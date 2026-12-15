#!/usr/bin/env python3
"""Generic comparison-sheet layout: N option panels side by side, then a rounded
table aligned under them: header (accent bar, Option label, name), Key numbers,
PRO (soft green, check marks) and CONS (soft red, crosses) rows with pill labels.
Row heights come from the wrapped text, so nothing overflows (the sheet grows).
Entries ending in "(est.)", "(estimate)" or "(judgement)" get a small grey italic tag. One landscape page per sheet; writes SVG + PNG (and optional PDF
via build_pdf).

Use from a project script:

    import sys; sys.path.insert(0, "<skill>/scripts")
    from compare_sheet import Option, draw_sheet, build_pdf

    def draw_a(ax):            # draw in mm, same view, same scale on every panel
        ...
    opts = [Option("Option A", "snap clip", draw_a, ["wall 2.4 mm"], ["easy to print"], ["weak in tension"]), ...]
    draw_sheet(opts, "01-wall-fixing", "Decision 1: wall fixing", "side view, mm",
               xlim=(-20, 80), ylim=(-10, 60), out_dir="outputs/compare",
               basis="PRO/CONS are judgement unless marked (measured).")

Rules baked in: identical axis limits and equal aspect on every panel (same
scale, same reference outline); fixed role colours (REF grey, NEW one colour,
WARN keep-out); same criteria in the same order for every option.
Only matplotlib is needed. Never view the output yourself; verify the SVG text.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Callable, Sequence

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"  # keep text as text so the SVG can be checked by grep
import matplotlib.patches
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle

matplotlib.rcParams["font.family"] = ["DejaVu Sans", "Arial", "sans-serif"]
REF = "#9a9a9a"      # reference part (grey)
NEW = "#2b6cb0"      # new part (one colour for the part being designed)
WARN = "#e07b00"     # keep-out / warning areas
PRO_FILL, PRO_PILL = "#E8F5E9", "#2E7D32"
CON_FILL, CON_PILL = "#FDECEA", "#C62828"
NUM_FILL = "#F2F2F2"
SEP = "#D5D5D5"
TEXT = "#222222"
GREY = "#777777"
ACCENTS = ["#37474F", "#5E35B1", "#00838F", "#6D4C41", "#AD1457"]  # one per option, dark enough for greyscale
TAG_RE = re.compile(r"\s*\((est\.|estimate|judgement|judgment)\)\s*$", re.I)

W_IN = 16.5            # sheet width, inches (landscape)
PAD = 0.14             # cell padding, inches
GUTTER = 1.0           # label gutter (pills), inches
F_HEAD, F_BODY, F_TAG = 12.5, 9.5, 8.0


@dataclass
class Option:
    label: str                      # "Option A"
    name: str                       # descriptive name
    draw: Callable                  # draw(ax): plots in mm on one shared view
    numbers: Sequence[str] = field(default_factory=list)  # key numbers (row above PRO)
    pros: Sequence[str] = field(default_factory=list)
    cons: Sequence[str] = field(default_factory=list)
    color: str = ""                 # accent; default from ACCENTS


class _Measure:
    """Text widths in inches, measured with the real renderer."""
    def __init__(self, fig):
        self.fig, self.r = fig, fig.canvas.get_renderer()

    def width(self, text, size, **kw):
        t = self.fig.text(0, 0, text, fontsize=size, **kw)
        w = t.get_window_extent(self.r).width / self.fig.dpi
        t.remove()
        return w

    def wrap(self, text, size, maxw, **kw):
        lines, cur = [], ""
        for word in text.split():
            trial = (cur + " " + word).strip()
            if cur and self.width(trial, size, **kw) > maxw:
                lines.append(cur); cur = word
            else:
                cur = trial
        return lines + ([cur] if cur else [])


def _entries(m, items, maxw, indent):
    """-> list of (lines, tag, tag_on_new_line) from entries, wrapped to the column."""
    out = []
    for it in items:
        mt = TAG_RE.search(it)
        tag = "(" + ("est." if mt.group(1).lower() in ("est.", "estimate") else "judgement") + ")" if mt else ""
        body = TAG_RE.sub("", it)
        lines = m.wrap(body, F_BODY, maxw - indent)
        newline = False
        if tag and m.width(lines[-1] + " " + tag, F_BODY) > maxw - indent:
            newline = True
        out.append((lines, tag, newline))
    return out


def _entry_h(e, lh):
    lines, tag, newline = e
    return (len(lines) + (1 if newline else 0)) * lh


def draw_sheet(options: Sequence[Option], stem: str, title: str, subtitle: str,
               xlim, ylim, out_dir: str, basis: str = ""):
    """Render one landscape sheet to <out_dir>/<stem>.svg and .png; return paths.

    Layout in inches. Row heights come from the wrapped text, so nothing overflows;
    the sheet gets as tall as it needs. Table columns sit exactly under the panels."""
    from matplotlib.patches import FancyBboxPatch

    n = len(options)
    cols = [o.color or ACCENTS[i % len(ACCENTS)] for i, o in enumerate(options)]
    left = 0.3
    tab_w = W_IN - 2 * left
    colw = (tab_w - GUTTER) / n
    m = _Measure(plt.figure(figsize=(W_IN, 4)))
    lh = F_BODY * 1.45 / 72
    gap = 0.06
    inner = colw - 2 * PAD
    ind = 0.24

    # ---- measure rows
    head = [(m.wrap(o.label, F_HEAD, inner), m.wrap(o.name, F_BODY, inner)) for o in options]
    head_h = 2 * PAD + 0.08 + max(len(a) * F_HEAD * 1.4 / 72 + len(b) * lh for a, b in head)
    nums = [[l for t in o.numbers for l in m.wrap(t, F_BODY - 0.5, inner)] for o in options]
    nums_h = 2 * PAD + max(len(x) for x in nums) * (F_BODY - 0.5) * 1.45 / 72 if any(nums) else 0
    pro = [_entries(m, o.pros, inner, ind) for o in options]
    con = [_entries(m, o.cons, inner, ind) for o in options]
    def rowh(es):
        return 2 * PAD + max((sum(_entry_h(e, lh) for e in c) + gap * max(len(c) - 1, 0)) for c in es)
    pro_h, con_h = rowh(pro), rowh(con)
    plt.close(m.fig)

    title_h, pic_h, pic_gap = 0.95, 5.2, 0.35
    foot_h = 0.45 if basis else 0.2
    tab_h = head_h + nums_h + pro_h + con_h
    H = title_h + pic_h + pic_gap + tab_h + foot_h
    fig = plt.figure(figsize=(W_IN, H))
    ov = fig.add_axes([0, 0, 1, 1]); ov.set_xlim(0, W_IN); ov.set_ylim(H, 0); ov.axis("off")
    ov.set_zorder(0)
    ov.text(left, 0.38, title, fontsize=16, fontweight="bold", va="center", color=TEXT)
    ov.text(left, 0.72, subtitle, fontsize=9, color=GREY, va="center")

    # ---- panels, aligned with the table columns
    x0 = left + GUTTER
    for i, o in enumerate(options):
        ax = fig.add_axes([(x0 + i * colw + 0.06) / W_IN, 1 - (title_h + pic_h) / H,
                           (colw - 0.12) / W_IN, (pic_h - 0.1) / H])
        ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_aspect("equal")
        ax.tick_params(labelsize=6, colors=GREY); ax.grid(True, lw=0.3, color="#ddd")
        for sp in ax.spines.values():
            sp.set_color(cols[i]); sp.set_linewidth(1.6)
        o.draw(ax)
        ax.set_zorder(1)

    # ---- table
    ty = title_h + pic_h + pic_gap
    clip = FancyBboxPatch((left, ty), tab_w, tab_h, boxstyle="round,pad=0,rounding_size=0.16",
                          fc="white", ec=SEP, lw=1.0)
    ov.add_patch(clip)
    def band(y, h, fill):
        r = matplotlib.patches.Rectangle((left, y), tab_w, h, fc=fill, ec="none")
        ov.add_patch(r); r.set_clip_path(clip)
    def hline(y):
        ov.plot([left, left + tab_w], [y, y], color=SEP, lw=0.8)
    y_head, y_nums = ty, ty + head_h
    y_pro, y_con = y_nums + nums_h, y_nums + nums_h + pro_h
    if nums_h: band(y_nums, nums_h, NUM_FILL)
    band(y_pro, pro_h, PRO_FILL); band(y_con, con_h, CON_FILL)
    for y in ([y_nums] if nums_h else []) + [y_pro, y_con]:
        hline(y)
    for i in range(1, n):
        ov.plot([x0 + i * colw] * 2, [ty + 0.12, ty + tab_h - 0.12], color=SEP, lw=0.8)
    ov.add_patch(FancyBboxPatch((left, ty), tab_w, tab_h, boxstyle="round,pad=0,rounding_size=0.16",
                                fc="none", ec=SEP, lw=1.0))

    def pill(y, h, label, color):
        pw, ph = GUTTER - 0.3, 0.3
        ov.add_patch(FancyBboxPatch((left + 0.15, y + PAD), pw, ph, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc=color, ec="none"))
        ov.text(left + 0.15 + pw / 2, y + PAD + ph / 2, label, color="white", fontsize=F_BODY,
                fontweight="bold", ha="center", va="center")

    for i, o in enumerate(options):
        cx = x0 + i * colw + PAD
        # header: accent bar, bold label, descriptive name
        ov.add_patch(matplotlib.patches.Rectangle((x0 + i * colw + 0.08, ty + 0.1), colw - 0.16, 0.05,
                                                  fc=cols[i], ec="none"))
        y = ty + PAD + 0.1
        for l in head[i][0]:
            ov.text(cx, y, l, fontsize=F_HEAD, fontweight="bold", va="top", color=TEXT); y += F_HEAD * 1.4 / 72
        for l in head[i][1]:
            ov.text(cx, y, l, fontsize=F_BODY, va="top", color=GREY); y += lh
        # key numbers
        y = y_nums + PAD
        for l in nums[i]:
            ov.text(cx, y, l, fontsize=F_BODY - 0.5, va="top", color=TEXT, family="DejaVu Sans Mono"); y += (F_BODY - 0.5) * 1.45 / 72
        # pro / cons entries
        for es, y0, mark, mcol in ((pro[i], y_pro, "\u2713", PRO_PILL), (con[i], y_con, "\u2717", CON_PILL)):
            y = y0 + PAD
            for lines, tag, newline in es:
                ov.text(cx, y, mark, fontsize=F_BODY + 1, fontweight="bold", color=mcol, va="top")
                for k, l in enumerate(lines):
                    ov.text(cx + ind, y + k * lh, l, fontsize=F_BODY, color=TEXT, va="top")
                if tag:
                    if newline:
                        ov.text(cx + ind, y + len(lines) * lh, tag, fontsize=F_TAG, color=GREY, style="italic", va="top")
                    else:
                        tw = m_width(fig, lines[-1], F_BODY)
                        ov.text(cx + ind + tw + 0.07, y + (len(lines) - 1) * lh + 0.01, tag, fontsize=F_TAG,
                                color=GREY, style="italic", va="top")
                y += _entry_h((lines, tag, newline), lh) + gap
    if nums_h:
        ov.text(left + 0.15, y_nums + PAD + 0.02, "Key numbers", fontsize=F_BODY - 0.5, color=GREY, va="top", fontweight="bold")
    pill(y_pro, pro_h, "PRO", PRO_PILL); pill(y_con, con_h, "CONS", CON_PILL)
    if basis:
        ov.text(left, ty + tab_h + 0.2, basis, fontsize=8, color=GREY, va="top")
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for ext in ("svg", "png"):
        p = os.path.join(out_dir, f"{stem}.{ext}")
        fig.savefig(p, dpi=110 if ext == "png" else None)
        paths.append(p)
    plt.close(fig)
    return paths


def m_width(fig, text, size):
    t = fig.text(0, 0, text, fontsize=size)
    w = t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
    t.remove()
    return w


def build_pdf(png_paths: Sequence[str], pdf_path: str):
    """Combine the sheet PNGs (in the given order) into one PDF (needs Pillow)."""
    from PIL import Image
    ims = [Image.open(p).convert("RGB") for p in png_paths]
    ims[0].save(pdf_path, save_all=True, append_images=ims[1:])
    return pdf_path


# Small drawing helpers shared by sheets (same colours on every sheet)
def ref_poly(ax, pts):
    ax.add_patch(Polygon(pts, closed=True, fc="#dcdcdc", ec=REF, lw=1.2))


def new_poly(ax, pts):
    ax.add_patch(Polygon(pts, closed=True, fc="#b9d4f0", ec=NEW, lw=1.5))


def warn_poly(ax, pts):
    ax.add_patch(Polygon(pts, closed=True, fc="#fde0b8", ec=WARN, lw=1, hatch="//", alpha=0.8))


def dim(ax, p, q, text, off=4):
    """Dimension line between two points with a text label."""
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="<->", lw=0.8, color="#222"))
    ax.text((p[0] + q[0]) / 2 + off, (p[1] + q[1]) / 2, text, fontsize=7, color="#222")
