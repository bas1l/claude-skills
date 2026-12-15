# Style rules (generic, all outputs)

## Visual-first (the core requirement)

The reader asked for a result report because they want to SEE the result. **Visuals carry the understanding; text is a caption.**

- Every unit has a visual as its main element: every definition, fixed decision, derived property, the question, the pipeline overview, every pipeline step (stage), every result, every conjecture. A unit without a visual is a build error (`rr_content.py`), not a warning. Definitions may share one schematic only by drawing it with different highlights (a visual per unit; the same drawing function with different `args`).
- **Text budget per unit: a heading plus a caption of at most 200 characters (about two short lines).** Everything else (full statement, basis, purpose, worked-example sentence, source) is detail: collapsed on the page, in the speaker notes of a slide, in the narration of a video. Move detail there; never raise the limit to pass.
- One strong figure per idea. A result that needs two figures is two results.
- The figure must carry the argument, not decorate it: the numbers of the worked example are drawn on it (annotated points, labelled bars, a threshold line with its value), so a reader who skips the caption still gets the claim.
- Tag every figure real data or made-up data; say in `origin` where the drawn numbers come from.

### Catalogue: what to draw for which kind of claim

| Claim | Visual |
|---|---|
| comparison of settings, variants, groups | paired or grouped bars with the count printed on each bar; or side-by-side maps / plots with the same axes |
| distribution | histogram or strip plot with the median or threshold marked |
| definition of a quantity | annotated schematic with one worked number drawn in it (arrow, bracket, label) |
| rule, threshold, cut-off | the plot of the data with the threshold line drawn and its value written; kept versus removed points in two marks |
| before / after, with / without | two panels with identical axes and colour scale |
| spatial result | annotated map or image: outline, marked point, scale, colour bar |
| one case explained | worked-example graphic: the single case drawn with its numbers |
| pipeline | pipeline map (`pipeline_map:`, built with the `pipeline-map` skill; `core/uml.md`), the step the report is about under `highlight:` |
| scale over orders of magnitude | log axis, labelled as log |
| status of a claim | chip beside the figure (proven, plausible, measured, conjecture); never only colour |

Charts follow the `dataviz` skill (palette, form, axes, legends). Colour is never the only signal (marker shape, line style, direct labels as well). Text inside a figure must not overlap other text or leave the figure: the build checks it and fails.

## Wording

- **Purpose before numbers.** Every term and every step gets its purpose in plain words before any number appears.
- **Plain words, worked examples.** Prefer a concrete numeric example (drawn) to an abstract statement. Numbers only when they carry the argument.
- **Real versus made up.** Every example and figure is tagged real data (with its source and count) or made-up data (how it was made). Never mix them unlabelled.
- **Claim status is always shown**: proven, plausible, measured, or conjecture. Do not state more than the evidence shows; say what was not measured.
- **Options**: when several choices are genuinely viable, present all of them with the trade-offs of each; recommend only if exactly one survives scrutiny. Do not collapse to one recommendation by default.
- **Stand-alone**: the reader remembers nothing of the conversation. No reference to a chat, an earlier page, or another tab.
- **Direct tone**: no praise, no emotional framing, no filler. Answer first.
- **Vocabulary**: take required and banned wording and the name of the unit of analysis from the project's `CLAUDE.md`, glossary or memory; list banned patterns in `meta.banned_terms` so builds fail on them. No internal labels or code names unless defined in the report.
- **Paths**: every file or folder mentioned to the user is a full absolute path.
- **Process flows** are a pipeline map (`core/uml.md`): UML activity notation on every level, leaf details of at most 9 visible lines. A hand-written `diagram:` is deprecated.
