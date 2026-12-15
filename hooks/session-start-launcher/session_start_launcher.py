#!/usr/bin/env python3
"""SessionStart launcher: runs the two SessionStart hooks that both move folders
under ~\\.claude\\projects, one after the other instead of in parallel.

Why: Claude Code runs all matching hooks of an event in parallel. On a fresh
Orca worktree startup, orca-worktree-junction (makes the worktree's encoded
project folder a junction) and session-colocate (moves the session's temp data
into <project folder>\\<session-id>\\) could race on the same folder.

Order, with the same stdin JSON passed unchanged to each child:
  1. orca-worktree-junction/orca_worktree_junction.py  ONLY when source == "startup"
  2. session-colocate/session_colocate.py              always

Both always run (SessionStart cannot block, and a failure of the first must not
prevent co-location).

Combining results:
  * exit code: the highest child exit code (0 if both 0; 2 if either returned 2).
  * stderr: each child's stderr is forwarded to stderr, in order (Claude Code
    shows it to the user when the exit code is 2).
  * stdout: children's stdout is normally empty. If only one child printed
    something, it is passed through byte for byte. If both did and both are JSON
    objects, they are merged into one object: "systemMessage" and
    hookSpecificOutput.additionalContext are joined with a newline, every other
    key is taken from the later child. If they are not all JSON objects, the
    outputs are concatenated in order, separated by a newline (SessionStart
    stdout is added to the context as plain text).
  * a child that cannot be started, or times out (30 s each), counts as exit 2
    with a message on stderr.

Stdlib only. Test overrides: SESSION_START_LAUNCHER_JUNCTION and
SESSION_START_LAUNCHER_COLOCATE replace the child script paths (never set in
production).
"""
import json
import os
import subprocess
import sys

HOOKS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JUNCTION = os.environ.get("SESSION_START_LAUNCHER_JUNCTION") or os.path.join(
    HOOKS, "orca-worktree-junction", "orca_worktree_junction.py")
COLOCATE = os.environ.get("SESSION_START_LAUNCHER_COLOCATE") or os.path.join(
    HOOKS, "session-colocate", "session_colocate.py")
CHILD_TIMEOUT = 30


def run_child(script, raw):
    try:
        r = subprocess.run([sys.executable, script], input=raw, capture_output=True,
                           timeout=CHILD_TIMEOUT)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return 2, b"", f"session-start-launcher: {script} timed out after {CHILD_TIMEOUT} s\n".encode()
    except Exception as exc:  # cannot start
        return 2, b"", f"session-start-launcher: could not run {script}: {exc}\n".encode()


def combine_stdout(outs):
    outs = [o for o in outs if o.strip()]
    if len(outs) <= 1:
        return outs[0] if outs else b""
    try:
        objs = [json.loads(o) for o in outs]
        if not all(isinstance(o, dict) for o in objs):
            raise ValueError("not all objects")
    except ValueError:
        return b"\n".join(o.rstrip(b"\r\n") for o in outs) + b"\n"
    merged = {}
    for o in objs:
        for k, v in o.items():
            if k == "systemMessage" and "systemMessage" in merged:
                merged[k] = merged[k] + "\n" + v
            elif k == "hookSpecificOutput" and isinstance(v, dict) and isinstance(merged.get(k), dict):
                h = dict(merged[k])
                for hk, hv in v.items():
                    if hk == "additionalContext" and "additionalContext" in h:
                        h[hk] = h[hk] + "\n" + hv
                    else:
                        h[hk] = hv
                merged[k] = h
            else:
                merged[k] = v
    return (json.dumps(merged) + "\n").encode()


def main():
    raw = sys.stdin.buffer.read()
    try:
        source = json.loads(raw).get("source")
    except Exception:
        source = None  # unparsable input: skip the junction hook; colocate reports the error itself
    scripts = []
    if source == "startup":
        scripts.append(JUNCTION)
    scripts.append(COLOCATE)
    code, outs = 0, []
    for s in scripts:
        rc, out, err = run_child(s, raw)
        code = max(code, rc)
        outs.append(out)
        if err:
            sys.stderr.buffer.write(err)
            sys.stderr.buffer.flush()
    sys.stdout.buffer.write(combine_stdout(outs))
    sys.stdout.buffer.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
