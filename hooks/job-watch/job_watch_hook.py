#!/usr/bin/env python3
"""job-watch hook wrapper: UserPromptSubmit, Stop and SubagentStop.

    job_watch_hook.py prompt | stop | subagent-stop     (hook JSON on stdin)

Fast path: with no registered job, prompt and stop print nothing and exit 0 without
starting PowerShell. Otherwise it runs `job-watch.ps1 check -Json` and maps the result to
the hook protocol:
  prompt         unhealthy/done jobs -> additionalContext only (one channel). Every alert is
                 acknowledged by this very check (-AckShown), so it is shown once. A missing
                 watcher is mentioned once per job. With no registered job: total silence.
  stop           unhealthy, not yet acknowledged, not yet blocked once -> {"decision":"block"}
                 (and acknowledged by that block); also blocks ONCE per job while it has no
                 live `watch <name>` / `watch-all` process, with the command to run.
  subagent-stop  same block, but only for jobs whose owner text names this agent. Otherwise
                 silent; when jobs are registered it leaves a flag, and the first prompt after
                 it carries one short line listing them. With no job it does nothing at all.
                 It must NOT use additionalContext: the docs say that keeps the subagent running.

An internal error (timeout, crash) is always logged to hook-errors.log and the hook exits 0:
a broken watch hook must never lock the user out. The user sees it (systemMessage, never the
model) at most once per session. stdlib only.

Manager guard (../manager-guard): while it applies, the main agent can run no command, so
the texts tell it to have a subagent run `watch`. The watcher is asked for once per job
(prompt or stop, whichever comes first), guard or not, so a main agent that has delegated is
never blocked again while the subagent starts it. A finished job whose line was printed to a
watcher (hence to a subagent) is also left in notices/, and the next prompt hook of the
session that ran the watcher (the subagent's return is such a prompt) reports it once.
"""
import glob, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get("CLAUDE_JOB_WATCH_DIR") or os.path.join(os.path.expanduser("~"), ".claude", "job-watch")
JOBS = os.path.join(BASE, "jobs")
PS1 = os.path.join(HERE, "job-watch.ps1")
NOTICES = os.path.join(BASE, "notices")
TIMEOUT = 15
NOTICE_ORPHAN_HOURS = 24
_SESSION = {}


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))
    sys.stdout.flush()


def guarded(data):
    """True while the manager guard applies to this session's main agent."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "manager-guard"))
    try:
        import manager_guard
    except ImportError:
        return False
    return not manager_guard.exempt() and not manager_guard.is_off(data.get("session_id"))


def how_text(names, delegate):
    """What to do about unhealthy jobs. The alert is already acknowledged: nothing to run afterwards."""
    if delegate:
        return "Have a subagent investigate or resume %s and tell the user (alert already acknowledged)." % ", ".join(names)
    return "Investigate or resume %s and tell the user (alert already acknowledged)." % ", ".join(names)


def session_file(folder, data, suffix):
    sid = "".join(c for c in str(data.get("session_id") or "none") if c.isalnum() or c in "-_")
    return os.path.join(BASE, folder, sid + suffix)


def take_notices(data):
    """Lines of finished jobs reported to a watcher of this session (or orphaned); each once."""
    lines = []
    for p in sorted(glob.glob(os.path.join(NOTICES, "*.json"))):
        with open(p, encoding="utf-8-sig") as f:
            n = json.load(f)
        mine = n.get("session") == data.get("session_id")
        if mine or not n.get("session") or time.time() - os.path.getmtime(p) > NOTICE_ORPHAN_HOURS * 3600:
            lines.append(n["line"])
            os.remove(p)
    return lines


def job_key(j):
    return "%s@%s" % (j["name"], j.get("started", ""))


def not_yet_told(names, jobs, record):
    """Names for which nobody has yet been told "no live watcher" (once per job, any session)."""
    path = os.path.join(BASE, "asked", "watcher-asked.json")
    told = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            told = json.load(f)
    keys = {j["name"]: job_key(j) for j in jobs}
    due = [n for n in names if keys.get(n, n) not in told]
    if record and due:
        told.update((keys.get(n, n), time.time()) for n in due)
        told = {k: v for k, v in told.items() if time.time() - v < 30 * 86400}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(told, f)
    return due


def registered():
    jobs = []
    for p in sorted(glob.glob(os.path.join(JOBS, "*.json"))):
        with open(p, encoding="utf-8-sig") as f:
            j = json.load(f)
        jobs.append(j)
    return jobs


def listing_text(jobs):
    names = "; ".join("%s (%s)" % (j["name"], j.get("owner", "?")) for j in jobs)
    return "Registered long jobs: %s. A long job not listed is unwatched." % names


def pid_alive(pid):
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        if not k.GetExitCodeProcess(h, ctypes.byref(code)):
            raise OSError("GetExitCodeProcess failed for pid %s" % pid)
        return code.value == 259                        # STILL_ACTIVE
    finally:
        k.CloseHandle(h)


def live_watch_scopes():
    """Scopes (job name or '*') of watchers whose process is still alive; stale files are removed."""
    scopes = set()
    for p in glob.glob(os.path.join(BASE, "watchers", "*.json")):
        with open(p, encoding="utf-8-sig") as f:
            w = json.load(f)
        if pid_alive(w["pid"]):
            scopes.add(w["scope"])
        else:
            os.remove(p)
    return scopes


def unwatched(res):
    """Names of registered, unfinished jobs that no live background watcher covers."""
    scopes = live_watch_scopes()
    if "*" in scopes:
        return []
    return [r["name"] for r in res if r["name"] not in scopes and not r.get("finished") and r["status"] != "done"]


def arm_text(names, delegate):
    cmds = " ; ".join('pwsh -NoProfile -File "%s" watch %s' % (PS1, n) for n in names)
    if delegate:
        cmd = cmds if len(names) == 1 else 'pwsh -NoProfile -File "%s" watch-all' % PS1
        return ("NO LIVE BACKGROUND WATCHER for job(s): %s. Have ONE subagent start it (the agent that owns "
                "the job, by SendMessage, or a new Agent). Its brief: run with Bash, run_in_background true: %s "
                "-- then hand back at once, without polling. The watcher outlives that turn; when it exits you "
                "get a task notification and this hook tells you the outcome. If you have already delegated "
                "this, do nothing." % (", ".join(names), cmd))
    text = ("NO LIVE BACKGROUND WATCHER for job(s): %s. Start each with run_in_background (so its exit wakes you): %s"
            % (", ".join(names), cmds))
    if len(names) > 1:
        text += ' -- or one process for all jobs: pwsh -NoProfile -File "%s" watch-all' % PS1
    return text


def run_check(extra):
    pwsh = os.environ.get("JOB_WATCH_PWSH") or shutil.which("pwsh")
    if not pwsh:
        raise RuntimeError("pwsh (PowerShell 7) not found on PATH")
    cmd = [pwsh, "-NoProfile", "-NoLogo", "-NonInteractive", "-File", PS1, "check", "-Json"] + extra
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT)
    if r.returncode not in (0, 2):
        raise RuntimeError("job-watch.ps1 check exited %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[:500]))
    out = r.stdout.strip()
    if not out:
        raise RuntimeError("job-watch.ps1 check printed nothing (stderr: %s)" % r.stderr.strip()[:300])
    if r.stderr.strip():                      # e.g. toast failure: pass it on, do not hide it
        sys.stderr.write(r.stderr)
    return json.loads(out)


def main(mode):
    raw = sys.stdin.buffer.read().decode("utf-8-sig", errors="strict").strip()
    data = json.loads(raw) if raw else {}
    _SESSION["session_id"] = data.get("session_id")
    event = {"prompt": "UserPromptSubmit", "stop": "Stop", "subagent-stop": "SubagentStop"}[mode]

    jobs = registered()
    flag = session_file("stopped", data, ".flag")
    notices = take_notices(data) if mode == "prompt" and not data.get("agent_id") else []
    if not jobs and not notices:
        if os.path.exists(flag):
            os.remove(flag)                                     # a stale flag must not speak for an empty registry
        return                                                  # fast path: total silence, no PowerShell
    delegate = guarded(data)

    if mode == "prompt":
        res = run_check(["-AckShown"]) if jobs else []
        lines = notices + [r["line"] for r in res if r["status"] in ("unhealthy", "stopblock", "done")]
        bad = [r["name"] for r in res if r["status"] in ("unhealthy", "stopblock")]
        missing = not_yet_told(unwatched(res), jobs, record=True)
        if missing:
            lines.append(arm_text(missing, delegate))
        if os.path.exists(flag):                      # a subagent of this session stopped since its last prompt
            os.remove(flag)
            lines.append(listing_text(jobs))
        if lines:
            text = "JOB-WATCH: " + "\n".join(lines)
            if bad:
                text += "\n" + how_text(bad, delegate)
            emit({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}})
        return

    if data.get("stop_hook_active") and mode != "subagent-stop":
        return                                                  # already continuing because of a stop hook
    if mode == "stop":
        res = run_check(["-StopMode"])
    elif data.get("stop_hook_active"):
        res = []
    else:
        tokens = [t for t in (data.get("agent_id"), data.get("agent_type")) if t]
        res = run_check(["-StopMode", "-OwnerAny", ",".join(tokens)]) if jobs and tokens else []
    blocked = [r["line"] for r in res if r["status"] == "stopblock"]
    bad = [r["name"] for r in res if r["status"] == "stopblock"]
    if mode == "stop":
        missing = not_yet_told(unwatched(res), jobs, record=True)
        if missing:
            blocked.append(arm_text(missing, delegate))

    if blocked:
        head = "a registered job is unhealthy. " if bad else ""
        # A subagent can run the commands itself, so only the main agent is told to delegate.
        how = how_text(bad, delegate and mode == "stop") + "\n" if bad else ""
        emit({"decision": "block", "reason": "JOB-WATCH: " + head + " ".join(blocked) + "\n" + how + listing_text(jobs)})
    elif mode == "subagent-stop":
        if not data.get("agent_type") or not jobs:
            return                                              # internal agent, or nothing registered: silent
        os.makedirs(os.path.dirname(flag), exist_ok=True)
        with open(flag, "w", encoding="utf-8") as f:
            f.write("%s %s" % (data.get("agent_type", "?"), data.get("agent_id", "?")))


def warn_once(data):
    """True the first time in this session: the user sees one error warning per session, not one per event."""
    path = session_file("errwarned", data, ".flag")
    if os.path.exists(path):
        return False
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").close()
    except OSError:
        pass
    return True


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if mode not in ("prompt", "stop", "subagent-stop"):
            raise RuntimeError("usage: job_watch_hook.py prompt|stop|subagent-stop")
        main(mode)
    except Exception as e:                                      # logged, non-blocking, user-visible once per session
        msg = "JOB-WATCH HOOK ERROR (%s): %s: %s. Job monitoring was not working for this event." % (mode, type(e).__name__, e)
        try:
            os.makedirs(BASE, exist_ok=True)
            with open(os.path.join(BASE, "hook-errors.log"), "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), msg))
        except OSError as le:
            msg += " (could not write hook-errors.log: %s)" % le
        if warn_once(_SESSION):
            emit({"systemMessage": msg + " Further errors this session go to hook-errors.log only."})
        sys.stderr.write(msg + "\n")
        sys.exit(0)
