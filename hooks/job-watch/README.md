# job-watch

A crashed or stalled long background job must not go unnoticed. Text rules were not followed, so this is enforced by hooks plus a watchdog.

State (not in git): `$HOME\.claude\job-watch\` (`jobs\`, `done\`, `alerts.log`, `hook-errors.log`). Override with `CLAUDE_JOB_WATCH_DIR`. `JOB_WATCH_TOAST=0` turns the toast off and `JOB_WATCH_TOAST=dry` takes the toast path without showing anything (tests; the test suite shows one real toast only with `JOB_WATCH_TEST_REAL_TOAST=1`). Toasts are silent by default; `JOB_WATCH_TOAST_SOUND=on` keeps the alarm sound (read by `toast.ps1`, inherited from the job-watch process).

## Files

| File | Purpose |
|---|---|
| `job-watch.ps1` | `register`, `unregister`, `list`, `ack`, `check`, `watch` (PowerShell 7) |
| `toast.ps1` | Windows toast, run through Windows PowerShell 5.1 (PowerShell 7 cannot load the toast types) |
| `job_watch_hook.py` | Hook wrapper for `UserPromptSubmit`, `Stop`, `SubagentStop` (stdlib only) |
| `tests/run_tests.ps1` | Tests with dummy jobs in a temp registry (86 checks, about 1.5 min) |

## Use

```powershell
$jw = "$HOME\.claude\skills\hooks\job-watch\job-watch.ps1"
# 1. register BEFORE launching (-Force on a restart: resets the job's state)
pwsh -File $jw register fits-r -Owner "orchestrator/fit-agent" -Heartbeat <run-dir>\status.log `
     -ProcessName Rscript -MinProcesses 12 -StallMinutes 45 -NoProcessMinutes 10 `
     -ResumeHint "pwsh -File <run-dir>\launch.ps1 -Resume"
# 2. launch the job, then start the watcher with run_in_background (exit wakes the orchestrator)
pwsh -File $jw watch fits-r          # exit 2 = new alert, 0 = done, 3 = not registered
pwsh -File $jw watch-all             # one watcher for all jobs, also ones registered later
# other
pwsh -File $jw check                 # one pass; silent when healthy; exit 2 if any unhealthy (-AckShown: also acknowledge what it returns)
pwsh -File $jw ack fits-r            # "I know": stops repeats of this alert (a new alert re-fires)
pwsh -File $jw list ; pwsh -File $jw unregister fits-r
```

Heartbeat = a file, or a folder (newest file inside counts). The job writes a status line per finished unit and a final `JOB DONE ...` or `JOB FAILED ...` line (regexes `-DoneRegex` / `-FailedRegex`, or `-DoneFile`). Markers older than the registration are ignored.

## Health rules

| Alert | Fires when |
|---|---|
| `failed` | the job wrote its FAILED line |
| `early` | fewer than `MinProcesses` processes after having been alive for at most `EarlyMinutes` (default 3) in total: immediate |
| `noproc` | fewer than `MinProcesses` processes for `NoProcessMinutes` (counted from registration if never seen alive) |
| `nohb` | heartbeat path missing or folder empty, `NoProcessMinutes` after registration |
| `stall` | newest heartbeat (or registration, if later) older than `StallMinutes` |

A new alert is appended to `alerts.log` and raised as a toast once. `check` repeats the line until `ack`. A finished job is reported once, then moved to `done\`.

## Watchers: what they exit on

`watch <name>` and `watch-all` poll every `-PollSeconds` (30) and announce themselves in `watchers\<pid>.json`. They are meant to be left running ("always armed"):

| Situation when running | Watcher does |
|---|---|
| Job healthy, or in launch grace (no process / no heartbeat yet) | keeps waiting |
| Alert already acknowledged | keeps waiting |
| Unacknowledged alert that already existed when the watcher started | keeps waiting, prints a `note:` line; only a different alert id wakes it |
| New alert id (stall, noproc, early, nohb) | prints the alert, exit 2 |
| FAILED marker | always exit 2, even if it existed at start |
| DONE marker | prints the line, exit 0 (`watch-all`: exit 0 as soon as any job finishes, since the job is then archived and the line would otherwise be lost) |
| Job unregistered / no jobs left | exit 0 |

## Early-death rule and `-MinProcesses`

The early rule only applies once `MinProcesses` processes were seen alive, and `register` now refuses to run without an explicit `-MinProcesses`: set it to the real worker count. A short test run (one process) then no longer looks like a job that died early when the 12-worker queue was meant. After `ack` of an `early` or `noproc` alert the rule restarts from scratch, so the next fleet is judged on its own.

## Hooks (registered in `setup/settings.hooks.json`)

Rule of thumb: the hooks speak only when a registered job needs attention. With no registered job they print nothing at all (the Python wrapper exits in about 0.1 s without starting PowerShell).

- `UserPromptSubmit`: runs `check -AckShown`. Each unhealthy or done line goes out once, through `additionalContext` only (never also `systemMessage`), and the alert is acknowledged by that very check, so no `ack` is needed and it is not repeated. A missing watcher is mentioned once per job. After a subagent stopped, and only if jobs are registered, the first prompt carries one short line: `Registered long jobs: name (owner); ...`.
- `Stop`: blocks once per alert (and that block acknowledges it). It blocks once per job (not per session, not repeatedly) while a registered job has no live watcher (`watch <name>` or `watch-all`), with the exact command to run. Never blocks when `stop_hook_active` is true. Whichever of prompt or Stop first tells the agent about a missing watcher uses up that one time.
- `SubagentStop`: blocks only if a job's `Owner` text contains the agent id or type (so put the agent's name in `-Owner`). Otherwise silent; if jobs are registered it leaves a flag for the next prompt hook, with no registered job nothing is written. It deliberately uses no `additionalContext`: per the docs that keeps the subagent running.
- Manager guard on (`../manager-guard`): the main agent can run no command, so the watcher text tells it to have a subagent run `watch`. A watcher started by a subagent outlives that subagent's turn; its exit wakes the subagent, whose return notifies the main session. A finished job printed by a watcher is also written to `notices\`, and the prompt hook of the same session reports it once.
- Errors and timeouts: a hook error is always appended to `hook-errors.log`, the hook exits 0 (the session is never locked), and the user (systemMessage only, never the model) is warned at most once per session. `check` waits at most 4 s for the registry lock and otherwise skips that pass silently; the next prompt or stop repeats it. The alert toast is started detached (it used to run inside the lock, with Windows PowerShell 5.1 start-up on top); a toast failure is written to `hook-errors.log`.

Why the 15 s timeouts happened: at rest a check with a job takes about 0.65 s (PowerShell 7 start-up 0.27 s, process query 0.04 s), so the 60 logged timeouts (11-13, 11-14, 11-30, 12-08) came from load or lock waits (the old lock wait was 20 s, longer than the 15 s hook limit), not from the code path itself. This could not be reproduced on an idle machine; the lock wait, the detached toast and the once-per-session warning are the mitigations.

## Done and failed lines

The default markers `^JOB DONE\b` and `^JOB FAILED\b` also match behind a short prefix such as a timestamp (`2026-12-14T22:45:24 JOB DONE ...`); before, a finished job whose line had a timestamp was reported as "processes died early". A done line that contains `exit N` with N other than 0 is reported as `JOB FAILED [name] exit N: ...` (the job is archived, `watch` exits 2). Custom `-DoneRegex` / `-FailedRegex` values are used as given.

## Activation (not done by the author)

1. Review the diff of `setup/settings.hooks.json`, then `pwsh -File $HOME\.claude\skills\setup\install.ps1`, restart Claude Code.
2. Paste the two texts below.
3. Optional, closes the "no session open" gap (untested): `schtasks /Create /SC MINUTE /MO 10 /TN ClaudeJobWatch /TR "pwsh -NoProfile -File %USERPROFILE%\.claude\skills\hooks\job-watch\job-watch.ps1 check"` (logs and toasts new alerts with no session).

## Text for the global instructions

> **Long background jobs.** A job expected to run longer than about 15 minutes (worker pools, R or Python batch runs) must be registered with `hooks/job-watch/job-watch.ps1 register` before it is launched, and `watch <name>` must be started with `run_in_background` right after launch. Hooks check the registry on every prompt and every stop and will block a stop while a registered job is unhealthy; an unregistered job is invisible to them. Never report "waiting" on a job without having registered it. Acknowledge (`ack`) only after telling the user.

## Snippet for long-job agent briefs

```
Long-job rules:
1. Register the job before launching it (job-watch.ps1 register ... -Owner <your agent name> -ResumeHint <restart command>).
2. Append one status line to the heartbeat file per finished unit (fit, chunk, stage).
3. End with exactly one line: "JOB DONE <summary>" or "JOB FAILED <reason>".
4. The launcher must fail loudly if any worker exits within its first minute (check after 60 s, print and exit non-zero).
5. Start "job-watch.ps1 watch <name>" in the background; if it exits 2, stop waiting and report.
```
