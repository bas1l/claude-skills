# Video (passive)

VISUAL-FIRST narrated video from the content file. Builder: `scripts/video_build.py`.

```
python "${CLAUDE_SKILL_DIR}/scripts/video_build.py" content.yaml --lang en --outdir <abs folder> [--check-only] [--limit N]
```

## The pipeline beat (pipeline map)

With `pipeline_map:` in the content file, the pipeline beat shows ONE level of the map as a flat figure: the level named by `pipeline_map.level` (default: the root, level 0). The build exports it with pipeline-map's `export_uml_spec.py` (called by `rr_content.py`; to inspect it: `python <pipeline-map>/scripts/export_uml_spec.py pipeline.json --level <id> --out spec.json`, then `uml_build.py spec.json --check-only`) and `rr_uml_mpl.py` draws it; the steps named in `highlight` carry the dashed ring. Drill-down, details and badges stay on the page. To show a deeper level as well, add a stage-style beat with a `visuals:` loader of your own; do not edit the exported spec. A legacy `diagram:` is drawn the same way (deprecated, `core/uml.md`).

## What it does

1. Beats from the content (`scripts/rr_beats.py`), in this order: title, each definition, each fixed decision, each derived property (status shown), the question, the pipeline overview, one beat per stage, each result (status and real/made tag shown), each conjecture. One beat = one 1920x1080 frame = **heading + the unit's visual as the main element + a caption**. The title frame is the only frame without a figure. Optional per-item `say` overrides the narration.
2. **Visual and layout checks before any audio** (any flag exits non-zero; `--check-only` stops here):
   - a beat without a visual (text-only frame): error;
   - on-screen text per frame (heading + caption + tags) at most **300 characters**;
   - the figure covers at least **30 %** of the frame (a wide figure sits under the heading with the caption below; a tall one, aspect under 1.2, sits left with heading and caption right); otherwise redraw the figure wider or larger;
   - text/text and text/figure overlap, 20 px edge margin.
   The build prints `visual coverage: n/N beats show a figure` (100 % required).
3. Narration with edge-tts (`en-US-JennyNeural` for English, `fr-FR-DeniseNeural` for French; override with `--voice`). One clip per beat, cached by hash of voice + rate + text; stale clips of a beat are deleted. 0.3 s silence after each clip.
4. **Audio length drives frame duration** (ffprobe). ffmpeg concat of frames, audio AAC, H.264, 25 fps.
5. Subtitles are a **separate `.srt`** (42 characters x 2 lines per cue, cue ends 0.04 s before the next) plus a soft `mov_text` track in the mp4. Never burned in.
6. Asserts: audio length = clips + pauses (within 0.5 s); video length = audio; the written SRT is re-read and checked.

Outputs: `<outdir>/<content stem>_<lang>.mp4`, `.srt`, and `<outdir>/_work/` (frames, clips, rendered visuals). Frames and video are for the user to open; do not view or play them.

## Requirements

matplotlib, Pillow; `python -m pip install edge-tts` (version 7.3 or newer; 7.2.x gets HTTP 403; the script raises otherwise); ffmpeg and ffprobe on PATH; network access for TTS. On a conda setup, run with the environment's DLL path active (a native `0xC06D007F` crash means the environment was not activated).

## Writing for narration

The screen shows only the heading and a caption; **the narration carries the detail**. Default narration is caption + the item's full text (premise `text`, stage `purpose`, result worked example); write a `say` per item to keep it short and to spell units. Common units after a number are spelled out automatically in the default narration (`mm²`/`mm2`, `mm/s`, `mm`, `cm`, `ms`, `Hz`, `%`, ` × `; table `units_say` in `scripts/rr_lang.py`); an item's own `say` is spoken as written. The build prints a word-count estimate (150 words per minute) before any audio.

Frames are tied to the figure: say what the figure shows ("the red outline is...") rather than reading the caption again. Split a long result into two results rather than shrinking text.

Expect many ffmpeg "non monotonically increasing dts" warnings from the audio concat (stream copy, see `NOTES.md`); they are harmless and the length asserts still hold.

## Known limits

The frame style is fixed (heading, figure, caption, tags). Equations are not rendered as typeset math: draw them inside the figure. Pronunciation of project terms is not corrected automatically. Checks are computed; the frames are never viewed.
