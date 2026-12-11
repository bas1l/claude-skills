---
name: plan-commit
description: Commits the uncommitted files that belong to one or more plans, after listing them for the user. Use when work for a plan is left uncommitted.
argument-hint: "<plan> [<plan> ...] [auto]"
disable-model-invocation: true
allowed-tools: Bash(git *) Bash(plan-resolve *) Read
---

# Plan commit

Commits the working-tree changes that belong to the named plans, in one commit.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` when this skill starts.

## Rules

1. Only plan-related files and the plans themselves are committed. Unrelated files are shown and left alone unless the user includes them.
2. A sensitive path is excluded and reported, never committed.

## Arguments

`$ARGUMENTS`: plan identifiers separated by whitespace or by `- ` list markers; a last token `auto` skips the confirmation questions but not the checks.

## Step 1: Resolve the plans

Run `plan-resolve --dirs active,pending <identifier>...`. Exit 1 or 2 ends the run with its message. A `BRANCH_CONFLICT` line (plans name different branches) ends it too. Show `Plan: <title> | Branch: <branch> | Status: <status>` per plan.

## Step 2: Check the branch and the tree

Read `${CLAUDE_PLUGIN_ROOT}/references/git-safety.md` when this step starts.

- On `main`, `master` or a detached head: stop.
- Current branch differs from the plans' branch: ask whether to go on; in auto mode stop.
- `git status --porcelain` empty: report a clean tree and stop.

## Step 3: Sort the changed files

Sort every path from `git status --porcelain` into four groups:

| Group | Test |
|-------|------|
| plan-related | equals or lies under a path in a plan's `Files Modified` or `Modified Files` |
| plan file | a plan document with changes |
| sensitive | secret-like name, per git-safety.md |
| unrelated | everything else |

Show each group with its status letters (`M`, `A`, `??`). Without `auto`, ask `Commit these files? (yes / no / select specific files)`; no ends the run.

## Step 4: Commit

Read `${CLAUDE_PLUGIN_ROOT}/references/commit-format.md` when this step starts.

1. Stage the chosen paths by name.
2. Write the message: type from the plan titles, scope from the branch name or the project's Dev workflow section, an imperative subject (several plans: one combined subject, or the first title and `(+ N more)`), a body that lists each plan path.
3. Without `auto`, show the message and wait for a yes; then commit.
4. Run `git log -1 --stat` and `git status`.

## Output

```
--- plan-commit complete ---
Commit: <short hash> <type>(<scope>): <subject>
Branch: <branch>
Files committed (<n>): <paths, grouped plan-related and plan files>
Remaining uncommitted: <n> <paths | none>
```

## Stop conditions

Resolution failure, branch conflict between plans, trunk branch, wrong branch in auto mode, clean tree, a user no, a rejected commit (show the hook message, do not retry).
