"""Narrated VISUAL-FIRST video from a content file: one 1920x1080 frame per beat (title, then a figure with a short caption),
edge-tts narration that carries the detail, ffmpeg mux.

    python video_build.py content.yaml --lang en --outdir <abs folder> [--check-only] [--skip-premises] [--limit N]

Per beat: a frame (heading, the unit's visual as the main element, a caption of at most 200 characters; the title frame is the only
frame without a figure) and a narration clip; the clip's length sets
how long the frame is shown (ffprobe). Subtitles are a SEPARATE .srt (42 chars x 2 lines) plus an optional soft
mov_text track, never burned in. A code-computed layout check (text/text, text/axes, axes/axes overlap, 20 px edge
margin, left-column overflow) runs on every frame before any audio is made; any flag exits non-zero. --check-only
stops after that check. The frames and the video are for the USER to open; Claude must never view or play them.
Needs: matplotlib, edge-tts >= 7.3 (python -m pip install edge-tts), ffmpeg and ffprobe on PATH, network for TTS.
"""
import argparse
import asyncio
import hashlib
import json
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.text import Text

from rr_beats import beats as make_beats
import rr_visuals
from rr_content import Content
from rr_lang import labels

BG, INK, GREY, PANEL = "#fbfaf7", "#1f1f1f", "#6b6b6b", "#ffffff"
BLUE, ORANGE, GREEN = "#0072B2", "#E69F00", "#009E73"
plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans", "text.color": INK, "axes.edgecolor": INK,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
NL = chr(10)
FW, FH, EDGE = 1920, 1080, 20
XL, Y0, YMIN = 0.04, 0.88, 0.12
SZ = 26


def tool(name):
    p = shutil.which(name)
    if not p:
        raise FileNotFoundError(f"{name} not found on PATH")
    return p


def probe(path):
    return float(subprocess.check_output([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).decode())


def cpl(x, size, xr):
    return max(8, int((xr - x) * FW / (0.62 * size * 100 / 72)))


def wrap(s, x, size, xr):
    c = cpl(x, size, xr)
    return NL.join(w for par in s.split(NL) for w in (textwrap.wrap(par, c, break_long_words=False) or [""]))


def n_lines(s, x, size, xr):
    return wrap(s, x, size, xr).count(NL) + 1


def isect(a, b, tol=1.0):
    return min(a.x1, b.x1) - max(a.x0, b.x0) > tol and min(a.y1, b.y1) - max(a.y0, b.y0) > tol


def text_boxes(fig):
    out = []
    for t in fig.findobj(Text):
        if not t.get_visible() or not t.get_text().strip():
            continue
        bb = Text.get_window_extent(t)
        bp = t.get_bbox_patch()
        if bp is not None:
            bb = matplotlib.transforms.Bbox.union([bb, bp.get_window_extent()])
        out.append((bb, "text[" + t.get_text().replace(NL, " / ")[:48] + "]"))
    return out


def frame_flags(fig, img_ax):
    """text/text overlap, text/image overlap, 20 px edge margin for text and image."""
    items = text_boxes(fig)
    flags = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if isect(items[i][0], items[j][0]):
                flags.append(f"(a) text overlap: {items[i][1]}  X  {items[j][1]}")
    boxes = list(items)
    if img_ax is not None:
        ib = img_ax.get_window_extent()
        for bb, d in items:
            if isect(bb, ib):
                flags.append(f"(b) text/figure overlap: {d}")
        boxes.append((ib, "figure"))
    for bb, d in boxes:
        if bb.x0 < EDGE or bb.y0 < EDGE or bb.x1 > FW - EDGE or bb.y1 > FH - EDGE:
            flags.append(f"(d) edge margin: {d} extents={tuple(int(v) for v in bb.extents)}")
    return flags


def render_frame(beat, img, path):
    """One frame. The visual is the main element; the title beat (img None) is the only frame without one.
    A wide visual sits under the heading with the caption below it; a tall one (aspect < 1.2) sits on the left, caption right."""
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=BG)
    img_ax, frac = None, 0.0
    if img is None:
        fig.text(0.5, 0.56, wrap(beat["heading"], 0.05, 54, 0.95), fontsize=54, fontweight="bold", ha="center", va="center")
        fig.text(0.5, 0.40, beat["caption"], fontsize=30, color=GREY, ha="center", va="center")
    else:
        im = plt.imread(str(img))
        ih, iw = im.shape[0], im.shape[1]
        tall = iw / ih < 1.2
        reg = (0.03, 0.04, 0.55, 0.92) if tall else (0.03, 0.20, 0.94, 0.70)  # x, y, w, h of the picture region (figure fractions)
        scale = min(reg[2] * FW / iw, reg[3] * FH / ih)
        wpx, hpx = iw * scale, ih * scale
        x0 = reg[0] + (reg[2] - wpx / FW) / 2
        y0 = reg[1] + (reg[3] - hpx / FH) / 2
        img_ax = fig.add_axes([x0, y0, wpx / FW, hpx / FH])
        img_ax.imshow(im)
        img_ax.axis("off")
        frac = wpx * hpx / (FW * FH)
        tags = "   ".join(beat["tags"])
        if tall:
            fig.text(0.62, 0.95, wrap(beat["heading"], 0.62, SZ + 8, 0.97), fontsize=SZ + 8, fontweight="bold", ha="left", va="top")
            fig.text(0.62, 0.68, wrap(beat["caption"], 0.62, SZ + 2, 0.97), fontsize=SZ + 2, ha="left", va="top", linespacing=1.35)
            if tags:
                fig.text(0.62, 0.12, tags, fontsize=SZ - 4, color=BLUE, fontweight="bold", ha="left", va="top")
        else:
            fig.text(0.03, 0.965, wrap(beat["heading"], 0.03, SZ + 8, 0.72), fontsize=SZ + 8, fontweight="bold", ha="left", va="top")
            fig.text(0.03, 0.175, wrap(beat["caption"], 0.03, SZ + 2, 0.97), fontsize=SZ + 2, ha="left", va="top", linespacing=1.35)
            if tags:
                fig.text(0.97, 0.965, tags, fontsize=SZ - 4, color=BLUE, fontweight="bold", ha="right", va="top")
        if frac < rr_visuals.MIN_VIDEO_IMAGE_FRAC:
            plt.close(fig)
            return [f"[{beat['id']}] (f) the figure covers {frac:.0%} of the frame, at least {rr_visuals.MIN_VIDEO_IMAGE_FRAC:.0%} needed: redraw the visual wider or larger"], frac
    fig.canvas.draw()
    flags = [f"[{beat['id']}] {f}" for f in frame_flags(fig, img_ax)]
    fig.savefig(path, dpi=100, facecolor=BG)
    plt.close(fig)
    return flags, frac


async def tts_one(text, path, voice, rate, sem):
    import edge_tts
    async with sem:
        await edge_tts.Communicate(text, voice, rate=rate).save(str(path))
    if not path.exists() or probe(path) < 0.3:
        raise RuntimeError("TTS produced no audio for: " + text[:80])


def synth(beats_, clips, voice, rate):
    try:
        import edge_tts
    except ImportError as e:
        raise ImportError("edge-tts is required for narration: python -m pip install edge-tts") from e
    if tuple(int(x) for x in edge_tts.__version__.split(".")[:2]) < (7, 3):
        raise RuntimeError(f"edge-tts {edge_tts.__version__} is too old (7.2.x gets HTTP 403); need >= 7.3")
    clips.mkdir(parents=True, exist_ok=True)
    paths, todo = [], []
    for i, b in enumerate(beats_):
        h = hashlib.sha1(f"{voice}|{rate}|{b['say']}".encode("utf8")).hexdigest()[:10]
        p = clips / f"b{i:02d}_{h}.mp3"
        paths.append(p)
        for f in clips.glob(f"b{i:02d}_*.mp3"):
            if f != p:
                f.unlink()
        if not p.exists():
            todo.append((b["say"], p))

    async def run():
        sem = asyncio.Semaphore(3)
        await asyncio.gather(*[tts_one(t, p, voice, rate, sem) for t, p in todo])

    if todo:
        asyncio.run(run())
    return paths


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(segs, total, path, width=42, max_lines=2):
    cues = []
    for i, sg in enumerate(segs):
        t0 = sg["t0"]
        t1 = min(t0 + sg["dur"] - 0.04, total) if i + 1 < len(segs) else min(t0 + sg["dur"], total - 0.05)
        sents = [s for s in re.split(r"(?<=[.?!])\s+", sg["text"]) if s]
        n = [len(s) for s in sents]
        cum = [0]
        for v in n:
            cum.append(cum[-1] + v)
        lines_of = lambda ws: textwrap.wrap(" ".join(ws), width, break_long_words=False)
        for k, s in enumerate(sents):
            a0 = t0 + (t1 - t0) * cum[k] / cum[-1]
            a1 = t0 + (t1 - t0) * cum[k + 1] / cum[-1]
            chunks, cur = [], []
            for w in s.split():
                if len(lines_of(cur + [w])) > max_lines:
                    chunks.append(cur)
                    cur = [w]
                else:
                    cur.append(w)
            chunks.append(cur)
            tot, acc = sum(len(" ".join(c)) for c in chunks), 0
            for c in chunks:
                a = a0 + (a1 - a0) * acc / tot
                acc += len(" ".join(c))
                cues.append((a, a0 + (a1 - a0) * acc / tot, NL.join(lines_of(c))))
    with open(path, "w", encoding="utf-8", newline=NL) as f:
        for k, (a, b, t) in enumerate(cues, 1):
            f.write(f"{k}{NL}{srt_time(a)} --> {srt_time(b)}{NL}{t}{NL}{NL}")
    return len(cues)


def check_srt(path, total, width=42, max_lines=2):
    """Re-read the written SRT: monotonic, inside the audio, at most 2 lines of 42 characters."""
    def secs(t):
        h, m, rest = t.split(":")
        s, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000
    last, n = 0.0, 0
    for block in path.read_text(encoding="utf8").strip().split(NL + NL):
        lines = block.split(NL)
        a, b = (secs(x) for x in lines[1].split(" --> "))
        text = lines[2:]
        if a < last - 1e-3 or b <= a or b > total + 0.05:
            raise ValueError(f"SRT cue {lines[0]} timing out of order or beyond the audio ({a:.2f}-{b:.2f}, audio {total:.2f})")
        if len(text) > max_lines or any(len(t) > width for t in text):
            raise ValueError(f"SRT cue {lines[0]} exceeds {max_lines} lines x {width} chars: {text}")
        last, n = b, n + 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("content", type=Path)
    ap.add_argument("--lang", required=True)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--check-only", action="store_true", help="render frames and run the layout check only; no audio, no video")
    ap.add_argument("--skip-premises", action="store_true", help="draft only")
    ap.add_argument("--limit", type=int, help="use only the first N beats (test runs)")
    ap.add_argument("--voice", help="override the language's default edge-tts voice")
    a = ap.parse_args()
    if not a.outdir.is_absolute():
        raise ValueError("--outdir must be an absolute path")
    cont = Content(a.content)
    if not a.skip_premises:
        cont.check_premises()
    lab = labels(a.lang)
    c = cont.localized(a.lang)
    bl = make_beats(c, lab, cont.load_tables())
    if a.limit:
        bl = bl[:a.limit]
    work = a.outdir / "_work"
    fdir = work / "frames"
    fdir.mkdir(parents=True, exist_ok=True)
    vis = rr_visuals.Visuals(cont, work / "visuals")
    flags, frames, fracs = [], [], []
    for b in bl:  # budgets first: on-screen text per frame
        n_chars = len(b["heading"]) + len(b["caption"]) + sum(len(t) for t in b["tags"])
        if b["id"] != "title" and n_chars > rr_visuals.MAX_FRAME_TEXT:
            flags.append(f"[{b['id']}] (g) {n_chars} characters of on-screen text, the budget is {rr_visuals.MAX_FRAME_TEXT}: move detail into `say`")
        if b["id"] != "title" and not b["visual"]:
            flags.append(f"[{b['id']}] (h) text-only frame: every beat except the title shows a figure")
    if flags:
        for f in sorted(flags):
            print("  FLAG", f)
        sys.exit(1)
    for i, b in enumerate(bl):
        p = fdir / f"beat_{i:02d}.png"
        frames.append(p)
        fl, frac = render_frame(b, vis.png(b["visual"], a.lang) if b["visual"] else None, p)
        flags += fl
        if b["visual"]:
            fracs.append(frac)
    shown = len(fracs)
    total_beats = len([b for b in bl if b["id"] != "title"])
    print(f"visual coverage: {shown}/{total_beats} beats show a figure ({100 * shown // total_beats}%), figures cover {min(fracs):.0%} to {max(fracs):.0%} of a frame")
    if shown != total_beats:
        raise RuntimeError(f"visual coverage {shown}/{total_beats}: it must be 100 %")
    words = sum(len(b["say"].split()) for b in bl)
    print(f"NARRATION ESTIMATE: {words} words, about {words / 150:.1f} minutes at 150 words per minute; cut long premise text with `say` if that is too long")
    flags = sorted(set(flags))
    print(f"LAYOUT CHECK: {len(bl)} frames, {len(flags)} flags")
    for f in flags:
        print("  FLAG", f)
    if flags:
        sys.exit(1)
    if a.check_only:
        print("check-only: done")
        return
    voice, rate = a.voice or lab["voice"], lab["rate"]
    clips = synth(bl, work / "clips", voice, rate)
    durs = [probe(p) for p in clips]
    pause = work / "pause.mp3"
    subprocess.run([tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(lab["pause_s"]), "-c:a", "libmp3lame", str(pause)], check=True)
    pz = probe(pause)
    lst, mp3 = work / "audio.txt", work / "audio.mp3"
    lst.write_text("".join(f"file '{p.as_posix()}'\nfile '{pause.as_posix()}'\n" for p in clips), encoding="utf8")
    subprocess.run([tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(mp3)], check=True)
    total = probe(mp3)
    if abs(total - (sum(durs) + pz * len(durs))) > 0.5:
        raise RuntimeError(f"audio length {total:.2f} differs from clips {sum(durs) + pz * len(durs):.2f}")
    segs, t = [], 0.0
    for d, b, fr in zip(durs, bl, frames):
        segs.append(dict(t0=t, dur=d + pz, text=b["say"], path=fr))
        t += d + pz
    stem = a.outdir / f"{a.content.name.split('.')[0]}_{a.lang}"
    ncues = write_srt(segs, total, stem.with_suffix(".srt"))
    check_srt(stem.with_suffix(".srt"), total)
    cl = work / "concat.txt"
    cl.write_text("".join(f"file '{s['path'].as_posix()}'\nduration {s['dur']:.4f}\n" for s in segs) + f"file '{segs[-1]['path'].as_posix()}'\n", encoding="utf8")
    subprocess.run([tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(cl), "-i", str(mp3), "-i", str(stem.with_suffix(".srt")),
                    "-map", "0:v", "-map", "1:a", "-map", "2:s", "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-c:a", "aac", "-b:a", "128k", "-c:s", "mov_text", "-metadata:s:s:0", f"language={lab['srt_lang']}", "-t", f"{total:.3f}", str(stem.with_suffix(".mp4"))], check=True)
    dv = probe(stem.with_suffix(".mp4"))
    if abs(dv - total) > 0.5:
        raise RuntimeError(f"video length {dv:.2f} differs from audio {total:.2f}")
    print(f"video {stem.with_suffix('.mp4')} ({stem.with_suffix('.mp4').stat().st_size} bytes, {dv:.1f} s), audio {total:.1f} s, subtitles {stem.with_suffix('.srt')} ({ncues} cues)")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
