#!/usr/bin/env python3
"""Manager guard: the main conversation only delegates, it runs no work tool itself.

    manager_guard.py guard     PreToolUse: deny work tools on the main thread
    manager_guard.py prompt    UserPromptSubmit: `manager on|off|status` switch + reminder

Main thread = hook input without `agent_id` (Claude Code sets it only inside a subagent
or in-process teammate). `agent_type` is not used: it is also set by `claude --agent`.

Not guarded: CLAUDE_MANAGER_GUARD=off, headless `claude -p`
(CLAUDE_CODE_ENTRYPOINT=sdk-cli), and a session the user switched off. The switch is one
file per session id, written only for a prompt that is exactly the switch phrase. Task
notifications and peer messages arrive wrapped in tags, so they cannot match; a scheduled
prompt arrives bare, so CronCreate and ScheduleWakeup are denied (subagents too) when an
input is that phrase. Where the hook input carries `source` (Claude Code documents it as
optional; 2.1.334 does not send it), it must also be "user".
CLAUDE_MANAGER_GUARD=force is for tests only: it guards headless runs and lets a headless
prompt (source "sdk") use the switch.

Fails open: on unreadable input or a crash it writes to stderr and exits 1, which does not
block the call, so a broken guard cannot lock the user out. Once the input is read, a
missing session id or an unreadable state counts as guard ON. stdlib only.
"""
import json, os, re, sys

BASE = os.environ.get("CLAUDE_MANAGER_GUARD_DIR") or os.path.join(
    os.path.expanduser("~"), ".claude", "state", "manager-guard")

DENIED = {"Bash", "PowerShell", "Read", "Edit", "Write", "NotebookEdit", "Grep", "Glob",
          "WebFetch", "WebSearch", "Monitor"}
SCHEDULERS = {"CronCreate", "ScheduleWakeup"}
DENIED_PREFIXES = ("mcp__claude-in-chrome__",)

# The bare phrase is the supported form: Claude Code 2.1.334 rejects `/manager off` as an
# unknown command before any hook runs.
TRIGGER = re.compile(r"/?manager[ ]+(on|off|status)", re.IGNORECASE)
HEADLESS_ENTRYPOINTS = {"sdk-cli"}

DENIAL = ("Manager guard: %s is forbidden in the main conversation. Do not retry it or look for "
          "another tool that does the same. Give this work to a subagent now: call Agent with a "
          "complete brief, or SendMessage to an agent that already has the context, then relay its "
          "report. For a skill's steps, give the worker the SKILL.md path; it returns every question or "
          "confirmation gate to you for the user.")
REMINDER_ON = ("[manager-guard] Manager only: do no task yourself, however small. Give every piece of "
               "work to a subagent (Agent, or SendMessage to a running one) and relay the result.")
REMINDER_OFF = ("[manager-guard] The user switched the manager-only rule off for this session: "
                "you may work directly.")


def mode():
    return os.environ.get("CLAUDE_MANAGER_GUARD", "").strip().lower()


def exempt():
    if mode() == "off":
        return True
    return mode() != "force" and os.environ.get("CLAUDE_CODE_ENTRYPOINT") in HEADLESS_ENTRYPOINTS


def flag(session_id):
    """Path of the session's off-flag, or None without a usable session id."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", session_id):
        return None
    return os.path.join(BASE, session_id + ".off")


def is_off(session_id):
    path = flag(session_id)
    return bool(path) and os.path.isfile(path)


def is_denied(tool):
    return tool in DENIED or tool.startswith(DENIED_PREFIXES)


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": reason}}))


def guard(data):
    tool = data["tool_name"]
    if tool in SCHEDULERS and any(isinstance(v, str) and TRIGGER.fullmatch(v.strip())
                                  for v in (data.get("tool_input") or {}).values()):
        deny("Manager guard: only the user may type the manager switch; do not schedule it.")
        return
    if data.get("agent_id") or not is_denied(tool) or is_off(data.get("session_id")):
        return
    deny(DENIAL % tool)


def switch(action, session_id):
    path = flag(session_id)
    if path is None:
        return "Manager guard: no usable session id, state unchanged (ON)"
    if action == "off":
        os.makedirs(BASE, exist_ok=True)
        with open(path, "w", encoding="utf-8"):
            pass
    elif action == "on" and os.path.exists(path):
        os.remove(path)
    return "Manager guard: %s for this session" % ("OFF" if is_off(session_id) else "ON")


def prompt(data):
    if data.get("agent_id"):
        return
    typed = {"user", None} | ({"sdk"} if mode() == "force" else set())
    m = TRIGGER.fullmatch((data.get("prompt") or "").strip())
    if m and data.get("source") in typed:
        # "block" erases the control phrase and shows the reason to the user.
        print(json.dumps({"decision": "block", "reason": switch(m.group(1).lower(), data.get("session_id"))}))
        return
    print(REMINDER_OFF if is_off(data.get("session_id")) else REMINDER_ON)


def main():
    try:
        if exempt():
            return 0
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        {"guard": guard, "prompt": prompt}[sys.argv[1]](data)
    except Exception as e:
        print("manager-guard ERROR, call NOT guarded: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
