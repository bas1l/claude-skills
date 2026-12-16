# Global rules: every section, every task

Read this for any work on the article, whatever the section. The section files under
`references/sections/` hold only what is specific to one section. The project's
drafting-strategy file (see profile) is the detailed procedure for one analysis block and wins
where it is more specific. Paths such as `references/...` and `scripts/...` in this file are
relative to the plugin root. The back-and-forth between Claude and the author that every section
follows is generalised in `references/iteration-loop.md`; section 9 below holds its mechanics for
a docx he has edited.

## 1. Working style

- **Manager, not worker.** Push data extraction, statistics checks, prototype drawing, docx
  builds and verification to background subagents; keep only their conclusions. Resume the same
  figure agent (SendMessage) for follow-up variants so it keeps its context.
- **Plain, concrete language.** Lead with the answer; tie every term to a real file or number.
  Name things by their own name or the paper's own numbering (5.2, Figure 5a). Never coin
  shorthand codes (M1, "#A3") in documents or replies.
- **Options with trade-offs, in prose.** When several choices are viable, list them with the
  consequence of each and let him choose. When one reading is clearly likeliest, act on it and
  state the assumption.
- **Deliver, then ask.** Build the requested file in the same run, record every default under
  "Notes for the author", and put the questions next to the finished file.
- **Ping when done** with full absolute paths (file, build script, gallery page), never
  `scratchpad/...` or other relative forms.

## 2. Cross-section boundaries and claim strength

- **Results describe, Discussion interprets.** No causes, "suggests", evaluative adjectives
  ("tidy", "defect", "realistic", "better") or literature in Results; Methods states what was
  compared, not why it reads as good or bad.
- **Claim at the strength the statistics support**: a significant difference may be called a
  difference; a descriptive pattern is described as such; a non-significant result is not
  evidence of equality.
- **No untested joint claims.** Two separate findings do not make a "trade-off", a mechanism or a
  dominance claim unless a test addressed the joint statement. (One draft's "trade-off"
  framing was dropped for this reason and became a banned body word.)
- **Every number traces to a file and key**, rounded once from the stored value. Numbers computed
  only in scratch are listed as new in the notes.
- **Every test reported is one that exists, is interpretable and is described in Methods**, and
  every Methods test has a Results sentence. Degenerate cases are stated without a p value.

## 3. Terminology

- Use the settled terms everywhere, and the same rank or level names in figure, caption, Results
  and Methods. The figure's term table (`references/sections/figures.md` section 5) records
  the match.

## 4. Citations

- Literature only from verified sources. Each citation is marked checked against the source or
  snippet-only; snippet-only references are listed in the notes to verify before submission.
- The full verification procedure is `references/citation-verification.md`.
- Finding sources: hand a search to the lit-review skill unprompted whenever a claim needs one
  (Consensus only when Basil names it), per
  `references/literature-search.md` (Introduction, state of the art, Discussion, missing-citation
  sweep).

## 5. House writing style

- **No em dashes, straight quotes only**, and the project's banned-word list, in every output.
- **Minus sign and dashes.** Each character has one job.
  - **Minus sign U+2212** for negative numbers ("−0.007"), subtraction ("1 − P", "P(x) − Q(x)")
    and negative exponents ("10−5", typed with U+2212). Applies in body text, captions, tables and
    equations (OMML runs too). Never a hyphen-minus (U+002D) or an en dash (U+2013) for these.
    Basis: the Chicago Manual of Style prefers U+2212 to the en dash, and the Microsoft Style
    Guide uses the minus sign for subtraction and negatives, not an en dash. The npj and Springer
    Nature guides could not be read online.
  - **En dash U+2013** for a pair of names (Shapiro–Wilk, Clopper–Pearson, Greenhouse–Geisser,
    Benjamini–Hochberg) and, only where the house style allows dashed ranges, for numeric ranges.
    This manuscript's house style writes "0.586 to 0.629", not a dashed range.
  - **Hyphen U+002D** only inside compound words and identifiers (model names such as GPT-5.6 or
    DeepSeek-R1, codes, URLs, DOIs). Never change these.
  - **Em dash:** none, as above. Not restated here.
  - **Interval rounding.** If a rounded confidence-interval bound would print as "0.00" or
    "−0.00" while the stored value is negative, give that bound one more decimal (for example
    [−0.003, 0.07]), so that an interval crossing zero never looks as if it excludes zero.
  - **Check before delivery.** Scan the accept-all text and the OMML for U+002D or U+2013 between
    digits, for a "1 - x" pattern, and for "10-" exponents. Report the counts per class: negative
    number, subtraction, exponent, name pair, range, identifier.
- **His own text keeps his voice.** Flag corrections, never rewrite silently.
- **Tense.** Past tense for what this study did and found, present tense for what the literature
  establishes. Hold one tense through a passage. A section file's rule for one part or one venue
  (the Abstract's conclusion, an ML venue's present-tense results) wins in that place only.
- **Voice.** Active first person plural for what was done ("We retrieved thirteen tables"). Plain
  declaratives for findings.
- **Statistics.** Report the estimate with its confidence interval and the exact P value. Estimates
  to two decimals; P to two significant figures, written as the number, in exponent form when small
  (P = 3.1 x 10^-9, set with a true multiplication sign and a superscript). Never a bound such as
  "p < 0.001", except where the method has a floor (a permutation test), and then say so in
  Methods. P is always reported and is written with a capital letter. A test with no estimate (an
  omnibus test) reports its statistic instead. One omnibus test is reported in full. A family of
  pairwise tests is reported as the range of the corrected P values ("corrected P = 4.0 x 10^-6 to
  2.3 x 10^-4"), with the estimate, interval and effect size of the one contrast the paper rests on.
  Round once, from the stored value, as a separate statistics step: a language pass never changes
  a number. Applies unless the project or venue sets another format; read the venue's format before
  the first number is written.
- **A result at the significance threshold gets its own sentence** that names the factor and
  gives the test ("The effect of the site was small but nominally significant (F(3, 40) = 2.90,
  P = 0.047)."). Never an appended clause, and never a parenthesis after another result.
- **Back-references.** In text Claude adds or revises, repeat the noun instead of "its", "their",
  "those", "itself" or "themselves": "the effect size of the treatment", "the mean error of the two
  groups", "the classifier returned two results" (not "it returned"). "This", "these" and "it" are
  allowed when the referent is the subject of the previous clause. Reason: with several nouns in
  one sentence the referent is ambiguous. In the author's own text, propose the replacement as a
  tracked change and never apply it silently.
- **Semicolons.** Avoid them. Write two sentences, or join with ", and" or a comma pair. This
  includes the replacement for an em dash.

## 6. Building a docx

- **Build** with the project docx toolkit: copy `_helpers.py` and the example builder into the
  output folder, adapt the copy, never run the toolkit in place.
- **Assert every number** in the builder: load the source CSV and JSON files at the top, check
  each printed value against them (`chk(cond, what)`), and fail before anything is written.
- **Banned-token check refusing to save**: a guard on every paragraph (em dash, curly quotes,
  ASCII "e-" notation, hyphen-minus or en dash before a digit and in "1 - x", see section 5) plus word lists per part (global: where, via,
  yield, beyond, linked to, AI vocabulary; inserted text only: its, their, those, itself, themselves, semicolons; body: method, underscores, figure ids, config ids,
  ground truth; Results only: evaluative words). After saving, read the file back and grep again;
  on a hit, delete the file and stop.
  - **AI vocabulary list** (the "AI vocabulary" word list above): additionally, align with, crucial, delve, emphasizing, enduring, enhance, fostering, garner, highlight (verb), interplay, intricate/intricacies, key (adjective), landscape (abstract noun), pivotal, showcase, tapestry (abstract noun), testament, underscore (verb), valuable, vibrant.
    Source: the `humanizer_academic` skill, section 7 (itself based on Wikipedia's "Signs of AI writing").
- **Equations are native Word equations (Office Math, OMML), never plain text or a picture.**
  Every numbered display equation and every inline mathematical expression or variable with a
  subscript, superscript or Greek letter is written from LaTeX with `scripts/word_equations.py`
  (`add_display_equation(doc, latex, number)`, `add_inline_equation(paragraph, latex)`), so that
  Word shows it in its equation editor and he can edit it there. Plain-text, Unicode-approximated
  and image equations are forbidden. A LaTeX string that does not convert raises, and the build
  stops: no fallback to text.
  - **Prerequisites** (state them in the notes if missing, do not install silently): the
    packages python-docx, lxml and `latex2mathml` in the builder's environment, and
    `MML2OMML.XSL` from an installed Microsoft Office (or the path in the environment variable
    `MML2OMML_XSL`).
  - **Layout.** A numbered display equation is a borderless three-column table: empty, the
    equation centred as `m:oMathPara`, "(n)" right-aligned. Reason: Word keeps a display equation
    centred only when it is alone in its paragraph, so a tab stop beside it turns it inline and
    shrinks fractions and sums. Numbers run in order of appearance, one sequence for the paper's
    Methods; in-text references read "Equation n", checked against the numbers (`E`/`R` helpers).
  - **Inline.** A symbol with a sub- or superscript or a Greek letter in prose (x_1, R^2, mu) is
    an inline `m:oMath` through `add_inline_equation`, so that symbols match the display
    equations. A plain number or a single Latin letter without script may stay text.
  - **LaTeX conventions.** `\times` for multiplication (never the letter x), `\le`, `\ge`,
    `\mu`, `\exp`, `\log_{10}`, `\hat{y}`, `\text{...}` for words inside an equation. The
    banned-token guard (em dash, curly quotes) runs on the LaTeX string before conversion.
  - **Interaction with the banned-token guards.** python-docx's `paragraph.text` and
    `doc.paragraphs` do not return OMML, and equation tables are not in `doc.paragraphs`, so the
    prose guards (underscores, the letter x as multiplication, "e-" notation, hyphen-minus before
    a digit) never scan inside an equation, and an equation no longer needs the old exemption for
    underscores. Run the guards on the LaTeX source instead, with the underscore and caret
    checks off for it. Prose that contains an underscore or a caret is still a hit.
  - **Verify after saving**: `verify_docx_equations(path, n_display, n_inline)` unzips the file
    and raises unless the count of `m:oMathPara` equals the number of numbered equations, the
    count of other `m:oMath` equals the number of inline expressions, each holds a math run, and
    no body text outside OMML looks like an equation. Also grep `word/document.xml` for the
    structures the equations need (`m:f` for a fraction, `m:sSub`, `m:sSup`, `m:nary` for a
    sum). Never open the file in Word to check.
- **Never overwrite**: `assert not os.path.exists(OUT)`; a new pass gets a new suffix
  (`.draft`, `.trimmed`, `-02`).
- Place the docx beside the figure's caption file in the staged-figure captions folder, named
  `<figure stem>.<scope>-draft.docx` (scope: results, methods-results,
  methods-results-discussion).

## 7. Notes for the author

- Heading "Notes for the author (not for submission)" after the body, numbered items, one bold
  label each.
- Contents: every default chosen, convention conflicts (numbering, term choices, equation layout, missing equation prerequisites,
  CI format), unverified facts, tests not in the pipeline, numbers newly computed in scratch,
  figure and caption mismatches, what was cut and what now depends on it, open items carried over.
- On later passes mark items "(resolved)" rather than deleting them.

## 8. Hand-over reply

Full absolute paths (docx, build script), outline with word counts per part, the banned-token
result and the equation check (counts of display and inline equations), defaults chosen, newly computed numbers, unverified facts, open questions. He pastes the
accepted paragraphs into the manuscript skeleton himself; do not write to the skeleton unless asked.

## 9. Review and trim loop: working on a docx he has edited

Applies when he hands back `...reviewed.docx`, `...trimmed.docx` or any draft he has opened, and
asks for criticism, corrections or suggested edits. Section-specific checks on kept text live in
the section file (for Results: `references/sections/results.md` section 2).

### 9.1 What a trim means

His trim is deliberate: its purpose is to limit how much information the article carries. **A
trim is a decision**: the review works **only on what he kept**, adds the minimum context a kept
sentence needs, and never restores a cut.

- Allowed: the minimal context a kept sentence needs (name an unlabelled rate, give the
  denominator, say which comparison a p value belongs to), factual corrections (a wrong number, a
  wrong figure or panel reference), grammar and punctuation, terminology fixes.
- Not allowed: re-pasting removed results, tests, tables or paragraphs, even when Methods or
  Discussion still depend on them. Flag the dependency in prose (in the reply or the notes) and
  let him decide whether to cut the other section too.
- Default to the smallest edit. Mention missing blocks; do not insert them.

### 9.2 Mechanics

1. **Backup first**, before any edit to a file he has opened: copy the file to the project backup
   folder as `<name>_YYYY-MM-DD_HHMM.docx`; assert the backup name does not already exist.
2. **Lock check**: refuse while a `~$` Word lock file sits beside it; ask him to close Word.
3. **Scope**: touch only the section or paragraph he asked about. Record the paragraph texts
   before, and assert afterwards that every other paragraph is identical.
4. **Tracked changes**, edited in place at run level in `word/document.xml`: `w:del` around the
   old runs (their `w:t` renamed to `w:delText`) and `w:ins` with the new run, copying the
   original run properties. Author is **"Suggested edits"**, never a name and never Claude. One
   tracked change per logical edit.
5. **Verify**: count `w:ins` and `w:del`, re-read the text, re-run the banned-token checks and `verify_docx_equations` on the
   inserted text, and report old and new word counts of each changed paragraph.
6. Never regenerate a file he has opened from its build script.

### 9.3 Unresolved revisions in his file

If his file still holds tracked changes he has not accepted or rejected, stop and ask which way
he wants them, unless they are trivial punctuation. Trivial ones may be resolved **in a copy
only**, never in his file, and each resolution is listed in the notes (what, accepted or
rejected, why).

### 9.4 Building a new version from his trimmed text

When he asks for a next version (for example Methods and Discussion fitted to his trimmed
Results), copy his kept text and formatting verbatim into the new file, build the new parts
around it, save under a new suffix, and list in the notes exactly what was taken from his file
and what remains open. What each section must additionally list is in its section file.

### 9.5 Restructuring a section he wrote

When he asks to reorder a section (for example Methods to follow the Results order,
`references/sections/methods.md` section 2):

- Move his sentences verbatim; split only a sentence that mixes two outcomes, keeping its words.
  No rewording, no new content beyond the minimal bridge a moved sentence needs (flag each one).
- Deliver as **tracked changes in a new file** (moves as `w:del` at the old place and `w:ins` at
  the new one, author "Suggested edits"), never in his file, after the backup and lock checks of
  section 9.2.
- Also deliver a **clean accepted-view preview** (a separate file with all changes accepted) so
  he can read the new order without the markup.
- Verify that the multiset of his words is unchanged apart from listed splits and bridges, and
  that equation numbers and references follow the new order and that each equation is still a native
  Word equation (`m:oMath` count unchanged; moved equations move as whole `m:oMathPara` tables).
