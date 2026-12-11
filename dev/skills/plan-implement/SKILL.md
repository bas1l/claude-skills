---
name: plan-implement
description: Opens the feature branch for an approved plan and implements it phase by phase through agents, one commit per phase, optionally opening the pull request. Use when the user starts building a plan.
argument-hint: "<plan> [auto] [commit] [pr] [no-pr] [draft] [implement here]"
disable-model-invocation: true
allowed-tools: Read Edit Glob Grep Agent Bash(git *) Bash(date *) Bash(plan-resolve *) Bash(gh *)
---

# Plan implement

Moves a plan from `pending/` to `active/`, opens its branch and drives one agent per phase. This skill is the orchestrator: it never writes implementation code.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` when this skill starts.

A caller without shell and file tools (manager mode) starts one worker that reads this file and runs all steps. The worker returns at each gate (Steps 2, 4 and 7) as global.md describes; the caller asks the user and continues the same worker.

## Rules

1. The orchestrator edits only the plan document (header fields, tick state, the move, `Modified Files`). A change to any other file, even one line, goes to a phase agent.
2. One phase gives one commit, made by the orchestrator after it validated the result. Phases never share a commit and are never reordered or merged to make one pass.
3. Paths that were dirty before the run (the pre-existing set) are never staged, unless a phase names them.
4. A rule of the project's Dev workflow section holds for every agent; pass the section to them.

## Arguments

`$ARGUMENTS`: the plan identifier plus flags, in any order.

| Flag | Effect |
|------|--------|
| `auto` | Unattended run: all phases without gates, final sweep, pull request without approval. Implies `commit` and `pr` |
| `commit` | Final sweep commit after the last phase |
| `pr` | Open the pull request after the sweep (Step 7). Implies `commit` |
| `no-pr` | Cancels the `pr` that `auto` implies. With `pr` as well: report the contradiction and stop |
| `draft` | Open the pull request as a draft |
| `implement here` | Stay on the current branch; skip Step 2's branch creation and base recording |

Without `auto`, each phase ends at a gate (manual mode). The pull request gate is skipped only under `auto`.

## Step 1: Resolve and read the plan

1. `plan-resolve --dirs pending,active <plan>`; exit 1 or 2 ends the run with its message.
2. Read the plan and the project's Dev workflow section. Print title, status, branch, phase count.

## Step 2: Open the branch

1. `git branch --show-current` is the fork point. On `main` or `master`: stop and ask the user to switch to the right base first.
2. Run `git status --porcelain`; keep the paths, minus the plan file, as the pre-existing set and list them (they travel with the checkout).
3. If the plan's branch already exists, gate: switch to it or abort (under `auto`, stop). On switch, leave `Base Branch` alone.
4. Otherwise run `git checkout -b <branch>` and set `Base Branch` to the fork point as plan-format.md describes (replace it, or insert it above `Branch`; no edit when equal). Print `Base branch: <old or absent> -> <fork point>` when it changed.

## Step 3: Activate the plan

Only for a plan in `pending/`: `git mv` the file (plain `mv` when git does not track it yet; likewise the folder of phase files, if there is one) into `active/`, set `Status` to `In Progress` and `Started` to the current date-time. Do not commit; this rides in the Phase 1 commit.

## Step 4: Run the phases

List the `### Phase N:` sections that still have an open task. For each, in order:

1. Print `--- Phase N/M: <title> --- Goal, tasks, files`.
2. Choose the model: `sonnet`, or `opus` when the plan's `Model` line says so or the phase is hard (statistics, numerical or geometry algorithms, cross-cutting refactor). After two failed verifications on sonnet, rerun the phase on `opus` and say so.
3. Start one agent for the phase and wait for its result. Its brief gives: the plan's absolute path and the phase number; two or three sentences on the earlier phases; the project's Dev workflow section; the paths `${CLAUDE_PLUGIN_ROOT}/references/phase-brief.md`, `${CLAUDE_PLUGIN_ROOT}/references/conventions.md` and `${CLAUDE_PLUGIN_ROOT}/references/anonymity.md`, to read first.
4. Validate: `git status` shows changes, and the agent reported no blocker. Otherwise stop.
5. Commit the phase: read `${CLAUDE_PLUGIN_ROOT}/references/commit-format.md` and `${CLAUDE_PLUGIN_ROOT}/references/git-safety.md`, then follow "Phase commit" yourself, with no agent. A rejected commit stops the run; never edit files to satisfy a hook.
6. Add `git show --name-only --format= HEAD` to the modified-files set. List any path from `git status --porcelain` that is neither pre-existing nor committed as a straggler.
7. Manual mode: show `git show --stat HEAD` and any stragglers, then gate: `Phase N complete: <hash> <subject>. Continue to Phase N+1? (yes / no)`. Anything but yes stops; the plan stays in `active/` and a rerun resumes at the first open task. Auto mode: print `Phase N complete: <hash> <subject>. Remaining: <n>` and go on.

## Step 5: Record the modified files

Write `## Modified Files` into the plan as plan-format.md describes, from the modified-files set.

## Step 6: Sweep

Only with `commit`, `pr` or `auto`. If the tree is clean or holds only pre-existing paths, report `Final sweep: nothing to commit` as a success. Otherwise commit the remaining plan paths (normally the `Modified Files` edit) by the commit-format.md rules. A failed sweep is reported, not fatal. Without these flags, say that the `Modified Files` edit is uncommitted and point to `/dev:plan-commit <plan>`.

## Step 7: Open the pull request

Only with `pr`, or `auto` without `no-pr`. Skip it, and say why, unless all phases finished, the sweep succeeded or was empty, and the tree holds only pre-existing paths. Print `Peer review skipped: <reason>. Run /dev:plan-pr when ready.` on a skip.

Read `${CLAUDE_PLUGIN_ROOT}/references/pr-handoff.md` when this step starts. Use two agents with the gate between them; never merge them into one.

1. Compose: start an agent (`model: "sonnet"`) briefed to read `${CLAUDE_PLUGIN_ROOT}/references/pr-compose.md`, with the plan path, the source branch, `draft` if set, and the ban on pushing, `gh pr create` and repository edits. It returns the result block of that file. `Preflight: FAILED` ends this step with the reason.
2. Gate: show the composed block as pr-handoff.md says. Attended: ask and handle `edit` and `no`. Under `auto`: print the block and the auto-mode line, and go on.
3. Execute: start an agent (`model: "haiku"`) briefed to read `${CLAUDE_PLUGIN_ROOT}/references/pr-execute.md`, with the title, body file, source, base, existing-pull-request state from step 1, `draft`, the path `${CLAUDE_PLUGIN_ROOT}/references/pr-handoff.md` for the report format, and exactly one authorization line:
   - attended: `Approval granted: the user answered yes at the orchestrator's gate.`
   - auto: `Approval granted: auto mode - standing authorization, no gate was run.`
4. Print the agent's report and the review block verbatim, then the closing lines of Output.

## Output

```
--- plan-implement complete ---
Plan: <title>   Branch: <branch>   Mode: <auto | manual>
Phases: <n>/<m>   Modified files: <count>
Phase commits: <hash> <subject>, one line each
Final sweep: <hash> <subject> | nothing to commit | not requested
Review a phase at a time: git log --oneline <base>..<branch>, then git show <hash>
```

Then: the plan stays in `active/` with status `In Progress`; with a pull request, its URL and the line `Merge it on the host, then run /dev:plan-finish <plan>`; otherwise `Review, then run /dev:plan-finish <plan>`.

## Stop conditions

Unresolved or ambiguous plan; trunk branch; a user no at a gate; a phase with no change or a blocker; a rejected commit; a sensitive path in the dirty set (report it, stage nothing); `pr` with `no-pr`; a failed preflight, a rejected push or a closed or merged pull request in Step 7.
