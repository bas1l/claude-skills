---
name: idea
description: Scores a raw build request 0-4 on eight readiness characteristics, refines the weak ones and writes a brief that plan-create can promote. Use at the start of a request to build something new.
argument-hint: "<rough idea | empty = the opening message>"
effort: high
allowed-tools: Read Write Glob Grep AskUserQuestion Bash(plan-resolve *) Bash(git *) Bash(date *)
---

# Idea

Fixes a project at the cheapest point: before any plan or code exists. It scores a raw idea on eight characteristics, asks a few questions about the weak ones and writes a sharpened brief. A strong idea maps onto the plan template, so a high score means ready to plan.

Read `${CLAUDE_PLUGIN_ROOT}/references/plan-format.md` when this skill starts (for the plans root).

## Rules

1. Score what is stated, not what can be inferred; be conservative.
2. Refinement is not interrogation: at most 6 questions in total, 2 or 3 per round.
3. Never invent scope; confirm the intent before scoring.
4. No ceremony: skip the skill for a typo, a question, a one-line tweak or a request that already carries a full spec.

## Arguments

`$ARGUMENTS`: the rough idea. Empty: use the user's opening message.

## Step 1: Take the idea

Restate it in one sentence and confirm the intent with the user. When the idea has a file in `ideas/`, read it (`plan-resolve --dirs ideas <slug>`) and refine it instead of starting over.

## Step 2: Score

Read `${CLAUDE_PLUGIN_ROOT}/templates/idea-scale.md` and score each of the eight characteristics 0 to 4 against its rungs. A score of 2 or less is weak. Show a scorecard:

```
Readiness for: <one-line idea>
  1 Goal and motivation      3/4
  2 Success criteria         1/4  weak
  ...
  8 Risks and unknowns       2/4  weak
  overall 17/32
```

## Step 3: Refine the weak ones

When every characteristic scores 3 or more, skip the questions: say it is plan-ready and go to Step 4.

Otherwise form one question per weak characteristic, using the scale's "next" hint, and ask them in batches with AskUserQuestion (in plain text when that tool is unavailable; a worker returns them as a gate, as global.md describes). Re-score after each round. Whatever is still weak after the cap goes under Open questions in the brief. For the architecture characteristic, capture the modules touched and their boundaries (what each must not know about); they seed the plan's module contracts.

## Step 4: Write the brief

Copy `${CLAUDE_PLUGIN_ROOT}/templates/idea.md` to `<plans root>/ideas/<slug>.md` (`<slug>`: kebab-case of a short title; create the folder when it is missing; with no project, write beside the working folder and say so). Fill it in, delete the template's HTML comments and set `Date` from `date +"%Y-%m-%d"`, write the readiness line as `<after>/32 (<before> to <after> after refinement)` and put the scorecard in its block. Keep `# Idea:`, `Date`, `Status` and `Summary` as the template has them: the overview script reads them.

## Output

```
--- idea complete ---
Brief: <path>
Readiness: <before>/32 to <after>/32
Open questions: <n>
Next: /dev:plan-create <slug>
```

## Stop conditions

The user does not confirm the intent (Step 1); a request that needs no idea stage (Rule 4); an existing brief with the same name (ask before replacing it).
