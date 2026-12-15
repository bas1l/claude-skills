# session-colocate

SessionStart hook (all sources: startup, resume, clear, compact, fork) that
co-locates a session's temp data with its transcript, so everything a
conversation produced lives in one folder under `~\.claude\projects`.

## Why

Claude Code splits a session's data across two trees:

- `~\.claude\projects\<project>\<session-id>.jsonl` (transcript) and its sibling
  folder `<session-id>\` (`subagents\`, `tool-results\`);
- `%TEMP%\claude\<project>\<session-id>\` (`scratchpad\`, `tasks\`, ...), which
  OS temp cleaners may delete.

## Two scratchpad forms

Claude Code changed where the scratchpad lives. The hook handles both.

| Form | Scratchpad path | Other data (`tasks\`, `started\`, `images\`) |
|---|---|---|
| old | `%TEMP%\claude\<project-hash>\<session-id>\scratchpad\` | same session folder |
| new | `%TEMP%\claude\s\<12 digits>\scratchpad\` | still `%TEMP%\claude\<project-hash>\<session-id>\` |

In the new form the 12-digit folder is one per session id: all 52 logged
sessions match the first 8 bytes of `sha256(session_id)` read as a big-endian
integer, modulo 10^12. Resume and compact reuse it; fork and clear produce a new
session id and so a new folder. The `<project-hash>` is not derivable from the
hook input, so the hook finds the other data by searching `%TEMP%\claude\*\<session-id>`
(one level, folder `s` excluded). That folder may not exist yet at a fresh
startup; a later resume or compact co-locates it.

Where things end up for one session, all under
`~\.claude\projects\<project>\<session-id>\`:

- old form: the whole `%TEMP%\claude\<project-hash>\<session-id>\` folder is moved
  into `<session-id>\` (scratchpad at `<session-id>\scratchpad\`);
- new form: `%TEMP%\claude\s\<12 digits>\` is moved into
  `<session-id>\scratchpads\<12 digits>\` (scratchpad at
  `<session-id>\scratchpads\<12 digits>\scratchpad\`), and the
  `<project-hash>\<session-id>` folder, if present, into `<session-id>\` as in the old form.
  A subfolder per scratchpad means a second scratchpad, or one left by an older
  Claude Code version at `<session-id>\scratchpad\`, never collides.

The two jobs are independent: if one fails (for example an open handle on a live
session's `tasks\`), the other still runs and the hook exits 2.

## Design: move + junction

- Temp session dir (old form): parent of the hook input `scratchpad_dir`,
  i.e. `%TEMP%\claude\<project>\<session-id>\`.
- Target: `transcript_path` minus `.jsonl`,
  i.e. `~\.claude\projects\<project>\<session-id>\`.
  (New form: see the previous section.)

Paths come only from the hook input (`scratchpad_dir`, `transcript_path`,
`session_id`), never from parsing the project-name string.

The temp session dir's contents are moved into the target and the temp session
dir is replaced by a Windows directory junction to the target. Claude Code keeps
using its usual temp path; anything it creates there later (scratchpad, tasks,
...) physically lands in `projects`. A junction (not a symlink) is used because
it needs no admin rights or Developer Mode.

## Behaviour

| State of temp session dir | Action |
|---|---|
| junction to target | no-op (resume / rerun) |
| junction/symlink elsewhere | fail |
| missing | create target, create junction |
| real dir | preflight collisions -> rename aside to `<sid>.colocate-staging` -> junction -> move entries (dirs merged) -> rmdir staging |
| `scratchpad_dir` absent from input | skip (documented: session has no scratchpad) |

Order for a real dir is chosen so a failure never leaves the session without its
data at the expected path: the atomic rename happens only after the preflight,
and the junction is created immediately after it.

## Fail-loud cases

Errors go to stderr with exit 2 (SessionStart cannot block; Claude Code shows
the notice to the user and the session continues). Nothing is ever overwritten.

- a file, link or file/dir type mismatch already present in the target
  (detected in preflight; nothing is moved);
- the temp session dir is a junction/symlink to somewhere other than the target;
- the target exists but is not a real directory;
- an open handle blocks the initial rename (nothing changes);
- inconsistent hook input (`scratchpad_dir` not ending in `scratchpad`, the
  transcript not named after `session_id`, or a scratchpad folder that is
  neither `<session-id>` nor `s\<12 digits>`);
- a leftover `<sid>.colocate-staging` from an earlier mid-move failure (resolve
  by hand);
- a mid-move failure reports what was moved and what is still in staging.

Every run appends one line to `session_colocate.log` next to the script
(git-ignored). `SESSION_COLOCATE_LOG` overrides the log path (tests only).

## Installation

`setup/install.ps1` registers it in `~/.claude/settings.json` ->
`hooks.SessionStart`, using the `command` + `args` form:

```json
{ "type": "command", "command": "<python.exe>",
  "args": ["<~/.claude>/skills/hooks/session-colocate/session_colocate.py"],
  "timeout": 30 }
```

The quoted-string form (`"\"python.exe\" \"script.py\""`) failed under
PowerShell in a `claude -p` probe; `args` passes the script path without any
shell quoting. The installer also sets `cleanupPeriodDays: 36500` (see below).
Stdlib only; Python >= 3.12.

## Tests

```powershell
python $HOME\.claude\skills\hooks\session-colocate\tests\run_tests.py
```

44 checks in 17 end-to-end cases (fresh, move, merge, resume/compact rerun, file
and type collisions, junction elsewhere, open handle, missing `scratchpad_dir`,
bad input; each repeated for the new `s\<12 digits>` form, plus new form with
old-form data, a second scratchpad for one session id, and malformed new-form
input). Fixtures are built under `%TEMP%\session-colocate-tests-*`, deleted when
all pass and kept otherwise.

## Deletion of the temp tree

- **Windows Storage Sense** (tested 2026-10-02): it deleted a junction in
  `%TEMP%` but did NOT follow it; the files behind it, in `projects`, survived.
- Explorer, `rmdir /s` and Node's `fs.rm` remove a junction without descending
  into it. Tools that do not distinguish junctions could delete the target's
  contents.
- **Claude Code's retention sweep**: the docs do not state whether it follows
  junctions. `cleanupPeriodDays` is set to 36500 so the sweep effectively never
  runs.

## Caveats

- Windows only (`_winapi.CreateJunction`, `os.path.isjunction`, Python >= 3.12).
- `claude -p` sessions may get no `scratchpad_dir` in the hook input; the hook
  then logs a skip and does nothing.
- If the temp junction is deleted mid-session (e.g. by Storage Sense), the live
  session may recreate a fresh plain temp dir and write there until the next
  SessionStart (resume, clear, compact), which then moves it into the target.
- Old sessions (created before the hook) are migrated the first time they are
  resumed or compacted. A compaction in a live session migrates that session in
  place; if any process holds a handle inside the temp dir the rename fails
  cleanly and the session keeps its original temp dir.
