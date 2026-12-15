---
name: scientific-writing
description: "Coordinator for co-writing a scientific journal article with Basil: fixes the stage order (figures, then Results with Methods, then Discussion with state of the art, then Introduction with Conclusion, then Abstract with title), runs multi-stage tasks as a team of background teammates one per section, and owns what is not one section pair: whole-paper or several-section requests, a reviewed or trimmed .docx whose section is not yet known, review of a co-author's or journal's revision one type of change at a time (review chain), citation verification and missing-citation sweeps across the paper, term checks across figure, caption and text, venue profiles such as npj, and the project profile for an article. Use whenever work touches a manuscript, article or paper and is not clearly one section: 'work on my paper', 'fit Methods and Discussion to my trimmed Results', 'check the whole manuscript', 'verify the citations', 'review the co-author's revision', 'which section is next'. Single-section requests go to scientific-writing:figures, :methods-results, :discussion-sota, :intro-conclusion or :abstract-title. Applies in any article's code repository or manuscript folder, even when 'skill' or 'article' is not said."
argument-hint: "<task, or one of: citations, review-chain, venue-npj, review, trim>"
---

# Scientific writing: the coordinator

The way Basil (researcher, sole author voice) and Claude produce a journal article together.
This skill is the router: it fixes the order, sends a one-section request to the section skill,
runs a task that spans several stages as a team, and holds the work that belongs to no single
section pair. Each section skill runs the same back-and-forth loop
(`${CLAUDE_PLUGIN_ROOT}/references/iteration-loop.md`) with its own inputs, outputs and checks.

## Order (fixed): linked pairs

Sections come in linked pairs, drafted together and loaded together.

1. **Figures** (`/scientific-writing:figures`). Their own first step, but part of the Results and
   Methods stage: the Results are written from the figures.
2. **Results + Materials and Methods** (`/scientific-writing:methods-results`). Results for one
   analysis block, as a standalone docx; he trims and reviews it in Word. Materials and Methods
   is then generated to cover exactly what the kept Results report.
3. **Discussion + state of the art** (`/scientific-writing:discussion-sota`). The Discussion
   interprets the kept Results; its comparison with prior work takes up the strands the state of
   the art positions (`references/sections/state-of-the-art.md` section 2).
4. **Introduction + Conclusion** (`/scientific-writing:intro-conclusion`), drafted after the
   Discussion, or revised then if an earlier draft exists, so that the gap, the questions and the
   take-home message match the kept Results; the Conclusion answers the aim and questions the
   Introduction states (`references/sections/conclusion.md` section 2).
5. **Abstract + title** (`/scientific-writing:abstract-title`), alone, written last, once every
   section is kept, because it summarises them; any earlier abstract or title text is revised
   then.

Each stage is written from what the author kept after his trim of the stage before, so drafting
ahead of his trim wastes his time and bloats the paper.

## Hard rule before any file is read

Read `${CLAUDE_PLUGIN_ROOT}/references/start-here.md` first: the permission rule (never edit
files he owns without an explicit request; never write Claude into any artefact), the project
profile (Step 0) and how to add a new article. Then read
`${CLAUDE_PLUGIN_ROOT}/references/global.md` for any task.

## Which skill, which file

If the request is one section or one pair, start that section skill and let it load its files.
The old section arguments map as follows.

| Old argument or intent | Start |
|---|---|
| `figures`: any figure (even a scratch one), gallery, prototype, variant, export, caption, staging | `/scientific-writing:figures` |
| `results`, `methods`: Results block, kept-Results correctness pass, Methods cut to the kept Results or reordered | `/scientific-writing:methods-results` with the argument `results` or `methods` |
| `discussion`, `state-of-the-art` (related work, background, literature review) | `/scientific-writing:discussion-sota` with the argument `discussion` or `state-of-the-art` |
| `introduction`, `conclusion` | `/scientific-writing:intro-conclusion` with the argument `introduction` or `conclusion` |
| `abstract` (and the title) | `/scientific-writing:abstract-title` |
| `review` or `trim` with no section named: a reviewed or trimmed docx, corrections, criticism | Identify the section the docx holds, then start that section's skill; the mechanics are `references/global.md` section 9 |

What stays with this coordinator:

| Intent | File |
|---|---|
| `venue-npj`: the target is npj Artificial Intelligence or another npj journal (formatting, limits, statistics and disclosure rules, verified against the live pages) | `references/venue-npj.md`, together with the section file of the section being written (the section skill reads it) |
| `citations`: "verify citations", "check references", "is this citation adequate", before submission, after a revision that touched cited sentences, missing-citation sweep | `references/citation-verification.md`; searches run through `references/literature-search.md` |
| `review-chain`: review a co-author's or journal's revision of the whole manuscript, split tracked changes by type, compare two manuscript versions step by step, "A to Z review", review one type of change at a time | `references/review-chain.md` (engine in `scripts/review-chain/`) |
| Terms across figure, caption and text | The figure's term table (`references/sections/figures.md` section 5) against `references/global.md` section 3; start the section skills that own each place when a fix is needed |
| Improving this plugin | `references/potential-improvements.md` only; it is a parked backlog and no rule |

All paths in this table are relative to `${CLAUDE_PLUGIN_ROOT}`.

## Tasks spanning several stages: a section team

A task that touches sections from more than one stage is run by a team of teammates, one per
section touched, so that no context window holds every section's rules and text at once.

1. **Say so first.** Before spawning anything, tell him: which sections the task touches, that
   one teammate per section will be started, and that they will message each other. He can
   narrow the set before it starts.
2. **One teammate per section**, started in the background with the Agent tool and a `name` equal
   to the section argument (`results`, `methods`, `discussion`, ...). Each one is briefed to
   follow the section skill that owns its section (`${CLAUDE_PLUGIN_ROOT}/skills/<skill>/SKILL.md`)
   with that section's argument, which makes it read `start-here.md`, `global.md`,
   `iteration-loop.md`, its own section file and the project profile, and no other section file.
   Its brief names the docx or text it owns and what the task asks of that section.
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
7. **Every teammate runs the iteration loop** of its section skill: its drafts reach him in the
   loop's step 3, and his feedback goes back to the teammate that owns the file.

A task inside one stage (one section, or one pair) needs no team: start the section skill, which
loads the section file and its pair's file directly.
