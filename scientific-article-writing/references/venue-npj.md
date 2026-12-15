# Venue guide: npj Artificial Intelligence (Nature Portfolio, npj series)

Load when the target venue is npj Artificial Intelligence or another npj journal. Every rule below
was checked against the live pages on 2026-11-25; the quote and the page are given. Nothing here
comes from memory. Section 4 lists what could not be verified, so an unchecked point is never taken
for a checked one. Re-fetch before submission: these pages change.

Pages (the journal pages win over the Nature Portfolio pages where both speak):

- J-CT https://www.nature.com/npjai/content-types
- J-SG https://www.nature.com/npjai/for-authors-and-referees/submission-guidelines
- J-GA https://www.nature.com/npjai/for-authors-and-referees/guide-to-authors
- J-EP https://www.nature.com/npjai/for-authors-and-referees/editorial-process
- J-OA https://www.nature.com/npjai/open-access
- NP-AI https://www.nature.com/nature-portfolio/editorial-policies/ai
- NP-RS https://www.nature.com/nature-portfolio/editorial-policies/reporting-standards
- NP-AU https://www.nature.com/nature-portfolio/editorial-policies/authorship
- NP-CI https://www.nature.com/nature-portfolio/editorial-policies/competing-interests
- NP-PRE https://www.nature.com/nature-portfolio/editorial-policies/preprints-conference-proceedings
- NP-ETH https://www.nature.com/nature-portfolio/editorial-policies/ethics-and-biosecurity

Fetch note: the web-fetch tool cannot read nature.com (redirect loop ending in a cookies error).
`curl` with a cookie jar and a plain User-Agent, with the HTML stripped to text, works.

## 1. Rules

**N1. Article type and length (J-CT).** "The main text (excluding abstract, Methods, references and
figure legends) is typically no more than 4,000-4,500 words. The abstract is typically 150 words,
unreferenced. Articles have up to 10 display items (figures and/or tables)." "As a guideline,
Articles have around 60 references." Brief Communication: abstract "usually no more than 70 words",
main text "typically 1,000-1,500 words, including abstract, references and figure legends",
"no more than 2 display items", "around 20 references". Perspective: "should not normally exceed
3,000 words", up to 70 references. Review: "normally 3,000-4,000 words", references "typically
limited to 100". These are guidelines ("typically"), not hard caps, and J-SG applies formatting
requirements only at acceptance (N11).

**N2. Abstract.** "typically 150 words, unreferenced" (J-CT). No structured-heading requirement on any
fetched page.

**N3. Section order (J-CT).** "An Introduction section is followed by sections headed Results,
Discussion, Methods and Data Availability. The Results and Methods should be divided by topical
subheadings; the Discussion may contain subheadings at the editors' discretion." Methods come after
the Discussion. J-SG: "The Methods section should be subdivided by short bold headings referring to
methods used and we encourage the inclusion of specific subsections for statistics, reagents and
animal models." There is no Related work or Conclusion section in this template.

**N4. Figures, tables and legends (J-SG).**
- Placement at first submission: "We encourage authors to incorporate the manuscript text and
  figures into a single PDF or Microsoft Word file. Suitably high resolution figures may be inserted
  within the text at appropriate positions or grouped at the end. Each figure legend should be
  presented on the same page as its figure." Tables: "Please submit tables at the end of your text
  document".
- Legend: "Figure legends begin with a brief title for the whole figure and continue with a short
  description of each panel and the symbols used". The title "summarizes the whole figure and does
  not refer to specific panels". The body is "limited to 350 words". "Do not use symbols in your
  legend, instead please write out the symbols in words (blue circles, red dashed line, etc.)."
  "The meaning of all error bars and how they were calculated should be described."
- Numbering: "Figures should be numbered separately with Arabic numerals in the order of occurrence
  in the text of the manuscript."
- Panel labels: the page says both "labeled with a lower-case bold a, b, and so on" and "labeled
  using an a), b), c) convention". It is inconsistent; follow the lowercase form.
- Final files: "Provide images in RGB color and at 300 dpi or higher resolution." "the optimum font
  size is 8pt". "Use the same typeface (Arial or Helvetica) for all figures." Units: "a single space
  between the number and the unit, and follow SI nomenclature".
- Legends in the manuscript file go "after references".

**N5. References (J-SG).** "The npj Series journals use standard Nature referencing style."
"References are numbered sequentially as they appear in the text, methods, tables, figure legends."
"All authors should be included in reference lists unless there are more than five, in which case
only the first author should be given, followed by 'et al.'." "Footnotes are not used." "URLs for
web sites should be cited parenthetically in the text, not in the reference list". No hard cap
(N1 gives guideline counts).

**N6. Statistics and P values (J-SG, "Statistical guidelines").** "Every article that contains
statistical testing should state the name of the statistical test, the n value for each statistical
analysis, the comparisons of interest, a justification for the use of that test (including, for
example, a discussion of the normality of the data when the test is appropriate only for normal
data), the alpha level for all tests, whether the tests were one-tailed or two-tailed, and the
actual P value for each test (not merely "significant" or "P < 0.05")." "Use of the word
"significant" should always be accompanied by a P value". "The Methods must include a statistics and
reproducibility section". "Authors must state whether a number that follows the ± sign is a
standard error (s.e.m.) or a standard deviation (s.d.)." Bar charts need "individual data points
... overlaid on the bars" or a dot-plot or box-and-whisker format. Multiple comparisons: "authors
should explain how they adjusted the alpha level". Reporting Summary: required for the life, health,
earth and social science fields, "together with the revised version of your manuscript after
peer-review" (J-SG); J-GA only encourages it at submission.

**N7. Data and code availability.** J-SG: "Data availability statements should be provided as a
separate section after the Methods section before the References, under the heading "Data
Availability"", covering "the minimal dataset that would be necessary to interpret, replicate and
build upon the methods or findings". Code: "a statement must be included in the Methods section,
under the heading "Code availability", indicating whether and how the code can be accessed". "The
Editors reserve the right to decline the manuscript if important code is unavailable." NP-RS instead
puts the code statement in a separate section after the data statement; the journal page (J-SG)
wins. NP-RS: code "should be deposited in a DOI-minting repository such as Zenodo or Code Ocean".
"The journal does not permit Supplementary Methods, all Methods should be reported in the main
manuscript file." Supplementary information goes in "a separate, single merged PDF".

**N8. AI use (J-SG, NP-AI).** "Large Language Models (LLMs), such as ChatGPT, do not currently
satisfy our authorship criteria ... Use of an LLM should be properly documented in the Methods
section". NP-AI sorts use into permitted (assistive, such as polishing language), permitted with
oversight and disclosure (extensive writing support) and not permitted (fabricated data or
citations, undisclosed LLM-generated core reasoning, AI as author); authors "Remain fully
accountable" and "Disclose AI use". Put the disclosure in Methods.

**N9. Competing interests (J-SG).** "A competing interests statement is required for all accepted
papers ... If there is no competing interest, a statement declaring this is still required."
Example wording: "All authors declare no financial or non-financial competing interests." J-GA: the
corresponding author submits "a mandatory, signed, competing interests statement on behalf of all
authors" at submission.

**N10. Author contributions (J-SG, NP-AU).** "The npj Series journals require an Author
Contribution Statement that specifies the individual contributions of each co-author." "Please use
initials to refer to each author's contribution". Authorship changes are "not permitted after
acceptance". CRediT is not mentioned.

**N11. The submitted file (J-SG).** "Manuscripts submitted to npj Artificial Intelligence do not
need to adhere to our formatting requirements at the point of initial submission; formatting
requirements only apply at the time of acceptance." Single PDF or Word file with figures inline
(N4). "We can accept LaTeX files at the acceptance stage, but before then please supply compiled
PDFs." J-GA, a stronger version of the timing: formatting is mandatory once peer review starts, so
build to the rules from the first draft. Cover letter is uploaded with the manuscript; suggested and
excluded referees go in it (J-SG, J-EP).

**N12. Licence, fee and review model.** J-OA: open access under CC BY-NC-ND or CC BY; the fee was
listed in pounds, dollars and euros on the page (re-check; it changes). J-EP: "The npj Series
operate a single-anonymized peer review process." Authors are therefore named at submission.

**N13. Other mandatory items.** Preprints are allowed and disclosed at submission (NP-PRE). Human
participants: ethics committee name and reference number, and an informed-consent statement
(NP-ETH). Related manuscripts under consideration elsewhere must be included (J-SG). "Funding
information should be placed in the Acknowledgement section." (J-SG).

## 2. Writing conventions seen in a final npj AI manuscript

These come from one final-form manuscript prepared for the venue, not from the venue's pages. Treat them as habits, not
rules, and check them against the venue before enforcing them.

- No heading numbers; a subsection is pointed to by its heading text, not by "Section N".
- Results open with a short design subsection (what was compared, on which units, with which
  measure), which holds no result.
- No Related work and no Conclusion section: prior work sits in the Introduction and the
  Discussion; limits and the next step close the Discussion.
- Prior work in prose as "Surname and colleagues" with a superscript number, and one sentence on
  what was done and found.
- Detail cut for length moves to numbered Supplementary Notes, each cited once from the sentence it
  supports. The venue forbids Supplementary Methods (N7), so check what the notes hold.
- Abstract near 150 words, conditions described by what was done, with no internal labels.

## 3. Interaction with the house rules

- Captions: use `references/sections/figures.md` section 6. The venue's "Fig. 1 |" separator is not
  required by any fetched page; the house form "Fig. n." stands.
- Statistics: the venue requires the actual P value, which matches `references/global.md` section 5.
- The Introduction, Results, Discussion, Methods order inverts the usual Methods-first order; write
  Results so they can be read before Methods (design subsection, N3 and section 2).

## 4. Not verified

- Title length, case and abbreviation rules: no fetched page states them.
- Whether the abstract is structured, and a hard maximum for an Article abstract.
- Line numbers, font and spacing for npj AI. An older generic Nature Partner Journals guide
  (https://www.nature.com/documents/npj-gta.pdf) says double-spaced, single column, page numbers in
  the footer; it is not specific to this journal, so it is weak evidence.
- The literal "Fig. 1" label and the in-text citation form; superscript versus bracket markers
  (only "standard Nature referencing style" is stated).
- A hard reference cap for Articles.
- Whether the Reporting Summary applies to a computational AI paper (it is stated by subject area,
  and AI is not listed).
- Where to disclose AI use that was limited to language polishing (NP-AI says "disclose", J-SG says
  Methods; reading both strictly, disclose it in Methods).
- The exact fee and waiver terms at submission time.
