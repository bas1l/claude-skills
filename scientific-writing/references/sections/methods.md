# Materials and Methods: cut to the kept Results

Paired with the Results (`references/sections/results.md`) and written after he has trimmed
them, never before: Methods written ahead of the trim covers results he later cuts and must be
cut again.

## 1. Content

- Generated after the trim, from the kept Results: every test in a kept Results sentence is
  defined (instrument, statistic with numbered equation, outcome, test, correction family,
  effect size, alpha, software with versions); nothing whose result was cut stays.
- One bridging sentence for anything a neighbouring Methods subsection already covers.
- A short plain explanation of why a technical baseline is needed, in his register (for example
  why a chance level is estimated from the reference data itself).
- List what was cut from Methods to match the kept Results, and why, in the notes.

## 2. Methods follow the order of the Results (rule of 2026-09-22)

The logical writing of a Methods section follows the ordering of the Results section.

- **Shared introduction first**, short, holding only what is common to all outcomes: the
  outcomes named in the order the Results report them, the design and factors, the units.
  Nothing that belongs to one outcome alone goes in it.
- **Then one Methods block per Results outcome or subsection, in the same order.** Each block
  keeps together that outcome's definition, its data scope (which participants, which
  conditions, which denominator) and its own statistics (test, correction family, effect size).
- **No interleaving.** Two outcomes never share a paragraph or alternate between definitions and
  tests. Failure case: one Methods subsection mixed the definitions and tests of two outcomes; he
  asked for introduction + first-outcome block + second-outcome block, matching the Results.
- **A procedure shared by several blocks** is defined in full at its first use and referenced
  afterwards ("as for the first outcome"), not repeated.
- **Significance level and software sentence once**, not per block.
- **Equations are native Word equations** written from LaTeX (`references/global.md` section 6),
  numbered in order of appearance after any reordering; check every in-text
  equation reference against the new numbers and list renumberings in the notes.

Restructuring an existing Methods to this order follows `references/global.md` section 9.5.
