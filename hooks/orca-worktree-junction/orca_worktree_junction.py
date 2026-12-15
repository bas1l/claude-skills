#!/usr/bin/env python3
"""SessionStart hook (matcher "startup"): activate the orca-worktree-conversations skill.

When Claude Code starts inside an Orca linked worktree (ORCA_WORKTREE_PATH and
ORCA_ROOT_PATH set, different), make the worktree's encoded project folder a
junction into <main project folder>\\worktrees\\<name>\\ by running the skill's
setup-claude-junction.ps1.

  encoded folder is already a junction            -> nothing
  missing, or a real folder without .jsonl files  -> run the setup script
  real folder holding .jsonl files                -> nothing, log "migrate manually"

Silent on stdout (zero tokens). Always exits 0; failures are logged as ERROR in
orca_worktree_junction.log next to this script. Stdlib only, Python >= 3.12.
"""
import datetime
import os
import re
import subprocess
import sys
import time
import traceback

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HOOK_DIR, "orca_worktree_junction.log")
CLAUDE_DIR = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
SETUP = os.path.join(CLAUDE_DIR, "skills", "orca-worktree-conversations", "scripts", "setup-claude-junction.ps1")


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now().isoformat(timespec='milliseconds')} {msg}\n")


def encode(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def main():
    t0 = time.perf_counter()
    wt = os.environ.get("ORCA_WORKTREE_PATH")
    root = os.environ.get("ORCA_ROOT_PATH")
    if not wt or not root:
        return  # not an Orca terminal: stay quiet
    wt = os.path.abspath(wt).rstrip("\\/")
    root = os.path.abspath(root).rstrip("\\/")
    if os.path.normcase(wt) == os.path.normcase(root):
        return  # main checkout
    name = encode(wt)
    if len(name) > 200:
        log(f"ERROR encoded name {len(name)} chars > 200, skipping: {wt}")
        return
    link = os.path.join(CLAUDE_DIR, "projects", name)
    exists = os.path.lexists(link)
    if exists and os.path.isjunction(link):
        log(f"{wt}: already a junction, nothing to do ({(time.perf_counter()-t0)*1000:.0f} ms)")
        return
    if exists:
        jsonl = [n for n in os.listdir(link) if n.endswith(".jsonl")]
        if jsonl:
            log(f"{wt}: existing transcripts ({len(jsonl)} .jsonl), migrate manually")
            return
    state = "real folder without .jsonl" if exists else "folder did not exist"
    r = subprocess.run(
        ["pwsh", "-NoProfile", "-File", SETUP],
        env={**os.environ, "ORCA_WORKTREE_PATH": wt, "ORCA_ROOT_PATH": root},
        capture_output=True, text=True, timeout=25, stdin=subprocess.DEVNULL,
    )
    ms = (time.perf_counter() - t0) * 1000
    if r.returncode != 0:
        log(f"ERROR {wt}: setup exit {r.returncode} ({state}): {(r.stderr or r.stdout).strip()}")
    else:
        log(f"{wt}: {state} at SessionStart; setup ran OK in {ms:.0f} ms: {r.stdout.strip()}")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        try:
            log("ERROR " + traceback.format_exc().replace("\n", " | "))
        except BaseException:
            pass
    sys.exit(0)
