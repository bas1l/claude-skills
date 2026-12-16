---
name: intro-conclusion
description: "The Introduction with the Conclusion, as a back-and-forth with Basil: the gap, the aim and the questions, the opening moves and length of the Introduction, then the Conclusion that answers each stated question, the spin check, and how the Discussion ends when the venue has no Conclusions section. Use whenever the request is about the Introduction, the take-home message, the Conclusion or Conclusions, the aim or research questions, the contribution list, or the last paragraph of the Discussion. Takes an optional argument, introduction or conclusion, to load only that half. A request that spans several sections, the Abstract or title, the Discussion or related work, or the whole paper belongs to scientific-writing:scientific-writing."
argument-hint: "[introduction|conclusion] <task>"
---

# Introduction and Conclusion

Fourth stage of the article order, drafted after the Discussion or revised then, so that the gap,
the aim and the questions match the kept Results. The Conclusion answers the aim and the
questions the Introduction states.

## Step 1: read the shared rules

`${CLAUDE_PLUGIN_ROOT}` is the plugin root; every `references/...` path in these files is
relative to it.

1. `${CLAUDE_PLUGIN_ROOT}/references/start-here.md` (permission rule, project profile).
2. `${CLAUDE_PLUGIN_ROOT}/references/global.md` (claim strength, citations, house style, docx
   build, notes, hand-over, review and trim loop).
3. `${CLAUDE_PLUGIN_ROOT}/references/iteration-loop.md`.
4. `${CLAUDE_PLUGIN_ROOT}/references/sections/introduction.md` and
   `${CLAUDE_PLUGIN_ROOT}/references/sections/conclusion.md` (the pair). With the argument
   `introduction` or `conclusion` read that file and its partner; a teammate started by the
   coordinator reads only its own half and asks the partner by message.
5. `${CLAUDE_PLUGIN_ROOT}/references/literature-search.md` (each background or gap claim
   triggers a lit-review search, unprompted).
6. The project profile named in `start-here.md`.

If the target is an npj journal, also read `${CLAUDE_PLUGIN_ROOT}/references/venue-npj.md`. For a
task that spans another section, stop and use `scientific-writing:scientific-writing`.

## The loop for Introduction and Conclusion

Follow `iteration-loop.md`; the section-specific content of each step is:

| Loop step | Introduction and Conclusion: inputs, outputs, checks |
|---|---|
| 1 Fix the basis | Inputs: the kept Results, the kept Discussion and state of the art, any earlier draft. Settle the aim, the gap and the questions so that a kept Results sentence can answer each one (`introduction.md` section 1); settle the venue's convention for results preview and roadmap, or propose it (`introduction.md` section 3). |
| 2 Propose or draft | Introduction by the CARS moves or the venue's form (`introduction.md` sections 2 and 6), literature only to justify the gap (section 4), tense and person (section 7). Conclusion: the short answer to the aim, key findings without inferential statistics, one implication or specific next step, no new data, arguments or citations (`conclusion.md` sections 1 to 3). Without a Conclusions section, the last paragraph of the Discussion follows `conclusion.md` section 6. |
| 3 Present | Docx with Notes for the author: each stated question and the conclusion that answers it, any question left unanswered and any conclusion answering no question (`conclusion.md` section 2), citations marked checked or snippet-only, literature searches logged. |
| 4 Author feedback | His edits and trims in Word; a trim is a decision (`global.md` section 9.1). |
| 5 Revise | Tracked changes by "Suggested edits"; mistake checks for the Introduction (`introduction.md` section 5) and the spin checks for the Conclusion (`conclusion.md` section 4); clause-by-clause check that an aim listing N outcomes gets N answers. |
| 6 Repeat until approval | Until he says the named version is final. |
| 7 Finalise | Length checks (`introduction.md` section 4, `conclusion.md` section 2); comparison of the Conclusion with the Abstract's conclusion sentence by sentence once the Abstract exists (`conclusion.md` section 3); hand-over. |
| 8 Reopen | After a change in the kept Results, in the Discussion, or in the Abstract. |
