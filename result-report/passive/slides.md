# Slides (passive, PowerPoint)

VISUAL-FIRST: every slide except the title is a figure with a short caption; the long text is in the speaker notes. The skill supplies content, order and a deck builder (`scripts/slides_build.js`, pptxgenjs); the `.pptx` tooling and checks are those of **`anthropic-skills:pptx`** (validate, text extraction). Charts follow the `dataviz` skill.

## The pipeline slide (pipeline map)

With `pipeline_map:` in the content file, the pipeline slide shows ONE level of the map as a flat figure: `pipeline_map.level` (default: the root, level 0), exported by pipeline-map's `export_uml_spec.py` and drawn by `rr_uml_mpl.py`; the steps in `highlight` carry the dashed ring. Drill-down stays on the page. A legacy `diagram:` is drawn the same way (deprecated, `core/uml.md`).

## Steps

1. Validate the content file (`rr_content.py`).
2. Build the outline, one slide per beat (same beats as the video, so slides never disagree with the page or video):
   ```
   python "${CLAUDE_SKILL_DIR}/scripts/slides_outline.py" content.yaml --lang en --out <abs>/outline.json --figures <abs folder>
   ```
   `outline.json`: list of `{id, section, section_start, title, bullets, tags, notes, image, image_alt, numbers}`. `bullets` are the sentences of the caption; `notes` is the speaker text (narration plus source lines); `image` is a PNG of the unit's visual in `--figures` (for the user; do not view it).
3. **Computed enforcement** (exit 1, outline still written for inspection):
   - every slide except the title has an `image`;
   - body (bullets + tags) at most **40 words** (`--max-words`);
   - no bullet over **120 characters** (`--max-bullet-chars`; a caption is split into its sentences, so write short sentences);
   - unique titles, no unresolved token.
   Fix by shortening the caption or moving text to `say` / `text`; never raise the limit to pass. The step prints `visual coverage: n/N slides show an image` (100 % required).
4. Build the deck:
   ```
   NODE_PATH=<folder that contains node_modules/pptxgenjs> node "${CLAUDE_SKILL_DIR}/scripts/slides_build.js" <abs>/outline.json <abs>/report.pptx
   ```
   One slide per outline entry, in order: title, the image fitted (aspect kept) as the main element, the caption, the status and real/made tags, speaker notes. Sections follow `section`. A missing image raises.
5. Check the file by its own text extraction (the pptx skill's `scripts/slide_text.py`: slide count equals the outline's, no empty slide, notes on every slide, every number in `numbers` appears on its slide), the pptx skill's `scripts/office/validate.py`, and a picture count equal to the number of outline images. If `validate.py` notes folder entries in the ZIP, rewrite the file without the directory entries (Python `zipfile`, copy every non-directory member). The hard rules in `SKILL.md` apply: nothing is opened or rendered visibly.

## Computed checks replace the pptx skill's visual QA

The pptx skill's mandatory visual QA (convert slides to images and look at them) is **not** done: hard rule 1 of `SKILL.md` forbids viewing slides or images. The checks above plus the layout arithmetic of `slides_build.js` (image region fixed; caption box sized for 40 words at 20 pt) replace it.

## Installing the pptx tooling

`pptxgenjs` is not always installed; check with `node -e "require('pptxgenjs')"`. If it fails: `npm install pptxgenjs` in a scratch folder, then set `NODE_PATH` to the folder that contains `node_modules` before running `slides_build.js` (or any script of the pptx skill). On Windows give Node a Windows-style path (`C:/Users/...`); a Git Bash path such as `/c/Users/...` fails inside `require`. Do not run a long `find /` to look for it. <!-- pii-allow -->

## Section order on the deck

Title, definitions, fixed decisions, derived properties (status), question, pipeline overview, stages, results (figure + claim; worked example and source in the notes), conjectures.

## Known limits

Interactive elements are not carried into slides; the UML diagram appears as the figure drawn by `rr_uml_mpl.py`. Theme is fixed (white content slides, dark title slide); restyle with the pptx skill's `apply_theme.js` if needed. The fit of the caption is estimated from word count, not measured.
