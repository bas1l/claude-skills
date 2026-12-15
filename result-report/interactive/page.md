# Interactive page (HTML)

VISUAL-FIRST: every unit is a figure (image or pipeline map) with a caption of at most 200 characters; the long text sits in collapsed "Details". One offline file: inline CSS, JS, SVG, images (base64) and data; no CDN, no external resource (the builder refuses any). Light and dark colour tokens (system theme, or `data-theme` on `<html>`), 16 px gutters, usable at phone width.

```
python "${CLAUDE_SKILL_DIR}/scripts/build_page.py" content.yaml --lang en --out <abs>/report.html [--row-cap 300]
```

Never write the page with Write or Edit; the builder writes it. Templates live in `assets/` (`page.html.tmpl`, `page.css`, `uml.css`, `page.js`), deliberately not named `.html`; the map page comes from the pipeline-map skill's `templates/page/`, included at build time, not copied.

## Sections (fixed order)

1. **Background**: definitions, fixed decisions, derived properties (proven / plausible chip): each an annotated figure with its caption; text, date and source under Details.
2. **The question**: a schematic figure plus caption.
3. **How the data is processed**: the pipeline map (`pipeline_map:`, built with the `pipeline-map` skill; `core/uml.md`) as the figure, caption = `pipeline.caption`. Drill-down works inside the page: click a box with a thick outline to open the level below, click any other box for its details (inputs, outputs, scripts, config, cited numbers, sources), the breadcrumb goes back up, See-also chips jump to related steps, search and the two dimming toggles work. The map's own legend is collapsed above it; the dashed ring marks the steps named in `highlight`. A legacy `diagram:` (deprecated) is drawn as one flat clickable diagram with its legend instead.
4. **Explore the data**: pick a stage (input data, each step, final outcome). Shows the stage figure and caption first, then purpose (under Details), real/made tag and origin, rows in and out, column summary, and a sortable, filterable sample table.
5. **Results**: the figure that draws the worked example, claim as caption, status chip, worked example (collapsed, tagged real/made), source file.
6. **Conjectures**: figure, caption, label, why it is not established (collapsed).

## Build and check

1. `build_page.py` (premises, loaders, tokens, banned wording, caption budgets, figure layout, the geometry of every map level (or legacy diagram) are all checked; any failure stops the build; prints the visual coverage).
2. `html_check.py --text-out cold_read.txt`: every unit and section has a figure, every caption at most 200 characters, coverage 100 %. The text dump contains each figure's alt text.
3. `render_check.py --work <scratch> --screenshots <folder>` in hidden Brave: clicks every legacy diagram box, drives the embedded map through every level and every leaf detail (label problems inside the map fail), opens every stage, checks every image loaded and is shown at least 280 px wide, writes one `fig_*.png` per figure.
4. Cold read by a fresh subagent from `cold_read.txt` and the `fig_*.png` files.
Details: `core/verification.md`. Hand over the absolute path; the user opens it.

## How the map sits in the page (embedding)

The map is built by pipeline-map's `build_page.build(..., embed=...)` and put in an `<iframe class="pipemap" srcdoc="...">` inside `<figure class="vis" data-unit="pipeline">`, so the single file stays offline and the map keeps its own ids, CSS and JS (no clash with this page's `#panel`, `#diagram`, `#explorer` or its caption rules; the iframe's `title` is its alt text, the figure's caption is `pipeline.caption`). The two sides talk only by `postMessage` (works from `file://`): the map reports its content height (the frame resizes, no inner scrollbar), the page sends its theme (`data-theme` or the system theme) and node ids. URL hash: opening a node writes `#map-<node id>` to the page URL (replaceState, no history spam); loading or editing `#map-<node id>` opens that node in the map; the root writes no hash. Under 700 px the map shows its card list instead of the diagram. `html_check.py` counts the frame as the figure of the pipeline unit and adds the map's static text (all levels) to the cold-read dump.

## Page-specific click tests

Write `clicks.js` for any extra interaction and pass it with `--test`. It runs after load and calls `check("what", condition)`; `window.__rr.select(id)`, `window.__rr.showStage(id)` and `window.__rr.clear()` drive the diagram and explorer.

## Limits

The embedded data is a capped sample per stage (row cap), so the page shows structure and a sample, not the full table; the Python explorer (`interactive/script.md`) reads the full loader output. A page for several languages is a separate build per language from the same content file (`shared/languages.md`).
