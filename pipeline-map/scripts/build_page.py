"""Build the one-file offline drill-down page from a pipeline.json (schema 2).

    python build_page.py <pipeline.json> --out <pipeline_map.html>

Every parent node becomes one UML activity diagram (layout_uml.py -> result-report's uml_build, which fails the build
on overlaps, edges through boxes, label collisions, text overflow). The page embeds the data as JSON, all level
SVGs, a card list for narrow screens (under 700 px) and the numbered hand-over list; no network, no emoji, light and
dark. The HTML is written only by this script (never create or edit .html by hand). Templates: templates/page/.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

from pm_common import BADGE_LABEL, BADGE_MARK, RESULT_REPORT_SCRIPTS, STRUCTURAL_KINDS, add_result_report_path, is_parent

add_result_report_path()
import uml_build as U  # noqa: E402
from rr_lang import labels  # noqa: E402

import layout_uml  # noqa: E402

TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "page"
KIND_LABEL = {"action": "Action", "object": "Object", "datastore": "Data store", "decision": "Decision"}
STRUCT_LABEL = {"start": "Start", "final": "End", "fork": "Fork", "join": "Join", "note": "Note"}


def esc(s):
    return html.escape(str(s), quote=True)


def order_levels(nodes, root):
    out, queue = [], [root]
    while queue:
        n = queue.pop(0)
        if is_parent(nodes[n]):
            out.append(n)
            queue += [c for c in nodes[n]["children"] if c in nodes]
    return out


def node_name(nodes, k):
    n = nodes[k]
    return n["title"] if n["kind"] not in STRUCTURAL_KINDS or n.get("title") else STRUCT_LABEL.get(n["kind"], n["kind"])


def decorate(svg, res, nodes, level):
    """Strip the standalone attributes and add overlays (badge circle, square check tag), classes and keyboard access."""
    svg = re.sub(r'^<svg id="diagram" class="uml" xmlns="[^"]*"', f'<svg class="uml" data-level="{esc(level)}"', svg)
    # inline <b>/<i> inside SVG <text> break out of the SVG in an HTML document: use tspans
    for a, b in (("<b>", '<tspan font-weight="700">'), ("</b>", "</tspan>"), ("<i>", '<tspan font-style="italic">'), ("</i>", "</tspan>")):
        svg = svg.replace(a, b)
    w = res["spec"]["canvas"][0]
    svg = svg.replace(f'data-level="{esc(level)}"', f'data-level="{esc(level)}" style="max-width:{w}px"', 1)
    for k in res["spec"]["boxes"]:
        n = nodes[k]
        extra = ["fixed"] if n["kind"] in STRUCTURAL_KINDS else (["parent"] if is_parent(n) else [])
        tag = re.compile(r'<g class="(node [^"]*)" data-id="' + re.escape(k) + '">')
        m = tag.search(svg)
        if not m:
            raise ValueError(f"node group for {k} not found in the SVG of level {level}")
        attrs = ""
        inner = ""
        if n["kind"] not in STRUCTURAL_KINDS:
            what = "opens its level" if is_parent(n) else "shows its details"
            lab = f"{n['title']}: {n['oneLine']} ({what})"
            attrs = f' tabindex="0" role="button" aria-label="{esc(lab)}"'
            inner = f"<title>{esc(lab)}</title>"
        elif n["kind"] == "note":
            inner = f"<title>{esc(n['oneLine'])}</title>"
        new = f'<g class="{(m.group(1) + " " + " ".join(extra)).strip()}" data-id="{k}"{attrs}>{inner}'
        svg = svg[:m.start()] + new + svg[m.end():]
        dec = res["decor"].get(k)
        if dec:
            ov = ""
            if "badge" in dec:
                cx, cy, r = dec["badge"]
                ov += (f'<g class="ov badge b-{n["badge"]}"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}"/>'
                       f'<text x="{cx:.1f}" y="{cy + 4:.1f}">{esc(BADGE_MARK[n["badge"]])}</text></g>')
            if "check" in dec:
                x, y, tw, th = dec["check"]
                ck = n["check"]
                q = 14 if n["checkUnsure"] else 0
                main_w = tw - q
                if ck == "claude":
                    ov += (f'<g class="ov ctag"><rect class="fill" x="{x:.1f}" y="{y:.1f}" width="{main_w}" height="{th}"/>'
                           f'<text class="on" x="{x + main_w / 2:.1f}" y="{y + 12.5:.1f}">Claude</text>')
                elif ck == "script":
                    ov += (f'<g class="ov ctag"><rect x="{x:.1f}" y="{y:.1f}" width="{main_w}" height="{th}"/>'
                           f'<text class="off" x="{x + main_w / 2:.1f}" y="{y + 12.5:.1f}">Script</text>')
                else:
                    hw = main_w / 2
                    ov += (f'<g class="ov ctag"><rect x="{x:.1f}" y="{y:.1f}" width="{hw}" height="{th}"/>'
                           f'<rect class="fill" x="{x + hw:.1f}" y="{y:.1f}" width="{hw}" height="{th}"/>'
                           f'<text class="off" x="{x + hw / 2:.1f}" y="{y + 12.5:.1f}">Script +</text>'
                           f'<text class="on" x="{x + hw * 1.5:.1f}" y="{y + 12.5:.1f}">Claude</text>')
                if q:
                    ov += (f'<rect x="{x + main_w:.1f}" y="{y:.1f}" width="{q}" height="{th}"/>'
                           f'<text class="off" x="{x + main_w + q / 2:.1f}" y="{y + 12.5:.1f}">?</text>')
                ov += "</g>"
            pos = svg.index(f'data-id="{k}"')
            end = svg.index("</g>", pos)
            svg = svg[:end] + ov + svg[end:]
    return svg


def check_tag_html(n):
    ck = n.get("check", "none")
    if ck == "none":
        return ""
    unsure = "<span>?</span>" if n.get("checkUnsure") else ""
    if ck == "claude":
        return f'<span class="ctagh ctagh-claude"><span>Claude</span>{unsure}</span>'
    if ck == "mixed":
        return f'<span class="ctagh ctagh-mixed"><span class="l">Script +</span><span class="r">Claude</span>{unsure}</span>'
    return f'<span class="ctagh ctagh-script"><span>Script</span>{unsure}</span>'


def cards_html(pid, nodes, hl=()):
    items = []
    for k in nodes[pid]["children"]:
        n = nodes[k]
        if n["kind"] in STRUCTURAL_KINDS:
            txt = n.get("oneLine") if n["kind"] == "note" else {"start": "Start of the flow.", "final": "End of this path.",
                                                              "fork": "Fork: the branches that follow run in parallel.",
                                                              "join": "Join: waits for all branches before it."}[n["kind"]]
            items.append(f'<li class="plain" data-id="{esc(k)}">{esc(txt)}</li>')
            continue
        row = (f'<span class="row1"><span class="kl">{esc(KIND_LABEL[n["kind"]])}</span>{check_tag_html(n)}</span>'
               f'<span class="bt">{esc(n["title"])}</span><span class="bo">{esc(n["oneLine"])}</span>')
        if n["badge"] != "none":
            row += (f'<span class="brow"><span class="badge badge-{n["badge"]}">{esc(BADGE_MARK[n["badge"]])}</span>'
                    f'<span class="bword">{esc(BADGE_LABEL[n["badge"]])}</span></span><span class="bnote">{esc(n["badgeNote"])}</span>')
        if is_parent(n):
            row += f'<span class="bopen">Opens {len(n["children"])} steps</span>'
        ring = ' rrhl' if k in hl else ""
        items.append(f'<li><button type="button" class="card k-{n["kind"]}{ring}" data-id="{esc(k)}">{row}</button></li>')
    return '<ul class="cards">' + "".join(items) + "</ul>"


def hand_html(pid, nodes):
    p = nodes[pid]
    lis = []
    for e in p["edges"]:
        a, b = node_name(nodes, e["from"]), node_name(nodes, e["to"])
        txt = ((f"[{e['guard']}] " if e.get("guard") else "") + (e.get("label") or "")).strip()
        fb = ' <span class="fbk">(feedback: loops back)</span>' if e.get("feedback") else ""
        lis.append(f"<li><strong>{esc(a)}</strong> to <strong>{esc(b)}</strong>{(': ' + esc(txt)) if txt else ''}{fb}</li>")
    notes = [f'<p class="small muted">Note on {esc(node_name(nodes, nodes[k]["attach"]))}: {esc(nodes[k]["oneLine"])}</p>'
             for k in p["children"] if nodes[k]["kind"] == "note"]
    if not lis and not notes:
        return ""
    head = '<h3>What each arrow passes on</h3><ol>' + "".join(lis) + "</ol>" if lis else ""
    return f'<section class="hand" aria-label="What each arrow passes on">{head}{"".join(notes)}</section>'


def legend_for(levels, nodes, highlighted=False):
    kinds = {nodes[k]["kind"] for pid in levels for k in nodes[pid]["children"]}
    spec = {"boxes": {f"k_{k}": {"kind": k} for k in sorted(kinds)}, "highlight": ["k_action"] if highlighted else []}
    lab = labels("en")
    out = U.legend_html(spec, lab)
    extra = []
    if any(e.get("feedback") for pid in levels for e in nodes[pid]["edges"]):
        extra.append('<div class="item"><svg width="46" height="26" viewBox="0 0 46 26" aria-hidden="true">'
                     '<line class="edge feedback" x1="2" y1="13" x2="38" y2="13" style="stroke-dasharray:8 4"/>'
                     '<path class="arrowhead" d="M36,9 L44,13 L36,17 z"/></svg><span>Dashed arrow: feedback, the flow loops back</span></div>')
    extra.append('<div class="item"><svg width="46" height="26" viewBox="0 0 46 26" aria-hidden="true">'
                 '<rect class="shape" x="2" y="3" width="42" height="20" rx="8" style="stroke-width:2.8"/></svg>'
                 '<span>Thick outline and "opens N steps": click to open the level below</span></div>')
    return out[:-len("</div>")] + "".join(extra) + "</div>"


def ring_ids(nodes, root, highlight):
    """Node ids that get the dashed ring: the highlighted steps and every parent that contains one (so the ring leads the
    reader down to the step the host report is about). Raises on an unknown, root or structural id."""
    parent = {c: p for p, n in nodes.items() for c in n.get("children", [])}
    ring = set()
    for h in highlight:
        if h not in nodes or h == root or nodes[h]["kind"] in STRUCTURAL_KINDS:
            raise ValueError(f"highlight {h!r} is not a content node of the map (not found, the root, or a structural node)")
        while h and h != root:
            ring.add(h)
            h = parent.get(h)
    return ring


def build(data, embed=None):
    """-> (page html, per-level stats). embed = {"id": str, "highlight": [node ids]} makes the variant that result-report
    puts into an iframe (data-embed, header trimmed, host messaging in embed.js, dashed ring on the highlighted steps)."""
    nodes, root, meta = data["nodes"], data["root"], data["meta"]
    lab = labels("en")
    levels = order_levels(nodes, root)
    ring = ring_ids(nodes, root, embed.get("highlight", [])) if embed else set()
    sections, stats = [], []
    for i, pid in enumerate(levels):
        here = [k for k in nodes[pid]["children"] if k in ring]
        res = layout_uml.build_level(pid, nodes, f"L{i}", lab, highlight=here)
        svg = decorate(res["svg"], res, nodes, pid)
        sections.append(f'<section class="level" data-level="{esc(pid)}" hidden>'
                        f'<div class="svgwrap">{svg}</div>{cards_html(pid, nodes, here)}{hand_html(pid, nodes)}</section>')
        stats.append((pid, len(res["spec"]["boxes"]), len(res["spec"]["edges"]), res["spec"]["canvas"]))
    css = (RESULT_REPORT_SCRIPTS.parent / "assets" / "uml.css").read_text(encoding="utf8") + "\n" + (TEMPLATES / "page.css").read_text(encoding="utf8")
    js = (TEMPLATES / "page.js").read_text(encoding="utf8")
    attr, extra = "", ""
    if embed:
        css += chr(10) + (TEMPLATES / "embed.css").read_text(encoding="utf8")
        js += chr(10) + (TEMPLATES / "embed.js").read_text(encoding="utf8")
        attr = " data-embed"
        extra = f'<script type="application/json" id="pipeline-embed">{json.dumps({"id": embed["id"]})}</script>'
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = (TEMPLATES / "page.tmpl").read_text(encoding="utf8")
    for key, val in (("__TITLE__", esc(meta["title"])), ("__CSS__", css), ("__LEGEND__", legend_for(levels, nodes, bool(ring))),
                     ("__HTMLATTR__", attr), ("__EMBED__", extra),
                     ("__LEVELS__", "\n".join(sections)), ("__DATA__", payload), ("__JS__", js)):
        if key not in page:
            raise ValueError(f"template placeholder {key} missing")
        page = page.replace(key, val)
    return page, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path, help="pipeline.json")
    ap.add_argument("--out", type=Path, required=True, help="page to write (one .html file)")
    a = ap.parse_args()
    data = json.loads(a.path.read_text(encoding="utf-8"))
    if data.get("meta", {}).get("schema") != 2:
        raise ValueError("pipeline.json is not schema 2 (run migrate_v1.py)")
    page, stats = build(data)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(page, encoding="utf-8")
    for pid, nb, ne, cv in stats:
        print(f"  level {pid}: {nb} boxes, {ne} edges, canvas {cv[0]}x{cv[1]}")
    print(f"wrote {a.out.resolve()} ({a.out.stat().st_size} bytes, {len(stats)} levels)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
