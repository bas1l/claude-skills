# Process flows: pipeline map (UML engine reference)

**Every process flow or pipeline unit of a report is a pipeline map**, built with the `pipeline-map` skill (drill-down levels, each a UML activity diagram, leaf details with cited sources). result-report no longer asks for a hand-placed flat diagram. Decision (2026-11): a flat diagram cannot show a real pipeline at readable size, and two diagram builders would drift; pipeline-map already lays out every level with this skill's engine.

## What to do

1. Build the map with the `pipeline-map` skill (`pipeline-map/SKILL.md`): content modules, `make_pipeline.py`, `validate_pipeline.py`. A small report needs a small map: a root with 3-7 steps and one level below the steps that matter (the toy: `templates/toy_map_src/`, 12 nodes; the 60-150 node aim of pipeline-map is a warning, not a failure).
2. Point the content file at the generated `pipeline.json` with the `pipeline_map:` key (`core/content-model.md`). Name the steps the report is about under `highlight:`.
3. Page: the map is embedded as the pipeline unit's figure (`interactive/page.md`). Video and slides: the level named by `level:` (default: the root) is exported to a diagram spec and drawn as a figure (`passive/video.md`, `passive/slides.md`).

Numbers on a map are cited, not tokens: each `numbers` entry names `path:line` and the validator checks that the value appears on that line. A number computed from the report's stage data belongs in a caption or a result (tokens), not on the map.

## Deprecated: hand-written `diagram:`

A content file with a `diagram:` key still validates and builds on every output (existing reports keep working), and every script that loads the content file prints `DEPRECATED: ...` on stderr. Do not use it for new reports; migrate by building a pipeline map. A file may hold `diagram:` or `pipeline_map:`, never both (the build raises). Everything below is the engine's reference, kept because (a) pipeline-map draws each level with it, (b) the legacy `diagram:` still uses it, and (c) the exported level spec for video and slides is in this format.

## Engine: `scripts/uml_build.py`

`python uml_build.py spec.json --out diagram.svg` or `--check-only` (YAML or JSON spec; pipeline-map calls its functions directly). Drawn as a figure by `scripts/rr_uml_mpl.py`.

| Kind | Shape | Use |
|---|---|---|
| `action` | rounded box | a processing step |
| `object` | square box titled `name : type` | data passed between steps |
| `datastore` | box with the datastore label | a saved file; real file names |
| `decision` | diamond; exits carry `[guard]` edge labels | a check |
| `fork` / `join` | bar | parallel branches / wait for all |
| `start`, `final`, `connector` | circles | begin, end of a path, continue elsewhere |
| `note` | folded corner | comment |
| bands | swimlanes | who or what does the step |

Spec: `canvas: [W, H]`; `boxes: ID: {kind, name, type?, lines?[], desc, detail?[], stage?, tags?[]}`; `layout: ID: [x, y, w]` (decision `[cx, cy, w, h]`, circles `[cx, cy]`, bars `[x1, x2, y]`); `edges: [{s, sp, d, dp, label?, style?, via?[], lx?, ly?}]`; `bands`; `nested`; `highlight: [box ids]` (dashed ring: the step the report is about). A pipeline map never writes this by hand: `pipeline-map/scripts/layout_uml.py` computes `layout` and `edges` from a grid.

Click panel `detail` items (legacy `diagram:` only): a string is a bullet; `{eq: [lines]}`, `{ex: text}`, `{lead: text}`, `{svg: name}`; at most 9 lines; inline HTML limited to `sub sup b i`; a lone `<` is an error.

## Build failures (by design)

A box without a position; an edge to an unknown box; overlapping boxes (4 px pad); a box outside the canvas; a diagonal edge; an edge running through a box; text estimated wider than its box; an edge label overlapping a box or another label; more than 9 detail lines; an unknown nested diagram. Fix the layout (for a map: move grid cells, shorten labels), never relax the check.
