"""Grid -> UML activity-diagram spec for one level (stdlib + result-report's uml_build).

    python layout_uml.py <pipeline.json> --level <node id> [--dump spec.json]

`layout_level(parent_id, nodes)` turns the children's `grid` cells, kinds, texts, lanes and edges into the dict that
result-report's uml_build.build() takes (canvas, boxes, layout, edges, bands). uml_build then runs its geometry checks
(overlap, edge through a box, label collisions, text overflow, box outside the canvas) and raises on any problem.

How the layout works (details: references/page.md):
  * Used columns and rows are packed; a column is as wide as its widest box, the gap after it holds the longest
    arrow label of that gap plus the staggered elbows; a row is as high as its tallest box; boxes are centred in
    their cell, so edges between same-row boxes are straight and all others have one elbow in the gap.
  * Elbow x positions in one gap are ordered so that edges sharing a row do not run on top of each other.
  * Fork and join are vertical bars spanning the rows of their neighbours; lanes are horizontal bands.
  * Feedback edges leave the bottom of the source, run through the row gap below it (and a column gap when the
    rows differ) and enter the destination from below; extra gap space is reserved for them.
  * Feedback gutters in a column gap take their own x slots after the forward elbows of that gap, so they never
    run on top of an elbow. Edges that run on top of each other (collinear segments of edges that share neither
    source nor target) make the layout fail (`collinear_problems`), as does a final title that an edge or a
    box touches.
  * A final circle carries its title to the right of the circle; a start circle is drawn bare (its arrow usually
    leaves to the right, where a title would sit on it).
  * Arrow labels are placed on the first free spot that touches no box, tag, band title, other label or other
    edge, trying the segment next to the arrowhead first (so the label stays by its own arrow even when several
    arrows share a stem), then the other segments (above a long segment, below it, beside a vertical segment); if
    none is free the gap is widened and the layout is repeated; after 5 tries it raises.
"""
import argparse
import json
import math
import sys
from pathlib import Path

from pm_common import BARS, add_result_report_path, is_parent, wrap

add_result_report_path()
import uml_build as U  # noqa: E402

W_BASE, W_MAX = 220, 290
BODY, TITLE, LABEL = U.CHAR_W_BODY, U.CHAR_W_TITLE, U.CHAR_W_LABEL
TOP, LEFT, RIGHT, BOTTOM = 46, 26, 26, 30
ROW_GAP, COL_GAP, LANE_HEAD, LANE_FOOT, LANE_EXTRA = 70, 130, 40, 16, 24
CHECK_W = {"claude": 56, "script": 54, "mixed": 116}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_lines(lines):
    return [esc(x) for x in lines]


def edge_text(e):
    t = (f"[{e['guard']}] " if e.get("guard") else "") + (e.get("label") or "")
    return t.strip()


def status_lines(n, width_chars):
    """badge word + note, then the 'opens N steps' line; HTML-escaped, bold labels."""
    out = []
    if n.get("badge", "none") != "none":
        from pm_common import BADGE_LABEL
        head = BADGE_LABEL[n["badge"]] + ":"
        rows = wrap(head + " " + n.get("badgeNote", ""), width_chars)
        for i, r in enumerate(rows):
            if i == 0 and r.startswith(head):
                out.append(f"<b>{esc(head)}</b>{esc(r[len(head):])}")
            else:
                out.append(esc(r))
    if is_parent(n):
        out.append(f"<b>opens {len(n['children'])} steps</b>")
    return out


def box_spec(n):
    """-> (box dict for uml_build, width or None, kind)"""
    kind = n["kind"]
    title, one = n.get("title", ""), n.get("oneLine", "")
    if kind in ("action", "object"):
        head = f"{title} : {n.get('type') or 'data'}" if kind == "object" else title
        w = max(W_BASE, min(W_MAX, math.ceil(len(head) * TITLE) + 20))
        chars = int((w - (22 if kind == "object" else 18)) / BODY)
        lines = []
        if n.get("stereotype"):
            lines.append(f"<i>«{esc(n['stereotype'])}»</i>")
        lines += esc_lines(wrap(one, chars)) + status_lines(n, chars)
        if kind == "action":
            return {"kind": "action", "name": title, "lines": lines}, w
        return {"kind": "object", "name": title, "type": n.get("type") or "data", "lines": lines}, w
    if kind == "datastore":
        name = n.get("file") or title
        w = max(W_BASE, min(W_MAX, math.ceil(len(name) * BODY) + 24))
        chars = int((w - 18) / BODY)
        lines = ([f"<b>{esc(title)}</b>"] if n.get("file") and n["file"] != title else []) + esc_lines(wrap(one, chars)) + status_lines(n, chars)
        return {"kind": "datastore", "name": [name], "lines": lines}, w
    if kind == "decision":
        lines = wrap(title, 15)
        w = max(180, math.ceil(max(len(x) for x in lines) * BODY / 0.62) + 14)
        return {"kind": "decision", "lines": esc_lines(lines)}, w
    if kind == "note":
        w = 200
        return {"kind": "note", "lines": esc_lines(wrap(one, int((w - 18) / BODY)))}, w
    if kind in ("start", "final"):
        if kind == "start":  # a start circle is drawn bare: its arrow leaves to the right, where a title would sit
            return {"kind": "start"}, 2 * U.R
        return {"kind": "final", "name": str(title).strip()}, 2 * U.R
    return {"kind": kind}, 7  # fork, join


def box_size(b, w):
    k = b["kind"]
    if k in ("action", "object", "datastore", "note"):
        return w, U.box_height(b, "?")
    if k == "decision":
        return w, 15 * len(b["lines"]) + 58
    if k in ("start", "final"):
        return 2 * U.R, 2 * U.R
    return 7, 0


def overlap(a, b, pad=0):
    return U.rects_overlap(a, b, pad)


def seg_rects(pts):
    out = []
    for a, b in zip(pts, pts[1:]):
        x1, x2 = sorted((a[0], b[0]))
        y1, y2 = sorted((a[1], b[1]))
        out.append(dict(x=x1 - 1, y=y1 - 1, w=x2 - x1 + 2, h=y2 - y1 + 2))
    return out


def label_candidates(pts, w):
    """Candidate label centres for one route: the segment that ends at the arrowhead first (a label there stays by
    its own arrow even when several arrows share the earlier part of the path), then the others, longest first."""
    segs = [(a, b) for a, b in zip(pts, pts[1:])]
    last = segs[-1] if segs else None
    horiz = lambda a, b: abs(a[1] - b[1]) < 0.5 and abs(a[0] - b[0]) > 0.5  # noqa: E731
    vert = lambda a, b: abs(a[0] - b[0]) < 0.5 and abs(a[1] - b[1]) > 0.5  # noqa: E731
    hs = sorted([s for s in segs if horiz(*s)], key=lambda s: (s is not last, -abs(s[0][0] - s[1][0])))
    vs = sorted([s for s in segs if vert(*s)], key=lambda s: (s is not last, -abs(s[0][1] - s[1][1])))
    out = []
    for a, b in hs:
        x1, x2 = sorted((a[0], b[0]))
        y = a[1]
        if x2 - x1 >= w + 8:
            if (a, b) == last:
                near_head = x2 - 6 - w / 2 if b[0] > a[0] else x1 + 6 + w / 2
                far = x1 + 6 + w / 2 if b[0] > a[0] else x2 - 6 - w / 2
                xs = [near_head, (x1 + x2) / 2, far]
            else:
                xs = [(x1 + x2) / 2, x1 + 6 + w / 2, x2 - 6 - w / 2]
            out += [(x, y - 6) for x in xs] + [(x, y + 18) for x in xs]
    for a, b in vs:
        ym = (a[1] + b[1]) / 2 + 4
        if (a, b) == last:  # towards the arrowhead end first, the middle as a fallback
            yh = b[1] - 14 if b[1] > a[1] else b[1] + 22
            yh = min(max(yh, min(a[1], b[1]) + 12), max(a[1], b[1]) - 4)
            out += [(a[0] + 8 + w / 2, yh), (a[0] - 8 - w / 2, yh)]
        out += [(a[0] + 8 + w / 2, ym), (a[0] - 8 - w / 2, ym)]
    return out


def collinear_problems(meta, routes):
    """Pairs of edges that run on top of each other: collinear segments (overlap over 2 px) of two edges that share
    neither source nor target. Edges that share a source or a target share their stem on purpose (a T junction)."""
    out = []
    for i in range(len(routes)):
        for j in range(i + 1, len(routes)):
            mi, mj = meta[i], meta[j]
            if mi.get("note") or mj.get("note"):
                continue
            if mi["frm"] == mj["frm"] or mi["to"] == mj["to"]:
                continue
            hit = False
            for a, b in zip(routes[i], routes[i][1:]):
                for c, d in zip(routes[j], routes[j][1:]):
                    for ax in (0, 1):  # 0: both vertical (same x), 1: both horizontal (same y)
                        o = 1 - ax
                        if abs(a[ax] - b[ax]) < 0.5 and abs(c[ax] - d[ax]) < 0.5 and abs(a[ax] - c[ax]) < 0.5:
                            lo = max(min(a[o], b[o]), min(c[o], d[o]))
                            hi = min(max(a[o], b[o]), max(c[o], d[o]))
                            if hi - lo > 2:
                                hit = True
            if hit:
                out.append(f"edges {mi['frm']}->{mi['to']} and {mj['frm']}->{mj['to']} run on top of each other")
    return out


class Level:
    def __init__(self, pid, nodes, extra_col=None, extra_row=None):
        self.pid, self.nodes = pid, nodes
        self.p = nodes[pid]
        self.kids = list(self.p["children"])
        self.extra_col, self.extra_row = extra_col or {}, extra_row or {}

    # ------------------------------------------------------------------ cells
    def pack(self):
        g = self.p["grid"]
        cols = sorted({g[k]["col"] for k in self.kids})
        rows = sorted({g[k]["row"] for k in self.kids})
        self.ncol, self.nrow = len(cols), len(rows)
        self.pos = {k: (cols.index(g[k]["col"]), rows.index(g[k]["row"])) for k in self.kids}
        self.boxes, self.bw, self.bh = {}, {}, {}
        for k in self.kids:
            b, w = box_spec(self.nodes[k])
            self.boxes[k] = b
            self.bw[k], self.bh[k] = box_size(b, w)
        self.fwd = [e for e in self.p["edges"] if not e.get("feedback")]
        self.back = [e for e in self.p["edges"] if e.get("feedback")]
        self.lanes = {k: self.nodes[k].get("lane") for k in self.kids}
        self.use_lanes = any(self.lanes.values())

    def etext(self, e):
        return edge_text(e)

    def circle_label(self, k):
        b = self.boxes[k]
        if b["kind"] == "final":
            return b.get("name") or ""
        return ""

    def circle_label_rects(self, geo):
        """k -> rect of the title drawn to the right of a final circle."""
        out = {}
        for k in self.kids:
            lab = self.circle_label(k)
            if lab:
                g = geo[k]
                out[k] = dict(x=g["x"] + 2 * U.R + 2, y=g["y"] + U.R - 9, w=len(lab) * BODY + 14, h=18)
        return out

    # ------------------------------------------------------------------ geometry
    def geometry(self):
        pos, kids = self.pos, self.kids
        is_bar = {k: self.nodes[k]["kind"] in BARS for k in kids}
        colw = [max([self.bw[k] for k in kids if pos[k][0] == c] or [0]) for c in range(self.ncol)]
        # gutters used by feedback edges: the column gap after the destination column
        fb_gap = {}
        fb_row = {}
        for e in self.back:
            (c1, r1), (c2, r2) = pos[e["from"]], pos[e["to"]]
            fb_row[r1] = fb_row.get(r1, 0) + 1
            if r1 != r2:
                fb_row[r2] = fb_row.get(r2, 0) + 1
                g = min(c2, self.ncol - 2) if self.ncol >= 2 else -1
                fb_gap[g] = fb_gap.get(g, 0) + 1
        gaps = []
        self.elbows = {}
        for c in range(self.ncol - 1):
            es = [e for e in self.fwd if pos[e["from"]][0] == c and pos[e["to"]][0] == c + 1]
            self.elbows[c] = es
            lab = max([len(self.etext(e)) * LABEL + 8 for e in es] or [0])
            m = sum(1 for e in es if pos[e["from"]][1] != pos[e["to"]][1])
            gaps.append(max(COL_GAP, lab + 44 + 12 * m) + 16 * fb_gap.get(c, 0) + self.extra_col.get(c, 0))
        self.right_extra = 16 * fb_gap.get(-1, 0)
        x = LEFT
        self.colx, self.colcx = [], []
        for c in range(self.ncol):
            self.colx.append(x)
            self.colcx.append(x + colw[c] / 2)
            x += colw[c] + (gaps[c] if c < self.ncol - 1 else 0)
        self.gaps, self.colw = gaps, colw
        self.W = x + RIGHT + self.right_extra
        for k in kids:  # the title of a final circle is drawn to the right of it: keep it inside the canvas
            lab = self.circle_label(k)
            if lab:
                dx = (self.nodes[k].get("nudge") or [0, 0])[0]
                self.W = max(self.W, self.colcx[pos[k][0]] + dx + 20 + len(lab) * BODY + 12)
        # rows
        rowh = []
        for r in range(self.nrow):
            hs = [self.bh[k] for k in kids if pos[k][1] == r and not is_bar[k]]
            rowh.append(max(hs or [0] + [40]))
        row_lane = {}
        for k in kids:
            if self.use_lanes:
                row_lane[pos[k][1]] = self.lanes[k]
        self.rowtop, self.rowcy, self.rowgap = [], [], []
        y = TOP + (LANE_HEAD if self.use_lanes else 0)
        self.bands = []
        for r in range(self.nrow):
            self.rowtop.append(y)
            self.rowcy.append(y + rowh[r] / 2)
            if r < self.nrow - 1:
                gap = ROW_GAP + 16 * fb_row.get(r, 0) + self.extra_row.get(r, 0)
                if self.use_lanes and row_lane.get(r) != row_lane.get(r + 1):
                    gap += LANE_EXTRA + LANE_HEAD // 2
                self.rowgap.append(gap)
                y += rowh[r] + gap
            else:
                y += rowh[r]
        self.rowh = rowh
        self.H = y + BOTTOM + (ROW_GAP // 2 if fb_row.get(self.nrow - 1) else 0) + 16 * fb_row.get(self.nrow - 1, 0) + self.extra_row.get(self.nrow - 1, 0)
        if self.use_lanes:
            order, seen = [], set()
            for r in range(self.nrow):
                ln = row_lane.get(r)
                if ln not in seen:
                    seen.add(ln)
                    order.append(ln)
            for ln in order:
                rs = [r for r in range(self.nrow) if row_lane.get(r) == ln]
                top = self.rowtop[rs[0]] - LANE_HEAD
                bot = self.rowtop[rs[-1]] + rowh[rs[-1]] + LANE_FOOT
                self.bands.append(dict(x=4, y=top, w=self.W - 8, h=bot - top, title=ln))
            self.H = max(self.H, self.bands[-1]["y"] + self.bands[-1]["h"] + 12)
        # positions
        self.layout, self.geo_c = {}, {}
        for k in kids:
            c, r = pos[k]
            n = self.nodes[k]
            dx, dy = (n.get("nudge") or [0, 0])
            cx, cy = self.colcx[c] + dx, self.rowcy[r] + dy
            kind = n["kind"]
            if is_bar[k]:
                continue
            w, h = self.bw[k], self.bh[k]
            if kind in ("action", "object", "datastore", "note"):
                self.layout[k] = [cx - w / 2, cy - h / 2, w]
            elif kind == "decision":
                self.layout[k] = [cx, cy, w, h]
            else:
                self.layout[k] = [cx, cy]
            self.geo_c[k] = (cx, cy)
        # bars: span the centres of their neighbours
        for k in kids:
            if not is_bar[k]:
                continue
            ys = []
            for e in self.fwd:
                o = e["to"] if e["from"] == k else e["from"] if e["to"] == k else None
                if o and o in self.geo_c:
                    ys.append(self.geo_c[o][1])
            c = pos[k][0]
            dx, dy = (self.nodes[k].get("nudge") or [0, 0])
            cx = self.colcx[c] + dx
            y1, y2 = (min(ys) - 22, max(ys) + 22) if ys else (self.rowcy[pos[k][1]] - 22, self.rowcy[pos[k][1]] + 22)
            self.layout[k] = {"x": cx, "y1": y1 + dy, "y2": y2 + dy}
            self.geo_c[k] = (cx, (y1 + y2) / 2 + dy)
        self.H = max(self.H, max([self.layout[k]["y2"] for k in kids if is_bar[k]] or [0]) + BOTTOM)
        self.canvas = [round(self.W), round(self.H)]

    # ------------------------------------------------------------------ edges
    def build_edges(self, geo):
        pos, nodes = self.pos, self.nodes
        out, meta = [], []
        kind = lambda k: nodes[k]["kind"]  # noqa: E731
        cy = lambda k: geo[k]["y"] + geo[k]["h"] / 2  # noqa: E731
        cx = lambda k: geo[k]["x"] + geo[k]["w"] / 2  # noqa: E731
        # feedback gutters per column gap (they take the x slots after the elbows of the same gap)
        def gut_count_in_gap(c):
            return sum(1 for e in self.back if pos[e["from"]][1] != pos[e["to"]][1]
                       and (min(pos[e["to"]][0], self.ncol - 2) if self.ncol >= 2 else -1) == c)

        # forward edges, grouped by gap for elbow ordering
        elbow_x, n_elbow = {}, {}
        for c, es in self.elbows.items():
            els = [e for e in es if abs(cy(e["from"]) - cy(e["to"])) > 0.5]
            downs = sorted([e for e in els if cy(e["to"]) > cy(e["from"])], key=lambda e: -pos[e["from"]][1])
            ups = sorted([e for e in els if cy(e["to"]) < cy(e["from"])], key=lambda e: pos[e["from"]][1])
            order = downs + ups
            xl = max(geo[k]["x"] + geo[k]["w"] for k in self.kids if pos[k][0] == c)
            xr = min(geo[k]["x"] for k in self.kids if pos[k][0] == c + 1)
            m = len(order)
            n_elbow[c] = m
            slots = m + gut_count_in_gap(c)
            for i, e in enumerate(order):
                elbow_x[(e["from"], e["to"])] = xl + (xr - xl) * (i + 1) / (slots + 1)
        # feedback channel allocation
        row_gap_y = {}
        for r in range(self.nrow):
            top_r = self.rowtop[r] + self.rowh[r]
            gap_h = (self.rowgap[r] if r < self.nrow - 1 else self.H - top_r - 6)
            row_gap_y[r] = (top_r, gap_h)
        use_count = {}
        for e in self.back:
            for r in {pos[e["from"]][1], pos[e["to"]][1]}:
                use_count[r] = use_count.get(r, 0) + 1
        used_idx = {}
        gut_count, gut_used = {}, {}
        for e in self.back:
            (c1, r1), (c2, r2) = pos[e["from"]], pos[e["to"]]
            if r1 != r2:
                g = min(c2, self.ncol - 2) if self.ncol >= 2 else -1
                gut_count[g] = gut_count.get(g, 0) + 1

        def channel(r):
            top_r, gap_h = row_gap_y[r]
            i = used_idx.get(r, 0)
            used_idx[r] = i + 1
            # spread feedback channels over the lower part of the gap, leaving the upper part for labels of vertical edges
            return top_r + gap_h * (0.35 + 0.55 * (i + 1) / (use_count[r] + 1))

        def gutter(g):
            i = gut_used.get(g, 0)
            gut_used[g] = i + 1
            n = gut_count[g]
            if g < 0:
                return geo_right + 10 + 14 * i
            xl = max(geo[k]["x"] + geo[k]["w"] for k in self.kids if pos[k][0] == g)
            xr = min(geo[k]["x"] for k in self.kids if pos[k][0] == g + 1)
            m = n_elbow.get(g, 0)
            return xl + (xr - xl) * (m + i + 1) / (m + n + 1)

        geo_right = max(geo[k]["x"] + geo[k]["w"] for k in self.kids)
        for e in self.p["edges"]:
            a, b = e["from"], e["to"]
            d = {"s": a, "d": b}
            text = self.etext(e)
            if e.get("feedback"):
                (c1, r1), (c2, r2) = pos[a], pos[b]

                def off(k, v):
                    return v if kind(k) in ("action", "object", "datastore") else 0
                d["sp"], d["dp"] = f"b{off(a, 16)}", f"b{off(b, -16)}"
                ya = channel(r1)
                if r1 == r2:
                    d["via"] = [{"y": ya}]
                else:
                    g = min(c2, self.ncol - 2) if self.ncol >= 2 else -1
                    d["via"] = [{"y": ya}, {"x": gutter(g)}, {"y": channel(r2)}]
                d["style"] = "feedback"
            else:
                (c1, r1), (c2, r2) = pos[a], pos[b]
                if c1 == c2:
                    down = cy(b) > cy(a)
                    d["sp"], d["dp"] = ("b", "t") if down else ("t", "b")
                else:
                    ya_, yb_ = cy(a), cy(b)
                    sp = f"r@{yb_:.1f}" if kind(a) in BARS else "r"
                    dp = f"l@{ya_:.1f}" if kind(b) in BARS else "l"
                    if kind(a) in BARS and kind(b) in BARS:
                        sp, dp = f"r@{ya_:.1f}", f"l@{ya_:.1f}"
                    d["sp"], d["dp"] = sp, dp
                    if (a, b) in elbow_x:
                        d["via"] = [{"x": round(elbow_x[(a, b)], 1)}]
            if text:
                d["label"] = text
            out.append(d)
            meta.append(dict(frm=a, to=b, label=e.get("label", ""), guard=e.get("guard", ""), feedback=bool(e.get("feedback"))))
        # notes: dashed attachment lines
        for k in self.kids:
            n = nodes[k]
            if n["kind"] != "note":
                continue
            t = n["attach"]
            (c1, r1), (c2, r2) = pos[k], pos[t]
            if c1 == c2:
                sp, dp = ("b", "t") if r1 < r2 else ("t", "b")
            else:
                sp, dp = ("r", "l") if c1 < c2 else ("l", "r")
            out.append({"s": k, "sp": sp, "d": t, "dp": dp, "style": "note"})
            meta.append(dict(frm=k, to=t, label="", guard="", feedback=False, note=True))
        return out, meta

    # ------------------------------------------------------------------ decor (badge circle, check tag) rectangles
    def decor(self, geo):
        dec = {}
        for k in self.kids:
            n, g = self.nodes[k], geo[k]
            if n["kind"] not in ("action", "object", "datastore", "decision"):
                continue
            d = {"x": g["x"], "y": g["y"], "w": g["w"], "h": g["h"]}
            cxm = g["x"] + g["w"] / 2
            if n["badge"] != "none":
                if n["kind"] == "decision":  # outside the diamond: left of the top vertex
                    d["badge"] = (cxm - 22, g["y"] - 6, 11)
                else:
                    d["badge"] = (g["x"] + 14, g["y"] - 4, 11)
            if n["check"] != "none":
                tw = CHECK_W[n["check"]] + (14 if n["checkUnsure"] else 0)
                if n["kind"] == "decision":  # outside the diamond: right of the top vertex
                    d["check"] = (cxm + 14, g["y"] - 17, tw, 17)
                else:
                    d["check"] = (g["x"] + g["w"] - tw - 10, g["y"] - 13, tw, 17)
            dec[k] = d
        return dec

    # ------------------------------------------------------------------ labels
    def place_labels(self, edges, geo, routes, decor):
        obstacles = list(self.circle_label_rects(geo).values())
        for k, g in geo.items():
            obstacles.append(dict(x=g["x"] - 2, y=g["y"] - 2, w=g["w"] + 4, h=g["h"] + 4))
        for d in decor.values():
            if "badge" in d:
                cx, cy, r = d["badge"]
                obstacles.append(dict(x=cx - r - 1, y=cy - r - 1, w=2 * r + 2, h=2 * r + 2))
            if "check" in d:
                x, y, w, h = d["check"]
                obstacles.append(dict(x=x - 1, y=y - 1, w=w + 2, h=h + 2))
        for b in self.bands:
            obstacles.append(dict(x=b["x"], y=b["y"], w=len(str(b["title"])) * 9 + 30, h=26))
        segs = [(i, seg_rects(pts)) for i, pts in enumerate(routes)]
        placed = []
        order = sorted([i for i, e in enumerate(edges) if "label" in e], key=lambda i: (edges[i].get("style") == "feedback", -len(edges[i]["label"])))
        for i in order:
            e = edges[i]
            w = LABEL * len(e["label"]) + 6
            ok = None
            for lx, ly in label_candidates(routes[i], w):
                r = U.label_rect(e, lx, ly, "middle")
                if r["x"] < 2 or r["x"] + r["w"] > self.canvas[0] - 2 or r["y"] < 2 or r["y"] + r["h"] > self.canvas[1] - 2:
                    continue
                if any(overlap(r, o) for o in obstacles) or any(overlap(r, p, 2) for p in placed):
                    continue
                if any(overlap(r, s, 1) for j, ss in segs for s in ss):
                    continue
                ok = (lx, ly, r)
                break
            if not ok:
                return i
            e["lx"], e["ly"] = round(ok[0], 1), round(ok[1], 1)
            placed.append(ok[2])
        return None


def layout_level(pid, nodes):
    """-> dict(spec, meta, decor, parent) for the level `pid`. Raises ValueError when labels cannot be placed."""
    extra_col, extra_row = {}, {}
    for attempt in range(5):
        L = Level(pid, nodes, extra_col, extra_row)
        L.pack()
        L.geometry()
        boxes_geo = U.geometry_of(L.boxes, L.layout, L.canvas)
        ids = list(boxes_geo)
        for i, a_ in enumerate(ids):
            for b_ in ids[i + 1:]:
                if overlap(boxes_geo[a_], boxes_geo[b_], 4):
                    raise ValueError(f"Layout problems in diagram {pid}: overlap {a_} {b_} (a nudge or a wide box pushes boxes together)")
        edges, meta = L.build_edges(boxes_geo)
        routes = [U.route(e, boxes_geo) for e in edges]
        bad_lines = collinear_problems(meta, routes)
        for k, r in L.circle_label_rects(boxes_geo).items():
            for o, g in boxes_geo.items():
                if o != k and overlap(r, g, 0):
                    bad_lines.append(f"the title of {k} runs into box {o} (leave the cell to its right free or shorten the title)")
            for i, pts in enumerate(routes):
                if any(overlap(r, sr, 0) for sr in seg_rects(pts)):
                    bad_lines.append(f"the title of {k} sits on edge {meta[i]['frm']}->{meta[i]['to']} (shorten or empty it)")
        if bad_lines:
            raise ValueError(f"Layout problems in diagram {pid}: " + "; ".join(bad_lines))
        decor = L.decor(boxes_geo)
        bad = L.place_labels(edges, boxes_geo, routes, decor)
        if bad is None:
            spec = {"canvas": L.canvas, "boxes": L.boxes, "layout": L.layout, "edges": edges}
            if L.bands:
                spec["bands"] = L.bands
            return {"spec": spec, "meta": meta, "decor": decor, "parent": pid}
        e = edges[bad]
        a, b = L.pos[meta[bad]["frm"]], L.pos[meta[bad]["to"]]
        if e.get("style") == "feedback":
            extra_row[a[1]] = extra_row.get(a[1], 0) + 30
            extra_row[b[1]] = extra_row.get(b[1], 0) + 30
        else:
            c = min(a[0], b[0])
            extra_col[c] = extra_col.get(c, 0) + 50
            extra_row[min(a[1], b[1])] = extra_row.get(min(a[1], b[1]), 0) + 20
    raise ValueError(f"level {pid}: no free spot for the label of edge {meta[bad]['frm']}->{meta[bad]['to']} ({e['label']!r}) after 5 layouts; shorten the label or move boxes apart")


def build_level(pid, nodes, uid, lab, highlight=()):
    """layout + uml_build checks and drawing -> dict(svg, ...layout result).
    `highlight`: child ids of this level that get uml_build's dashed ring (result-report's embedded map marks the step
    the report is about); an id that is not a box of this level raises."""
    res = layout_level(pid, nodes)
    if highlight:
        missing = [h for h in highlight if h not in res["spec"]["boxes"]]
        if missing:
            raise ValueError(f"level {pid}: highlight names boxes that are not on this level: {missing}")
        res["spec"]["highlight"] = list(highlight)
    out = U.build(res["spec"], uid, lab)
    res["svg"] = out["svg"]
    res["legend_html"] = out["legend_html"]
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path, help="pipeline.json")
    ap.add_argument("--level", required=True, help="id of the parent node whose level is laid out")
    ap.add_argument("--dump", type=Path, help="write the uml_build spec as JSON here")
    a = ap.parse_args()
    data = json.loads(a.path.read_text(encoding="utf-8"))
    nodes = data["nodes"]
    if a.level not in nodes or not nodes[a.level].get("children"):
        raise ValueError(f"{a.level!r} is not a parent node")
    from rr_lang import labels
    res = build_level(a.level, nodes, "d", labels("en"))
    spec = res["spec"]
    print(f"OK: level {a.level}: canvas {spec['canvas']}, {len(spec['boxes'])} boxes, {len(spec['edges'])} edges, geometry checks passed")
    if a.dump:
        a.dump.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
        print(a.dump.resolve())


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
