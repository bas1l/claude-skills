"""Build the interactive HTML page from a content file: one offline file (inline CSS, JS, images, data).

    python build_page.py content.yaml --lang en --out <abs>/report.html [--row-cap 300] [--skip-premises]

VISUAL-FIRST: every unit (premise, question, pipeline, stage, result, conjecture) is a figure with a caption of at most
200 characters; the long text sits in collapsed "Details". Sections: Background (definitions, fixed decisions, derived
properties with proven/plausible), The question, How the data is processed (the pipeline map in an iframe, or the deprecated UML diagram), Explore
the data (a figure per stage, then the tables of input, every stage, final outcome), Results (each with a worked
example and a source file), Conjectures. Fails fast on any content, premise, loader, token, budget, figure-layout,
diagram-geometry or banned-wording problem. The page is written by this script, never by the Write tool.
"""
import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

import rr_map
import rr_visuals
import uml_build
from rr_content import Content, snapshot
from rr_lang import labels

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def esc(s):
    return html.escape(str(s), quote=True)


def src_text(src):
    k = src["kind"]
    if k == "file":
        return src["path"]
    if k == "config":
        return f"{src['path']} : {src['key']} = {src['expect']}"
    return f"commit {str(src['sha'])[:10]}"


def chip(kind, lab):
    glyph = {"proven": "✓", "measured": "#", "plausible": "~", "conjecture": "?"}[kind]
    return f'<span class="chip {kind}">{glyph} {esc(lab[kind])}</span>'


def fig_html(vid, vis, c, lab, cap, unit, uid, extra_attr=""):
    """The visual of one unit: image, real/made tag, caption (budgeted by build and html_check). The image is the main element."""
    spec = c["visuals"][vid]
    path = vis.get(vid)
    mime = "image/svg+xml" if path.suffix.lower() == ".svg" else "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    tagk = "real" if spec["real"] else "made"
    return (f'<figure class="vis" data-unit="{unit}" data-uid="{esc(uid)}"{extra_attr}><img src="data:{mime};base64,{b64}" alt="{esc(spec["alt"])}">'
            f'<figcaption><span class="tag {tagk}">{esc(lab[tagk])}</span> <span class="cap">{esc(cap)}</span></figcaption></figure>')


def vis_origin(vid, c, lab):
    spec = c["visuals"][vid]
    return f'<div class="meta">{esc(lab["figure_origin"])}: {esc(spec["origin"])}. {esc(spec["alt"])}</div>'


def premise_item(it, lab, vis, c, kind_chip=None):
    head = f'<span class="pid">{esc(it["id"])}</span>'
    if "term" in it:
        head += f'<b>{esc(it["term"])}</b>'
    if kind_chip:
        head += chip(kind_chip, lab)
    meta = f'{esc(lab["date"])} {esc(it["date"])} · {esc(lab["source"])}: <span class="src">{esc(src_text(it["source"]))}</span>'
    if "basis" in it:
        meta += f' · {esc(lab["basis"])}: {esc(it["basis"])}'
    cls = "item premise" + (" derived" if kind_chip else "")
    return (f'<article class="{cls}" id="{esc(it["id"])}"><div class="head">{head}</div>'
            f'{fig_html(it["visual"], vis, c, lab, it["caption"], "premise", it["id"])}'
            f'<details class="more"><summary>{esc(lab["details"])}</summary><div>{esc(it["text"])}</div>{vis_origin(it["visual"], c, lab)}<div class="meta">{meta}</div></details></article>')


def build_body(c, lab, tables, checked_note, vis, pmap=None):
    p = c["premises"]
    o = []
    o.append(f'<header><h1>{esc(c["meta"]["title"])}</h1><p class="sub">{esc(c["meta"]["date"])} · {esc(checked_note)}</p></header>')
    nav = [("background", lab["background"]), ("question", lab["question"]), ("pipeline", lab["pipeline"]), ("explorer", lab["explorer"]), ("results", lab["results"])]
    if c.get("conjectures"):
        nav.append(("conjectures", lab["conjectures"]))
    o.append("<nav>" + "".join(f'<a href="#{i}">{esc(t)}</a>' for i, t in nav) + "</nav><main>")
    o.append(f'<section id="background"><h2>{esc(lab["background"])}</h2>')
    o.append(f'<h3 id="definitions">{esc(lab["definitions"])}</h3>' + "".join(premise_item(i, lab, vis, c) for i in p["definitions"]))
    o.append(f'<h3 id="fixed_decisions">{esc(lab["fixed_decisions"])}</h3>' + "".join(premise_item(i, lab, vis, c) for i in p["fixed_decisions"]))
    o.append(f'<h3 id="derived">{esc(lab["derived"])}</h3>' + "".join(premise_item(i, lab, vis, c, i["status"]) for i in p["derived"]))
    o.append("</section>")
    q = c["question"]
    o.append(f'<section id="question"><h2>{esc(lab["question"])}</h2>{fig_html(q["visual"], vis, c, lab, q["caption"], "question", "question")}'
             f'<details class="more"><summary>{esc(lab["details"])}</summary><p class="question">{esc(q["text"])}</p>{vis_origin(q["visual"], c, lab)}</details></section>')
    diagram = None
    pl = c["pipeline"]
    if pmap:
        # the pipeline map (pipeline-map skill) in an iframe: its own ids, CSS and JS cannot clash with this page
        o.append(f'<section id="pipeline"><h2>{esc(lab["pipeline"])}</h2><p class="sub">{esc(lab["map_help"])}</p>'
                 f'<figure class="vis" data-unit="pipeline" data-uid="pipeline">{rr_map.iframe_html(pmap, lab)}'
                 f'<figcaption><span class="cap">{esc(pl["caption"])}</span></figcaption></figure></section>')
    elif c.get("diagram"):
        diagram = uml_build.build(c["diagram"], "d", lab)
        o.append(f'<section id="pipeline"><h2>{esc(lab["pipeline"])}</h2><p class="sub">{esc(lab["diagram_help"])}</p>{diagram["legend_html"]}'
                 f'<figure class="vis" data-unit="pipeline" data-uid="pipeline"><div id="wrap">{diagram["svg"]}</div>'
                 f'<figcaption><span class="cap">{esc(pl["caption"])}</span></figcaption></figure></section>')
    else:
        o.append(f'<section id="pipeline"><h2>{esc(lab["pipeline"])}</h2>{fig_html(pl["visual"], vis, c, lab, pl["caption"], "pipeline", "pipeline")}</section>')
    o.append(f'<section id="explorer"><h2>{esc(lab["explorer"])}</h2><div class="controls"><label>{esc(lab["pick_stage"])} <select id="stagepick"></select></label></div>'
             '<div id="stagefigs">')
    for k, s in enumerate(c["stages"]):
        o.append(fig_html(s["visual"], vis, c, lab, s["caption"], "stage", s["id"], f' data-stage="{esc(s["id"])}"' + ("" if k == 0 else " hidden")))
    o.append('</div><div id="stagebox"></div></section>')
    o.append(f'<section id="results"><h2>{esc(lab["results"])}</h2>')
    for r in c["results"]:
        ex = r["example"]
        tagk = "real" if ex["real"] else "made"
        o.append(f'<article class="item result" id="{esc(r["id"])}"><div class="head"><span class="pid">{esc(r["id"])}</span>{chip(r["status"], lab)}</div>'
                 f'{fig_html(r["visual"], vis, c, lab, r["claim"], "result", r["id"])}'
                 f'<details class="example"><summary>{esc(lab["worked_example"])} <span class="tag {tagk}">{esc(lab[tagk])}</span></summary><div>{esc(ex["text"])}</div></details>'
                 f'<details class="more"><summary>{esc(lab["details"])}</summary>{vis_origin(r["visual"], c, lab)}</details>'
                 f'<div class="meta">{esc(lab["source"])}: <span class="src">{esc(r["source_file"])}</span></div></article>')
    o.append("</section>")
    if c.get("conjectures"):
        o.append(f'<section id="conjectures"><h2>{esc(lab["conjectures"])}</h2>')
        for k in c["conjectures"]:
            o.append(f'<article class="item conjecture" id="{esc(k["id"])}"><div class="head"><span class="pid">{esc(k["id"])}</span>{chip("conjecture", lab)}</div>'
                     f'{fig_html(k["visual"], vis, c, lab, k["text"], "conjecture", k["id"])}'
                     f'<details class="more"><summary>{esc(lab["why_unproven"])}</summary><div>{esc(k["why_unproven"])}</div>{vis_origin(k["visual"], c, lab)}</details></article>')
        o.append("</section>")
    o.append("</main>")
    o.append('<aside id="panel" aria-live="polite"></aside>')
    return "".join(o), diagram


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("content", type=Path)
    ap.add_argument("--lang", required=True)
    ap.add_argument("--out", required=True, type=Path, help="absolute path of the HTML file to write")
    ap.add_argument("--row-cap", type=int, default=300, help="max rows embedded per stage in the explorer (evenly spaced sample); default 300")
    ap.add_argument("--skip-premises", action="store_true", help="draft only: skip the premise check; the page then says so")
    a = ap.parse_args()
    if not a.out.is_absolute():
        raise ValueError("--out must be an absolute path")
    cont = Content(a.content)
    if a.skip_premises:
        checked = "DRAFT: premises NOT checked against the code"
    else:
        notes = cont.check_premises()
        head = cont.head() if any(i["source"]["kind"] == "commit" for cat in cont.raw["premises"].values() for i in cat) else None
        checked = f'{labels(a.lang)["checked"]} {__import__("datetime").date.today().isoformat()}' + (f" (HEAD {head})" if head else "") + f": {len(notes)} premises"
    lab = labels(a.lang)
    c = cont.localized(a.lang)
    tables = cont.load_tables()
    vis = rr_visuals.Visuals(cont, a.out.parent / "_visuals" / a.lang)
    body, diagram = build_body(c, lab, tables, checked, vis, cont.map)

    stages, order = {}, []
    for s in c["stages"]:
        snap = snapshot(tables[s["id"]], a.row_cap)
        nin = [snapshot(tables[i], 1)["n"] for i in s.get("inputs", [])]
        ndrop = nin[0] - snap["n"] if len(nin) == 1 and nin[0] >= snap["n"] else None
        stages[s["id"]] = dict(title=s["title"], purpose=s["purpose"], origin=s["origin"], real=s["real"], final=bool(s.get("final")),
                               inputs=s.get("inputs", []), drops=s.get("drops", ""), ndrop=ndrop, **snap)
        order.append(s["id"])
    data = dict(STAGES=stages, STAGE_ORDER=order, LAB=lab,
                BOXES=diagram["boxes"] if diagram else {}, EDGES=diagram["edges"] if diagram else [], NESTED=diagram["nested"] if diagram else {})
    data_json = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    css = (ASSETS / "page.css").read_text(encoding="utf8") + "\n" + (ASSETS / "uml.css").read_text(encoding="utf8")
    js = (ASSETS / "page.js").read_text(encoding="utf8")
    if "</script" in js:
        raise ValueError("page.js contains </script")
    tpl = (ASSETS / "page.html.tmpl").read_text(encoding="utf8")
    parts = dict(LANG=lab["html_lang"], TITLE=esc(c["meta"]["title"]), CSS=css, BODY=body, DATA=data_json, JS=js)
    page = re.sub(r"@@(\w+)@@", lambda m: parts[m.group(1)], tpl)  # single pass: inserted text is never re-substituted
    for ext in re.findall(r'(?:src|href)="(https?:[^"]+)"', page):
        raise ValueError(f"external resource not allowed (page must work offline): {ext}")
    if len(page.encode("utf8")) > 16 * 1024 * 1024:
        raise ValueError("page larger than 16 MB: use fewer or smaller visuals")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(page, encoding="utf8")
    n, total = rr_visuals.coverage(c)
    print(f"wrote {a.out} ({a.out.stat().st_size} bytes), lang {a.lang}, {len(order)} stages")
    print(f"visual coverage: {n}/{total} units have a visual ({100 * n // total}%)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
