---
name: dev
description: Routes to the dev workflow steps (idea, plan, implement, review, commit, pull request, merge). Use when the user asks what the workflow offers or which step comes next.
---

# dev

Each step is a command named `/dev:<step>`. Pick the row that matches the situation and run that command; this page holds no procedure.

| Command | Purpose | Use when |
|---------|---------|----------|
| `/dev:interview` | Mature an idea by an interview and settle its decisions | an idea is raw and decisions are open |
| `/dev:idea` | Score an idea for readiness and write a sharpened brief | a request to build something new has no spec yet |
| `/dev:critique` | Challenge a plan, then adjudicate the challenge | a plan exists and needs a hostile read before work starts |
| `/dev:plan-create` | Research and write a plan into `pending/` | the work is understood and needs a reviewable plan |
| `/dev:plan-overview` | List plans and ideas in tables | the user asks what plans exist |
| `/dev:plan-implement` | Open the branch and implement the plan, one commit per phase | a plan is approved |
| `/dev:plan-review` | Review the implementation against the plan | phases are done and not yet merged |
| `/dev:arch-diff` | Draw the current architecture and a color-coded before/after delta of a plan | a plan has module contracts, or the implemented change should be checked against them |
| `/dev:plan-commit` | Commit uncommitted work that belongs to a plan | files are left over after implementation |
| `/dev:plan-pr` | Open a pull request for the feature branch | the branch is ready for peer review |
| `/dev:plan-finish` | Complete the plan and merge, or sync after a hosted merge | the work is accepted |
| `/dev:wrap-up` | Analyse the branch cascade, fold branches, open pull requests | several feature branches are open |
| `/dev:publish-main` | Merge `dev` into `main` and push | `dev` is ready to release |

Typical order: interview or idea, plan-create, critique, plan-implement, plan-review, plan-pr, plan-finish.

The scripts `plan-resolve` and `plan-list` are on the Bash path while the plugin is loaded. A step that needs a plan file or a table calls them instead of searching by hand.
