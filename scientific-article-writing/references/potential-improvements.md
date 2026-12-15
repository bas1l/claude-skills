# Potential improvements (parking lot, not rules)

Status: NOT ACTIVE. Nothing in this file is a rule. It is a backlog of changes to investigate before they enter the skill. Do not load it when writing; read it only when the task is to improve this skill.

Origin: a comparison (2026-11-17) of a manuscript draft against its venue-reformatted and co-author-reviewed version (npj AI, 61 edited paragraphs, 294 edit hunks), set against the rule inventory of this skill and the project rule files. Venue versus co-author origin of each edit is inferred, not known. Counts are approximate (regex heuristics). Rule ids (G035, PT020, R24 and so on) refer to the rule inventory built at that time and may have shifted.

How to use: take one item, check its evidence on a second manuscript or venue, decide, then move it to the right reference file and delete it here. Record the decision and date on the item.

## A. Additions to investigate

1. **Venue profile file**: moved 2026-11-25 to `references/venue-npj.md` (verified against the live pages, routed from SKILL.md). The caption lines below ("Fig. N |", uppercase panels) are superseded by `references/sections/figures.md` section 6. Remaining candidate content, still unchecked:
   - no heading numbers; subsections pointed to by heading text
   - order Introduction, Results, Discussion, Methods
   - superscript citations after punctuation, "Surname and colleagues" in running text
   - Nature-style references, no DOI, "(accessed date)" for web pages
   - capital italic P
   - integers zero to ten spelled out (inferred, applied unevenly)
   - "Supplementary Note N" pointers for detail cut from the main text
   - word-limit cut of about 34 percent (the limit itself was not in the inputs)
   Open: check against the venue's live author instructions before writing; make the profile a pattern for other venues, not npj only.
2. **Re-guard after conversion** (global.md section 6, after G045): rerun the banned-token guard (em dash, curly quotes, ASCII "e-" notation, hyphen-minus before a digit) after any template conversion or co-author round trip. Evidence: 8 curly characters in the converted text, 0 before.
3. **Interpretation test in Results** (results.md section 2, after R012): search for therefore, thus, hence, mattered, explains, because, suggests, implies, price, closer fit; rewrite as description or move to Discussion. Evidence: two new interpretive sentences in the reviewed Results.
4. **Vague quantifier rule** (results.md section 2, after R008): replace minor, some, several, slight, large by the count or value in the same sentence. Evidence: "minor differences" became "differences in seven of the 14 attributes".
5. **Evaluative-word check for title and abstract** (abstract.md sections 6 and 7): each evaluative word (highly, accurate, close, realistic, strong) must map to a Results number and threshold, else replace by the number or delete. Evidence: the reviewed title and abstract used "highly accurate" and "close to the national distribution of every characteristic" with no threshold.
6. **Confidence interval format** (global.md section 5): "95% CI x to y", one minus character for negatives, regex-testable.
7. Pronoun reference rule: moved 2026-11-25 to `references/global.md` section 5 (Back-references).
8. **Concision examples** (H16 or the sentence-length rules): add three verbatim before and after pairs for nominalisation and filler deletion, the most frequent edit family (78 hunks). No new rule, examples only.
9. **Terminology table entries** (project TERMINOLOGY-RULES, not the skill): "LLM" versus "model"; collective term for generated individuals; add "characteristic", "person" (for one member of a population) and "generation method" as check-script violations. Blocked on decisions C3.

## B. Modifications to investigate

1. **Figure reference form** (project FIGURE-CAPTION-RULES R24 and global.md G004): the printed form (Figure or Fig.) comes from the venue profile, default "Figure"; headings keep numbering "unless the venue profile removes it".
2. Statistics P form: settled 2026-11-25 in `references/global.md` section 5 (exact P, capital P, exponent form, no bounds).
3. **Citation matching** (citation-verification.md section 2, V004 and V016): generalise from bracket format to any in-text mention ("Author et al. (year) [n]", "Author and colleagues" with a superscript, bare number), keep the order-of-first-appearance clause.
4. **Venue qualifiers on existing rules**: add "or per venue" wording where an observed edit contradicts a rule only because the venue changes the format (figure form, heading numbers, P case, bracket citations).

## C. Open decisions (take one at a time)

1. Exponent-form P values: settled 2026-11-25 (exact P, exponent form allowed, no floor bound).
2. Voice in Methods (G032): "we" for choices and passive for steps, or "we" throughout. The reviewed Methods has about 90 passive clauses.
3. Is "LLM" the settled term for a language model, with "model" reserved for the statistical model; is "synthetic humans" a standing term next to "individual".
4. American or British spelling. The rule record says British; both reviewed texts are American.

## D. Rules to keep unchanged (checked, no action)

- Minimal-trim rule for related work (SA004): the reviewed text exceeded it under a word limit; the rule stays and the notes should list what was rewritten.
- Verified-DOI rule (V012): keep DOIs in the bibliography source, drop them only at venue export.

## E. Findings that are text problems, not skill problems

Seven of eleven spot-checked rules were ignored in the reviewed text (straight quotes, "characteristic", "method" for a strategy, "person" for an individual, interpretation in Results, unsupported evaluative title, exponent P form). These show where a rule is failing to bite and are candidates for a mechanical check script, not for new rule text.

## F. Caveats

- Edit provenance (venue versus co-author) is inferred.
- Counts come from word-list and regex clustering and exclude tables.
- A single manuscript and a single venue: every item needs a second example before it becomes general.
