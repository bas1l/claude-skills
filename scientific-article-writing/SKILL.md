---
name: scientific-article-writing
description: "How Basil and Claude co-write a scientific journal article, in linked section pairs drafted and loaded together: figures first (claim check, gallery of house-style prototypes, ranked proposals, variants, export, staging); then Results with Materials and Methods (Results as verified standalone docx drafts, the Word review and trim loop with tracked changes, Methods cut to the kept Results); then Discussion with the state of the art; then Introduction with Conclusion, fitted to what was kept; then the Abstract last, alone. Takes an optional section argument (figures, results, methods, discussion, introduction, state-of-the-art, conclusion, abstract) and loads only that section's guidance, its pair's guidance and the global rules; a task spanning several stages runs as a team of background teammates, one per section, that message each other and may spawn their own subagents. Use whenever work touches a manuscript, article or paper: writing, drafting, revising, trimming or restructuring a Results, Methods, Discussion, Introduction, related-work, Conclusion or Abstract section (restructure the methods to follow the Results); generating, choosing or redrawing a paper figure; writing or shortening captions; building a figure gallery or prototype set; reviewing a reviewed or trimmed .docx edited in Word; reviewing a co-author's or journal's revision one type of change at a time (review chain); adding context or corrections to kept text; staging figures; checking terms across figure, caption and text; verifying citations, checking references against their sources or adding missing ones. Applies in any article's code repository or manuscript folder, even when 'skill' or 'article' is not said."
---

# Scientific article writing

The way Basil (researcher, sole author voice) and Claude produce a journal article together.
This file is a router: it fixes the order, then sends you to the global rules and to the
section pair the task needs.

## Order (fixed): linked pairs

Sections come in linked pairs, drafted together and loaded together.

1. **Figures.** Their own first step, but part of the Results and Methods stage: the Results are
   written from the figures.
2. **Results + Materials and Methods.** Results for one analysis block, as a standalone docx; he
   trims and reviews it in Word. Materials and Methods is then generated to cover exactly what
   the kept Results report.
3. **Discussion + state of the art.** The Discussion interprets the kept Results; its comparison
   with prior work takes up the strands the state of the art positions
   (`references/sections/state-of-the-art.md` section 2).
4. **Introduction + Conclusion**, drafted after the Discussion, or revised then if an earlier
   draft exists, so that the gap, the questions and the take-home message match the kept Results;
   the Conclusion answers the aim and questions the Introduction states
   (`references/sections/conclusion.md` section 2).
5. **Abstract**, alone, written last, once every section is kept, because it summarises them; any
   earlier abstract text is revised then.

Each stage is written from what the author kept after his trim of the stage before, so drafting
ahead of his trim wastes his time and bloats the paper.

## Hard rule before any file is read

**Permission.** Never edit files he owns (rule files, skeleton, reviewed docx, repo code, either
`CLAUDE.md`) without an explicit request. Never write Claude into any artefact: no attribution
lines, no "Claude" as a tracked-change author.

## What to read

1. **Always** read `references/global.md` (working style, claim strength, terminology, citations,
   house style, docx build with native Word equations via `scripts/word_equations.py`, notes and hand-over, the review and trim loop).
2. **Then read the targeted section's file and its pair's file** from the table, and no other
   section file. If no section is named, infer it from the request. When the task genuinely spans
   two stages (for example Methods and Discussion fitted to his trimmed Results), do not load the
   second pair yourself: start a section team ("Tasks spanning several stages" below).
3. **Then the project profile** (Step 0 below) when working on that project.

| Section argument or intent | File | Pair (load too) |
|---|---|---|
| `figures`: any figure (even a scratch one), gallery, prototype, variant, export, caption, staging, term table | `references/sections/figures.md` | none; `references/sections/results.md` only if the task also touches text |
| `results`: drafting a Results block, or a correctness pass on his kept Results | `references/sections/results.md` | `references/sections/methods.md` |
| `methods`: Materials and Methods, cutting it to the kept Results, reordering it to follow the Results | `references/sections/methods.md` | `references/sections/results.md` |
| `discussion`: interpreting the kept Results, limitations, comparison with literature, venue fit | `references/sections/discussion.md` | `references/sections/state-of-the-art.md` |
| `state-of-the-art` (also related work, background, literature review): positioning against prior work, placement, search, "first" claims | `references/sections/state-of-the-art.md` | `references/sections/discussion.md` |
| `introduction`: the gap, the question, the contributions, opening moves, length | `references/sections/introduction.md` | `references/sections/conclusion.md` |
| `conclusion`: the take-home message, spin check, how the Discussion ends without a Conclusions section | `references/sections/conclusion.md` | `references/sections/introduction.md` |
| `abstract`: the standalone summary, its structure and moves, main numbers, venue word limits, keywords and discoverability | `references/sections/abstract.md` | none |
| `venue-npj`: the target is npj Artificial Intelligence or another npj journal (formatting, limits, statistics and disclosure rules, verified against the live pages) | `references/venue-npj.md` | the section file of the section being written |
| `citations`: "verify citations", "check references", "is this citation adequate", before submission, after a revision that touched cited sentences | `references/citation-verification.md` | none |
| `review` or `trim` with no section named: a reviewed or trimmed docx, corrections, criticism | `references/global.md` section 9 only, plus the file of the section the docx holds | that section's pair |
| `review-chain`: review a co-author's or journal's revision of the whole manuscript, split tracked changes by type, compare two manuscript versions step by step, "A to Z review", review one type of change at a time | `references/review-chain.md` (engine in `scripts/review-chain/`) | none |

## Tasks spanning several stages: a section team

A task that touches sections from more than one stage is run by a team of teammates, one per
section touched, so that no context window holds every section's rules and text at once.

1. **Say so first.** Before spawning anything, tell him: which sections the task touches, that
   one teammate per section will be started, and that they will message each other. He can
   narrow the set before it starts.
2. **One teammate per section**, started in the background with the Agent tool and a `name` equal
   to the section argument (`results`, `methods`, `discussion`, ...). Each one reads
   `references/global.md`, its own section file and the project profile, and no other section
   file. Its brief names the docx or text it owns and what the task asks of that section.
3. **Teammates discuss directly** with SendMessage, addressed by name, instead of reading each
   other's files: pair partners first (`methods` asks `results` for the order of outcomes,
   `discussion` asks `state-of-the-art` which strands to take up, `conclusion` asks
   `introduction` for the aim and questions), then across pairs where one section rests on
   another. Each replies with conclusions, not file dumps.
4. **Each teammate may spawn its own subagents** (number checks, literature lookups, docx builds)
   to keep its own context window clean; it keeps their conclusions only.
5. **The calling session orchestrates**: it briefs the teammates, relays every decision that is
   his to make (never settled between teammates), and integrates their reports. It does not read
   the section files itself.
6. **One writer per file.** A docx or section text is edited by the teammate that owns it only;
   the permission rule above binds every teammate and subagent.

A task inside one stage (one section, or one pair) needs no team: the calling session loads the
section file and its pair's file directly.

## Step 0: load the project profile

Generic rules live in `references/`. Everything specific to one article (paths, rule files,
toolkit, env, terminology owners) lives in a private profile outside this public repository,
`~/.claude/private-notes/<article-slug>.md`. Identify the article from the working directory or
the files named, list that folder, then read the matching profile.

The profile names the manuscript folder's own `CLAUDE.md` and rule files. **Those win over this
skill** wherever they are more specific. If no profile matches, see "Adding a new article" below.

## Adding a new article

Create `~/.claude/private-notes/<article-slug>.md` with these sections. Never commit a profile to
this repository:

1. Identity: title, venue, where the manuscript folder and the code repository live.
2. Authorities: the manuscript folder's `CLAUDE.md` and rule files (tone, terminology, format,
   captions), in order of precedence. Reference them by path; do not copy their rules.
3. Figures: presentation layer, figure conventions doc, journal width, model or factor order
   source, staged-figure folder, provenance file, gallery index file.
4. Text: docx toolkit and example builder, drafting-strategy file, style template docx, style
   model article, skeleton document, captions folder, backup folder.
5. Environment: python interpreter, required env vars, data output roots.
6. Terminology owners and known open conflicts.

Keep generic lessons in `references/` (section-agnostic ones in `global.md`, section ones in
`sections/`); only paths and article-specific decisions go in the profile.
