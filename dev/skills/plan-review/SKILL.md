---
name: plan-review
description: Reviews an implementation against its plan, one agent per phase, and reports unverified tasks, stale callers, scope creep and boundary violations. Read-only. Use before merging.
argument-hint: "<plan> [phase N ...] [all]"
allowed-tools: Read Glob Grep Agent Bash(git *) Bash(plan-resolve *)
---

# Plan review

Checks what was built against what the plan says. It changes nothing.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` when this skill starts.

## Rules

1. Read-only: no file edit, no commit, no checkout. Every git command names its refs explicitly.
2. A stale caller is the most serious finding; a changed signature is always followed to its callers.
3. Phase agents run on `model: "opus"`: review judgement needs the strongest model.
4. A verdict needs evidence in code; without it the verdict is `UNCERTAIN` or `NOT FOUND`, never `VERIFIED`.

## Arguments

`$ARGUMENTS`: the plan identifier, then `phase N` (repeatable) or `all`. With neither, the scope is the phases that have a `Completed` line or all tasks ticked.

## Step 1: Resolve the plan

`plan-resolve --dirs active,pending,completed <plan>`; exit 1 or 2 ends the run with its message. In `pending/`, warn that no implementation is likely and go on. Print title, folder, status, branch.

## Step 2: Read the plan

Read the whole plan. Take out: success criteria, out of scope, each phase (goal, `Started` and `Completed`, tasks with tick state, `Files Modified`), testing plan, documentation plan, definitions, module contracts. A missing section skips its checks, and the report says so.

## Step 3: Set the scope

Apply the argument rules. An empty scope ends the run with `No completed phases. Use phase N or all.` A phase number out of range lists the valid numbers and stops. Print the phases in and out of scope.

## Step 4: Find the diff baseline

1. The base is the plan's `Base Branch`, else `dev` unless the Dev workflow section says otherwise.
2. If the plan's branch exists and `git merge-base <base> <branch>` succeeds, take `git diff --name-only <merge-base>..<branch>` as `changed_files`.
3. Otherwise (merged, deleted, no merge base) work in file-read mode: read the files directly, skip the diff checks and say so in the report header.

## Step 5: Review each phase

Start one agent per phase in scope, in parallel, each with: the plan path and the phase number; the branch and `changed_files`; the out-of-scope list; the definitions and module contracts; the project's Dev workflow section; the path `${CLAUDE_PLUGIN_ROOT}/references/conventions.md`. Each agent returns findings per check:

| Check | Verdicts |
|-------|----------|
| Tasks: ticked tasks verified in code; unticked tasks checked for work done anyway | `VERIFIED`, `UNCERTAIN`, `NOT FOUND`; `INCOMPLETE`, `DONE-BUT-UNCHECKED` |
| Files Modified: each listed file exists and is in `changed_files`; changed files no phase lists | `OK`, `LISTED-BUT-UNCHANGED`, `FILE-NOT-FOUND`, `UNLISTED-CHANGE` |
| Quality: `TODO`, `FIXME`, `HACK` markers; the file's role matches the plan | findings with file and line |
| Callers: for each changed signature, constructor or API, search every caller | `CALLER-UPDATED`, `CALLER-STALE`, `CALLER-MISSING` (file and line) |
| Scope: changed files outside the phase's list, against the out-of-scope items | findings |
| Boundaries: each contract row, above all "must not know about"; each definition; the conventions file; the project constraints | `BOUNDARY-VIOLATION`, `TERM-DRIFT`, `CONVENTION-VIOLATION` (name the rule, file and line) |

## Step 6: Check the plan as a whole

After the agents return:

- Success criteria: `COVERED`, `PARTIALLY COVERED`, `NOT COVERED`, `CANNOT ASSESS`.
- Testing plan items: `TEST EXISTS`, `NO TEST FILE`, `MANUAL`.
- Documentation plan items: `UPDATED`, `NOT UPDATED`.
- Unlisted files: every `changed_files` path that no phase lists.

## Step 7: Report

```
=== PLAN REVIEW: <title> ===
Branch: <branch> | Status: <status> | Folder: <folder>
Baseline: <merge-base hash> | file-read mode
Scope: Phase <list> (of <n>)

--- Phase N: <title> ---
Tasks / Files / Quality / Callers / Scope / Boundaries: one line per finding, verdict first

=== PLAN-LEVEL CHECKS ===
Success criteria / Testing / Documentation / Unlisted files

=== SUMMARY ===
Phases reviewed, tasks (verified, uncertain, not found), file and caller issues, scope creep,
boundary and convention violations, criteria (covered, partial, not covered)
```

Offer `/dev:arch-diff <plan>` for a visual comparison of the module boundaries (optional).

## Output

The report above, and nothing written to disk.

## Stop conditions

Unresolved or ambiguous plan, empty scope, phase number out of range.
