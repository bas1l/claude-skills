---
name: wrap-up
description: Analyses the branch cascade rooted on dev, commits outstanding work, folds intermediate branches locally and opens a pull request for each branch that lands on dev. Use when several feature branches are open.
argument-hint: "[run | auto] [no-pr]"
disable-model-invocation: true
allowed-tools: Read Edit Glob Grep Agent Bash(git *) Bash(gh *) Bash(date *) Bash(mkdir *) Bash(plan-resolve *) Bash(plan-list *)
---

# Wrap up

Reads the active plans and the local branches, draws the cascade of branches rooted on `dev`, commits what is left over, and brings the cascade home in two kinds of edge:

| Edge | Handling | Why |
|------|----------|-----|
| feature branch into feature branch | local merge | the parent moves too; a pull request into it would need retargeting |
| feature branch into `dev` | pull request | this branch lands on the integration line, so it is the one reviewed |

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` and `${CLAUDE_PLUGIN_ROOT}/references/git-safety.md` when this skill starts.

A caller without shell and file tools (manager mode) starts one worker that reads this file and runs all steps. The worker returns at each gate (Steps 6 to 10) as global.md describes; the caller asks the user and continues the same worker.

## Rules

1. Without `run` or `auto`, nothing is changed: Steps 1 to 6 only read.
2. A branch that has a pull request of its own is never merged locally and never deleted; deleting it would close the request. A pull request edge deletes nothing.
3. `dev` is written only by a pull request merged on the host, by the sync of Step 10, or by local merges when `no-pr` or no GitHub applies.
4. Pull requests are composed and opened one branch at a time: every branch shares one working tree.
5. `auto` skips confirmations, including the pull request gate, but never resolves a conflict and never reopens a closed pull request.
6. The base branch is `dev` unless the project's Dev workflow section names another; the cascade holds only branches that chain back to it.

## Arguments

`$ARGUMENTS`: at most one of `run` (step by step: confirm after each phase, merge and pull request) or `auto` (no confirmations, stop on errors and conflicts), and the flag `no-pr` (no pull requests: every edge is a local merge). Both `run` and `auto`: report the contradiction and stop.

## Step 1: Gather branches and plans

1. `git branch --format='%(refname:short)'` and `git branch --show-current`. Remember the current branch as the starting branch. Feature branches are those named `feature/*` or `fix/*`.
2. `plan-list active` names the active plans. Resolve them all with `plan-resolve --dirs active <file> ...` for `Branch`, `Base Branch` and `Status`; ignore a `BRANCH_CONFLICT` line here. Exit 3 (no plans folder): report the branches only and stop.

## Step 2: Map plans to branches

- Matched: a feature branch with one or more active plans. Plans sharing a `Branch` (including fix plans) form one group that is completed together with that branch.
- Orphan branch: a feature branch with no active plan. Orphan plan: an active plan whose `Branch` is not a local branch.

## Step 3: Build the cascade

Place each matched branch under its `Base Branch`, starting from the base branch. Leave out branches that do not chain back to it and list them as excluded. Before inserting a node, walk up its ancestors: a cycle is reported and that subtree is not built. A base that is no local branch is shown as `(missing)`. For each branch whose base exists, count `git rev-list --count <base>..<branch>`.

## Step 4: Probe pull requests

Skip with `no-pr`: every edge is `local`.

`gh auth status` and `git remote get-url origin` must succeed with a GitHub address; otherwise note `no-github`, make every edge `local` and say so in the report. Else run `gh pr view <branch> --json number,state,url,mergedAt` per cascade branch and assign the edge kind:

| Pull request | Edge into `dev` | Edge into a feature branch |
|--------------|-----------------|----------------------------|
| none | `pr` | `local` |
| `OPEN` | `skip` | `blocked` |
| `MERGED` | `sync` | `blocked` |
| `CLOSED`, not merged | `ask` | `blocked` |

A `blocked` branch is excluded together with its subtree, in both modes: folding it into its parent would void the diff of its pull request.

## Step 5: Gather uncommitted files

`git status --short`. A file belongs to the current branch's plan group by default. Flag it cross-plan when `Grep` finds its name in another active plan, and unassociated when no plan mentions it (editor settings, generated output).

## Step 6: Report the analysis

Print the report and stop without `run` or `auto`. With `run`, ask: continue, or stop here. With `auto`, continue.

```
--- wrap-up analysis ---
Cascade:
  dev
  |- feature/a  <plan title> (1 commit)   pr
  |- feature/b  <plan title> (2 commits)  pr
     |- feature/c  <plan title> (1 commit)  local into feature/b
Co-located plans: <branch: plan, plan | none>
Orphan plans: <plan -> branch (not found) | none>
Orphan branches: <names | none>
Excluded: <branch, reason | none>
Uncommitted: <path (plan group | cross-plan | unassociated)> | clean
Order: 1. local <source> -> <target> ... then pull requests ...
```

Edges of kind `skip` say `PR #<n> already open`, `sync` says `PR #<n> merged, cleanup only`, `blocked` says why. With `no-github`, print `GitHub unreachable: every edge is a local merge`.

## Step 7: Commit outstanding files

Only with `run` or `auto`, and only with uncommitted files. Read `${CLAUDE_PLUGIN_ROOT}/references/commit-format.md` when this step starts.

1. Assign files to a plan group. Several plans on the current branch: ask which plan each file belongs to; under `auto` use the first plan by file name. Unassociated files: ask to commit with the current plan, skip, or add to `.gitignore`; under `auto` skip them.
2. For each group: stage its files by name, read `git diff --cached --stat`, and commit on the current branch. The type is inferred from the change, the scope is the branch name without its `feature/` or `fix/` prefix. With `run`, show the message first and ask: commit, edit, or skip.

## Step 8: Clear the tree

Only with `run` or `auto`. If `git status --porcelain` prints anything, stash with `git stash push --include-untracked -m "wrap-up: auto-stash from <branch>"` and remember that this stash exists; with `run`, ask first (stash or stop). Step 11 pops it. Pull request preflight and every merge need this clean tree.

## Step 9: Fold the local edges

Read `${CLAUDE_PLUGIN_ROOT}/references/merge-local.md` when this step starts. For each `local` edge, leaves first:

1. `git checkout <source>`. For each plan of the source branch, set `Status` to `Completed` and `Completed` to `date +"%Y-%m-%d %H:%M"`, `mkdir -p` the `completed/` folder, and `git mv` the plan (with its phase folder) there. Make the "Plan completion commit" of commit-format.md with those files staged by name.
2. "Local merge" of `<source>` into `<target>`, steps 2, 3, 6 and 7 only: Step 8 cleared the tree and nothing is pushed here, so its stash and push steps do not apply. The branch is deleted locally with `-d`.
3. With `run`: show `<source> -> <target>`, the plans completed, the merge commit and the branch deleted, and ask whether to continue.

With `no-pr` or `no-github` the edges into `dev` are `local` too, so this step ends on `dev`, which is not pushed.

## Step 10: Handle the edges into dev

Skip with `no-pr` or `no-github`. Fold-first order matters: every `dev`-rooted branch now contains its folded children. Take the branches one at a time, by kind:

- `skip`: report `PR #<n> already open`; no push, no merge, no new description.
- `sync`: the work is on `dev` already. With `run`, ask first. Read merge-local.md "Sync after a hosted merge" and follow it for this branch, with the plan completion of Step 9 item 1 as the bookkeeping of its step 4, committed on `dev`.
- `ask`: with `run`, ask whether to open a new pull request, merge locally (treat the edge as `local`, Step 9) or skip. Under `auto`, skip the branch and list it as needing a decision.
- `pr`:
  1. `git checkout <branch>` and make the plan completion of Step 9 item 1, so the commit travels inside the request.
  2. Read `${CLAUDE_PLUGIN_ROOT}/references/pr-handoff.md` when this item starts. Start an agent (`model: "sonnet"`) briefed to read `${CLAUDE_PLUGIN_ROOT}/references/pr-compose.md`, with the plan path, the branch, `dev` as the base, and the ban on pushing, `gh pr create` and repository edits. `Preflight: FAILED` skips this branch with the reason; the other branches go on.
  3. Gate: show the composed block as pr-handoff.md says. With `run` ask and handle `edit` and `no` (the completion commit stays on the branch). Under `auto` print the block and the auto-mode line.
  4. Start an agent (`model: "haiku"`) briefed to read `${CLAUDE_PLUGIN_ROOT}/references/pr-execute.md`, with the title, body file, branch, base, the existing-request state from the compose result, the path of pr-handoff.md for the report format, and exactly one authorization line:
     - `run`: `Approval granted: the user answered yes at the orchestrator's gate.`
     - `auto`: `Approval granted: auto mode - standing authorization, no gate was run.`
  5. Print the agent's report and the review block verbatim. Do not delete the branch.

## Step 11: Restore

`git checkout` the starting branch if it still exists, otherwise `dev`. Pop the stash made in Step 8, if any; with conflicts, tell the user to fix them and then run `git stash drop`; do not resolve them.

## Step 12: Report

```
--- wrap-up complete ---
Local merges: <source -> target (merge hash)> | none
Pull requests: <branch -> dev: PR #<n> opened <url> | skipped, PR #<n> open | synced, branch deleted> | none
Needing a decision: <branch: reason> | none
Plans completed: <n> (<titles>)
Branches still open for review: <names | none>
Current branch: <branch>   Working tree: clean | <n> files
Next: merge each pull request on the host with "Create a merge commit", then run /dev:plan-finish <plan>.
```

Then run `git status` and show it. A branch that failed preflight, was skipped or needs a decision is listed as such, never as completed.

## Output

The analysis report (Step 6), and with `run` or `auto` the completion report above.

## Stop conditions

Both `run` and `auto`; no plans folder; a conflicting merge; a failed checkout; a rejected push; a `no` at a gate (that branch only); a stash pop with conflicts. Without `run` or `auto` the skill stops after Step 6 by design.
