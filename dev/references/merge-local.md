# Merging branches

Two procedures: folding a branch into its target locally, and syncing after the host (GitHub) merged a pull request. The calling step says which one applies and whether to push.

## Local merge

Merge with a merge commit: `git merge --no-ff`. Use a fast-forward only when the user asks for one in words, never as your own choice. A fast-forward erases which branch a commit came from; a merge commit keeps that record.

1. Run `git status`. If anything is uncommitted, stash it with `git stash push --include-untracked -m "<step>: auto-stash from <branch>"`, or stop, as the calling step says. Remember whether a stash was made.
2. `git checkout <target>`. If it fails, report and stop.
3. `git merge --no-ff <source>`. On conflicts, list the conflicting files and stop.
4. Pop the stash, if one was made.
5. Push the target (`git push origin <target>`) only when the calling step says so. A rejected push stops the step.
6. Delete the source: `git branch -d <source>`. If the calling step also deletes the remote branch, run `git push origin --delete <source>`; a failure because the branch is already gone is a warning. `-d` refuses when the branch is not merged; report that and do not escalate to `-D`.
7. Report: merge commit (`git log -1 --oneline`), current branch, what was pushed, what was deleted.

Never merge into a branch that has an open pull request behind its back, and never delete a branch that has one: deleting it closes the pull request.

## Sync after a hosted merge

The pull request was merged on the host. No `git merge` runs here.

1. Run `git status`; stash if needed and remember it.
2. `git checkout <target>` then `git pull origin <target>`. A failure stops the step; do not merge or reset.
3. Check that the merge arrived: `git log origin/<target> --oneline -5` shows the pull request's merge commit, or the target contains the feature's work. If not, stop and report: the host says merged but the local target disagrees, and guessing risks losing work.
4. Do the plan bookkeeping on the target, if the calling step has any (it commits on the target, using the feature name as scope), then push the target. A rejected push stops the step.
5. `git branch -d <source>`, then `git push origin --delete <source>` (a branch the host already deleted is a warning, not an error).
6. If `-d` refuses (a squash or rebase merge rewrote the commits, so the branch tip is not an ancestor), explain that the work is in the target and ask before running `git branch -D <source>`. Without a yes, keep the branch and say so.
7. Pop the stash, if one was made, and report.
