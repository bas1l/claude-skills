---
name: plan-finish
description: Completes a feature's plans and brings its branch into the base, by local merge or by syncing after a hosted pull request merge. Use when the work is accepted.
argument-hint: "[plan ...] [no-merge | merge]"
disable-model-invocation: true
allowed-tools: Read Edit Bash(git *) Bash(gh *) Bash(date *) Bash(plan-resolve *) Bash(plan-list *)
---

# Plan finish

Marks plans as completed, moves them to `completed/`, commits that, and reconciles the feature branch with its base. It detects whether the host already merged the branch and never merges twice.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` when this skill starts.

## Rules

1. A branch that has an open pull request is never merged locally behind its back and never deleted.
2. Sync mode runs no `git merge`.
3. The plan bookkeeping commit uses the feature name from the source branch as its scope, even when it lands on the base branch.

## Arguments

`$ARGUMENTS`: plan identifiers (file name, slug or title part), then at most one flag. `no-merge` completes the plans on the current branch and stops, so the commit rides along in a pull request. `merge` forces the local merge and skips pull request detection. Both together: report the contradiction and stop. With no plan names, Step 4 is skipped and the branch is still finished.

## Step 1: Find the branches

1. `git branch --show-current` is `<source>`. Stop when it is empty, `main` or `master`.
2. `<target>` is the `Base Branch` of the named plans (`plan-resolve --dirs active <plan>`; plans that disagree: list them and stop). With no names, take the plan from `plan-list active` whose `Branch` equals `<source>` and read its `Base Branch`. With no plan or no field, use `dev`, unless the project's Dev workflow section names another branch.
3. Stop when `<source>` equals `<target>`.

## Step 2: Choose and announce the mode

The flags decide `bookkeep` or `merge`. Otherwise run `gh pr view <source> --json number,state,url,mergedAt`:

| Result | Mode |
|--------|------|
| `gh` unusable, remote not GitHub, or no pull request | `merge`; say so in the report |
| `MERGED` | `sync` |
| `OPEN` | stop, with the text below |
| `CLOSED` without a merge | ask whether to merge locally; only a yes gives `merge` |

On `OPEN`, print `PR #<n> is open and not yet merged: <url>`, then: merge it on the host and rerun this command, or run it with `merge` to abandon the pull request and merge locally. Do not close the pull request.

Print `Mode`, `Branch: <source> -> <target>`, `PR` (url and state, or none) and `Plans`.

## Step 3: Sync with the host (sync mode only)

Read `${CLAUDE_PLUGIN_ROOT}/references/merge-local.md` when this step starts. Follow "Sync after a hosted merge" through its step 3: stash, check out and pull `<target>`, confirm the merge arrived. Step 4 then runs on `<target>`.

## Step 4: Complete the plans

Skip without plan names. Resolve the plans again here, since `<target>` may have been checked out since Step 1: `plan-resolve --dirs active <plan>`; exit 1 or 2 ends the run with its message. Then, for each plan:

1. Set `Status` to `Completed` and `Completed` to `date +"%Y-%m-%d %H:%M"`.
2. `git mv` it from `active/` to `completed/` (with its phase folder, if any).
3. Read `${CLAUDE_PLUGIN_ROOT}/references/commit-format.md` and make the "Plan completion commit" with the plan files staged by name.

In `bookkeep` mode report and stop here:

```
--- plan-finish complete (bookkeep) ---
Plans completed: <names>
Committed on: <source> <hash> <subject>
Not merged. Open the pull request with /dev:plan-pr, or merge with /dev:plan-finish <plan> merge.
```

## Step 5: Bring the branch into the target

Read `${CLAUDE_PLUGIN_ROOT}/references/merge-local.md` when this step starts if Step 3 did not.

- `merge` mode: "Local merge" of `<source>` into `<target>`, pushing `<target>` and deleting `<source>` locally and on the remote. Without an `origin` remote, skip the push and the remote deletion and say so.
- `sync` mode: continue "Sync after a hosted merge" at its step 4; the bookkeeping there is Step 4 above, so push `<target>` now, then delete the branch and pop the stash.

## Step 6: Report

```
--- plan-finish complete (<merge | sync>) ---
PR: #<n> <url>   (sync only)
Source -> target: <source> -> <target>   (sync: pulled, not merged locally)
Plans completed: <names | none>
Merge commit: <hash subject>   (merge) | Bookkeeping: <hash subject> pushed   (sync)
Branch deleted: <source> (local and remote | local only | kept: <reason>)
Current branch: <target>
```

Then run `git status` and show it.

## Output

The report for the mode that ran, and the final working tree state.

## Stop conditions

Trunk or detached branch; source equals target; plans that disagree on the base; an open pull request; a hosted merge that the local target does not show; a merge conflict; a rejected push; a stash pop with conflicts; a plan not found in `active/`.
