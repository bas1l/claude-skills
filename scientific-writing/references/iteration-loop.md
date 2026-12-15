# The iteration loop: back and forth with the author, in every section

Every section skill runs the same loop between Claude and Basil. This file states the loop in
generic steps. Each section skill then states, per step, only what is specific to its section:
inputs, outputs and checks. Nothing here is a new process: every step is taken from guidance that
already existed (the figures pipeline in `references/sections/figures.md` section 4, the Results
draft, Word review and trim loop in `references/global.md` section 9 and
`references/sections/results.md`, the hand-over rules of `references/global.md` sections 7 and 8,
the layered review in `references/review-chain.md`). Rules written for figures only now apply to
every section; see "Rules that apply to every section" below.

## The loop

1. **Fix the basis.** Settle what the round rests on before anything is drawn or written: the
   claim or messages (figures), the verified numbers and the kept text (Results, Methods), the
   kept results and the strands of prior work (Discussion, state of the art), the aim and the
   questions (Introduction, Conclusion), every kept section (Abstract, title). A background agent
   checks the basis against the data or the kept text and says what is supported, descriptive
   only or unsupported. If the basis is not settled, settle it before producing a draft. (Source:
   figures section 1, "A gallery does not replace the claim"; Results "Verify before writing".)
2. **Propose or draft.** Produce the first version in the same run, never a plan of one. Where
   several shapes are viable, produce several (figures: a gallery of distinct encodings; text:
   options with their trade-offs in prose), and keep every candidate. Build the file, record every
   default chosen under "Notes for the author", and put the questions next to the finished file
   (`references/global.md` section 1 "Deliver, then ask", section 7). Work in background agents;
   keep only their conclusions (`references/global.md` section 1 "Manager, not worker").
3. **Present to the author.** Hand over the full absolute path of each file, with a short
   outline (counts, ranks, what each option keeps and loses) and the open questions
   (`references/global.md` section 8). Present in the medium he reviews in: a local page or the
   PNG files for figures, a Word file for text. Rank or recommend if useful, but the ranking is
   advice and never a filter; no candidate is dropped on his behalf.
4. **Author feedback or edits.** He answers by pick (rank, id, file name, a part of a design,
   a join of two), by question, by an instruction, or by editing the file himself in Word or in
   an image editor. Read each kind as it is:
   - **A question is part of choosing.** Answer it, from the data if it concerns the data; do
     not answer a question with a new draft.
   - **A trim is a decision.** What he cut stays cut (`references/global.md` section 9.1).
   - **A file he edited is the specification.** Compare it with the last version, report an odd
     choice rather than fix it, then reproduce his edit exactly.
   - **Draw or write what was asked, literally.** Put an objection beside the requested version,
     never in its place.
5. **Revise.** One message from him is one round, answered with the new file and what changed.
   - Smallest edit that does what he asked; his own text keeps his voice, and corrections to it
     are proposed as tracked changes under the author "Suggested edits"
     (`references/global.md` section 9.2).
   - Back up any file of his before touching it; check for the Word lock file; never regenerate
     a file he has opened; never overwrite an earlier version: a new round gets a new id or
     suffix (`P15`, `P03b`, `.draft`, `.trimmed`, `-02`).
   - Resume the same agent for the next round so it keeps its context.
   - Flag every dependency a change creates in another section instead of editing that section.
6. **Repeat until he approves.** Go back to step 3 with the revised file. Only his explicit
   words about a named version end the loop ("P20 is what we need", "is good to go"). "Almost",
   "is better" and "is good with some slight changes" open another round. A round may also end
   with no change ("good as is"). Never narrow the set on his behalf, and never call a section
   done because the checks pass.
7. **Finalise.** Only after approval: the section's own closing work (figures: export, term
   table, staging and index; text: the final checks, the notes for the author, the hand-over
   reply). Check whatever the section's checks list. He pastes accepted text into the manuscript
   skeleton himself; do not write to the skeleton unless asked.
8. **Reopen on demand.** Approved is not frozen. A data re-run, a change in another section or a
   later look reopens the loop at step 4 or 5, with the same stopping rule.

## What each section skill states

For each step above, a section skill gives only: its **inputs** (files, data, kept text, the
partner section), its **outputs** (the file, its name and place), and its **checks** (what must
hold before the file is presented and before it is finalised). It does not restate the loop.

## Rules that apply to every section

- **Stop only on explicit approval.** Only his explicit words about a named version end the loop
  (step 6), in text sections as in figures.
- **Approved is not frozen.** Any section can be reopened (step 8), with the same stopping rule.
- **A named basis for every section** (step 1): the kept text of the stage before, as the earlier
  guidance already required.

Origin: the two rules above were written for figures (`references/sections/figures.md` section 4)
and were extended to all sections on 2026-12-15 by his decision.

## Where the mechanics live

- Docx building, banned-token guard, native Word equations, notes and hand-over:
  `references/global.md` sections 6 to 8.
- Review and trim of a Word file he edited, restructuring, unresolved revisions:
  `references/global.md` section 9.
- A whole-manuscript revision from a co-author or a journal, one type of change per layer:
  `references/review-chain.md` (coordinator skill).
