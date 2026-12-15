"""Browser-free check of a page built by build_page.py (HTML parser only; nothing is rendered or opened).

    python html_check.py page.html [--text-out cold_read.txt] [--banned REGEX ...]

VISUAL-FIRST checks (failures, not warnings): every unit (premise, question, pipeline, stage, result, conjecture) holds a
figure (an image with alt text, the deprecated diagram, or the embedded pipeline-map frame with a title); every section has at least one figure; every caption is at most
MAX_CAPTION characters (200); the printed "visual coverage" is 100 %.
Structure checks: balanced tags, unique ids, every #link resolves, no external resource, required sections present,
every result has a worked example + source + status chip, every derived property has proven/plausible, every conjecture
is labelled, embedded DATA parses and its box/stage references resolve, no banned wording in visible text.
--text-out writes the visible text, with the alt text of every figure (for the cold read by a fresh subagent). Exit 1 on any failure.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rr_visuals import MAX_CAPTION  # noqa: E402

VOID = {"meta", "br", "hr", "img", "input", "link", "col", "source"}
REQUIRED = ["background", "definitions", "fixed_decisions", "derived", "question", "pipeline", "explorer", "results"]


class P(HTMLParser):
    def __init__(s):
        super().__init__(convert_charrefs=True)
        s.stack, s.ids, s.links, s.err, s.text, s.skip = [], set(), [], [], [], 0
        s.ext = []
        s.items = []        # finished item records
        s.script = []
        s.in_script = False
        s.section = None
        s.group = None
        s.units = []        # one record per figure[data-unit]
        s.cur_unit = None
        s.cap_open = False
        s.cap_text = []
        s.maps = []         # srcdoc of every embedded pipeline map

    def handle_starttag(s, t, a):
        a = dict(a)
        if "id" in a:
            if a["id"] in s.ids:
                s.err.append("duplicate id " + a["id"])
            s.ids.add(a["id"])
        if t == "a" and a.get("href", "").startswith("#"):
            s.links.append(a["href"][1:])
        for k in ("src", "href"):
            if re.match(r"https?:", a.get(k, "")):
                s.ext.append(a[k])
        if t in ("style", "script"):
            s.skip += 1
            s.in_script = t == "script"
        cls = a.get("class", "").split()
        if t == "section":
            s.section = a.get("id")
        if t == "h3" and a.get("id"):
            s.group = a["id"]
        has_item = bool(s.items)
        if t == "figure" and a.get("data-unit"):
            s.cur_unit = dict(kind=a["data-unit"], uid=a.get("data-uid"), imgs=0, caps=[], section=s.section, group=s.group, stage=a.get("data-stage"))
            s.units.append(s.cur_unit)
            if has_item and s.items[-1]["depth"] <= len(s.stack):
                s.items[-1]["has_fig"] = True
        if s.cur_unit is not None:
            if t == "img" and a.get("src", "").startswith("data:"):
                s.cur_unit["imgs"] += 1
                if not a.get("alt", "").strip():
                    s.err.append(f"figure of {s.cur_unit['kind']} {s.cur_unit['uid']}: image without alt text")
                s.text.append(f"[figure of {s.cur_unit['kind']} {s.cur_unit['uid']}: {a.get('alt', '')}]")
            if t == "svg" and a.get("id") == "diagram":
                s.cur_unit["imgs"] += 1
            if t == "iframe" and "pipemap" in cls:  # the pipeline map (pipeline-map skill) is the figure; its title is the alt text
                s.cur_unit["imgs"] += 1
                if not a.get("title", "").strip():
                    s.err.append(f"figure of {s.cur_unit['kind']} {s.cur_unit['uid']}: map frame without title (alt text)")
                s.text.append(f"[figure of {s.cur_unit['kind']} {s.cur_unit['uid']}: {a.get('title', '')}]")
                s.maps.append(a.get("srcdoc", ""))
            if t == "span" and "cap" in cls:
                s.cap_open = True
                s.cap_text = []
        if t not in VOID:
            s.stack.append((t, cls, a.get("id")))
        if "item" in cls and t == "article":
            s.items.append(dict(id=a.get("id"), cls=cls, chips=[], has_example=False, has_src=False, has_fig=False, depth=len(s.stack)))
        elif s.items and s.items[-1]["depth"] <= len(s.stack):
            it = s.items[-1]
            if "chip" in cls:
                it["chips"] += [c for c in cls if c in ("proven", "plausible", "measured", "conjecture")]
            if "example" in cls:
                it["has_example"] = True
            if "src" in cls:
                it["has_src"] = True

    def handle_endtag(s, t):
        if t == "span" and s.cap_open:
            s.cap_open = False
            s.cur_unit["caps"].append("".join(s.cap_text).strip())
        if t == "figure":
            s.cur_unit = None
        if t in ("style", "script"):
            s.skip -= 1
            s.in_script = False
        if t in VOID:
            return
        if not s.stack or s.stack[-1][0] != t:
            s.err.append(f"mismatched </{t}>, open: {s.stack[-1][0] if s.stack else None}")
        else:
            s.stack.pop()

    def handle_data(s, d):
        if s.cap_open:
            s.cap_text.append(d)
        if s.in_script:
            s.script.append(d)
        elif not s.skip and d.strip():
            s.text.append(d.strip())


class MapText(HTMLParser):
    """Visible text of an embedded pipeline-map page (static HTML only: levels, cards, hand-over lists), for the cold read."""

    def __init__(s):
        super().__init__(convert_charrefs=True)
        s.skip, s.text, s.ext = 0, [], []

    def handle_starttag(s, t, a):
        a = dict(a)
        if t in ("style", "script", "svg"):
            s.skip += 1
        for k in ("src", "href"):
            if re.match(r"https?:", a.get(k, "")):
                s.ext.append(a[k])

    def handle_endtag(s, t):
        if t in ("style", "script", "svg"):
            s.skip -= 1

    def handle_data(s, d):
        if not s.skip and d.strip():
            s.text.append(d.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page", type=Path)
    ap.add_argument("--text-out", type=Path)
    ap.add_argument("--banned", nargs="*", default=[], help="regexes that must not occur in the visible text")
    a = ap.parse_args()
    if not a.page.is_file():
        raise FileNotFoundError(a.page)
    h = a.page.read_text(encoding="utf8")
    p = P()
    p.feed(h)
    fails = list(p.err)
    if p.stack:
        fails.append("unclosed tags: " + ", ".join(t for t, _, _ in p.stack))
    fails += [f"unresolved link #{l}" for l in p.links if l not in p.ids]
    fails += [f"external resource {u}" for u in p.ext]
    map_lines = []
    for doc in p.maps:
        mt = MapText()
        mt.feed(doc)
        fails += [f"external resource in the pipeline map {u}" for u in mt.ext]
        if "data-embed" not in doc or 'id="pipeline-data"' not in doc:
            fails.append("the pipeline map frame does not hold an embedded pipeline-map page")
        map_lines += mt.text
    fails += [f"required section id {i!r} missing" for i in REQUIRED if i not in p.ids]
    for it in p.items:
        cls = it["cls"]
        if "result" in cls:
            if not it["has_example"]:
                fails.append(f"result {it['id']}: no worked example")
            if not it["has_src"]:
                fails.append(f"result {it['id']}: no source file")
            if not it["chips"]:
                fails.append(f"result {it['id']}: no status chip")
        if "derived" in cls and not set(it["chips"]) & {"proven", "plausible"}:
            fails.append(f"derived {it['id']}: not marked proven or plausible")
        if "conjecture" in cls and "conjecture" not in it["chips"]:
            fails.append(f"conjecture {it['id']}: not labelled as a conjecture")
        if not it["has_fig"]:
            fails.append(f"{'/'.join(cls)} {it['id']}: no figure")
    # ---- visual-first checks
    for u in p.units:
        who = f"{u['kind']} {u['uid']}"
        if u["imgs"] < 1:
            fails.append(f"{who}: no figure (an image or the diagram). Every unit needs a visual as its main element")
        if len(u["caps"]) != 1 or not u["caps"][0]:
            fails.append(f"{who}: needs exactly one non-empty caption (class cap), found {len(u['caps'])}")
        for cap in u["caps"]:
            if len(cap) > MAX_CAPTION:
                fails.append(f"{who}: caption of {len(cap)} characters, the budget is {MAX_CAPTION}: {cap[:60]!r}...")
    ok_units = [u for u in p.units if u["imgs"] >= 1]
    for sec in ("question", "pipeline", "explorer", "results"):
        if not [u for u in ok_units if u["section"] == sec]:
            fails.append(f"section {sec}: no figure")
    if "conjectures" in p.ids and not [u for u in ok_units if u["section"] == "conjectures"]:
        fails.append("section conjectures: no figure")
    for g in ("definitions", "fixed_decisions", "derived"):
        if not [u for u in ok_units if u["section"] == "background" and u["group"] == g]:
            fails.append(f"section background / {g}: no figure")
    stage_ids = []
    script = chr(10).join(p.script)
    m = re.search(r"const DATA = (\{.*?\});\s*$", script, flags=re.S | re.M)
    if not m:
        fails.append("embedded DATA not found")
    else:
        try:
            d = json.loads(m.group(1).replace("<\\/", "</"))
            for k, b in d["BOXES"].items():
                if b.get("stage") and b["stage"] not in d["STAGES"]:
                    fails.append(f"box {k} refers to unknown stage {b['stage']}")
            for e in d["EDGES"]:
                if e["s"] not in d["BOXES"] or e["d"] not in d["BOXES"]:
                    fails.append(f"edge {e['s']}->{e['d']} refers to an unknown box")
            if sum(1 for s in d["STAGES"].values() if s["final"]) != 1:
                fails.append("exactly one stage must be the final outcome")
            stage_ids = list(d["STAGE_ORDER"])
            shown = {u["stage"] for u in ok_units if u["kind"] == "stage"}
            for sid in stage_ids:
                if sid not in shown:
                    fails.append(f"stage {sid}: no figure in the explorer")
        except (ValueError, KeyError) as e:
            fails.append(f"embedded DATA unusable: {e}")
    need = len(p.items) + 2 + len(stage_ids)  # premise/result/conjecture items, the question, the pipeline, each stage
    have = len([u for u in ok_units if u["kind"] != "stage"]) + len({u["stage"] for u in ok_units if u["kind"] == "stage"})
    print(f"visual coverage: {have}/{need} units have a visual ({100 * have // need}%)")
    if have != need:
        fails.append(f"visual coverage {have}/{need}: it must be 100 %")
    text = "\n".join(p.text + (["[pipeline map text, all levels]"] + map_lines if map_lines else []))
    for pat in a.banned:
        for mm in re.finditer(pat, text, flags=re.I):
            fails.append(f"banned wording /{pat}/: ...{text[max(0, mm.start() - 30):mm.end() + 30]!r}")
    if a.text_out:
        a.text_out.write_text(text, encoding="utf8")
        print(a.text_out.resolve(), a.text_out.stat().st_size, "bytes")
    for f in fails:
        print("FAIL:", f)
    print(f"{len(p.ids)} ids, {len(p.links)} links, {len(p.items)} items, {len(p.units)} figures, {len(text)} chars of visible text")
    print("RESULT:", f"FAIL ({len(fails)})" if fails else "PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
