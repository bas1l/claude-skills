"""Slide outline from a content file, for hand-off to the deck builder (scripts/slides_build.js via anthropic-skills:pptx tooling).

    python slides_outline.py content.yaml --lang en --out <abs>/outline.json --figures <abs folder> [--skip-premises]

VISUAL-FIRST: one slide per beat (same beats as the video, so slides, video, page and explorer never disagree). Every slide
except the title carries an image (the unit's visual) as its main element; the body is only a short caption; the long
text goes to the speaker notes. Writes JSON:
[{id, section, section_start, title, bullets[], tags[], notes, image|null, image_alt, numbers[]}].
Computed enforcement (no rendering, by rule); any violation is listed and the exit code is 1:
  - every slide except the title has an image that exists and is wide enough;
  - the body (bullets + tags) has at most --max-words words (default 40);
  - no bullet is longer than --max-bullet-chars characters (default 120); the caption is split into its sentences;
  - titles are unique; no unresolved token.
Prints "visual coverage": slides with an image / slides that need one (must be 100 %). Images are copied/rendered into --figures
for the USER and the deck builder; nobody views them.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import rr_visuals
from rr_beats import beats as make_beats
from rr_content import Content
from rr_lang import labels


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if s.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("content", type=Path)
    ap.add_argument("--lang", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--figures", required=True, type=Path, help="folder that receives one PNG per slide image")
    ap.add_argument("--skip-premises", action="store_true")
    ap.add_argument("--max-words", type=int, default=rr_visuals.MAX_SLIDE_WORDS, help="words allowed in the body of a slide (default %(default)s)")
    ap.add_argument("--max-bullet-chars", type=int, default=rr_visuals.MAX_BULLET, help="longest allowed bullet (default %(default)s)")
    a = ap.parse_args()
    if not a.out.is_absolute() or not a.figures.is_absolute():
        raise ValueError("--out and --figures must be absolute paths")
    cont = Content(a.content)
    if not a.skip_premises:
        cont.check_premises()
    lab = labels(a.lang)
    bl = make_beats(cont.localized(a.lang), lab, cont.load_tables())
    vis = rr_visuals.Visuals(cont, a.figures / "_render")
    slides, problems, titles, last_section = [], [], {}, None
    for b in bl:
        image = None
        if b["visual"]:
            src = vis.png(b["visual"], a.lang)
            a.figures.mkdir(parents=True, exist_ok=True)
            image = str((a.figures / f"{b['id']}.png").resolve())
            shutil.copyfile(src, image)
        elif b["id"] != "title":
            problems.append(f"slide {b['id']}: no image. Every slide except the title needs a visual as its main element")
        bullets = sentences(b["caption"]) if b["id"] != "title" else [b["caption"]]
        words = len(" ".join(bullets + b["tags"]).split())
        if b["heading"] in titles:
            problems.append(f"slide {b['id']}: title {b['heading']!r} is already the title of slide {titles[b['heading']]}")
        titles[b["heading"]] = b["id"]
        for t in bullets:
            if len(t) > a.max_bullet_chars:
                problems.append(f"slide {b['id']}: bullet of {len(t)} characters (max {a.max_bullet_chars}): {t[:60]!r}...")
            if "{{" in t or "}}" in t:
                problems.append(f"slide {b['id']}: unresolved token in a bullet")
        if words > a.max_words:
            problems.append(f"slide {b['id']}: body of {words} words (max {a.max_words}); text is a caption, move detail to `say`")
        spec = cont.raw["visuals"].get(b["visual"]) if b["visual"] and b["visual"] != rr_visuals.RESERVED_DIAGRAM else None
        alt = spec["alt"] if spec else ("the pipeline diagram" if b["visual"] else None)
        slides.append(dict(id=b["id"], section=b["section"], section_start=b["section"] != last_section, title=b["heading"], bullets=bullets, tags=b["tags"],
                           notes=b["notes"], image=image, image_alt=alt, numbers=re.findall(r"\d+(?:[.,]\d+)?", " ".join([b["heading"]] + bullets))))
        last_section = b["section"]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(slides, ensure_ascii=False, indent=2), encoding="utf8")
    need = [s for s in slides if s["id"] != "title"]
    have = [s for s in need if s["image"]]
    print(f"wrote {a.out} ({a.out.stat().st_size} bytes), {len(slides)} slides")
    print(f"visual coverage: {len(have)}/{len(need)} slides show an image ({100 * len(have) // len(need)}%)")
    for p in problems:
        print("FAIL:", p)
    if problems:
        raise ValueError(f"{len(problems)} slide problem(s): shorten the caption in the content file or move detail to `say` (outline written for inspection)")
    print(f"slide check: PASS (at most {a.max_words} words, {a.max_bullet_chars} characters per bullet, image on every slide but the title; computed, nothing rendered)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
