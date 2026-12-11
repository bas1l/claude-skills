# Pull request: gate, report and what comes next

## Approval gate

Show the composed pull request in full before anything is pushed:

```
--- PR to be opened ---
Head:   <source>
Base:   <base>
Draft:  yes | no
Title:  <title>

<full body>
```

- Attended: ask `Open this PR against <base>? (yes / edit / no)`. `edit` takes the user's changes to title or body, rewrites the body file, shows it again and asks again. `no` or anything else stops with the branch not pushed; that is not a failure.
- Unattended: print `auto mode - opening this PR without confirmation` after the block and go straight on. The display is the user's record of what was published and is never skipped.

Approval for an earlier run does not carry over.

## Report

```
--- pull request opened ---
PR:            <url>
Title:         <title>
Head -> Base:  <source> -> <base>
State:         open | draft
Plans:         <titles, or "none (commit-derived)">
Plan status:   <active | completed>, with a note when still in active/
Commits:       <n>
Files changed: <n> (+<additions>/-<deletions>)
Reviewers:     none assigned
```

An existing pull request that was updated, not created, says so and gives its URL.

## How to review

Print this block right after the report, on every run, copied from the body's `## Review order` section and not recomputed or turned into prose.

```
--- how to review ---
Code only. Documentation, the plan file and generated artifacts (<n> files) are excluded from every step.

1. Contracts (<n> files): what everything else must obey
   <file>: <what to check>
2. Core logic (<n> files): where a correctness bug would be
   <file>: <what to check>
3. Wiring (<n> files): every changed contract reached its callers
   <file>: <what to check>
4. Tests (<n> files): they pin the core logic down
   <file>: <what to check>

Read this first if you read only one: <path>, <why>.

Two ways through it:
  By layer: the host's "Files changed" view, in the order above
  By phase: the "Commits" view, <n> commits, one per plan phase
            locally: git log --oneline origin/<base>..<source>, then git show <hash>
```

- The order is fixed (contracts, logic, wiring, tests) and cuts across the diff's file order and the plan's phase order.
- Omit empty tiers and renumber so the list reads 1 to n.
- Every "what to check" names a condition, an edge case or an invariant; "review the changes" is not an instruction.
- The excluded count is always printed, also when it is 0.
- The by-phase route appears only when there is more than one commit.

## After the merge

State this follow-up in the report and do not perform it:

```
Merge the pull request on the host with "Create a merge commit", so the branch history stays visible and the branch deletes cleanly. Then run:

  /dev:plan-finish <plan>

It sees the merged pull request, pulls <base>, completes the plan there and deletes the feature branch. It does not merge locally.
```
