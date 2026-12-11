---
name: plan-overview
description: Lists plans and ideas as tables with description, date, status and branch. Use when the user asks which plans exist, or what is active, pending or still an idea.
argument-hint: "[active] [pending] [idea]"
allowed-tools: Bash(plan-list *)
---

# Plan overview

Shows the plan folders as tables. Read-only.

## Rules

1. Print the tables as `plan-list` produced them; do not rebuild or reorder rows.

## Arguments

`$ARGUMENTS`: any of `active`, `pending`, `idea`, separated by spaces. With none, all three are shown.

## Step 1: List the plans

Run `plan-list` with the requested names (or none). Exit 3 means there is no plans folder: say so and name the places `plan-list` looked (`git config dev.plansDir`, `docs/development/plans`, `plans`).

## Step 2: Show the tables

Print the output unchanged. An empty folder keeps its heading and header row.

## Output

One table per requested folder: plans carry filename, plan, description, created, status, branch; ideas carry filename, plan, summary, date.

## Stop conditions

An unknown argument (exit 64) or a missing plans folder (exit 3).
