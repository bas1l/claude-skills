"""Render a UML activity-diagram spec (core/uml.md, the `diagram:` key) as a matplotlib Figure, for video frames and slides.

The page draws the same spec as clickable SVG (uml_build.py); this module reuses its geometry and edge routing, so both
show the same boxes and flows. Boxes listed under the spec key `highlight` (a list of box ids) are drawn with a thick
orange ring and a light fill: use it to mark the step the report is about. Text is plain: inline sub/sup/b/i tags are
stripped, entities decoded. Click-panel details are not drawn (they belong to the page); the figure carries names,
lines and guards only.
"""
import html
import re

import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

import uml_build as U

INK, FILL, ACCENT, HL, HLFILL, GREY = "#1f1f1f", "#ffffff", "#0072B2", "#D55E00", "#fde9d9", "#6b6b6b"
FILLS = {"action": "#e8f1fa", "object": "#ffffff", "datastore": "#f2f0f7", "decision": "#fff7bc", "note": "#fffdf3"}
SCALE = 70  # canvas pixels per inch


def txt(s):
    return html.unescape(re.sub(r"</?(sub|sup|b|i)>", "", str(s)))


def diagram_figure(spec):
    """spec: a localised diagram dict (tokens resolved). Returns a Figure sized from the canvas."""
    cw, ch = spec["canvas"]
    geo = U.geometry_of(spec["boxes"], spec["layout"], spec["canvas"])
    routes = [U.route(e, geo) for e in spec["edges"]]
    problems = U.check_layout(spec, geo, routes, False)
    if problems:
        raise ValueError("Layout problems in the diagram:\n" + "\n".join(problems))
    hl = set(spec.get("highlight", []))
    for h in hl:
        if h not in spec["boxes"]:
            raise ValueError(f"diagram.highlight: unknown box {h!r}")
    fig = Figure(figsize=(cw / SCALE, ch / SCALE), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, cw)
    ax.set_ylim(ch, 0)
    ax.axis("off")
    for band in spec.get("bands", []):
        ax.add_patch(FancyBboxPatch((band["x"], band["y"]), band["w"], band["h"], boxstyle="round,pad=0,rounding_size=8", fc="#f1efe8", ec="#d6d3cb"))
        ax.text(band["x"] + 12, band["y"] + 16, txt(band["title"]), fontsize=11, fontweight="bold", color=GREY, va="center")
    for e, pts in zip(spec["edges"], routes):
        for a, b in zip(pts[:-2], pts[1:-1]):
            ax.plot([a[0], b[0]], [a[1], b[1]], color=INK, lw=1.4, solid_capstyle="butt", zorder=1)
        a, b = pts[-2], pts[-1]
        if e.get("style", "flow") == "note":
            ax.plot([a[0], b[0]], [a[1], b[1]], color=INK, lw=1.2, ls=":", zorder=1)
        else:
            ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14, color=INK, lw=1.4, shrinkA=0, shrinkB=0, zorder=1))
    for key, b in spec["boxes"].items():
        g, kind = geo[key], b["kind"]
        x, y, w, h = g["x"], g["y"], g["w"], g["h"]
        cx, cy = x + w / 2, y + h / 2
        on = key in hl
        ec, lw = (HL, 3.4) if on else (INK, 1.4)
        fc = HLFILL if on else FILLS.get(kind, FILL)
        z = 3
        if kind in U.RECT_KINDS:
            if kind == "action":
                ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=14", fc=fc, ec=ec, lw=lw, zorder=z))
                ax.text(cx, y + 18, txt(b["name"]), ha="center", va="center", fontsize=12.5, fontweight="bold", zorder=z + 1)
                for i, line in enumerate(b.get("lines", [])):
                    ax.text(cx, y + 35 + 15 * i, txt(line), ha="center", va="center", fontsize=11, zorder=z + 1)
            elif kind == "object":
                ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, zorder=z))
                ax.plot([x, x + w], [y + 26, y + 26], color=INK, lw=1, zorder=z + 1)
                ax.text(cx, y + 13, f"{txt(b['name'])} : {txt(b['type'])}", ha="center", va="center", fontsize=12, fontweight="bold", zorder=z + 1)
                for i, line in enumerate(b.get("lines", [])):
                    ax.text(x + 9, y + 26 + 15 * (i + 1) - 6, txt(line), ha="left", va="center", fontsize=11, zorder=z + 1)
            elif kind == "datastore":
                names = b["name"] if isinstance(b["name"], list) else [b["name"]]
                ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, zorder=z))
                ax.text(cx, y + 10, "«datastore»", ha="center", va="center", fontsize=9.5, color=GREY, zorder=z + 1)
                for i, line in enumerate(names):
                    ax.text(cx, y + 15 + 15 * (i + 1) - 7, txt(line), ha="center", va="center", fontsize=10.5, family="monospace", zorder=z + 1)
                base = y + 15 + 15 * len(names)
                for i, line in enumerate(b.get("lines", [])):
                    ax.text(cx, base + 15 * (i + 1) - 7, txt(line), ha="center", va="center", fontsize=11, zorder=z + 1)
            else:
                f = 12
                ax.add_patch(Polygon([(x, y), (x + w - f, y), (x + w, y + f), (x + w, y + h), (x, y + h)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
                for i, line in enumerate(b.get("lines", [])):
                    ax.text(x + 8, y + 10 + 15 * (i + 1) - 7, txt(line), ha="left", va="center", fontsize=11, zorder=z + 1)
        elif kind == "decision":
            ax.add_patch(Polygon([(cx, y), (x + w, cy), (cx, y + h), (x, cy)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
            lines = b["lines"]
            top = cy - (len(lines) - 1) * 7.5
            for i, line in enumerate(lines):
                ax.text(cx, top + 15 * i, txt(line), ha="center", va="center", fontsize=11, zorder=z + 1)
        elif kind in U.CIRCLE_KINDS:
            r = U.R
            if kind == "start":
                ax.add_patch(Circle((cx, cy), r, fc=HL if on else INK, ec=HL if on else INK, lw=lw, zorder=z))
                if b.get("lines"):
                    ax.text(cx + 18, cy, txt(b["lines"][0]), ha="left", va="center", fontsize=11, fontweight="bold", zorder=z + 1)
            elif kind == "final":
                d = r * 0.7
                ax.add_patch(Circle((cx, cy), r, fc=FILL, ec=ec, lw=lw, zorder=z))
                ax.plot([cx - d, cx + d], [cy - d, cy + d], color=INK, lw=1.4, zorder=z + 1)
                ax.plot([cx + d, cx - d], [cy - d, cy + d], color=INK, lw=1.4, zorder=z + 1)
                ax.text(cx + 16, cy, txt(b["name"]), ha="left", va="center", fontsize=11, zorder=z + 1)
            else:
                ax.add_patch(Circle((cx, cy), r, fc=FILL, ec=ec, lw=lw, zorder=z))
                ax.text(cx, cy, txt(b["label"]), ha="center", va="center", fontsize=11, fontweight="bold", zorder=z + 1)
        else:
            ax.add_patch(Rectangle((x, y), w, h, fc=INK, ec=INK, zorder=z))
        if "new" in b.get("tags", []) and kind != "decision" and not on:
            ax.add_patch(FancyBboxPatch((x - 5, y - 5), w + 10, h + 10, boxstyle="round,pad=0,rounding_size=16", fc="none", ec=HL, lw=2, ls=(0, (4, 2)), zorder=2))
    for e, pts in zip(spec["edges"], routes):
        if "label" in e:
            lx, ly, an = U.label_pos(e, pts)
            r = U.label_rect(e, lx, ly, an)
            ax.text(r["x"] + r["w"] / 2, r["y"] + 8, txt(e["label"]), ha="center", va="center", fontsize=10.5, color=INK, zorder=6,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    return fig
