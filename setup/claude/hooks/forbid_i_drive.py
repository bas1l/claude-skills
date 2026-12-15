"""PreToolUse hook: deny a tool call whose input names a path on the forbidden drive (letter I).

Global user rule (see ~/.claude/CLAUDE.md, "Forbidden drive"). Reads the hook JSON from stdin.
The letter is written as a character class, [i], so this file never contains the drive
reference that the hook itself looks for.

Cost: a raw-text fast path exits before any JSON parsing when the stdin text cannot hold a
drive reference. Python starts in tens of milliseconds, Windows PowerShell 5.1 in about 350.
Registered only for tools that act on paths or run commands (see settings matcher), so prose
in Agent / SendMessage / AskUserQuestion / task tools is never inspected.
"""
import json
import re
import sys

# Fast path: anything that could be a drive reference in the raw stdin text, any case, either
# slash style (JSON-escaped "\/" included), plus \u00XX escapes of the letter, colon and slashes.
FAST = re.compile(r'(?i)[i]:|/[i]\\?/|\\u00(?:49|69|3a|2f|5c)')

# Slow path (on the re-serialised tool_input, where backslashes are doubled):
#  1. letter + colon + slash, not preceded by a letter or digit
#  2. bare drive reference (cd, ls, cmd /c dir ...): after whitespace, quote, = or (, then
#     end, quote, ; | & ) or backtick
#  3. mount-style paths: slash, letter, slash (optionally under a mnt folder)
SLOW = (
    re.compile(r'(?i)(^|[^a-z0-9])[i]:(\\\\|/)'),
    re.compile(r'''(?i)(^|[\s"'=(])[i]:(["'`;|&)]|\s*(&&|;|\|)|$)'''),
    re.compile(r'''(?i)(^|[\s"'=(])/(mnt/)?[i]/'''),
)

REASON = ('The ' + chr(73) + ': drive is strictly forbidden (global user rule). '
          'Do not access it; tell the user instead.')


def main():
    raw = sys.stdin.buffer.read().decode('utf-8', errors='replace')
    if not FAST.search(raw):
        return 0
    try:
        data = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    text = json.dumps(data.get('tool_input'), ensure_ascii=False, separators=(',', ':'))
    if any(p.search(text) for p in SLOW):
        sys.stdout.write(json.dumps({'hookSpecificOutput': {
            'hookEventName': 'PreToolUse',
            'permissionDecision': 'deny',
            'permissionDecisionReason': REASON}}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
