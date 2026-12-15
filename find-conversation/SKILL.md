---
name: find-conversation
description: Search, recall or find past Claude Code conversations or sessions. USE THIS SKILL for ANY request to look back at earlier conversations, by the main agent or a subagent, for example "didn't we talk about...", "did we discuss...", "what did we decide about...", "remember when...", "in a previous session...", "find the session/conversation where...", "which conversation was about...", "search past conversations for <string>", "what was the last conversation about X", "which session did I say...", or when `claude --continue` resumed the wrong session and the user needs a session id for `claude --resume`. Default scope, deliberately narrow: the current folder's conversations only, sessions modified today, the last 10 messages of each, matched on a literal string. Older dates or more messages happen only when the user's own message explicitly asks for it (the script has -Days, -Since and -Last for that). Other project folders (even one named project, via -Cwd) are searched only when the user's own message this turn contains wide-scope wording such as "all folders", "every project" or "widen the search"; naming a project is not enough. Never hand-grep ~/.claude/projects instead. Not for searching the current conversation or project files.
---

# find-conversation: narrow, fast search of past sessions

This skill is the only way to search past Claude Code conversations, for the main agent and every subagent. Run the script ONCE, report its output, stop. The scope is deliberately narrow: the current project folder, today's sessions, the last 10 messages of each. Widening it is what made earlier searches slow, and only the user may widen it, in their own message. A hook denies transcript access to other folders unless the user's message contains wide-scope wording such as "all folders", "every project" or "widen the search".

## Run

```
pwsh -NoProfile -File "$HOME/.claude/skills/find-conversation/find-conversation.ps1" -Search "<literal string>"
```

- `-Search`: literal, case-insensitive text (not a pattern), for example `claude --continue`. Take it from the user's words; if they gave only a topic, use the most distinctive word or phrase.
- Run it from the project folder the user opened Claude Code in (the current working directory). The script derives the transcript folder from it (every non-alphanumeric character becomes `-`, so `C:\Users\x` becomes `C--Users-x`) and never touches other project folders.
- The current session is excluded automatically using the environment variable `CLAUDE_CODE_SESSION_ID`. A subagent inherits its parent's id, so the parent (manager) session is excluded too. If the variable is empty, pass `-Exclude <session id>`; your own id is the newest `.jsonl` file name in the project's transcript folder, or the id the user gives.
- Current limits, which you must not change on your own: sessions modified today (since local midnight), the last 10 text messages of each session, the current folder only.
- Widening, only when the user's own message asks for it (the script supports all four):
  - `-Days N`: sessions modified in the last N days (1 = today, the default).
  - `-Since 2026-12-01`: sessions modified on or after a date.
  - `-Last N`: messages inspected per session (default 10).
  - `-Cwd <folder>`: another project folder, only if the user's own message this turn contains wide-scope wording such as "all folders", "every project" or "widen the search". Naming a project alone is not enough. All folders at once is not supported by the script; run it once per folder the user names.
  - If the user asks about another project without such wording, do not try. Tell them to resend the request including the words "all folders", for example: `Search past conversations in all folders for "docker" in the home-lab-server project`.

## Report

- Relay the script output compactly: for each match the session id, last-modified time, first prompt, the matching sentence and whether it looks still running.
- If nothing matches, the script lists today's sessions (id, time, first prompt) so the user can choose. Report that list and ask which one; do not search again, and offer the wider scope instead of taking it.
- Resume a finished session with `claude --resume <session id>`. A session that looks still running (written to within the last 2 minutes) cannot be resumed; `claude agents` attaches to it.
- "Looks still running" is a heuristic based on the file's last write time, not a certainty.

## Never, unless the user's own message asks

- Search other projects' transcript folders (unless the message contains wide-scope wording such as "all folders", "every project" or "widen the search"), older dates, or more messages.
- Run a second or broader search, grep the `.jsonl` files by hand, or open transcripts to explore.
- Print whole transcripts or long message bodies.
