---
name: publish-main
description: Merges dev into main with a merge commit, pushes main to origin and returns to dev. Use when dev is ready to release.
disable-model-invocation: true
allowed-tools: Read Bash(git *)
---

# Publish main

Publishes the integration branch: after pulling the latest `dev` and `main`, merges `dev` into `main`, pushes `main` and returns to `dev`. It is the release counterpart of `/dev:plan-finish`, which brings feature branches into `dev`.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` and `${CLAUDE_PLUGIN_ROOT}/references/git-safety.md` when this skill starts.

## Rules

1. Run only from `dev`; the branch names are `dev` and `main`.
2. The merge is always a merge commit (`--no-ff`).
3. Nothing is force-pushed, least of all `main`.
4. A stop after Step 2 reports that a stash exists, by its message, so the user can find it.

## Arguments

None.

## Step 1: Check the branch

`git branch --show-current` must print `dev`; otherwise stop and report `Run /dev:publish-main from dev; the current branch is <branch>`. Stop too when `main` or `dev` does not exist, or when `origin` is not configured.

## Step 2: Stash uncommitted work

Run `git status --porcelain`. When it prints anything (staged, unstaged or untracked), run `git stash push --include-untracked -m "publish-main: auto-stash from dev"` and remember that this stash exists. With a clean tree, skip it. Step 7 pops it.

## Step 3: Bring dev in sync with origin

Run `git fetch origin` and `git rev-list --left-right --count dev...origin/dev`, which prints `<local ahead> <remote ahead>`.

| Counts | Action |
|--------|--------|
| 0 0 | continue |
| ahead, remote 0 | ask whether to push first: yes runs `git push origin dev`, no stops |
| 0, remote ahead | ask whether to pull first: yes runs `git pull --ff-only origin dev`, no stops |
| both above 0 | `dev` and `origin/dev` diverged: report it and stop; the user resolves it |

## Step 4: Update main

`git checkout main`, then `git pull --ff-only origin main`. A failure stops with git's message; a local `main` that cannot fast-forward is the user's decision.

## Step 5: Merge dev into main and push

Read `${CLAUDE_PLUGIN_ROOT}/references/merge-local.md` when this step starts. Follow its "Local merge" steps 3 and 5 with `dev` as the source and `main` as the target: `git merge --no-ff dev`, then `git push origin main`. Steps 1, 2, 4 and 6 of that procedure do not apply, since Steps 2 and 4 here did the stash and checkout, and `dev` is never deleted. On a conflict, list the files and stop: do not resolve them. A rejected push stops with the remote's message.

## Step 6: Return to dev

`git checkout dev`.

## Step 7: Restore the stash

Only when Step 2 made one: `git stash pop`. With conflicts, tell the user to fix them and then run `git stash drop`; do not resolve them.

## Step 8: Report

```
--- publish-main complete ---
Merge commit: <git log -1 --oneline main>
Pushed: origin/main
Current branch: dev
Stash: restored | none | kept (conflicts)
```

Then run `git status` and show it.

## Output

The report above and the final working tree state.

## Stop conditions

Not on `dev`; a missing `dev`, `main` or `origin`; diverged `dev`; a declined push or pull in Step 3; a failed checkout or fast-forward of `main`; a merge conflict; a rejected push; a stash pop with conflicts.
