"""SessionStart hook: show a reminder when a session starts in a given folder.

Reads a private reminders file (outside the repo), path from the environment
variable FOLDER_REMINDERS_FILE or default ~/.claude/private-notes/folder-reminders.json.
Format: a JSON list of {"folder": str, "message": str, "done_if_exists": str}.
An entry fires when the session cwd equals its folder (case-insensitive, normalised)
and the done_if_exists marker file does not exist. Output: systemMessage (shown to the
user) plus hookSpecificOutput.additionalContext (seen by Claude). Never blocks a session.
"""
import json
import os
import sys
import traceback
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def norm(p):
    return os.path.normcase(os.path.normpath(os.path.abspath(p))).rstrip("\\/")


def main():
    default = os.path.join(os.path.expanduser("~"), ".claude", "private-notes", "folder-reminders.json")
    path = os.environ.get("FOLDER_REMINDERS_FILE", default)
    if not os.path.isfile(path):
        return
    stdin = json.load(sys.stdin)
    cwd = stdin.get("cwd")
    if not cwd:
        return
    with open(path, encoding="utf-8") as f:
        entries = json.load(f)
    messages = []
    extras = []
    for e in entries:
        if norm(e["folder"]) != norm(cwd):
            continue
        if os.path.exists(e["done_if_exists"]):
            continue
        messages.append(e["message"])
        extras.append(e.get("context_extra", ""))
    if not messages:
        return
    text = "\n".join(messages)
    print(json.dumps({
        "systemMessage": text,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "Tell the user this reminder in your first reply:\n" + text + "\n" + "\n".join(x for x in extras if x),
        },
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        try:
            with open(os.path.join(HERE, "folder_reminders.log"), "a", encoding="utf-8") as log:
                log.write(f"{datetime.now().isoformat()}\n{traceback.format_exc()}\n")
        except Exception:
            pass
    sys.exit(0)
