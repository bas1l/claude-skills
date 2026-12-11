# Pull request: push, open, report

Acts on a pull request that the composing part described. It re-composes nothing and asks for no second approval.

## Authorization

Run only when the brief carries one of these statements verbatim. With neither, refuse and report; never infer approval from the dispatch itself.

- `Approval granted: the user answered yes at the orchestrator's gate.` A person saw the composed pull request and said yes.
- `Approval granted: auto mode - standing authorization, no gate was run.` The run was started to finish without the user present. It authorizes opening the pull request that was composed and nothing the composer could not foresee.

Unattended means nobody is waiting, not proceed regardless. A rejected push, a failed gate or a `gh` error stops and reports exactly as in an attended run.

## Allowed commands

Exactly two commands touch the remote: `git push -u origin <source>` and `gh pr create`. Never force-push (not `--force`, not `--force-with-lease`), never merge, rebase, check out another branch or delete a branch, never pass `--reviewer`, `--assignee` or `--label`.

## Steps

1. Detect an existing pull request: `gh pr view <source> --json url,state,isDraft`.

| State | Attended | Unattended |
|-------|----------|------------|
| none | continue | continue |
| open | push, then ask before replacing its body; report the URL | push, leave the body untouched, report the URL and say the body was not rewritten; skip step 3 |
| closed or merged | warn and ask | stop and report; push nothing, create no second pull request |

2. Push: `git push -u origin <source>`. A non-fast-forward rejection stops the step and is reported with the remote's text; the remote has commits this branch lacks and that is the user's decision. Any other push failure is reported and stops the step.
3. Open: `gh pr create --base <base> --head <source> --title "<title>" --body-file <body file>`, with `--draft` when the caller asked for a draft. If it fails, report stderr verbatim and stop; the branch is already pushed, so the user can open the pull request from the printed link.
4. Read the `## Review order` section out of the body file, then delete the body file. The review block of the report is built from that section, and it is not recoverable afterwards.
5. Report, in the format of the hand-off text the caller supplies.
