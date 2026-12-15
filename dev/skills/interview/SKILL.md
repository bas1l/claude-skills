---
name: interview
description: Matures a raw idea by interview: tests the goal, widens the options, then settles each decision in rounds with a recommended answer, saved to a file. Use to be interviewed or grilled on an idea.
argument-hint: "<rough idea | path or slug of an existing brainstorm file to continue>"
effort: high
allowed-tools: Read Write Edit Glob Grep Agent WebSearch WebFetch AskUserQuestion Bash(git *) Bash(date *)
---

# Interview

Explores an idea like a brainstorm and closes it like a decision review. It never scores readiness (that is `/dev:idea`) and never acts on the outcome.

Read `${CLAUDE_PLUGIN_ROOT}/references/plan-format.md` when this skill starts (for the plans root).

## Rules

1. The goal is a hypothesis: test whether the stated goal is the real one or a means to something else, and return to it whenever a later answer shifts it.
2. Facts are yours, decisions are the user's. Anything that can be looked up (files, code, the web, tools) is looked up by a subagent with a fresh context, never asked. Do not wait for it: only the questions that depend on its report are held back.
3. Every question carries a recommended answer, worded so that "yes" accepts it, with the reason in one line. When two or more answers are equally defensible, list them with their trade-offs instead of forcing one.
4. Never re-ask what is settled. The file is the known basis; reopen a settled decision only when a new answer or fact contradicts it, and say which.
5. Nothing is silently assumed: an assumption is put to the user as a question or written to the file as an assumption.
6. Write as you go: update the file after each round, not at the end.

## Arguments

`$ARGUMENTS`: a rough idea, or the path or slug of an existing brainstorm file to continue. Empty: use the user's message.

## Step 1: Establish the basis

With an existing brainstorm file, read it, say in one line where it stands, and list what it leaves open, split into facts to look up and decisions to put. Otherwise restate the idea's intent in one sentence and confirm it before going on.

The file lives at `brainstorms/<slug>.md` next to the plans root (`docs/development/brainstorms/` when the root is `docs/development/plans`), and is made from `${CLAUDE_PLUGIN_ROOT}/templates/brainstorm.md`. Add `Decisions settled` and `Facts established` to an older file on first use, without rewriting the rest.

## Step 2: Open the idea

Walk these only where the file has no answer, two or three per round, and reflect each round back reshaped, not echoed:

1. Real goal: the stated goal, or a means to a deeper one?
2. Trigger and stakes: why now, for whom, and what happens if it is not done?
3. Alternatives: at least two forms the user has not named, one of them an inversion or an extreme.
4. Essence: what is indispensable, what is optional?
5. Constraints: what is fixed, negotiable, ruled out?
6. Risks: the largest risk and the first unknown to resolve.

## Step 3: Settle the decisions

Treat the idea as a decision tree: each decision opens the decisions that depend on it. The frontier is every decision whose prerequisites are settled; a question that depends on a question still open, or on a fact still being looked up, belongs to a later round.

Each round: dispatch subagents for the facts the frontier needs, then ask the frontier, at most seven questions, the ones that unblock the most first; say how many are held back and why. After the answers, record them, recompute the frontier and ask the next round.

When the user's words conflict with the file, a `GLOSSARY.md` or the code, say so at once and ask which is right. When a term is vague or overloaded, propose one precise term. When a boundary is unclear, test the stated relationship with a concrete edge-case scenario.

Round format:

```
Q1. <title>: <question, with the options where there are several>
Recommended: <answer> (<one-line reason>)

---

Q2. <title>: ...
```

## Step 4: Capture

After each round update the brainstorm file. Use the date from `date +"%Y-%m-%d"`; no scores.

The glossary and the decision records belong to the project, not to the brainstorm. Create `GLOSSARY.md` or `docs/adr/` only after the user confirms, when the first term or decision is settled; afterwards update them in place.

- Glossary: one `GLOSSARY.md` per project (no multi-context maps).
  - Only terms specific to this project; general programming concepts do not belong.
  - Each entry: the term, a definition of one or two sentences saying what it is, not what it does, with no implementation detail, and an `Avoid:` line listing the rejected synonyms.
  - Be opinionated: when several words name one concept, pick the best and list the others under `Avoid:`.
- Decision records: `docs/adr/NNNN-slug.md`, numbered from the highest existing number.
  - One paragraph: context, decision, reason. Add Status, Considered options or Consequences only when they add value.
  - Write one only when all three hold: hard to reverse, surprising without context, and a real trade-off between alternatives.
  - What qualifies: architectural shape, integration patterns, technology choices with lock-in, boundary and scope decisions, deliberate deviations from the obvious path, constraints not visible in the code, non-obvious rejected alternatives.

## Step 5: Stop

The interview is complete when the frontier is empty: every branch visited, every fact reported, each remaining open item parked with its reason. The user may stop earlier; then write the state and list what is still open. Do not act on the outcome until the user confirms the shared understanding. When the result is buildable, offer `/dev:plan-create` with the file as the brief, or `/dev:idea` to score and sharpen it first.

## Output

```
--- interview complete ---
File: <path>   Status: <Brainstorming | Matured | Settled | Handed off>
Settled: <n> decisions   Open: <n> (<facts to look up>, <decisions waiting>, <parked>)
Next: /dev:plan-create or /dev:idea
```

## Stop conditions

The user does not confirm the intent (Step 1); the user stops the interview (state written first).
