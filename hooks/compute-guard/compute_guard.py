#!/usr/bin/env python3
"""Compute guard: heavy modelling work goes to the compute server, not to the PC.

    compute_guard.py        PreToolUse hook for Bash and PowerShell (reads the hook JSON on stdin)

Denies (and prints the exact runner command) when the command would run, on this machine:
  - python on a script / -c code / stdin that imports build123d, OCP, cadquery, ocp_vscode, trimesh or manifold3d
    (directly or through local modules, two levels deep), inside a project that has config/compute.json or cad/params.py,
    or under a folder named cad;
  - pytest in such a project when the selected tests (or what they import locally) import those libraries;
  - the headless OrcaSlicer command line (--slice, --export-*, --outputdir).
Never blocks: the runner itself, ssh/scp/git, editing, python -c without those imports or that only prints a library version,
imports that occur only in comments or strings (ast is used where the file parses), Blender, GUI OrcaSlicer, pytest in projects
without such tests, and the display-only viewer script scripts/view_step.py while its content equals the cad-modeling template
(normalised sha256 below; a renamed build script does not match). Viewer flow: build on the runner, pull the STEP, view it here.

No runner configured on this machine (no server.json in the runner folder) = no-op.
Server unreachable: the call is still denied, with a message telling the agent to ask the user (never silently run locally).
User override (agents must never set these): environment variable COMPUTE_GUARD=off in the Claude Code session, or the
file ~/.claude/state/compute-guard/off.
Fails open: on bad input or a crash it logs to stderr and ~/.claude/state/compute-guard/guard.log and exits 1 (the call proceeds).
stdlib only.
"""
import ast, hashlib, json, os, re, subprocess, sys, time
from pathlib import Path

HOME = Path.home()
RUNNER_DIR = HOME / ".claude" / "skills" / "private-compute-server"
RUNNER = RUNNER_DIR / "compute.py"
SERVER_JSON = Path(os.environ.get("COMPUTE_SERVER_CONFIG") or RUNNER_DIR / "server.json")
STATE = Path(os.environ.get("COMPUTE_GUARD_DIR") or HOME / ".claude" / "state" / "compute-guard")

CAD_RE = re.compile(r"^[ \t]*(?:import|from)[ \t]+(?:build123d|OCP|cadquery|ocp_vscode|trimesh|manifold3d)\b", re.M)
INLINE_CAD_RE = re.compile(r"\b(?:import|from)[ \t]+(?:build123d|OCP|cadquery|ocp_vscode|trimesh|manifold3d)\b")
LOCAL_IMPORT_RE = re.compile(r"^[ \t]*(?:from[ \t]+([A-Za-z_][\w.]*)[ \t]+import|import[ \t]+([A-Za-z_][\w.]*))", re.M)
PREFILTER = re.compile(r"python|pytest|py\.test|\bpy\b|\.py\b|orca|\buv\b", re.I)
ORCA_CLI_FLAGS = {"--slice", "--outputdir", "--export-3mf", "--export-slicedata", "--export-settings", "--min-save", "--load-settings"}
PY_NAMES = re.compile(r"^(python[\d.]*|pythonw|py)$", re.I)
BUDGET_S = 0.25
CAD_MODS = {"build123d", "OCP", "cadquery", "ocp_vscode", "trimesh", "manifold3d"}
# normalised sha256 (CRLF to LF, trailing blanks stripped) of cad-modeling/templates/project/scripts/view_step.py
VIEWER_SHA256 = {"ec391e612c8c9f8606ba66e17a75caede657165af9f904f0ad3b805aa95d719a"}
HEREDOC_RE = re.compile(r"^([^\n]*?)<<-?[ \t]*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n[ \t]*\2[ \t]*$", re.M | re.S)


def log(msg):
    print("compute-guard: " + msg, file=sys.stderr)
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        with open(STATE / "guard.log", "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


# ---------------------------------------------------------------- command parsing
def split_segments(cmd):
    """Split on && || ; | & and newlines outside quotes. Returns a list of (segment, separator_before)."""
    segs, cur, q, i, n = [], [], None, 0, len(cmd)
    while i < n:
        c = cmd[i]
        if q:
            cur.append(c)
            if c == q:
                q = None
        elif c in "'\"":
            q = c; cur.append(c)
        elif c in ";|&\n":
            if c in "|&" and i + 1 < n and cmd[i + 1] == c:
                i += 1
            segs.append("".join(cur)); cur = []
        else:
            cur.append(c)
        i += 1
    segs.append("".join(cur))
    return [x.strip() for x in segs if x.strip()]


def tokenize(seg):
    toks, cur, q, has = [], [], None, False
    for c in seg:
        if q:
            if c == q:
                q = None
            else:
                cur.append(c)
        elif c in "'\"":
            q = c; has = True
        elif c.isspace():
            if cur or has:
                toks.append("".join(cur)); cur = []; has = False
        else:
            cur.append(c)
    if cur or has:
        toks.append("".join(cur))
    return toks


def base(tok):
    return re.split(r"[\\/]", tok)[-1].lower()


def strip_exe(name):
    return name[:-4] if name.endswith(".exe") else name


def unwrap(toks):
    """Strip wrappers (nice, env, uv run, cmd /c, start, ...). Returns ('inner', string) for nested shells or ('cmd', toks)."""
    for _ in range(12):
        while toks and (re.fullmatch(r"[A-Za-z_]\w*=.*", toks[0]) or toks[0] in ("&", ".", "call", "exec", "command")):
            toks = toks[1:]
        if not toks:
            return "cmd", []
        p = strip_exe(base(toks[0]))
        rest = toks[1:]
        if p in ("nice", "ionice", "time", "nohup", "setsid", "sudo", "chrt", "taskset", "timeout", "stdbuf"):
            while rest and (rest[0].startswith("-") or (p == "nice" and False)):
                opt = rest[0]
                rest = rest[1:]
                if opt in ("-n", "-c", "-p", "-s", "-k") and rest:
                    rest = rest[1:]
            if p in ("taskset", "timeout", "chrt") and rest and re.fullmatch(r"[\d.,smhd-]+|0x[0-9a-f]+", rest[0]):
                rest = rest[1:]
            toks = rest; continue
        if p == "env":
            while rest and (rest[0].startswith("-") or re.fullmatch(r"[A-Za-z_]\w*=.*", rest[0])):
                rest = rest[1:]
            toks = rest; continue
        if p in ("cmd", "bash", "sh", "zsh", "pwsh", "powershell"):
            for i, t in enumerate(rest):
                tl = t.lower()
                if tl in ("/c", "/k", "-c", "-command", "-lc", "-ec") and i + 1 < len(rest):
                    return "inner", " ".join(rest[i + 1:])
                if tl in ("-file", "-f"):
                    return "cmd", ["__allowed_script__"]
            return "cmd", toks
        if p == "start":
            while rest and rest[0].startswith("/"):
                rest = rest[1:]
            toks = rest; continue
        if p == "start-process":
            fp, al, i = None, [], 0
            while i < len(rest):
                t = rest[i]; tl = t.lower()
                if tl in ("-filepath",) and i + 1 < len(rest):
                    fp = rest[i + 1]; i += 2; continue
                if tl in ("-argumentlist",) and i + 1 < len(rest):
                    al = tokenize(rest[i + 1]) if len(rest) == i + 2 else rest[i + 1:]
                    break
                if t.startswith("-"):
                    i += 1; continue
                if fp is None:
                    fp = t
                else:
                    al = rest[i:]; break
                i += 1
            toks = ([fp] if fp else []) + al; continue
        if p == "uv":
            if rest and rest[0] == "run":
                rest = rest[1:]
                valued = {"--with", "--python", "-p", "--project", "--directory", "--env-file", "--with-requirements", "--extra", "--group", "--index", "--with-editable"}
                while rest and rest[0].startswith("-"):
                    o = rest[0]; rest = rest[1:]
                    if o in valued and rest:
                        rest = rest[1:]
                toks = rest; continue
            return "cmd", toks
        if p == "conda" and rest[:1] == ["run"]:
            rest = rest[1:]
            while rest and rest[0].startswith("-"):
                o = rest[0]; rest = rest[1:]
                if o in ("-n", "-p", "--name", "--prefix") and rest:
                    rest = rest[1:]
            toks = rest; continue
        return "cmd", toks
    return "cmd", toks


def py_target(args):
    """Classify python arguments: ('c', code) | ('m', module, rest) | ('script', path, rest) | ('stdin',) | ('none',)."""
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-c" and i + 1 < len(args):
            return ("c", args[i + 1])
        if a == "-m" and i + 1 < len(args):
            return ("m", args[i + 1], args[i + 2:])
        if a in ("-W", "-X", "--check-hash-based-pycs") and i + 1 < len(args):
            i += 2; continue
        if a == "-":
            return ("stdin",)
        if a.startswith("-") or re.fullmatch(r"-?\d+(\.\d+)?", a):
            i += 1; continue
        return ("script", a, args[i + 1:])
    return ("stdin",)


# ---------------------------------------------------------------- import scan
def norm_hash(text):
    t = "\n".join(l.rstrip() for l in text.replace("\r\n", "\n").strip().split("\n"))
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def parse_imports(text):
    """(cad_import_found, [module names]) from import statements only. ast where the text parses, regex otherwise."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        cad = bool(CAD_RE.search(text))
        return cad, [(m.group(1) or m.group(2)) for m in LOCAL_IMPORT_RE.finditer(text)], None
    cad, mods = False, []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            names = [n.module]
        else:
            continue
        for nm in names:
            if nm.split(".")[0] in CAD_MODS:
                cad = True
            else:
                mods.append(nm)
    return cad, mods, tree


def only_version_print(tree):
    """True when the code only imports and prints version attributes (a quick version check, not modelling work)."""
    prints = 0
    for st in tree.body:
        if isinstance(st, (ast.Import, ast.ImportFrom)):
            continue
        if (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and isinstance(st.value.func, ast.Name)
                and st.value.func.id == "print"):
            versions = 0
            for n in ast.walk(st.value):
                if n is not st.value and isinstance(n, ast.Call):
                    return False
                if isinstance(n, ast.Attribute):
                    if n.attr.lower() not in ("__version__", "version"):
                        return False
                    versions += 1
                if isinstance(n, ast.Name) and n.id == "__version__":
                    versions += 1
            if not versions:
                return False
            prints += 1
            continue
        return False
    return prints > 0


def code_imports_cad(code):
    """For python -c code and heredoc bodies: CAD import that is not just a version check."""
    cad, _, tree = parse_imports(code)
    if not cad:
        return False
    return not (tree is not None and only_version_print(tree))


def stdin_code_imports_cad(cmd):
    """Python reading stdin: scan heredoc bodies attached to a python command line, else the whole text."""
    found = False
    for m in HEREDOC_RE.finditer(cmd):
        found = True
        if re.search(r"\b(?:python[\d.]*|py)(?:\.exe)?\b", m.group(1), re.I) and code_imports_cad(m.group(3)):
            return True
    return False if found else code_imports_cad(cmd)


class Scanner:
    def __init__(self):
        self.cache, self.t0, self.files = {}, time.time(), 0

    def timed_out(self):
        return time.time() - self.t0 > BUDGET_S or self.files > 40

    def read(self, p):
        try:
            self.files += 1
            return p.read_text(encoding="utf-8", errors="ignore")[:200000]
        except OSError:
            return ""

    def imports_cad(self, path, roots, depth=2, seen=None):
        seen = seen if seen is not None else set()
        key = str(path)
        if key in seen or self.timed_out():
            return False
        seen.add(key)
        text = self.read(path)
        if norm_hash(text) in VIEWER_SHA256:
            return False   # the display-only viewer template builds nothing
        cad, mods, _ = parse_imports(text)
        if cad:
            return True
        if depth <= 0:
            return False
        for modname in mods:
            mod = modname.split(".")
            for r in roots:
                for cand in (r.joinpath(*mod).with_suffix(".py"), r.joinpath(*mod) / "__init__.py"):
                    if cand.is_file() and self.imports_cad(cand, roots, depth - 1, seen):
                        return True
        return False


def project_root(start):
    p = Path(start)
    for d in [p, *p.parents]:
        if (d / "config" / "compute.json").is_file() or (d / "cad" / "params.py").is_file():
            return d
    return None


def in_cad_path(p):
    return any(x.lower() == "cad" for x in Path(p).parts)


# ---------------------------------------------------------------- decision
def inspect(cmd, cwd, sc, depth=0):
    """Return a verdict dict {kind, root, cwd, toks, orca} for the first heavy local command, else None."""
    cwd = Path(cwd)
    for seg in split_segments(cmd):
        toks = tokenize(seg)
        if not toks:
            continue
        head = strip_exe(base(toks[0]))
        if head in ("cd", "pushd", "set-location", "sl", "chdir"):
            arg = [t for t in toks[1:] if not t.startswith("/") and t.lower() not in ("-path", "-literalpath")]
            if arg:
                cwd = (cwd / arg[0]) if not Path(arg[0]).is_absolute() else Path(arg[0])
            continue
        if any("private-compute-server" in t or base(t) == "compute.py" for t in toks):
            continue
        kind, val = unwrap(toks)
        if kind == "inner":
            if depth < 3:
                v = inspect(val, cwd, sc, depth + 1)
                if v:
                    return v
            continue
        toks = val
        if not toks or toks == ["__allowed_script__"]:
            continue
        if base(toks[0]).endswith(".py"):   # `uv run script.py` or a script run directly
            toks = ["python"] + toks
        prog = strip_exe(base(toks[0]))
        args = toks[1:]
        if "orca" in prog and ("slicer" in prog or prog.startswith("orca")):
            if any(a.split("=")[0] in ORCA_CLI_FLAGS for a in args):
                return dict(kind="orca", cwd=cwd, toks=toks, root=project_root(cwd))
            continue
        is_py = bool(PY_NAMES.match(prog))
        if prog in ("pytest", "py.test"):
            v = pytest_verdict(args, cwd, sc, toks)
            if v:
                return v
            continue
        if not is_py:
            continue
        t = py_target(args)
        if t[0] == "m":
            if t[1] == "pytest":
                v = pytest_verdict(t[2], cwd, sc, toks)
                if v:
                    return v
                continue
            root = project_root(cwd)
            f = cwd / (t[1].replace(".", "/") + ".py")
            if f.is_file() and qualifies(root, f, cwd) and sc.imports_cad(f, [r for r in (root, cwd) if r]):
                return dict(kind="py", cwd=cwd, toks=toks, root=root)
            continue
        if t[0] == "c":
            if code_imports_cad(t[1]) and (project_root(cwd) or in_cad_path(cwd)):
                return dict(kind="py", cwd=cwd, toks=toks, root=project_root(cwd))
            continue
        if t[0] == "stdin":
            if stdin_code_imports_cad(cmd) and (project_root(cwd) or in_cad_path(cwd)):
                return dict(kind="py", cwd=cwd, toks=toks, root=project_root(cwd))
            continue
        if t[0] == "script":
            f = Path(t[1]) if Path(t[1]).is_absolute() else cwd / t[1]
            if not f.is_file():
                continue
            root = project_root(f.parent) or project_root(cwd)
            if qualifies(root, f, cwd) and sc.imports_cad(f, [r for r in (root, f.parent, cwd) if r]):
                return dict(kind="py", cwd=cwd, toks=toks, root=root)
    return None


def qualifies(root, f, cwd):
    return bool(root) or in_cad_path(f) or in_cad_path(cwd)


def pytest_verdict(args, cwd, sc, toks):
    root = project_root(cwd)
    if not root:
        return None
    targets, skip = [], False
    for a in args:
        if skip:
            skip = False; continue
        if a in ("-k", "-m", "-p", "-c", "--rootdir", "-o", "--maxfail", "-W"):
            skip = True; continue
        if a.startswith("-"):
            continue
        targets.append(a.split("::")[0])
    paths = []
    for t in targets or ["tests", "."]:
        p = Path(t) if Path(t).is_absolute() else cwd / t
        if p.is_file():
            paths.append(p)
        elif p.is_dir():
            paths += sorted(p.rglob("test_*.py"))[:40] + sorted(p.glob("conftest.py"))
        if paths and not targets:
            break
    roots = [r for r in (root, cwd) if r]
    for p in paths:
        if sc.imports_cad(p, roots + [p.parent]):
            return dict(kind="pytest", cwd=cwd, toks=toks, root=root)
    return None


def quote(s):
    return '"%s"' % s if re.search(r"[\s]", s) or not s else s


def runner_command(v):
    py = quote(sys.executable)
    run = quote(str(RUNNER))
    root = v.get("root")
    if v["kind"] == "orca":
        a = v["toks"][1:]
        f3 = next((x for x in a if x.lower().endswith(".3mf")), "<file.3mf relative to the project>")
        out = "<outdir>"
        for i, x in enumerate(a):
            if x == "--outputdir" and i + 1 < len(a):
                out = a[i + 1]
        proj = ("--project %s " % quote(str(root))) if root else ""
        return "%s %s %sslice %s %s   (outdir relative to the project; presets are the server's shared ones)" % (py, run, proj, quote(f3), quote(out))
    toks = list(v["toks"])
    if PY_NAMES.match(strip_exe(base(toks[0]))):
        toks[0] = "python"
    if strip_exe(base(toks[0])) in ("pytest", "py.test"):
        toks[0] = "pytest"
    line = " ".join(quote(t) for t in toks)
    proj = ("--project %s " % quote(str(root))) if root else ""
    rel = None
    if root:
        try:
            rel = Path(v["cwd"]).resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            rel = None
    if rel and rel != ".":
        return "%s %s %srun --sh %s" % (py, run, proj, quote(("cd %s && %s" % (rel, line)).replace('"', "'")))
    return "%s %s %srun -- %s" % (py, run, proj, line)


def reachable():
    """Fast ssh check, cached for 20 s. True when the server answers."""
    try:
        cfg = json.loads(SERVER_JSON.read_text(encoding="utf-8"))
        cache = STATE / "reach.json"
        try:
            c = json.loads(cache.read_text())
            if time.time() - c["t"] < 20:
                return c["ok"]
        except Exception:
            pass
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", cfg["ssh_target"], "true"],
                           capture_output=True, timeout=6)
        ok = r.returncode == 0
        STATE.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"t": time.time(), "ok": ok}))
        return ok
    except Exception:
        return False


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def main():
    try:
        if os.environ.get("COMPUTE_GUARD", "").strip().lower() == "off" or (STATE / "off").exists():
            return 0
        if not SERVER_JSON.is_file():
            return 0
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if data.get("tool_name") not in ("Bash", "PowerShell"):
            return 0
        cmd = (data.get("tool_input") or {}).get("command") or ""
        if not PREFILTER.search(cmd):
            return 0
        cwd = data.get("cwd") or os.getcwd()
        v = inspect(cmd, cwd, Scanner())
        if not v:
            return 0
        run = runner_command(v)
        what = {"py": "a Python script that builds or checks CAD models", "pytest": "pytest on tests that import CAD libraries",
                "orca": "headless OrcaSlicer slicing"}[v["kind"]]
        if not reachable():
            deny("Compute guard: this command runs %s locally, which is not allowed on this machine, and the compute server is "
                 "unreachable right now. Do not run it locally and do not look for a workaround: tell the user and ask what to do." % what)
            return 0
        deny("Compute guard: this command runs %s on the Windows PC. Run it on the compute server instead:\n  %s\n"
             "(pull results with: compute.py pull [--sub DIR]; they land in outputs/remote/). First time in a project: compute.py init. "
             "Only the user can lift this guard." % (what, run))
        return 0
    except Exception as e:
        log("ERROR, call NOT guarded: %s: %s" % (type(e).__name__, e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
