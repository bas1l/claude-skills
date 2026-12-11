# Brief for a phase agent

You implement one phase of a plan. The brief that started you gives the plan's path, the phase number, a short summary of the earlier phases, and the paths of the files you are told to read. Read this file and those files first.

## What you read

- The plan: the phase's goal, tasks, `Files Modified` and dependencies, plus the plan's `## Definitions` and `### Architecture & Module Contracts`.
- The conventions file named in the brief.
- The project's Dev workflow section in its `CLAUDE.md`, and any guide folder it names.
- Code-writing agents follow `references/anonymity.md` (its path is in the brief) up front: no absolute machine paths, API keys, tokens, passwords, secret files or private network addresses in code, comments, docs or commit messages.

## What you build

- Build to the plan's boundaries: respect each module's "must not know about" column and the conventions. If a task seems to need a violation, stop and report instead of working around it.
- Implement every task of the phase and nothing outside it. A change the plan did not list is allowed when the phase cannot work without it; name it in your report.
- Tick each finished task (`- [x]`). Write the phase's `Started` line when you begin and its `Completed` line when the last task is ticked (take the time from `date +"%Y-%m-%d %H:%M"`).
- Run the checks that the project defines for the files you changed (tests, linters). Do not invent a check; if none applies, say so.

## What you must not do

- Do not commit and do not stage. The orchestrator validates the result and commits the phase.
- Do not touch a file that was already modified before the run unless the phase lists it.
- Do not run a second phase, open a branch or move the plan file.

## What you return

A short report ending with this line, which the orchestrator copies into the phase commit:

```
Checks: <what was run and the outcome, or "not run (<reason>)">
```

Before it, list in two or three sentences what you did (the orchestrator passes it to the next phase), and any blocker. On a blocker, stop at once and return it; do not guess past it.
