# Timeline (HTML page layout)

A layout of the interactive page for **dated items that each carry a statement**: publications and the claims they are cited for, events and what was found at them, experiment runs and their results. The reader sees the order, the topic of each item, and how well each statement held, in one scroll. Choose it when the question is "what was said or found, in which order, and how far can each statement be trusted". For a result with stages and a pipeline use the standard page (`interactive/page.md`); the timeline replaces its fixed sections, it does not extend them.

```
python "${CLAUDE_SKILL_DIR}/scripts/build_timeline.py" timeline.yaml --out <abs>/timeline.html [--text-out cold_read.txt]
```

Never write the page with Write or Edit; the builder writes it. Data starts from `${CLAUDE_SKILL_DIR}/templates/timeline.example.yaml` (made up). The page uses `assets/page.html.tmpl`, `assets/page.css` (theme tokens, fonts), `assets/timeline.css` and `assets/timeline.js`. It is one offline file; the only external addresses are navigation links in the data, and nothing is loaded from them.

## Data each item needs

| Field | Content |
|---|---|
| `date` | quoted `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; not coarser than `meta.group_by`; items are listed in chronological order (a misordered item is an error, the builder never re-sorts) |
| `topic` | id from `topics`; sets the colour; the topic name is also written on the flag |
| `statement` | the claim or finding, bold, at most 200 characters |
| `qualification` | one line: scope, sample, caveat; at most 200 characters |
| `source` | the reference, as text |
| `verdict` | id from `verdicts` (how well the statement held) |
| `check` | id from `check_levels` (how far it was checked) |
| `link` | `label` (required) and `url` (optional, http or https); with no `url` the label is shown as plain text, for example "no confirmed identifier" |

Replaceable data, never fixed text: `topics` (at most 8, `id` + `label`), `verdicts` (`id`, `label`, `tone` in good / mixed / bad / theory / none; the tone sets colour and glyph), `check_levels` (`id`, `label`, `definition`), `labels` (every fixed word of the page), `meta.group_by` (`year`, `month` or `day`: what one pill stands for). For another language write a separate data file with its own labels and text; the timeline does not use `rr_lang.py`.

Closing section: the definitions of the checking levels, then `unplaced` (items found but not placed) and `unsourced` (statements with no source found); an empty list leaves its heading out.

## Layout

- A vertical axis down the centre; one pill at each new group; the spacing between groups is not to scale and the page says so (`labels.scale_note`).
- Each item is a dot on the axis joined by a horizontal line to a flag, alternating left and right; consecutive rows overlap by a negative top margin so the two sides interleave.
- A flag holds, in order: topic name and date, the statement (bold), the qualification, the source, then one row with the verdict badge, the checking level and the link.
- The topic sets the dot, the line and the flag's axis-side edge through one custom property (`--c`). The verdict badge carries a glyph as well as a colour. Colour is never the only carrier.
- Above the timeline: topic filter buttons (toggle, with counts; a switched-off topic is dashed and faded) and the verdict legend.
- Under 760 px the axis moves to the left and all flags sit on the right. Light and dark come from `page.css` tokens and `timeline.css` tokens.
- Items are rendered from one data array with DOM calls and `textContent`, never `innerHTML`.

## Visual-first for this layout

The timeline is the figure of the page. Its items carry text only, so the per-unit figure rule of `core/style.md` is met by the whole timeline, and the caption budget is applied to what the reader reads on a flag: `statement` and `qualification` at most 200 characters each, title at most 90. The builder prints `visual coverage: 1/1`. The `core/premises.md` check does not apply (no premise file); the real or made-up tag and the origin are required in `meta` instead.

## Build and check

1. `build_timeline.py` (structure, unknown fields, references, date order, budgets, link scheme, no external resource; any failure stops the build).
2. `render_check.py page.html --work <scratch> --screenshots <folder>` in hidden Brave: script errors, sideways scroll, clipped labels. The timeline is wrapped in `figure.vis`, so one `fig_*.png` of the whole timeline is written for the cold read. Add `--test "${CLAUDE_SKILL_DIR}/assets/timeline_clicks.js"`: the number of rows equals the number of items, every flag has all its parts, rows alternate sides, there is one pill per group, and switching a topic off removes exactly its rows.
3. Cold read by a fresh subagent from the `--text-out` dump and the screenshot (`core/verification.md`). `html_check.py` is not used: it checks the standard sections.

Limits: the page lists every item (no row cap); a timeline of several hundred items needs a filter by topic first. Nothing here was viewed by the builder; see `NOTES.md`.
