---
name: critique
description: Challenges a plan, idea or concept with an opposition agent, then adjudicates it against the challenge with a mediator agent. Use when a plan needs a hostile read before work starts.
argument-hint: "<plan | idea | file path | free-text concept>"
allowed-tools: Read Glob Agent Bash(plan-resolve *) Bash(git *)
---

# Critique

Runs two opus agents in sequence on one subject: an opposition analysis, then an adjudication of the subject against that analysis. It writes the two report files and changes nothing else. Read `${CLAUDE_PLUGIN_ROOT}/references/plan-format.md` when this skill starts (for the plans root).

## Rules

1. Both agents run in the foreground, one after the other, on `model: "opus"` and `subagent_type: "general-purpose"`: adversarial reasoning needs the strongest model, and the mediator needs the challenge file.
2. Brief each agent with the goal, the reference path, the subject path, the output path and the return format. Paste no procedure text.
3. Subject files and plans are never edited, committed or moved.

## Arguments

`$ARGUMENTS`: a plan or idea identifier, a file path, or free text describing a concept. Empty: ask what to critique and stop.

## Step 1: Locate the subject

1. If `$ARGUMENTS` is an existing file path, that file is the subject.
2. Otherwise run `plan-resolve --dirs ideas,pending,active,completed <arguments>`. Exit 0: take the `Path:` line as the subject. Exit 2: list the matches, ask which one, stop. Exit 1 or 3: the text is a free-text concept.
3. Compute the slug (lowercase file name without `.md`, or the concept with each run of other characters turned into one hyphen) and the challenges folder: `challenges` next to the plans root (`docs/development/challenges` when the root is `docs/development/plans`), `challenges` at the repository top otherwise. Output paths: `<challenges>/<slug>-challenge.md` and `<challenges>/<slug>-vs-<slug>-challenge.mediation.md`.

## Step 2: Run the challenge agent

Start one Agent (description `Challenge <slug>`) with this prompt, substituting the values; wait for it, and if the challenge file does not exist afterwards, report the failure and stop:

> Read `${CLAUDE_PLUGIN_ROOT}/references/challenge.md` in full and follow it exactly. Subject: `<subject path>` (or, for a free-text concept: `<the text>`). Output path: `<challenge output path>`. Write the file as the reference says, then reply with the path and the Assessment section.

## Step 3: Run the mediator agent

Start one Agent (description `Mediate <slug>`) with this prompt:

> Read `${CLAUDE_PLUGIN_ROOT}/references/mediator.md` in full and follow it exactly. Document A: `<subject path>` (or, for a free-text concept, the text: `<the text>`). Document B: `<challenge output path>`. Output path: `<mediation output path>`. Write the file as the reference says and return the full adjudication report.

## Step 4: Report

Print the output described below, with the adjudication report in full.

## Output

`--- critique complete ---`, then `Challenge: <path>` and `Mediation: <path>` on their own lines, then the adjudication report.

## Stop conditions

Empty arguments; an ambiguous identifier; a failed agent (report its error and the files written so far).
