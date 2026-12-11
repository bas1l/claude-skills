# Global rules for every dev step

These rules hold in every step, for the orchestrator and for every agent it starts.

## Authorship

- Commits use the configured git identity (`git config user.name`, `git config user.email`). Never set or override the author.
- No `Co-Authored-By` trailer and no other assistant attribution in a commit message.

## History

- Never force-push, with any flag, to any branch.
- Never rewrite published history: no rebase, amend or reset of a commit that is on a remote.
- Never resolve a merge conflict yourself. List the conflicting files, say what was attempted, and stop.

## Scope of action

- Do only what the step asks. A step that writes a plan does not implement it; a step that opens a pull request does not merge it.
- Never bypass a hook or a check (`--no-verify`, disabling a guard). When one blocks, report its message verbatim and stop.
- Report a failed command with its error text. Do not retry it in a different form to get around the failure.

## Gates in a worker

A worker (a subagent or any agent that cannot talk to the user) never answers a confirmation gate itself and never starts what follows a gate before the answer arrives. At a gate it stops and returns, as its last message:

```
Gate: <short name>
Question: <what the user must decide>
Options: <the choices, recommended one first>
State: <branch, plan path, steps done, commits made, files left uncommitted>
Resume: <the next step to run once the answer is known>
```

The caller asks the user and continues the same worker with the answer.

## Dates

Write dates as `YYYY-MM-DD` and date-times as `YYYY-MM-DD HH:MM` in local time, taken from `date +"%Y-%m-%d %H:%M"`. Never type a date from memory.
