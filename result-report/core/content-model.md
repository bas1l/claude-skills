# Content model: the single source of truth

One YAML file per report (read with ruamel.yaml; install: `python -m pip install ruamel.yaml`). Example with every field: `templates/content.example.yaml` (made-up toy). Validate: `python scripts/rr_content.py content.yaml`.

```
meta:        title, date, languages [en], project_root, banned_terms [regex...]
             (project_root: relative to the content file, or absolute, e.g. when the content file lies on another drive)
premises:    definitions[], fixed_decisions[], derived[]      (fields: premises.md; each has caption + visual)
question:    text, caption, visual
pipeline:    caption, visual?                                 (visual omitted only when `pipeline_map:` (or the deprecated `diagram:`) exists: the map is the picture)
stages[]:    id, title, purpose, caption, visual, origin, real (true|false), loader{file,function,args?},
             inputs[stage ids]?, drops?, final (exactly one stage)
pipeline_map: {file, repo?, level?, highlight?[]}              the pipeline unit's visual: a pipeline-map drill-down map (below, core/uml.md)
diagram:     DEPRECATED hand-written UML spec (core/uml.md); still builds, prints a notice; never together with `pipeline_map:`
results[]:   id, claim (= the caption), visual, status (proven|plausible|measured), example{text, real}, source_file, say?
conjectures[]: id, text (= the caption), visual, why_unproven, say?
visuals:     id -> {alt, real, origin, chart{...} | loader{file, function, args?}}     REQUIRED, see below
```

## Visuals: required on every unit

Report is visual-first (`core/style.md`). Every definition, fixed decision, derived property, the question, the pipeline, every stage, result and conjecture names a `visual` (an id under `visuals:`). A missing visual, an unknown id, or a visual that fails to render is an error. The title beat is the only exception.

```
visuals:
  V_gap:
    alt: what the picture shows, in words (at most 300 characters; goes into the text dump and screen readers)
    real: true                      # real project data (true) or made up (false); shown as a tag next to the figure
    origin: where the drawn numbers come from (file or stage)
    loader: {file: figures.py, function: fig_gap, args: {unit: "A"}}   # the project's own plot code
  V_hist:
    alt: ...
    real: true
    origin: stage fit
    chart: {type: scatter|line|bar|hist, stage, x, y?, x_label?, y_label?}   # drawn from stage data, no code needed
```

- `loader.file` is relative to the content file; the function is called with `args` as keyword arguments and returns a **matplotlib `Figure`** or the **path (str/Path) of a `.png` or `.svg` file**. Anything else raises. The skill stays project-agnostic: all project plotting lives in the project's functions (which may call heavy project code once, cache the result, and draw from the cache).
- Figures are rendered once per build into `<outdir>/_visuals/`. A figure is checked by code: text overlapping other text, text outside the figure, a PNG narrower than 900 px, all raise. A returned `Figure` should be about 10 x 5.6 inches (wide); a tall figure is allowed but must still cover 30 % of a video frame.
- SVG files work on the page; the video and slides need PNG (an SVG is converted with `cairosvg` when installed, otherwise the build raises).
- The reserved id `@diagram` is a UML diagram drawn with matplotlib (`scripts/rr_uml_mpl.py`): the exported level of the `pipeline_map:`, or the deprecated `diagram:`; it is used automatically for the pipeline unit of video and slides.
- Several units may name the same function with different `args` (a different highlight); each is its own visual id.

## Text budgets (enforced at `localized()`, so every renderer fails the same way)

Caption fields, at most **200 characters after tokens are resolved**: premise `caption`, `question.caption`, `pipeline.caption`, stage `caption`, result `claim`, conjecture `text`. Headings (`term`, stage `title`, `meta.title`) at most 90; `alt` at most 300. Longer text goes into the detail fields (`text`, `purpose`, `basis`, `example.text`, `why_unproven`, `say`), which the page collapses, the slides put in the speaker notes and the video narrates. Further per-output limits: `passive/video.md`, `passive/slides.md`, `interactive/page.md`.

## Pipeline map (`pipeline_map:`)

The visual of the pipeline unit for any process flow. The map is built with the `pipeline-map` skill and read as its generated `pipeline.json`:

```
pipeline_map:
  file: build/pipeline.json     # required; relative to the content file (or absolute); schema 2
  repo: ..                      # optional; the folder the map's cited sources are relative to (default: meta.project_root)
  level: control                # optional; passive outputs: the level drawn as the figure (a parent node id; default: the root)
  highlight: [drop_step]        # optional; node ids of the steps the report is about
```

- `rr_content.py` fails when the file or `repo` is missing, the file is not a schema-2 map, `pipeline-map`'s validator reports any error (cited line or number not found, forbidden path, layout), a level cannot be laid out, `level` is not a parent node, or a `highlight` id is unknown, the root or a fork/join/start/final/note. Warnings (such as the node-count aim) are printed as `note:`.
- `highlight` replaces the old highlight ring: the dashed ring is drawn round each highlighted step and round every parent that contains one, on every level of the page's map, and in the video and slides figure for the steps visible on `level` (a `highlight` id that is not inside `level` raises).
- The map's text is English only: with `pipeline_map:`, `meta.languages` must be `[en]` (the build raises otherwise).
- The map's box texts take part in `meta.banned_terms` through the exported level (all outputs); the caption budget (200 characters) applies to `pipeline.caption` as for any unit.
- `diagram:` and `pipeline_map:` together raise; `diagram:` alone is deprecated (`core/uml.md`).

## Stages and loaders

A stage is one step of the data's path: the input data, the data after each pipeline step, and the final outcome (`final: true`). Each declares:
- `inputs`: the stage ids it reads (empty for source data);
- `loader`: `file` (relative to the content file) and `function`; it returns a dict `column -> list`, all columns the same length, non-empty. It reads the real files the pipeline wrote and raises if one is missing. `args` are passed as keyword arguments;
- `real`: true for project data, false for made-up data; `origin`: where it came from (shown next to the real/made tag);
- `drops`: why rows disappear at this step (optional); row counts in and out are computed.

The page and explorer show, per stage: purpose, origin, rows in and out, column summary, and a sortable, filterable sample (evenly spaced, capped by `--row-cap`).

## Tokens: numbers are never typed

Any text field (also legacy `diagram:` box text) may contain `{{expr ## fmt}}`; both parts are mandatory. **Quote every YAML value that holds a token** (`"..."`, or a `|` block): in an unquoted value ` ##` starts a YAML comment and silently cuts the text. The loader refuses an unquoted token line and names the file and line; a token that fails names the field (for example `content.results[0].claim`). `expr` is a Python expression over the stage tables; `fmt` is a Python format spec. Available: `n(stage)`, `col(stage, name)`, `count(stage, name, value)` (rows equal to value), `mean`, `std`, `minv`, `maxv` (all `(stage, name)`), `len sum min max abs round math sorted set list range float int any all zip`. The names form one namespace, so a comprehension inside a token sees them: `{{sum(1 for v in col('fit','r') if v > 0.5) ## d}}`. Examples: `{{n('raw') ## d}}`, `{{mean('fit','residual') ## .2f}}`, `{{col('outcome','value')[0] ## .3f}}`. A failing expression, a missing stage or column, or a leftover `{{` raises. (A `pipeline_map:` is the exception: its numbers are cited to `path:line` and checked by pipeline-map's validator.) Because the video narration, slide notes, page text and diagram all read the resolved text, they cannot show different numbers. Decimal comma is applied for languages that use it.

## Results

Each result needs: `claim`; `status` (`proven` / `plausible` / `measured`); `visual` (required; the figure draws the worked example's numbers); `example` (a worked numeric example, `real: true` for project data, `false` for made up, shown with a real/made tag, as a collapsed detail); `source_file` (must exist; a relative path starts at `project_root`, an absolute path may lie anywhere, for example the data file on another drive; the reader sees the absolute path). The old `figure` field was removed: a chart from stage data is a visual with a `chart:` spec.

`say` (optional on any item) overrides the default narration for video and slide notes.

Per-unit results without pooling: make a stage whose rows are the units (one row per unit, columns = the result values) and draw `bar` with `x` = the unit column and one `y`, or write a loader function that draws one panel per unit.

## Heavy compute

A project whose numbers need its own heavy stack (another interpreter, long runs): run the compute once there and write plain CSV; the stage loader only reads that CSV (standard library `csv`) and re-checks it against the pipeline's own table (row count, one known value) so a stale CSV raises. Cite the compute script as a `file` premise or a result `source_file`, and the CSV as the stage `origin`. A loader should not cast counts to int when 0 would mean missing: the explorer shows values exactly as the loader returns them.

## Banned wording

`meta.banned_terms` is checked on prose only: titles, premise text/caption/term/basis, question, stage title/purpose/caption/drops, result claim/example, visual alt and chart axis labels, conjectures, diagram box names (not datastore names), descriptions, lines, details and `say` fields (not text drawn inside a project's own PNG file; text inside a returned `Figure` is checked too). Never on the ban list itself, `project_root`, paths, sources, origins, code quotes (`source.contains`) or ids. `html_check.py --banned` scans all visible text of the page, paths included; use it only for patterns that cannot occur in a path.

## Languages

`meta.languages: [en]` means plain strings. With several languages every human text field must be a mapping `{en: ..., fr: ...}`; see `shared/languages.md`.
