# Plan files: folders, lifecycle, header fields

## Plans root

The folder that holds all plan folders is, in order of preference: the value of `git config dev.plansDir`, `docs/development/plans`, then `plans`. The first that exists is used. A step that creates the first plan creates `docs/development/plans` unless the user names another place.

The scripts `plan-resolve` and `plan-list` apply this lookup. Steps use their output and do not repeat the lookup.

## Folders and lifecycle

```
ideas/      lightweight captures: no phases, no testing plan
pending/    drafted plans waiting for implementation
active/     plans with an open branch and commits
completed/  plans whose work was merged
archived/   plans that were superseded or abandoned
```

Flow: `ideas/` to `pending/` (promotion, the idea file is deleted or archived), `pending/` to `active/` (a branch is opened), `active/` to `completed/` (the work is merged). A plan is never written straight into `active/`.

A plan file is `<feature-name>.md`: lowercase, hyphens. A large plan (three or more phases with real detail) may keep a folder `<feature-name>/` next to it with one file per phase. The branch is `feature/<feature-name>`.

## Header fields

Each field is a bold label on its own line at the top: `**Label:** value`. Steps read and replace a field by its label, so labels are never renamed or reordered. An unset value is a single hyphen.

| Field | Written by | Value |
|-------|-----------|-------|
| `Created` | plan creation | date-time |
| `Status` | plan creation (`Draft` or `Approved`); implementation sets `In Progress`; finishing sets `Completed` | one of the four |
| `Base Branch` | plan creation writes the branch checked out then; implementation overwrites it with the branch the feature branch was cut from | branch name in backticks |
| `Branch` | plan creation | branch name in backticks |
| `Started` | implementation, when the plan moves to `active/` | date-time |
| `Completed` | finishing | date-time |

Each phase section carries `Started` and `Completed` lines in the same form. The phase agent writes `Started` when it begins and `Completed` when its last task is ticked.

The base branch is the branch the feature branch is merged back into. A plan that waits in `pending/` can outlive the branch it named, which is why implementation records the real fork point. A plan without a `Base Branch` falls back to `dev`, unless the project's Dev workflow section names another branch.

## Sections that steps read

- `## Overview`: a `**What:**` line (one sentence), a `**Why:**` line and a `**How:**` line. Overview tables use the `What` sentence.
- `## Definitions` and `### Architecture & Module Contracts`: passed to every phase agent.
- `### Phase N: <title>`: `Goal`, task checkboxes (`- [ ]`, `- [x]`), `Files Modified`, `Dependencies`, `Started`, `Completed`, and an optional `Model` line (`sonnet` or `opus`).
- `## Success Criteria`: checkboxes. A box is ticked only by someone who observed the criterion met.

## Files Modified and Modified Files

- `**Files Modified:**` inside a phase lists planned paths, one `- ` line each with the path in backticks and a short description. `plan-resolve` reads these.
- `## Modified Files` at the end of the plan is written after implementation from the commits actually made: a sorted bullet list of paths, including the plan file. It replaces any earlier version of the section and is the file list used when committing plan work.
