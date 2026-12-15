---
name: plan-create
description: Researches a feature and writes a reviewable plan into pending/, or captures a lightweight idea. Use when the user wants a plan, or says to plan, design or write up work before building it.
argument-hint: "<feature description | idea slug> | idea <text>"
allowed-tools: Read Write Edit Glob Grep Agent Bash(git *) Bash(date *) Bash(plan-resolve *)
---

# Plan create

Turns a request into a plan document. It writes the plan and nothing else.

Read `${CLAUDE_PLUGIN_ROOT}/references/global.md` and `${CLAUDE_PLUGIN_ROOT}/references/plan-format.md` when this skill starts.

## Rules

1. The plan file is the only change to the repository. No branch, source edit, commit or implementation, whatever the user says about the plan afterwards; only an explicit `/dev:plan-implement` starts work.
2. Present the findings and structure first; write the file only after the user approves them.
3. A plan starts in `pending/`, never in `active/`.
4. Be specific: name files and signatures, state measurable criteria, and define every term the correctness depends on in testable words under Definitions.
5. State module contracts as a table with a "must not know about" column, so reviewers can check boundaries.
6. Keep the plan as small as the problem: no phase, risk or section that carries no information.

## Arguments

`$ARGUMENTS`: a feature description, or the slug of a file in `ideas/` to promote. A first word `idea` captures a lightweight idea (Step 4) and skips the rest.

## Step 1: Research

1. Read the project's Dev workflow section in its `CLAUDE.md` and every guide folder it names.
2. Resolve an idea slug, if given: `plan-resolve --dirs ideas <slug>`; its Summary and characteristics seed the plan.
3. Explore the code: existing patterns, similar features, constraints, systems it touches. For broad reading, start Explore agents with `model: "sonnet"` and ask for conclusions.
4. List alternatives and the trade-off that decides between them.

## Step 2: Present the findings

Show the user, and write no file yet:

- what was found and the proposed approach;
- the structure: phases with goals, key decisions, module contracts, open questions;
- the base branch to record (`git branch --show-current`) and the feature name.

Ask for approval or changes. A worker returns this as a gate, as global.md describes. Revise until the user approves.

## Step 3: Write the plan

1. Copy `${CLAUDE_PLUGIN_ROOT}/templates/plan.md` to `<plans root>/pending/<feature-name>.md`; create the folder if it is missing (plan-format.md gives the plans root).
2. Fill every section the template lists. Set `Created` from `date +"%Y-%m-%d %H:%M"`, `Base Branch` from Step 2, `Status` to `Approved`, `Branch` to `feature/<feature-name>`; leave `Started` and `Completed` as `-`.
3. Mark a phase `Model: opus` only when it needs it (statistics, numerical or geometry algorithms, cross-cutting refactors).
4. A promoted idea file moves to `archived/`.
5. Check the file: no template placeholder (`<...>`) is left, each phase lists its files, the phase order respects the dependencies.

## Step 4: Capture an idea (only for `idea`)

Copy `${CLAUDE_PLUGIN_ROOT}/templates/idea.md` to `<plans root>/ideas/<idea-name>.md`, set `Date` and keep it to about ten lines: drop the sections the capture does not need. No approval step.

## Output

```
--- plan-create complete ---
Plan: <path>
Phases: <n>   Base branch: <branch>   Status: Approved
Next: review it, then /dev:plan-implement <feature-name>
```

Offer `/dev:arch-diff <plan>` when the contracts table has rows (optional).

## Stop conditions

The user has not approved (Step 2); a request that needs no plan; an existing plan with the same name (ask before replacing it).
