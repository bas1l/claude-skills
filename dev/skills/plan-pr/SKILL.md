---
name: plan-pr
description: Opens a GitHub pull request for a finished feature branch from its plan and commit log, after the user approves the composed text. Use when the branch is ready for peer review.
argument-hint: "[plan ...] [draft]"
disable-model-invocation: true
allowed-tools: Read Write Bash(git *) Bash(gh *) Bash(plan-resolve *)
---

# Plan pr

Submits the current branch for peer review. The pull request replaces the local merge: this skill never merges, never checks out the base branch and never deletes a branch. It makes no commit and edits no repository file.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` when this skill starts.

## Rules

1. Nothing is pushed before the user approved the composed pull request in this run; an earlier approval does not carry over.
2. No reviewer, assignee or label is set; the user assigns reviewers on the host.
3. Never state that tests passed unless they ran in this session, and never tick a success criterion the plan leaves open.
4. Every run ends with the review block of pr-handoff.md, even for a one-file change.

## Arguments

`$ARGUMENTS`: plan identifiers (file name, slug or title part) that source the description; with none, the plan whose `Branch` equals the current branch is used. The token `draft` opens the pull request as a draft.

## Step 1: Compose

Read `${CLAUDE_PLUGIN_ROOT}/references/pr-compose.md` when this step starts, and follow it from Preflight to Result. Every preflight gate is final: report its reason and stop.

## Step 2: Ask for approval

Read `${CLAUDE_PLUGIN_ROOT}/references/pr-handoff.md` when this step starts. Show the composed pull request as its "Approval gate" says and ask. A worker returns this as a gate, as global.md describes.

## Step 3: Push and open

Run only after a yes, with `draft` if it was given. Read `${CLAUDE_PLUGIN_ROOT}/references/pr-execute.md` when this step starts. The authorization it requires is the user's yes from Step 2, carried by this line: `Approval granted: the user answered yes at the orchestrator's gate.`

## Step 4: Report

Print the "Report" and "How to review" blocks of pr-handoff.md, then its "After the merge" follow-up. The follow-up is stated, not performed.

## Output

The report block, the review block and the follow-up text, all from pr-handoff.md.

## Stop conditions

A failed preflight gate; a no at the approval gate (the branch is not pushed, which is not a failure); a rejected push, a failed `gh pr create` or a closed or merged pull request for the branch (see pr-execute.md).
