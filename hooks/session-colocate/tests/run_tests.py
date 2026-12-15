"""End-to-end tests for session_colocate.py (Windows, Python >= 3.12).

    python hooks/session-colocate/tests/run_tests.py

Runs the hook as a subprocess against fake temp/projects trees. Fixtures and the
hook log (via SESSION_COLOCATE_LOG) go to a fresh dir under %TEMP%, never into
the repo; it is deleted when every case passes and kept for inspection otherwise.
Exit code 0 = all passed, 1 = at least one failure.
"""
import json, os, shutil, subprocess, sys, tempfile, _winapi

HOOK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "session_colocate.py")
PY = sys.executable
WORK = tempfile.mkdtemp(prefix="session-colocate-tests-")
BASE = os.path.join(WORK, "trees")
LOG = os.path.join(WORK, "test.log")


def rm(p):
    if os.path.isjunction(p) or os.path.islink(p):
        os.rmdir(p)
    elif os.path.exists(p):
        # remove junctions inside first so rmtree never follows them
        for root, dirs, _ in os.walk(p):
            for d in dirs:
                q = os.path.join(root, d)
                if os.path.isjunction(q):
                    os.rmdir(q)
        shutil.rmtree(p)


def setup(case, sid="sess-0001"):
    root = os.path.join(BASE, case)
    rm(root)
    temp_proj = os.path.join(root, "temp", "claude", "f--proj")
    proj = os.path.join(root, "home", ".claude", "projects", "F--proj")
    os.makedirs(temp_proj)
    os.makedirs(proj)
    open(os.path.join(proj, sid + ".jsonl"), "w").close()
    return dict(sid=sid, temp=os.path.join(temp_proj, sid), target=os.path.join(proj, sid),
                payload={"session_id": sid, "source": "startup", "hook_event_name": "SessionStart",
                         "transcript_path": os.path.join(proj, sid + ".jsonl"),
                         "scratchpad_dir": os.path.join(temp_proj, sid, "scratchpad")})


def run(payload):
    env = dict(os.environ, SESSION_COLOCATE_LOG=LOG)
    r = subprocess.run([PY, HOOK], input=json.dumps(payload), capture_output=True, text=True, env=env)
    return r.returncode, r.stderr.strip()


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def read(p):
    with open(p) as f:
        return f.read()


results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))


# 1 fresh: no temp dir
c = setup("fresh")
rc, err = run(c["payload"])
check("fresh: exit 0", rc == 0, err)
check("fresh: junction -> target", os.path.isjunction(c["temp"]) and os.path.samefile(c["temp"], c["target"]))
write(os.path.join(c["temp"], "scratchpad", "x.txt"), "via-junction")
check("fresh: write-through", read(os.path.join(c["target"], "scratchpad", "x.txt")) == "via-junction")

# 2 temp dir with scratchpad + tasks files, no target
c = setup("move")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
write(os.path.join(c["temp"], "scratchpad", "sub", "b.txt"), "B")
write(os.path.join(c["temp"], "tasks", "t1.output"), "T")
rc, err = run(c["payload"])
check("move: exit 0", rc == 0, err)
check("move: junction", os.path.isjunction(c["temp"]))
check("move: files in target", read(os.path.join(c["target"], "scratchpad", "sub", "b.txt")) == "B"
      and read(os.path.join(c["target"], "tasks", "t1.output")) == "T")
check("move: readable via junction", read(os.path.join(c["temp"], "scratchpad", "a.txt")) == "A")
write(os.path.join(c["target"], "tasks", "new.txt"), "N")
check("move: target write visible via junction", read(os.path.join(c["temp"], "tasks", "new.txt")) == "N")
check("move: no staging left", not os.path.lexists(c["temp"] + ".colocate-staging"))

# 3 merge with existing subagents/tool-results, plus overlapping dir name
c = setup("merge")
write(os.path.join(c["target"], "subagents", "agent-1.jsonl"), "S")
write(os.path.join(c["target"], "tool-results", "r1.txt"), "R")
write(os.path.join(c["target"], "scratchpad", "pre-existing.txt"), "P")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
write(os.path.join(c["temp"], "tasks", "t.txt"), "T")
rc, err = run(c["payload"])
check("merge: exit 0", rc == 0, err)
check("merge: all present", all(os.path.isfile(os.path.join(c["target"], *p)) for p in [
    ("subagents", "agent-1.jsonl"), ("tool-results", "r1.txt"), ("scratchpad", "pre-existing.txt"),
    ("scratchpad", "a.txt"), ("tasks", "t.txt")]))
check("merge: junction", os.path.isjunction(c["temp"]) and os.path.samefile(c["temp"], c["target"]))

# 4 rerun idempotency (resume) on merge case
before = sorted(os.listdir(c["target"]))
p = dict(c["payload"], source="resume")
rc, err = run(p)
check("resume: exit 0 noop", rc == 0, err)
check("resume: unchanged", sorted(os.listdir(c["target"])) == before and os.path.isjunction(c["temp"]))
rc, err = run(dict(c["payload"], source="compact"))
check("compact rerun: exit 0", rc == 0, err)

# 5 file collision: must fail, no data lost, nothing moved
c = setup("collision")
write(os.path.join(c["target"], "scratchpad", "a.txt"), "TARGET")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "TEMP")
write(os.path.join(c["temp"], "scratchpad", "other.txt"), "O")
rc, err = run(c["payload"])
check("collision: exit 2", rc == 2, err)
check("collision: message names file", "a.txt" in err, err)
check("collision: both copies intact, nothing moved",
      read(os.path.join(c["target"], "scratchpad", "a.txt")) == "TARGET"
      and read(os.path.join(c["temp"], "scratchpad", "a.txt")) == "TEMP"
      and os.path.isfile(os.path.join(c["temp"], "scratchpad", "other.txt"))
      and not os.path.exists(os.path.join(c["target"], "scratchpad", "other.txt"))
      and not os.path.isjunction(c["temp"]))

# 5b dir-vs-file type collision
c = setup("typecollision")
write(os.path.join(c["target"], "tasks"), "i am a file")
write(os.path.join(c["temp"], "tasks", "t.txt"), "T")
rc, err = run(c["payload"])
check("type collision: exit 2, intact", rc == 2 and os.path.isfile(os.path.join(c["temp"], "tasks", "t.txt")), err)

# 6 junction pointing elsewhere
c = setup("elsewhere")
other = os.path.join(BASE, "elsewhere", "other-target")
os.makedirs(other)
write(os.path.join(other, "keep.txt"), "K")
_winapi.CreateJunction(other, c["temp"])
rc, err = run(c["payload"])
check("elsewhere: exit 2", rc == 2, err)
check("elsewhere: untouched", os.path.isjunction(c["temp"]) and os.path.samefile(c["temp"], other)
      and read(os.path.join(other, "keep.txt")) == "K" and not os.path.exists(c["target"]))

# 7 open handle: cwd of a child process inside temp dir blocks rename
c = setup("openhandle")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
holder = subprocess.Popen([PY, "-c", "import time; time.sleep(30)"], cwd=os.path.join(c["temp"], "scratchpad"))
try:
    rc, err = run(c["payload"])
finally:
    holder.kill(); holder.wait()
check("open handle: exit 2, nothing moved", rc == 2 and read(os.path.join(c["temp"], "scratchpad", "a.txt")) == "A"
      and not os.path.isjunction(c["temp"]), err)

# 8 missing scratchpad_dir -> documented skip
c = setup("noscratch")
p = dict(c["payload"]); del p["scratchpad_dir"]
rc, err = run(p)
check("no scratchpad_dir: exit 0 skip", rc == 0 and not os.path.exists(c["temp"]), err)

# 9 inconsistent input (scratchpad parent not named after session) -> fail
c = setup("badinput")
p = dict(c["payload"], session_id="other-id")
rc, err = run(p)
check("bad input: exit 2", rc == 2, err)

# ---- new scratchpad form: %TEMP%\claude\s\<12 digits>\scratchpad ----
def setup_new(case, sid="sess-0001", digits="123456789012"):
    root = os.path.join(BASE, case)
    rm(root)
    claude = os.path.join(root, "temp", "claude")
    proj = os.path.join(root, "home", ".claude", "projects", "F--proj")
    os.makedirs(os.path.join(claude, "s"))
    os.makedirs(proj)
    open(os.path.join(proj, sid + ".jsonl"), "w").close()
    temp = os.path.join(claude, "s", digits)
    return dict(sid=sid, digits=digits, claude=claude, temp=temp, base=os.path.join(proj, sid),
                target=os.path.join(proj, sid, "scratchpads", digits),
                legacy=os.path.join(claude, "abcdef0123456789", sid),
                payload={"session_id": sid, "source": "startup", "hook_event_name": "SessionStart",
                         "transcript_path": os.path.join(proj, sid + ".jsonl"),
                         "scratchpad_dir": os.path.join(temp, "scratchpad")})


# 10 new form, fresh (no temp dir yet)
c = setup_new("new-fresh")
rc, err = run(c["payload"])
check("new fresh: exit 0", rc == 0, err)
check("new fresh: junction s/<digits> -> <sid>/scratchpads/<digits>",
      os.path.isjunction(c["temp"]) and os.path.samefile(c["temp"], c["target"]))
write(os.path.join(c["temp"], "scratchpad", "x.txt"), "via-junction")
check("new fresh: write-through", read(os.path.join(c["target"], "scratchpad", "x.txt")) == "via-junction")

# 11 new form, existing scratchpad moved; resume/compact reuse the same folder (no-op)
c = setup_new("new-move")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
write(os.path.join(c["temp"], "scratchpad", "sub", "b.txt"), "B")
rc, err = run(c["payload"])
check("new move: exit 0", rc == 0, err)
check("new move: files in target", read(os.path.join(c["target"], "scratchpad", "sub", "b.txt")) == "B"
      and read(os.path.join(c["target"], "scratchpad", "a.txt")) == "A")
check("new move: junction, no staging", os.path.isjunction(c["temp"])
      and not os.path.lexists(c["temp"] + ".colocate-staging"))
rc, err = run(dict(c["payload"], source="resume"))
check("new resume: exit 0 noop", rc == 0 and os.path.isjunction(c["temp"]), err)
rc, err = run(dict(c["payload"], source="compact"))
check("new compact: exit 0 noop", rc == 0, err)

# 12 new form + old-form data (tasks, started, images) in the unknown project-hash folder
c = setup_new("new-legacy")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
write(os.path.join(c["legacy"], "tasks", "t1.output"), "T")
write(os.path.join(c["legacy"], "started", "s1"), "S")
# a different session's folder under another hash must be left alone
write(os.path.join(c["claude"], "abcdef0123456789", "other-sess", "tasks", "o.output"), "O")
rc, err = run(c["payload"])
check("new+legacy: exit 0", rc == 0, err)
check("new+legacy: one conversation folder holds scratchpad, tasks, started",
      read(os.path.join(c["target"], "scratchpad", "a.txt")) == "A"
      and read(os.path.join(c["base"], "tasks", "t1.output")) == "T"
      and read(os.path.join(c["base"], "started", "s1")) == "S")
check("new+legacy: legacy path is a junction to <sid>",
      os.path.isjunction(c["legacy"]) and os.path.samefile(c["legacy"], c["base"]))
check("new+legacy: other session untouched",
      read(os.path.join(c["claude"], "abcdef0123456789", "other-sess", "tasks", "o.output")) == "O")
rc, err = run(dict(c["payload"], source="resume"))
check("new+legacy: rerun exit 0 noop", rc == 0, err)

# 13 second scratchpad for the same session id (other digits) and an old-form scratchpad: no overwrite
c = setup_new("new-second")
write(os.path.join(c["base"], "scratchpad", "old-form.txt"), "OLD")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
rc, err = run(c["payload"])
c2 = dict(c, digits="999999999999")
c2["temp"] = os.path.join(c["claude"], "s", "999999999999")
write(os.path.join(c2["temp"], "scratchpad", "b.txt"), "B")
p2 = dict(c["payload"], scratchpad_dir=os.path.join(c2["temp"], "scratchpad"))
rc2, err2 = run(p2)
check("new second: both exit 0", rc == 0 and rc2 == 0, err + err2)
check("new second: both scratchpads kept, old-form scratchpad untouched",
      read(os.path.join(c["base"], "scratchpads", "123456789012", "scratchpad", "a.txt")) == "A"
      and read(os.path.join(c["base"], "scratchpads", "999999999999", "scratchpad", "b.txt")) == "B"
      and read(os.path.join(c["base"], "scratchpad", "old-form.txt")) == "OLD")

# 14 new form collision: file already in target -> fail, nothing moved
c = setup_new("new-collision")
write(os.path.join(c["target"], "scratchpad", "a.txt"), "TARGET")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "TEMP")
rc, err = run(c["payload"])
check("new collision: exit 2, intact", rc == 2 and read(os.path.join(c["temp"], "scratchpad", "a.txt")) == "TEMP"
      and read(os.path.join(c["target"], "scratchpad", "a.txt")) == "TARGET"
      and not os.path.isjunction(c["temp"]), err)

# 15 new form, open handle on scratchpad: exit 2, nothing moved; legacy job still done
c = setup_new("new-openhandle")
write(os.path.join(c["temp"], "scratchpad", "a.txt"), "A")
write(os.path.join(c["legacy"], "tasks", "t1.output"), "T")
holder = subprocess.Popen([PY, "-c", "import time; time.sleep(30)"], cwd=os.path.join(c["temp"], "scratchpad"))
try:
    rc, err = run(c["payload"])
finally:
    holder.kill(); holder.wait()
check("new open handle: exit 2, scratchpad not moved", rc == 2 and not os.path.isjunction(c["temp"])
      and read(os.path.join(c["temp"], "scratchpad", "a.txt")) == "A", err)
check("new open handle: legacy job still ran", read(os.path.join(c["base"], "tasks", "t1.output")) == "T")

# 16 new form, s\<digits> is a junction elsewhere -> fail
c = setup_new("new-elsewhere")
other = os.path.join(BASE, "new-elsewhere", "other-target")
os.makedirs(other)
_winapi.CreateJunction(other, c["temp"])
rc, err = run(c["payload"])
check("new elsewhere: exit 2, untouched", rc == 2 and os.path.samefile(c["temp"], other), err)

# 17 bad new-form input: digits wrong length, or parent not 's'
c = setup_new("new-bad")
bad1 = dict(c["payload"], scratchpad_dir=os.path.join(c["claude"], "s", "12345", "scratchpad"))
bad2 = dict(c["payload"], scratchpad_dir=os.path.join(c["claude"], "x", "123456789012", "scratchpad"))
r1, r2 = run(bad1), run(bad2)
check("new bad input: exit 2 twice", r1[0] == 2 and r2[0] == 2, r1[1] + r2[1])


for name, ok, detail in results:
    print(("PASS " if ok else "FAIL ") + name + (("  | " + detail[:300]) if (detail and not ok) or name.endswith("exit 2") else ""))
passed = sum(ok for _, ok, _ in results)
print(f"{passed}/{len(results)} passed")
if passed == len(results):
    rm(WORK)
else:
    print(f"fixtures and log kept in {WORK}")
sys.exit(0 if passed == len(results) else 1)
