# Pull request: preflight and composition

Read-only. This part checks that a pull request can be opened and writes its title and body. It pushes nothing, runs no `gh pr create` and edits no file in the repository. Every check is a hard gate: on failure report the specific reason and stop. Do not work around it.

## Preflight

1. Working tree clean: `git status --porcelain` prints nothing (staged, unstaged and untracked all count). Otherwise list the files and tell the user to commit or stash; a pull request describes committed work only.
2. Branch: `git branch --show-current` is not empty (not a detached head) and is not `main` or `master`. Save it as `<source>`.
3. GitHub: `gh auth status` succeeds and `git remote get-url origin` is a GitHub address. Otherwise stop and print the `gh auth login` hint.
4. Plans: resolve the plans named by the caller with `plan-resolve --dirs active,completed,pending <identifier>`. With no identifier, take the one plan whose `Branch` equals `<source>` (several: list and stop; none: continue without a plan and say the description will be commit-derived and thinner). If a plan's `Branch` differs from `<source>`, warn and ask before going on.
5. Base: the plans' `Base Branch` (several that disagree: list and stop); without one, `dev` unless the project's Dev workflow section names another. Save it as `<base>`. Stop if `<base>` equals `<source>`. Stop if `git ls-remote --heads origin <base>` prints nothing: the pull request has no target.

## Gather

```bash
git fetch origin <base> --quiet
git log origin/<base>..HEAD --oneline --no-merges
git diff origin/<base>...HEAD --stat
git diff origin/<base>...HEAD --name-status
```

No commits ahead of `<base>` means nothing to review: stop. From each plan take, verbatim: the title, `## Overview`, `## Problem Statement`, `### Out of Scope`, `### In Scope`, and `## Success Criteria` with their real checkbox state.

## Review tiers

Give every path in `--name-status` exactly one tier, decided from what the diff does to the file, not from its directory. The earliest tier wins when a file fits two.

| Tier | Contents | Why it is read there |
|------|----------|----------------------|
| 0 Not reviewed | documentation, the plan file, changelogs, generated or vendored files, lockfiles, pure formatting or import reordering | cannot be wrong at a cost; counted, never listed as a step |
| 1 Contracts | interfaces, base classes, public signatures, schemas, config that defines behaviour, command or API declarations | fixes what everything else must obey |
| 2 Core logic | the modules that implement the new behaviour | where correctness bugs live |
| 3 Wiring | call sites, dispatch, flag plumbing, adapters, scripts | where a changed signature silently misses a caller |
| 4 Tests | test files | the executable specification |

A file that fits no tier from 1 to 4 goes to tier 3 and is named as unclassified. No file is dropped; every tier states its full count even when its list is cut. A tier without files is omitted from the output.

## Title

- One plan: its title, verbatim. Several plans: a title derived from the branch name, with the plan titles listed in the body. No plan: derived from the branch name.
- Under about 70 characters, no trailing period, no conventional-commit prefix unless `gh pr list --state all --limit 5 --json title` shows the repository uses one.

## Body

Write the body to a temporary file outside the repository (the session scratch folder if there is one), never inline in the shell. A section with nothing real to say is removed, not filled.

```markdown
## Summary
<2 to 4 sentences from the plan Overview, tightened. What the branch does and why.>

## Motivation
<Condensed Problem Statement. Omit without a plan.>

## What changed
<Bullets by area naming real paths, reconciled against --name-status. The diff states fact, the plan states intent; where they differ, describe the diff and flag it under Review notes.>

## Out of scope
<Verbatim from the plan. Omit without a plan.>

## Verification
<Success Criteria with their real checkbox state; never tick a box the plan leaves open. Name the test command if the plan has one and say whether it was run in this session; if not, write "not run in this session".>

## Review order
<Tiers 1 to 4 as an ordered walkthrough, code only. Each file carries a specific thing to check, not a restatement of its name. At most 8 files per tier, then "+N more" with the real count. One line naming the single file to read if only one is read, and why. Last line: "Not part of the code review: <n> documentation, plan or generated files.">

## Review notes
<Known rough edges, deliberate compromises, follow-ups; say which are choices and why. Omit if none.>

---
Plan: `<plan path relative to the repository root>`
Commits: <n> / Files changed: <n>
```

## Result

Return as text: `Preflight: OK` or `FAILED (<gate>)`, head and base, whether a pull request for the branch exists (`gh pr view <source> --json url,state,isDraft`), title, body file path, commit and file counts (with additions and deletions), and the full body.
