---
name: figures
description: "Paper figures and their captions, one figure at a time, as a back-and-forth with Basil: claim check, a gallery of house-style prototypes, ranked proposals, follow-up variants until he approves, final export, caption, term table and staging. Use whenever the request is about a single paper figure or caption, even a scratch one: generating, choosing, redrawing or auditing a figure, building a gallery or prototype set, drawing variants, writing or shortening a caption, exporting or staging a figure. A request that also touches Results, Methods, Discussion, Introduction, Conclusion or Abstract text, or several sections, or a term check across figure, caption and text, belongs to scientific-writing:scientific-writing."
argument-hint: "<figure, result or caption to work on>"
---

# Figures: from claim to staged figure

First stage of the article order, and part of the Results and Methods stage because the Results
are written from the figures. This skill owns the figure; the text that describes it belongs to
`scientific-writing:methods-results`.

## Step 1: read the shared rules

Read, in this order. `${CLAUDE_PLUGIN_ROOT}` is the plugin root; every `references/...` path in
these files is relative to it.

1. `${CLAUDE_PLUGIN_ROOT}/references/start-here.md` (permission rule, project profile).
2. `${CLAUDE_PLUGIN_ROOT}/references/global.md` (working style, claim strength, terminology,
   house style, notes and hand-over).
3. `${CLAUDE_PLUGIN_ROOT}/references/iteration-loop.md` (the back-and-forth loop; the steps
   below only say what is specific to figures).
4. `${CLAUDE_PLUGIN_ROOT}/references/sections/figures.md`. No other section file. If the task
   also touches text, stop and use `scientific-writing:scientific-writing`.
5. The project profile named in `start-here.md`. Figures go only through the repository
   presentation layer.

If the target is an npj journal, also read `${CLAUDE_PLUGIN_ROOT}/references/venue-npj.md`.

## The loop for figures

Follow `iteration-loop.md`; the section-specific content of each step is:

| Loop step | Figures: inputs, outputs, checks |
|---|---|
| 1 Fix the basis | Input: the analysis question and the data. Output: the messages the figure must carry, each marked supported, descriptive only or unsupported by a background stats agent (`figures.md` section 1). Checks: audit an existing figure against the recorded standard; identify it by the image in the current docx; settle the data labelling first. |
| 2 Propose or draft | Output: a gallery of about 14 distinct encodings (`P01`...), the current figure pinned as `P00`, in a durable gallery folder outside the staged folders (`figures.md` section 2). Checks: house constraints in the agent prompt, width and height verified, PNG only, one rerunnable function per prototype with asserted messages and denominators. |
| 3 Present | Output: `index.html` contact sheet and `proposals.md` with ranks, keeps and loses, precedents and a critical read (`figures.md` section 3). Hand over the absolute paths. Never open the page yourself. |
| 4 Author feedback | He picks by rank, id, file name, part or join, or asks a question; a file he edited by hand is the specification (`figures.md` section 4). |
| 5 Revise | One message is one round: a new id (`P15`, `P03b`), the same drawing agent, the absolute PNG path with what changed and what it cost; earlier files never overwritten; redraw every design when the data or denominator changes. |
| 6 Repeat until approval | Only his explicit words about a named version end it; a design chosen for an existing figure joins it as a panel unless he says otherwise. A fresh agent checks a diagram against the code before it is published. |
| 7 Finalise | Final export in PNG, SVG and EPS, previous version to `_prev`, builder and notes beside it, the term table, the caption (`figures.md` section 6), staging, provenance and gallery index, the scratchpad warning (`figures.md` sections 5 and 7). Swap an image into a docx only when he names the file. |
| 8 Reopen | After a data re-run, a text change or a later look; usually a direct edit of the published figure with no new gallery. |

Adopting the figure into the code pipeline is a separate step through the repository's plan
workflow; offer it, do not do it here.

## Hand-over

Follow `references/global.md` section 8 (absolute paths, defaults chosen, open questions). Never
open an HTML page or an image yourself; hand over the absolute path.
