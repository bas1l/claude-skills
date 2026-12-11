# Git safety

## Before touching the working tree

Run `git status` before `checkout`, `switch`, `reset`, `merge`, `rebase`, `stash` or `pull`. If there are uncommitted changes (staged, unstaged or untracked), stop and show them. Then do what the calling step says: stash them, or ask the user whether to commit, stash or accept the risk.

Uncommitted changes that exist before a step starts belong to the user. Record their paths at the start of the run (the pre-existing set) and never stage a path from that set unless the step's own work names it.

## Staging

- Stage by explicit path: `git add <path> <path>`. Never `git add .`, `git add -A`, `git add <directory>` or `git commit -a`.
- Read `git diff --cached --stat` before committing. Anything unexpected is unstaged first.
- A path whose name suggests a secret (`.env*`, `*credentials*`, `*secret*`, `*.pem`, `*.key`) is never staged. Stop and report it; do not exclude it and carry on.

## Stash

- Stash only when the calling step says so: `git stash push --include-untracked -m "<step>: auto-stash from <branch>"`. Record that a stash was made, in the step that makes it, and pop it in the last step that touches the tree.
- `git stash pop` with conflicts: warn, do not resolve, tell the user to fix them and then run `git stash drop`.

## Destructive commands

Before `git reset --hard`, `git checkout -- <path>`, `git restore`, `git clean -f` or `git branch -D`:

1. Run `git status` and show the output.
2. If something would be lost, list it and offer the alternatives: stash, commit first, or a gentler mode (`reset --soft` keeps everything staged; `reset --mixed` keeps the file edits).
3. Proceed only after the user confirms in words.

## Branches

- Feature work is committed on a feature branch, never directly on the base or trunk branch (`dev`, `main`, `master`). A step that has to commit on one says so.
- Create a branch from the right base: check `git branch --show-current` first and record it as the fork point.
- Delete a merged branch with `git branch -d`, never `-D` unless the user confirms. Never delete the base, `dev`, `main` or `master`, and never delete a branch that has an open pull request.
