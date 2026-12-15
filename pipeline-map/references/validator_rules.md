# Validator rules (`validate_pipeline.py pipeline.json --repo <root>`)

Prints `ERROR ...` lines, then `RESULT PASS|FAIL (n errors)`; exit 0/1. `WARN` lines never fail. Options: `--forbid PATTERN` (repeat), `--nolines GLOB` (repeat), `--allow-stubs` (staged build).

## Tree and shape
One root; every id resolves; exactly one parent per node; no cycles; all reachable. Id pattern, field lengths and enums as in `schema.md`. Content kinds need badge/check rules; structural kinds carry none. Link targets resolve and have a reason. Purpose has 2-3 sentences (abbreviations such as "e.g." do not split a sentence). Node count outside 60-150 is a warning.

## Per level (every parent)
- 2-7 content children, at most 12 in total; `levelSummary` at most 30 words.
- `grid` keys equal the children; cells inside 5 columns x 4 rows; one child per cell.
- Lanes all-or-none, one lane per row, contiguous, not interleaved.
- Normal edges join the same or the next column, at most one row apart, never point left; two diagonals never cross in one gap; no self or duplicate edge; no reverse pair (a to b and b to a) among normal edges (the return path is a `feedback` edge); both ends of an edge are children of the level; every child (notes aside) is touched by a normal edge. Edges at a fork or join bar are drawn straight at the other end's height, so they may span more than one row (a fork can have up to 4 branches).
- `feedback` edges must really point left or up, may not end at a bar; they are exempt from adjacency.
- Decision: at least two exits, each with a distinct guard (at most 14 characters); a guard anywhere else is an error. Fork: 1+ in, 2+ out. Join: 2+ in, 1+ out. Start: no in, 1+ out. Final: 1+ in, no out. A bar takes edges only from the neighbouring columns.
- A bar spans the rows of its neighbours; no other box may sit in that part of its column.
- A note is attached with `attach` to a sibling in the cell right next to it (not with an edge).
- Label at most 30 characters, required unless an end is structural or the edge is a guarded decision exit; arrow text `[guard] label` at most 36.
- Roll-up: the parent's `check` equals the roll-up of its content children (computed by make_pipeline).

## Evidence (leaves)
- Every `sources`, `scripts` and `config` path exists in the repository (repo-relative, no `..`, no drive letters) and its line numbers are inside the file. Forbidden paths (defaults: `.git/`, `.venv/`, `venv/`, `node_modules/`, `outputs/`, `*.local.*`, `.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa*`, plus `meta.forbidden_paths` and `--forbid`) are refused by name and never opened, even when they do not exist.
- Files matching `meta.no_line_paths` or `--nolines` must be cited without line numbers.
- Numbers: `src` is `path:line` or `path:a-b`; each number in `value` must appear on the cited lines as a WHOLE number token: 1 is not found in 18, 8 not in utf-8, 264 not in libx264, 1 not in 127.0.0.1; a unit may follow (8 GB, 1.2s), a minus sign must match, thousand separators are ignored (a value that itself contains letters, such as utf-8 or libx264, also passes when it appears whole); a value without digits is refused (put words in `issues`); `derived: "why"` skips the line check and is shown as derived on the page.
- `config.keys`: a key whose last dotted part is missing from the file is a warning.
- `{key}` in input/output locations must be in `meta.roots`.
- Node ids must not equal an id of the page itself (`view`, `levels`, `levelhead`, `key`, `detail`, `hits`, `crumbs`, `foot`, `live`, `q`, `theme`, `cands`).
- Forbidden and no-line patterns match case-insensitively.
- Unverified leaves need `missing`. No absolute machine path anywhere in the JSON.

## Layout failures (build_page.py / layout_uml.py)
Raised as `ValueError`, never relaxed: two boxes overlapping (4 px pad; also after a `nudge`), a box outside the canvas, an edge through a box or a diagonal segment, a label overlapping a box or another label, text wider than its box, no free spot for an arrow label after 5 layouts, two edges running on top of each other (collinear segments of edges that share neither source nor target, for example a feedback edge entering a decision from below where the decision's own exit leaves downward: move a cell), a final title that touches an edge or a box. Fix by moving cells, shortening labels or titles, adding a `nudge`, or splitting the level.
