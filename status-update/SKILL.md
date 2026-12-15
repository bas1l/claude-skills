---
name: status-update
description: Give a very short status report of the current work (main session, subagents, background and remote jobs) as one small table per worker (state, item, ETA). USE THIS SKILL whenever the user pings for progress in any wording, even dictated, misspelled or a single word - "update", "poke", "how is it going", "how's it going", "hows it going", "status", "where are we", "progress?", "any news", "eta", "time prediction", "how long", "how much longer", "is it done", "are you done", "what are you doing", "what's running", "still working?", "?". Do NOT use it when "update" is a work request on something (code, docs, README, packages, dependencies, the skills repo, a plugin, a file): "update the README", "update the skills repo" and "update config" are ordinary tasks.
---

# status-update: terse progress report with ETAs

Answer a progress ping with the real state of the work, in a few lines. No preamble, no recap of history, no apology.

## 1. Check the real state (cheap, read-only)

- Background agents and tasks: use their latest notifications or progress tools. Never read a subagent's full transcript or output file (it overflows context). If an agent has not reported, write "running, no result yet"; never invent or predict its result.
- Background shell jobs: check their status or the tail of their log, a few lines only.
- Remote work (another machine or server): one quick read-only probe, such as the process list or the newest output files (`ls -lt` on the output folder). Do not start or stop anything.
- Files produced since the last report: `ls -lt` on the output folders; count what exists against what is planned.
- Never touch a forbidden drive or path listed in the user's instructions.

## 2. ETA for every unfinished item

- Derive it from an observed rate: items done / elapsed, render or step times, log progress counters.
- Give a local clock time (the time of day, not "in 2 hours") and a range when uncertain, for example `ETA 11:45-12:15`.
- State the basis in 6 words or fewer, for example `(56 renders at ~1 min)`.
- No observable rate: write `ETA unknown` and, if it helps, what would give one. Never invent a number.
- Queued items: ETA = after the item they wait on, or `waiting on you`.

## 3. Output format (strict)

One small table per worker (the main session first, then one per running or recently finished subagent), each under its own heading line, with one empty line between tables. Then the questions. The terminal renderer shrinks and truncates cells (`runni…`) when a table is wider than the window, and padding makes it worse, so each table stays narrow: three columns, about 70 characters at most.

```
**Status 10:41**

**Me**
| Now | Current state | Item | ETA |
|---|---|---|---|
| ✅ | done | Saved hair report | — |

**Head-surface investigation** · Opus · server · 15 renders / 24 min
| Now | Current state | Item | ETA |
|---|---|---|---|
| ✅ | done | 73 of ~100 renders | — |
| ⏳ | RUNNING | Step-by-step renders | 11:55–12:20 |
| ⬜ | to do | Sheets + verdict table | ~12:30 |

**Hair investigation** · Opus · server
| Now | Current state | Item | ETA |
|---|---|---|---|
| ⏳ | RUNNING | Sharp close-up | unknown |

**❓ Waiting on you:** <decision>; <decision>.
```

- **Heading line per worker:** bold task name (what it does, never an internal ID) · model · where it runs · ETA basis in 6 words or fewer.
- **Emoji in its own column:** first column header `Now` holds only the emoji (`✅`, `⏳`, `⬜`, `⛔`); the second column, header `Current state`, holds the plain word (`done`, `RUNNING`, `to do`, `BLOCKED`). Never put an emoji and a word in the same cell: emoji are drawn two columns wide but the table renderer counts them as one, so a mixed cell is cut off (`⏳ runni…`). The 3-letter `Now` header leaves room for the wide emoji, and the long `Current state` header keeps the word column wide.
- **Item cell:** 5 words or fewer. **ETA cell:** a local clock time or range only (`11:55–12:20`, `~12:30`, `unknown`, `after X`), `—` for done rows.
- Rows: done, then running, then to do. A finished agent whose result was already reported gets one done row or is dropped; omit the Me table when the main session has nothing to report.
- `Waiting on you` is one bold line after the last table, decisions separated by semicolons; omit it when there is nothing.
- Put a path only when the user can open the thing now, on its own line under that worker's table.
- Header time is the current local time.
- If a global or project rule asks for a summary block (for example a TL;DR on long answers), this reply is normally short enough not to need one.

## 4. Do not

- Start new work, change plans or ask questions in a status reply, except under Waiting on you.
- Pad with reasoning, caveats or history. If something is blocked or failing, say so as one In progress or Waiting on you bullet.
