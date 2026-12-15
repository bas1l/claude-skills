"""UML activity-diagram builder: a YAML/JSON spec -> inline SVG with click targets, plus geometry checks.

Notation: action (rounded box), object (typed box 'name : type'), datastore, decision (diamond, [guards] on exits),
fork/join bars, start, final, connector, note, swimlane bands. Layout is manual (positions in the spec) and is
verified at build time. The build fails on: a box without a position, an edge to an unknown box, overlapping boxes,
a box outside the canvas, a diagonal edge segment, an edge running through a box, text wider than its box, an edge
label overlapping a box or another label, more than MAX_DETAIL_LINES lines in a click panel.

Library:  build(spec, uid, labels) -> dict(svg, boxes, edges, nested, legend_html)
CLI:      python uml_build.py spec.yaml --out diagram.svg [--lang en]     (standalone SVG; checks only with --check-only)
Spec keys: canvas [W,H]; highlight [box ids] (dashed ring: the step the report is about); bands [{x,y,w,h,title}]; boxes {ID: {kind,name,type?,lines?,desc,detail?,stage?,tags?}};
layout {ID: [x,y,w] | decision [cx,cy,w,h] | circle [cx,cy] | bar [x1,x2,y] (horizontal) or {x,y1,y2} (vertical)}; edges [{s,sp,d,dp,label?,style?,via?,lx?,ly?}];
nested {name: {canvas, boxes, layout, edges}} (mini diagrams for click panels, same format).
Ports: t|b|l|r plus optional offset ('b12') or absolute coordinate ('b@340'). via: [{x: 100}, {y: 80}] waypoints.
Detail items (click panel): string = bullet; {eq: [lines]} = equation chain; {ex: text} = worked number;
{lead: text} = one bold line; {svg: name} = nested diagram. Inline HTML limited to sub, sup, b, i.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

from rr_lang import labels

RECT_KINDS = {"action", "object", "datastore", "note"}
CIRCLE_KINDS = {"start", "final", "connector"}
BAR_KINDS = {"fork", "join"}
ALL_KINDS = RECT_KINDS | CIRCLE_KINDS | BAR_KINDS | {"decision"}
TAGS = ("new", "upstream", "planned")
R = 11
MAX_DETAIL_LINES = 9
CHAR_W_BODY, CHAR_W_TITLE, CHAR_W_LABEL = 6.4, 7.6, 6.6  # px per character, conservative estimates (12 px / 13.5 px bold / 11.5 px)
ALLOWED_TAG = re.compile(r"</?(sub|sup|b|i)>")


def esc(s):
    return html.escape(str(s), quote=True)


def check_inline(key, s):
    if "<" in ALLOWED_TAG.sub("", s):
        raise ValueError(f"{key}: raw '<' or a tag other than sub/sup/b/i in {s!r} (write a comparison in words, or use &lt;)")


def plain_len(s):
    return len(re.sub(r"</?(sub|sup|b|i)>|&\w+;", "", s))


def box_height(b, key):
    n = len(b.get("lines", []))
    k = b["kind"]
    if k == "action":
        return 12 + 17 + 15 * n + 10
    if k == "object":
        return 26 + 15 * n + 9
    if k == "datastore":
        names = b["name"] if isinstance(b["name"], list) else [b["name"]]
        return 20 + 15 * len(names) + 15 * n + 9
    if k == "note":
        return 10 + 15 * n + 8
    raise ValueError(f"{key}: no height for kind {k}")


def geometry_of(boxes, layout, canvas):
    geo = {}
    for key, b in boxes.items():
        if key not in layout:
            raise ValueError(f"{key} has no position in layout")
        if b.get("kind") not in ALL_KINDS:
            raise ValueError(f"{key}: unknown kind {b.get('kind')!r}")
        pos, k = layout[key], b["kind"]
        if k in RECT_KINDS:
            x, y, w = pos
            geo[key] = dict(x=x, y=y, w=w, h=box_height(b, key))
        elif k == "decision":
            cx, cy, w, h = pos
            geo[key] = dict(x=cx - w / 2, y=cy - h / 2, w=w, h=h)
        elif k in CIRCLE_KINDS:
            cx, cy = pos
            geo[key] = dict(x=cx - R, y=cy - R, w=2 * R, h=2 * R)
        elif isinstance(pos, dict):  # vertical bar: {"x": cx, "y1": top, "y2": bottom}
            geo[key] = dict(x=pos["x"] - 3.5, y=pos["y1"], w=7, h=pos["y2"] - pos["y1"])
        else:
            x1, x2, y = pos
            geo[key] = dict(x=x1, y=y, w=x2 - x1, h=7)
    extra = set(layout) - set(boxes)
    if extra:
        raise ValueError(f"layout has unknown boxes {sorted(extra)}")
    return geo


def rects_overlap(a, b, pad=4):
    return a["x"] < b["x"] + b["w"] + pad and b["x"] < a["x"] + a["w"] + pad and a["y"] < b["y"] + b["h"] + pad and b["y"] < a["y"] + a["h"] + pad


def port(g, spec):
    side, rest = spec[0], spec[1:]
    absolute, off = None, 0.0
    if rest.startswith("@"):
        absolute = float(rest[1:])
    elif rest:
        off = float(rest)
    cx, cy = g["x"] + g["w"] / 2, g["y"] + g["h"] / 2
    if side == "t":
        return (absolute if absolute is not None else cx + off, g["y"])
    if side == "b":
        return (absolute if absolute is not None else cx + off, g["y"] + g["h"])
    if side == "l":
        return (g["x"], absolute if absolute is not None else cy + off)
    if side == "r":
        return (g["x"] + g["w"], absolute if absolute is not None else cy + off)
    raise ValueError(f"bad port {spec!r}")


def route(e, geo):
    s, d = port(geo[e["s"]], e["sp"]), port(geo[e["d"]], e["dp"])
    sv, dv = e["sp"][0] in "tb", e["dp"][0] in "tb"
    pts = [s]
    via = e.get("via", [])
    if not via:
        if abs(s[0] - d[0]) < 0.5 and sv and dv:
            pts.append(d)
        elif abs(s[1] - d[1]) < 0.5 and not sv and not dv:
            pts.append(d)
        elif sv and dv:
            mid = (s[1] + d[1]) / 2
            pts += [(s[0], mid), (d[0], mid), d]
        elif not sv and not dv:
            mid = (s[0] + d[0]) / 2
            pts += [(mid, s[1]), (mid, d[1]), d]
        elif sv and not dv:
            pts += [(s[0], d[1]), d]
        else:
            pts += [(d[0], s[1]), d]
        return pts
    cur = s
    for v in via:
        cur = (v["x"], cur[1]) if "x" in v else (cur[0], v["y"])
        pts.append(cur)
    pts.append((d[0], cur[1]) if dv else (cur[0], d[1]))
    pts.append(d)
    return pts


def seg_hits(p, q, g, pad=1.0):
    x1, x2 = sorted((p[0], q[0]))
    y1, y2 = sorted((p[1], q[1]))
    return x1 < g["x"] + g["w"] - pad and x2 > g["x"] + pad and y1 < g["y"] + g["h"] - pad and y2 > g["y"] + pad


def label_pos(e, pts):
    if "lx" in e:
        return e["lx"], e["ly"], "middle"
    a, b = pts[0], pts[1]
    if abs(a[0] - b[0]) < 0.5:
        return a[0] + 6, (a[1] + b[1]) / 2 + 4, "start"
    return (a[0] + b[0]) / 2, a[1] - 6, "middle"


def label_rect(e, lx, ly, anchor):
    width = CHAR_W_LABEL * len(e["label"]) + 6
    rx = lx - 3 if anchor == "start" else lx - width / 2
    return dict(x=rx, y=ly - 12, w=width, h=16)


def text_overflow_problems(boxes, geo):
    out = []
    for key, b in boxes.items():
        g, k = geo[key], b["kind"]
        if k in ("action", "object", "datastore", "note"):
            lines = [(l, CHAR_W_BODY) for l in b.get("lines", [])]
            if k == "action":
                lines.append((b["name"], CHAR_W_TITLE))
            elif k == "object":
                lines.append((f"{b['name']} : {b['type']}", CHAR_W_TITLE))
            elif k == "datastore":
                lines += [(n, CHAR_W_BODY) for n in (b["name"] if isinstance(b["name"], list) else [b["name"]])]
            for text, cw in lines:
                if plain_len(text) * cw + 14 > g["w"]:
                    out.append(f"{key}: text {text!r} (~{plain_len(text) * cw + 14:.0f}px) wider than box ({g['w']:.0f}px)")
        elif k == "decision":
            for text in b.get("lines", []):
                if plain_len(text) * CHAR_W_BODY > g["w"] * 0.62:
                    out.append(f"{key}: decision text {text!r} too wide for the diamond ({g['w']:.0f}px)")
    return out


ID_LABEL_ABOVE = 4 + 11  # the box id of a circle is drawn 4 px above the circle, text about 11 px high


def circle_label_problems(spec, geo, nested):
    """Text drawn outside the circle must stay inside the canvas (the browser would clip it): the id above the circle
    (not drawn in nested diagrams) and the label to the right of a start or final circle."""
    out = []
    canvas_w = spec["canvas"][0]
    for key, b in spec["boxes"].items():
        if b["kind"] not in CIRCLE_KINDS:
            continue
        g = geo[key]
        if not nested and g["y"] - ID_LABEL_ABOVE < 0:
            out.append(f"{key}: the id label above the circle is clipped; the circle centre needs y >= {R + ID_LABEL_ABOVE} (is {g['y'] + R:.0f})")
        label = (b.get("lines") or [""])[0] if b["kind"] == "start" else (b["name"] if b["kind"] == "final" else "")
        if label:
            right = g["x"] + R + (18 - R if b["kind"] == "start" else 16 - R) + plain_len(str(label)) * CHAR_W_BODY
            if right > canvas_w:
                out.append(f"{key}: the label {label!r} to the right of the circle ends at ~{right:.0f}px, outside the canvas ({canvas_w}px)")
    return out


def check_layout(spec, geo, routes, nested=False):
    canvas_w, canvas_h = spec["canvas"]
    problems = []
    ids = list(geo)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if rects_overlap(geo[a], geo[b]):
                problems.append(f"overlap {a} {b}")
        g = geo[a]
        if g["x"] < 0 or g["y"] < 0 or g["x"] + g["w"] > canvas_w or g["y"] + g["h"] > canvas_h:
            problems.append(f"{a} outside canvas")
    rects = []
    for k, (e, pts) in enumerate(zip(spec["edges"], routes)):
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 0.5 and abs(a[1] - b[1]) > 0.5:
                problems.append(f"edge {k} {e['s']}->{e['d']} has a diagonal segment {a} {b}")
            for key, g in geo.items():
                if key not in (e["s"], e["d"]) and seg_hits(a, b, g):
                    problems.append(f"edge {k} {e['s']}->{e['d']} runs through {key}")
        if "label" in e:
            lx, ly, an = label_pos(e, pts)
            r = label_rect(e, lx, ly, an)
            for key, g in geo.items():
                if rects_overlap(r, g, pad=0):
                    problems.append(f"label {e['label']!r} of edge {k} overlaps box {key}")
            for other_k, o in rects:
                if rects_overlap(r, o, pad=0):
                    problems.append(f"label {e['label']!r} of edge {k} overlaps the label of edge {other_k}")
            rects.append((k, r))
    problems += text_overflow_problems(spec["boxes"], geo)
    problems += circle_label_problems(spec, geo, nested)
    return problems


def tag_svg(b, x_right, y_top):
    parts, x = [], x_right
    for t in b.get("tags", []):
        w = {"new": 36, "upstream": 64, "planned": 60}[t]
        x -= w
        parts.append(f'<g class="tag {t}"><rect x="{x:.1f}" y="{y_top - 13:.1f}" width="{w - 3}" height="16" rx="3"/>'
                     f'<text x="{x + (w - 3) / 2:.1f}" y="{y_top - 1:.1f}" text-anchor="middle">@@{t}@@</text></g>')
    return "".join(parts)


def draw(spec, geo, routes, uid, lab, nested):
    cw, ch = spec["canvas"]
    boxes = spec["boxes"]
    o = []
    cls = "uml nested" if nested else "uml"
    ident = "" if nested else ' id="diagram"'
    size = "" if nested else f'width="{cw}" height="{ch}" '
    o.append(f'<svg{ident} class="{cls}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cw} {ch}" {size}role="img">')
    o.append(f'<defs><marker id="arrow-{uid}" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse"><path class="arrowhead" d="M0,0 L10,5 L0,10 z"/></marker></defs>')
    for band in spec.get("bands", []):
        o.append(f'<g class="band"><rect x="{band["x"]}" y="{band["y"]}" width="{band["w"]}" height="{band["h"]}" rx="8"/>'
                 f'<text x="{band["x"] + 12}" y="{band["y"] + 20}">{esc(band["title"])}</text></g>')
    for k, (e, pts) in enumerate(zip(spec["edges"], routes)):
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        style = e.get("style", "flow")
        marker = "" if style == "note" else f' marker-end="url(#arrow-{uid})"'
        o.append(f'<path class="edge {style}" data-k="{k}" d="{d}"{marker}/>')
    for k, (e, pts) in enumerate(zip(spec["edges"], routes)):
        if "label" not in e:
            continue
        lx, ly, an = label_pos(e, pts)
        r = label_rect(e, lx, ly, an)
        o.append(f'<g class="elabel" data-k="{k}"><rect x="{r["x"]:.1f}" y="{r["y"]:.1f}" width="{r["w"]:.1f}" height="16" rx="3"/>'
                 f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{an}">{esc(e["label"])}</text></g>')
    for key, b in boxes.items():
        g, kind = geo[key], b["kind"]
        x, y, w, h = g["x"], g["y"], g["w"], g["h"]
        cx, cy = x + w / 2, y + h / 2
        marked = key in spec.get("highlight", [])
        classes = ["node", kind] + [t for t in b.get("tags", [])] + (["marked"] if marked else [])
        p = [f'<g class="{" ".join(classes)}" data-id="{esc(key)}">']
        if kind in RECT_KINDS:
            if "new" in b.get("tags", []) or marked:
                p.append(f'<rect class="newring" x="{x - 5}" y="{y - 5}" width="{w + 10}" height="{h + 10}" rx="{18 if kind == "action" else 3}"/>')
            if kind == "action":
                p.append(f'<rect class="shape" x="{x}" y="{y}" width="{w}" height="{h}" rx="14"/>')
                p.append(f'<text class="t-title" x="{cx}" y="{y + 25}" text-anchor="middle">{esc(b["name"])}</text>')
                for i, line in enumerate(b.get("lines", [])):
                    p.append(f'<text class="t-body" x="{cx}" y="{y + 41 + 15 * i}" text-anchor="middle">{line}</text>')
            elif kind == "object":
                p.append(f'<rect class="shape" x="{x}" y="{y}" width="{w}" height="{h}"/>')
                p.append(f'<text class="t-title" x="{cx}" y="{y + 18}" text-anchor="middle">{esc(b["name"])} : {esc(b["type"])}</text>')
                p.append(f'<line class="compart" x1="{x}" y1="{y + 26}" x2="{x + w}" y2="{y + 26}"/>')
                for i, line in enumerate(b.get("lines", [])):
                    p.append(f'<text class="t-body" x="{x + 9}" y="{y + 26 + 15 * (i + 1) - 1}">{line}</text>')
            elif kind == "datastore":
                names = b["name"] if isinstance(b["name"], list) else [b["name"]]
                p.append(f'<rect class="shape" x="{x}" y="{y}" width="{w}" height="{h}"/>')
                p.append(f'<text class="t-stereo" x="{cx}" y="{y + 14}" text-anchor="middle">«datastore»</text>')
                for i, line in enumerate(names):
                    p.append(f'<text class="t-mono" x="{cx}" y="{y + 15 + 15 * (i + 1)}" text-anchor="middle">{esc(line)}</text>')
                base = y + 15 + 15 * len(names)
                for i, line in enumerate(b.get("lines", [])):
                    p.append(f'<text class="t-body" x="{cx}" y="{base + 15 * (i + 1)}" text-anchor="middle">{line}</text>')
            else:
                fold = 12
                p.append(f'<path class="shape" d="M{x},{y} L{x + w - fold},{y} L{x + w},{y + fold} L{x + w},{y + h} L{x},{y + h} z"/>')
                p.append(f'<path class="fold" d="M{x + w - fold},{y} L{x + w - fold},{y + fold} L{x + w},{y + fold}"/>')
                for i, line in enumerate(b.get("lines", [])):
                    p.append(f'<text class="t-body" x="{x + 8}" y="{y + 10 + 15 * (i + 1) - 2}">{line}</text>')
            if not nested:
                p.append(f'<text class="t-id" x="{x + 2}" y="{y - 9}">{esc(key)}</text>')
            p.append(tag_svg(b, x + w + 2, y))
        elif kind == "decision":
            if "new" in b.get("tags", []) or marked:
                p.append(f'<polygon class="newring" points="{cx},{y - 8} {x + w + 12},{cy} {cx},{y + h + 8} {x - 12},{cy}"/>')
            p.append(f'<polygon class="shape" points="{cx},{y} {x + w},{cy} {cx},{y + h} {x},{cy}"/>')
            lines = b["lines"]
            top = cy - (len(lines) - 1) * 7.5 + 4
            for i, line in enumerate(lines):
                p.append(f'<text class="t-dec" x="{cx}" y="{top + 15 * i}" text-anchor="middle">{line}</text>')
            if not nested:
                p.append(f'<text class="t-id" x="{x + w * 0.18}" y="{y + 10}" text-anchor="end">{esc(key)}</text>')
            p.append(tag_svg(b, x + w, y + 4))
        elif kind in CIRCLE_KINDS:
            if kind == "start":
                p.append(f'<circle class="shape solid" cx="{cx}" cy="{cy}" r="{R}"/>')
                if b.get("lines"):
                    p.append(f'<text class="t-body bold" x="{cx + 18}" y="{cy + 4}">{b["lines"][0]}</text>')
            elif kind == "final":
                d = R * 0.7
                p.append(f'<circle class="shape hollow" cx="{cx}" cy="{cy}" r="{R}"/>')
                p.append(f'<path class="cross" d="M{cx - d},{cy - d} L{cx + d},{cy + d} M{cx + d},{cy - d} L{cx - d},{cy + d}"/>')
                p.append(f'<text class="t-body" x="{cx + 16}" y="{cy + 4}">{esc(b["name"])}</text>')
            else:
                p.append(f'<circle class="shape hollow" cx="{cx}" cy="{cy}" r="{R}"/>')
                p.append(f'<text class="t-title" x="{cx}" y="{cy + 5}" text-anchor="middle">{esc(b["label"])}</text>')
            if not nested:
                p.append(f'<text class="t-id" x="{cx - 4}" y="{cy - R - 4}" text-anchor="middle">{esc(key)}</text>')
        else:
            p.append(f'<rect class="shape solid" x="{x}" y="{y}" width="{w}" height="{h}"/>')
            if not nested:
                p.append(f'<text class="t-id" x="{x - 4}" y="{y + 7}" text-anchor="end">{esc(key)}</text>')
        p.append("</g>")
        o.append("".join(p))
    o.append("</svg>")
    svg = "".join(o)
    return re.sub(r"@@(\w+)@@", lambda m: esc(lab["tag_" + m.group(1)]), svg)


def build_one(spec, uid, lab, nested=False):
    for k in ("canvas", "boxes", "layout", "edges"):
        if k not in spec:
            raise ValueError(f"diagram spec {uid}: missing {k!r}")
    geo = geometry_of(spec["boxes"], spec["layout"], spec["canvas"])
    for h in spec.get("highlight", []):
        if h not in spec["boxes"]:
            raise ValueError(f"diagram {uid}: highlight names unknown box {h!r}")
    routes = []
    for k, e in enumerate(spec["edges"]):
        for end in (e["s"], e["d"]):
            if end not in spec["boxes"]:
                raise ValueError(f"{uid}: edge {k} has unknown box {end}")
        routes.append(route(e, geo))
    problems = check_layout(spec, geo, routes, nested)
    if problems:
        raise ValueError(f"Layout problems in diagram {uid}:\n" + "\n".join(problems))
    return draw(spec, geo, routes, uid, lab, nested)


def check_details(boxes, nested_names):
    for key, b in boxes.items():
        for line in b.get("lines", []):
            check_inline(f"{key}.lines", line)
        count = 0
        for item in b.get("detail", []):
            if isinstance(item, str):
                check_inline(f"{key}.detail", item)
                count += 1
            elif isinstance(item, dict) and len(item) == 1:
                kind, value = next(iter(item.items()))
                if kind == "eq":
                    for line in value:
                        check_inline(f"{key}.detail.eq", line)
                    count += len(value)
                elif kind in ("ex", "lead"):
                    check_inline(f"{key}.detail.{kind}", value)
                    count += 1
                elif kind == "svg":
                    if value not in nested_names:
                        raise ValueError(f"{key}: unknown nested diagram {value!r}")
                else:
                    raise ValueError(f"{key}: unknown detail item {item}")
            else:
                raise ValueError(f"{key}: bad detail item {item!r}")
        if count > MAX_DETAIL_LINES:
            raise ValueError(f"{key}: {count} detail lines, at most {MAX_DETAIL_LINES}")


def legend_html(spec, lab):
    def icon(inner, w=46, h=26):
        return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true">{inner}</svg>'
    items = {
        "action": icon('<rect class="shape" x="2" y="3" width="42" height="20" rx="8"/>'),
        "object": icon('<rect class="shape" x="2" y="3" width="42" height="20"/><line class="compart" x1="2" y1="10" x2="44" y2="10"/>'),
        "datastore": icon('<rect class="shape" x="2" y="3" width="42" height="20"/><text class="t-stereo" x="23" y="16" text-anchor="middle" style="font-size:8px">«ds»</text>'),
        "decision": icon('<polygon class="shape" points="23,2 44,13 23,24 2,13"/>'),
        "fork": icon('<rect class="shape solid" x="3" y="10" width="40" height="6"/>'),
        "start": icon('<circle class="shape solid" cx="23" cy="13" r="9"/>'),
        "final": icon('<circle class="shape hollow" cx="23" cy="13" r="9"/><path class="cross" d="M17,7 L29,19 M29,7 L17,19"/>'),
        "connector": icon('<circle class="shape hollow" cx="23" cy="13" r="9"/><text class="t-title" x="23" y="17" text-anchor="middle">a</text>'),
        "note": icon('<path class="shape" d="M2,3 L36,3 L44,11 L44,23 L2,23 z"/>'),
    }
    used = {b["kind"] for b in spec["boxes"].values()}
    used = {"fork" if k == "join" else k for k in used}
    tags = {t for b in spec["boxes"].values() for t in b.get("tags", [])}
    rows = [(items[k], lab["legend_" + k]) for k in items if k in used]
    rows.append((icon('<line class="edge" x1="2" y1="13" x2="40" y2="13"/><path class="arrowhead" d="M36,9 L44,13 L36,17 z"/>'), lab["legend_flow"]))
    if spec.get("highlight"):
        rows.append((icon('<rect class="shape" x="4" y="5" width="38" height="16" rx="6"/><rect class="newring" x="1" y="2" width="44" height="22" rx="9"/>'), lab["legend_highlight"]))
    if "new" in tags:
        rows.append((icon('<rect class="shape" x="4" y="5" width="38" height="16" rx="6"/><rect class="newring" x="1" y="2" width="44" height="22" rx="9"/>'), lab["legend_new"]))
    if "upstream" in tags:
        rows.append((icon('<g class="upstream"><rect class="shape" x="2" y="3" width="42" height="20" rx="8"/></g>'), lab["legend_upstream"]))
    if "planned" in tags:
        rows.append((icon('<g class="planned"><rect class="shape" x="2" y="3" width="42" height="20" rx="8"/></g>'), lab["legend_planned"]))
    return '<div class="legend">' + "".join(f'<div class="item">{i}<span>{esc(t)}</span></div>' for i, t in rows) + "</div>"


def build(spec, uid, lab):
    """spec is already localised. Returns dict(svg, boxes, edges, nested, legend_html)."""
    nested_specs = spec.get("nested", {})
    check_details(spec["boxes"], set(nested_specs))
    nested = {name: build_one(ns, f"{uid}-{name}", lab, nested=True) for name, ns in nested_specs.items()}
    svg = build_one(spec, uid, lab)
    return dict(svg=svg, boxes=spec["boxes"], edges=spec["edges"], nested=nested, legend_html=legend_html(spec, lab))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spec", type=Path, help="diagram spec (YAML or JSON); a content file works too (its 'diagram' key is used)")
    p.add_argument("--out", type=Path, help="standalone SVG to write")
    p.add_argument("--lang", default="en")
    p.add_argument("--check-only", action="store_true")
    a = p.parse_args()
    from rr_content import collapse, load_yaml
    raw = json.loads(a.spec.read_text(encoding="utf8")) if a.spec.suffix == ".json" else load_yaml(a.spec)
    spec = collapse(raw.get("diagram", raw), a.lang)
    lab = labels(a.lang)
    res = build(spec, "d", lab)
    print(f"OK: {len(spec['boxes'])} boxes, {len(spec['edges'])} edges, {len(res['nested'])} nested diagrams, geometry checks passed")
    if a.check_only:
        return
    if not a.out:
        raise ValueError("give --out or --check-only")
    css = (Path(__file__).resolve().parent.parent / "assets" / "uml.css").read_text(encoding="utf8")
    svg = res["svg"].replace(">", f"><style>{css}</style>", 1)
    a.out.write_text(svg, encoding="utf8")
    print(a.out.resolve(), a.out.stat().st_size, "bytes")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
