# Procedure: from a hand sketch to approved 2D comparisons (before any 3D modelling)

Use when the user gives a sketch or idea of a part and there are open design decisions. Output: a brief, 2D drawings, one comparison sheet per decision, the user's pick per sheet, then a drawing of the chosen combination for approval. No 3D model is built until that approval.

## Steps

1. **Read the sketch as intent only.** It is not to scale; every dimension comes from measured, published or scanned geometry. Read each feature carefully (where a rib starts, how far it stands off, which side is open) and write the reading down as a numbered list. Let the user correct it before going on.
2. **Write a short brief** (project docs, e.g. `docs/development/<date>-<part>-brief.md`): the reading of the sketch, hard limits that apply (measured or estimate), load path, assembly and entry direction, and the list of open decisions. Record user answers verbatim, with date.
3. **Draw the baseline in 2D** (side, front, top) from real geometry with key dimensions. Check the reference datums first (for example the true face plate, not a button top: one run was off by 6 mm). Numbers are read from the geometry in code, never typed from memory.
4. **One comparison sheet per open decision** (`scripts/compare_sheet.py`, generic helper; see its docstring):
   - Options side by side, labelled `Option A`, `Option B`, `Option C` plus a descriptive name; same view, same scale, same reference outline on every panel.
   - One colour per role, identical on every sheet: reference part grey, new part one colour, keep-out or warning areas one warning colour.
   - **Table below the pictures, aligned column by column under the panels** (rounded, thin light separators, sans-serif, header text larger than body): a header cell per option (accent bar in the option's colour, bold `Option A` with the descriptive name under it; the panel frame above has the same colour); a neutral grey **Key numbers** row (read from the drawn geometry); a **PRO** row (soft green, dark-green pill label, one line per entry with a green check mark); a **CONS** row (soft red, red pill label, a red cross per entry). Judge the same criteria for every option, same order. Mark judgement or estimate entries by ending them with `(est.)` or `(judgement)`: the helper renders a small grey italic tag; say in the footer that tagged entries are not measured. Row heights follow the wrapped text, so long entries never overflow (the sheet grows taller).
   - One landscape page per sheet, SVG + PNG, plus one combined PDF to flip through; files prefixed `01-`, `02-`, ...
5. **The user answers per sheet** ("sheet 1: B"). Record verbatim in the brief and project docs. Argue against a pick, with numbers, only when the user invites it or a hard limit is broken.
6. **Draw the chosen combination**, including assembly views (split halves, fasteners, entry direction), and get explicit approval. Only then start 3D modelling (section 3 of SKILL.md).

## Rules

- Never open images or HTML yourself. Verify drawings through the generating code and numbers (for the table: grep the SVG for the `PRO`/`CONS` cells and the two fill colours) and tell the user the sheets were not viewed. Hand over absolute paths.
- Heavy runs go through the compute runner (SKILL.md section 5b).
- Generic helper only in this skill: no project paths, scans or personal data. Project-specific drawing code lives in the project (`scripts/draw_<part>_compare.py`).
- Example to copy: `scripts/compare_example.py <out_dir>` (invented wall-bracket decision; writes `01-wall-fixing.svg/.png` and `comparison-sheets.pdf`).
