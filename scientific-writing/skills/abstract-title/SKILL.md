---
name: abstract-title
description: "The Abstract and the title, written last and alone, as a back-and-forth with Basil: the standalone summary built from the kept sections (moves, main numbers with comparators and intervals, conclusion sentence and spin check, venue word limit and headings), then the title and keywords for discoverability. Use whenever the request is about the Abstract, summary paragraph, title, short title, keywords or word limit of the abstract, or about checking that the abstract matches the body. Takes an optional argument, abstract or title, to load only that part. A request that spans several sections, or the body text of any other section, or the whole paper, belongs to scientific-writing:scientific-writing."
argument-hint: "[abstract|title] <task>"
---

# Abstract and title

Last stage of the article order. Written once every other section is kept, because it summarises
them; any earlier abstract or title text is revised then.

## Step 1: read the shared rules

`${CLAUDE_PLUGIN_ROOT}` is the plugin root; every `references/...` path in these files is
relative to it.

1. `${CLAUDE_PLUGIN_ROOT}/references/start-here.md` (permission rule, project profile).
2. `${CLAUDE_PLUGIN_ROOT}/references/global.md` (claim strength, terminology, house style, docx
   build, notes, hand-over, review and trim loop).
3. `${CLAUDE_PLUGIN_ROOT}/references/iteration-loop.md`.
4. `${CLAUDE_PLUGIN_ROOT}/references/sections/abstract.md` (holds the abstract in sections 1 to
   7 and the title in sections 5, 6 and 8). No other section file.
5. The project profile named in `start-here.md`.

If the target is an npj journal, also read `${CLAUDE_PLUGIN_ROOT}/references/venue-npj.md`. For a
task that spans another section, stop and use `scientific-writing:scientific-writing`.

## The loop for Abstract and title

Follow `iteration-loop.md`; the section-specific content of each step is:

| Loop step | Abstract and title: inputs, outputs, checks |
|---|---|
| 1 Fix the basis | Inputs: every kept section (Results, Methods, Discussion, Introduction with its aim, Conclusion), the venue's template, word limit and heading structure (`abstract.md` section 5). Settle whether the abstract is structured or unstructured by the venue's template (`abstract.md` section 2). |
| 2 Propose or draft | Abstract: the moves in order (context, purpose, method, results, conclusion), the objective restating every aim of the Introduction, headline numbers with comparator and the interval the Results give, about a third of the words on results, no citations, no undefined abbreviations, limitation only as one clause (`abstract.md` sections 2 and 3). Title: three to five candidate titles with their trade-offs, descriptive form, the venue's limits, the settled terms (`abstract.md` sections 6 and 8). Keywords with synonyms not already in the title (`abstract.md` section 6). |
| 3 Present | Docx with Notes for the author: the sentence-by-sentence check of every abstract statement against a kept body sentence, including unit, denominator and comparator of each number (`abstract.md` section 3); the comparison of the abstract's conclusion with the main-text conclusion including every hedge (`abstract.md` section 4); word count against the venue limit; the title options. |
| 4 Author feedback | His edits and choice of title in Word or in reply; a trim is a decision (`global.md` section 9.1). |
| 5 Revise | Tracked changes by "Suggested edits" on his text; run the spin checks first (`conclusion.md` section 4, as pointed to by `abstract.md` section 4); mistake checks (`abstract.md` section 7). |
| 6 Repeat until approval | Until he says the named version is final. |
| 7 Finalise | Final check of the numbers against the Results, word count, headings, title length and case, keywords; hand-over. |
| 8 Reopen | After any change in a kept section: the abstract and title are rechecked against the changed text. |
