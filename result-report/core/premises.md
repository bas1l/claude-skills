# Premises: schema and rules

Every output starts with a background section written like mathematics. Order is fixed:

1. **Definitions**: each term, measure, abbreviation and option, defined before first use (its purpose first, then any number).
2. **Fixed decisions**: choices already taken that the results depend on.
3. **Derived properties**: consequences of 1 and 2, each marked `proven` or `plausible`, with a `basis` (the argument or the reason it is only plausible). Never present a plausible property as proven.
4. **The question**: one statement of what is being found out.
5. **Results**: each tied to a worked example and a source file (see `content-model.md`).
6. **Conjectures**: labelled as such, each with `why_unproven`.

## Fields on every premise (definition, fixed decision, derived property)

- `id` (unique), `caption` (the on-screen sentence, at most 200 characters), `visual` (id under `visuals:`: the annotated schematic that makes the premise understood), `text` (the full statement, shown as detail), `date` (YYYY-MM-DD, not in the future), `source`.
- definitions also `term`; derived also `status` (`proven` | `plausible`) and `basis`.

## Source kinds and what "checked against the code" means

| `source.kind` | Fields | Stale (error) when |
|---|---|---|
| `file` | `path`, optional `contains` | file missing, or `contains` no longer in it |
| `config` | `path` (yaml/json), `key` (dotted), `expect` | file or key missing, or value differs from `expect` |
| `commit` | `sha`, `paths` (files whose change makes the premise stale) | commit unknown, not an ancestor of HEAD, or any of `paths` differs between the commit and the working tree |

`sha` must be a **quoted** string (`sha: "9690556"`): an all-digit sha is a YAML number and the load raises. For a file that has uncommitted edits use the `file` kind with `contains` (the normal choice); a `commit` premise goes stale as soon as any listed path differs from the commit. Paths resolve from `meta.project_root`; an absolute path is used as is. A result's `source_file` may also be absolute and outside the project; it must exist, and the reader sees the absolute path. `scripts/rr_content.py` runs the check; `build_page.py`, `video_build.py`, `slides_outline.py` and `explorer.py` run it before rendering (the `--skip-premises` flag exists for drafts only and the page then says so; never use it for a handover).

A premise whose source cannot be pointed at (a purely verbal decision) is not allowed; record the decision in a project file first, then cite that file.

## Style of a premise

One idea, plain words, no internal code names unless defined. State what the premise rests on, not who said it. If a premise is a measured fact, say what was counted and how many.
