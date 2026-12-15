---
name: methods-results
description: "Results with Materials and Methods, as a back-and-forth with Basil: Results as verified standalone docx drafts, his review and trim in Word, the correctness pass on kept text as tracked changes, then Methods cut to the kept Results and reordered to follow them. Use whenever the request is about the Results section, the Materials and Methods section, or both: drafting a Results block, checking his kept Results, cutting or reordering Methods to match the Results, restructuring methods to follow the results, equations in Methods. Takes an optional argument, results or methods, to load only that half. A request that spans several sections (for example Methods and Discussion fitted to his trimmed Results), figures, or the whole paper belongs to scientific-writing:scientific-writing."
argument-hint: "[results|methods] <task>"
---

# Results and Materials and Methods

Second stage of the article order. The Results are written from the kept figures; Methods is then
generated to cover exactly what the kept Results report, never before his trim.

## Step 1: read the shared rules

`${CLAUDE_PLUGIN_ROOT}` is the plugin root; every `references/...` and `scripts/...` path in
these files is relative to it.

1. `${CLAUDE_PLUGIN_ROOT}/references/start-here.md` (permission rule, project profile).
2. `${CLAUDE_PLUGIN_ROOT}/references/global.md` (all of it: style, docx build with native Word
   equations through `${CLAUDE_PLUGIN_ROOT}/scripts/word_equations.py`, notes, hand-over, review
   and trim loop).
3. `${CLAUDE_PLUGIN_ROOT}/references/iteration-loop.md`.
4. `${CLAUDE_PLUGIN_ROOT}/references/sections/results.md` and
   `${CLAUDE_PLUGIN_ROOT}/references/sections/methods.md` (the pair). With the argument
   `results` or `methods` read that file and its partner; a teammate started by the coordinator
   reads only its own half and asks the partner by message.
5. The project profile named in `start-here.md`.

If the target is an npj journal, also read `${CLAUDE_PLUGIN_ROOT}/references/venue-npj.md`. For a
task that spans another section, stop and use `scientific-writing:scientific-writing`.

## The loop for Results and Methods

Follow `iteration-loop.md`; the section-specific content of each step is:

| Loop step | Results and Methods: inputs, outputs, checks |
|---|---|
| 1 Fix the basis | Inputs: the kept figures, the analysis outputs. Gather in background agents (format and tone, his latest Word-side edits against the backup; content: every parameter as run, every number with file and key). Verify before writing: reproduce the numbers into scratch, check staleness and silent exclusions, every test exists, matches the design, is interpretable (`results.md` section 1). For Methods the basis is his kept Results. |
| 2 Propose or draft | Results: one standalone docx per analysis block, built with assertions on every number, the banned-token guard and `verify_docx_equations` (`global.md` section 6), named `<figure stem>.<scope>-draft.docx`. Methods: generated after the trim from the kept Results (`methods.md` section 1) and in the order of the Results (`methods.md` section 2). |
| 3 Present | Notes for the author, the hand-over reply with word counts per part, the banned-token result and the equation counts (`global.md` sections 7 and 8). |
| 4 Author feedback | He reviews and trims in Word. A trim is a decision (`global.md` section 9.1); unresolved tracked changes in his file are handled by `global.md` section 9.3. |
| 5 Revise | Correctness pass on his kept Results (`results.md` section 2) and context additions as tracked changes by "Suggested edits", after backup and lock check (`global.md` section 9.2); restructuring Methods to the Results order as tracked changes in a new file plus a clean preview (`global.md` section 9.5); building a new version from his trimmed text (`global.md` section 9.4). Flag Methods or Discussion dependencies on cut results; never restore a cut. |
| 6 Repeat until approval | Until he says the named version is final; every round a new suffix. |
| 7 Finalise | Methods lists what was cut to match the kept Results, and why; renumbered equations and references are listed; final banned-token and equation checks; hand-over. He pastes into the skeleton himself. |
| 8 Reopen | After a figure change, a data re-run or a Discussion that needs another Results sentence. |

Results describe, Discussion interprets: interpretation found here is moved to
`scientific-writing:discussion-sota` or flagged, never written into Results.
