---
name: find-conversation
description: Find a past Claude Code conversation of the current project quickly, by a literal string in its last messages, searching only today's session files. USE THIS SKILL when the user says "find the conversation where...", "which conversation was about...", "what was the last conversation about X", "search our conversations for <string>", "look at today's conversations", "which session did I say...", "find the session that mentions...", or when `claude --continue` resumed the wrong session, picked a session that "is running in the background", or the user needs the session id to resume with `claude --resume`. Do NOT use it for searching the current conversation, for files in the project, or for other projects' history unless the user explicitly asks to widen the scope.
---

# find-conversation: narrow, fast search of past sessions

Run the script ONCE, report its output, stop. The scope is deliberately narrow: the current project, today's sessions, the last 10 messages of each. Widening it is what made earlier searches slow.

## Run

```
pwsh -NoProfile -File "$HOME/.claude/skills/find-conversation/find-conversation.ps1" -Search "<literal string>"
```

- `-Search`: literal, case-insensitive text (not a pattern), for example `claude --continue`. Take it from the user's words; if they gave only a topic, use the most distinctive word or phrase.
- Run it from the project folder the user opened Claude Code in (the current working directory). The script derives the transcript folder from it (every non-alphanumeric character becomes `-`, so `C:\Users\x` becomes `C--Users-x`) and never touches other project folders.
- The current session is excluded automatically using the environment variable `CLAUDE_CODE_SESSION_ID`. A subagent inherits its parent's id, so the parent (manager) session is excluded too. If the variable is empty, pass `-Exclude <session id>`; your own id is the newest `.jsonl` file name in the project's transcript folder, or the id the user gives.
- Optional widening, only when the user asks:
  - `-Days N`: sessions modified in the last N days (1 = today, the default).
  - `-Since 2026-12-01`: sessions modified on or after a date.
  - `-Last N`: messages inspected per session (default 10).
  - `-Cwd <folder>`: another project folder, only if the user names it.

## Report

- Relay the script output compactly: for each match the session id, last-modified time, first prompt, the matching sentence and whether it looks still running.
- If nothing matches, the script lists today's sessions (id, time, first prompt) so the user can choose. Report that list and ask which one; do not search again.
- Resume a finished session with `claude --resume <session id>`. A session that looks still running (written to within the last 2 minutes) cannot be resumed; `claude agents` attaches to it.
- "Looks still running" is a heuristic based on the file's last write time, not a certainty.

## Never, unless the user asks

- Search other projects' transcript folders, all dates, or full transcripts.
- Run a second or broader search, grep the `.jsonl` files by hand, or open transcripts to explore.
- Print whole transcripts or long message bodies.
