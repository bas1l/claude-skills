# Schema 2 (pipeline.json, written by make_pipeline.py from content modules)

Top level: `meta`, `root` (default `"pipeline"`), `nodes` (object keyed by id). Never hand-edit the JSON; edit the modules.

## Content modules (`<out>/src/`)
- `content_meta.py`: `META` (dict), `PARTS` (module names, in order), optional `ROOT`.
- part modules: `from content_base import N, D, set_children, edge`. `N(...)` registers a node, `D(id, ...)` adds leaf details, `set_children(id, children, levelSummary, grid, edges)` fills a parent declared elsewhere. Ids are prefixed by their level-0 id to avoid collisions.
- `grid={child: (col, row)}`; `edges=[(from, to, label), edge(from, to, label, guard="yes"), edge(a, b, "text", feedback=True)]`.

## meta
`title`, `subtitle`, `generated`, `repo` (strings); `status` (1-4 lines: approved / in progress / waiting / open issues); `badges` and `checks` (legend text for exactly the keys listed below); `schema` (set by make_pipeline); optional `candidates.list` (`name`, `status`, `node`, `folder`, `what`), `roots` (folder keys written `{key}` in locations), `sources` (header facts), `forbidden_paths` (patterns, folders end in `/`), `no_line_paths` (globs of files cited WITHOUT line numbers).

## Kinds (UML activity notation)
| kind | shape | meaning | counts as content |
|---|---|---|---|
| `action` | rounded box | a step that does something; `stereotype: "external"` prints an external line (source, person, device) | yes |
| `object` | box `title : type` | data passed in memory or a queue (`type`, default `data`) | yes |
| `datastore` | box with the datastore label | a saved file (`file` = real name shown, default the title) | yes |
| `decision` | diamond | a check; every exit edge has a `guard` | yes |
| `fork` / `join` | vertical bar | parallel branches start / all must finish | no |
| `start` / `final` | circle | where the flow begins / a path ends; a final shows its title (at most 18 characters) beside the circle, a start is drawn bare | no |
| `note` | folded box | comment attached (`attach`) to the sibling in the neighbouring cell | no |

Kind mapping from v1 (migrate_v1.py): process -> action; artefact -> datastore when it looks like a saved file, else object; external -> action + stereotype external; decision -> decision (exits get placeholder guards, parents and single-exit decisions are demoted to action + stereotype check with --demote-bad-decisions).

## Every content node
`id` `[a-z][a-z0-9_]*` (URL hash; not one of the page's own ids: view, levels, levelhead, key, detail, hits, crumbs, foot, live, q, theme, cands) | `title` 1-4 words, at most 30 characters | `oneLine` at most 12 words | `kind` | `badge` approved/candidate/in_progress/open_issue/none + `badgeNote` (required unless none) | `check` claude/script/mixed/none + `checkNote` (required for claude/mixed) + `checkUnsure` | `children` (empty = leaf) | `links` `{target, reason}` ("See also") | optional `lane`, `nudge` `[dx, dy]` px, `stereotype`, `type`, `file`.
Parents also: `levelSummary` (at most 30 words), `grid`, `edges`.
Structural nodes (fork, join, start, final, note) have only `id`, `kind`, optional `title` (at most 18 characters; for a note the text is `oneLine`, at most 20 words), `lane`, `nudge`, `attach` (note), `links`; no badge, check, details or children.

## Edges (in a parent)
`{from, to, label, guard, feedback}` between children. `label`: what is passed on, at most 30 characters, required unless an end is a fork/join/start/final or the edge leaves a decision with a guard. `guard`: required on exits of a decision (at most 14 characters, distinct per decision), forbidden elsewhere. Arrow text is `[guard] label`, at most 36 characters. `feedback: true` marks a loop edge that points left or up; it is routed around the boxes (dashed on the page). Normal edges go to the same or next column, at most one row apart (edges at a fork or join bar may span more rows), never left; a pair a to b and b to a is not allowed among normal edges (use `feedback: true` for the return).

## Grid and lanes
Up to 5 columns x 4 rows, one child per cell. 2-7 content children per parent, at most 12 children in all. Lanes (`lane` on children, all or none per level): each row belongs to one lane, a lane's rows are contiguous, lanes do not interleave; a lane is drawn as a horizontal band.

## Leaf `details` (content leaves)
`purpose` (2-3 plain sentences) | `inputs` / `outputs` `{name, location}` | `scripts` `{path, note}` (`path` or `path:line`) | `config` `{file, keys}` | `numbers` `{label, value, src}` or `{label, value, derived}` | `issues` | `sources` (at least one `path`, `path:line` or `path:a-b`) | `verified` (bool) | `missing` (required when not verified).
`src` must be `path:line` or `path:a-b`; every numeric token of `value` must appear on those lines (a number the code does not show is `derived` with an explanation). `{key}` in locations must be in `meta.roots`.

## Roll-up
A parent's `check` is computed by make_pipeline from its content children (claude if all checked children are claude; mixed if any is mixed or claude meets any other; else script if any; else none). Never type it.
