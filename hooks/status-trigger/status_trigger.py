#!/usr/bin/env python3
"""UserPromptSubmit hook: an "eta" ping always runs the status-update skill.

When the whole prompt is an ETA ping ("eta", "eta?", "ETA skill", "etas"), the
hook prints an instruction on stdout, which Claude Code adds to the turn as
context. Any other prompt passes through with no output.
"""
import json, re, sys

TRIGGER = re.compile(r"\s*etas?\s*(skill)?\s*[?!.]*\s*", re.IGNORECASE)

def main():
    try:
        prompt = json.load(sys.stdin).get("prompt", "")
    except Exception:
        return 0
    if TRIGGER.fullmatch(prompt or ""):
        print("[status-trigger] The user sent an ETA ping. Your first action must be "
              "to invoke the Skill tool with skill \"status-update\" and answer "
              "exactly as that skill prescribes.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
