"""Build a timeline page from a timeline data file: one offline file (inline CSS, JS and data), no external resource.

    python build_timeline.py timeline.yaml --out <abs>/timeline.html [--text-out cold_read.txt]

For dated items that each carry a statement (publications and claims, events and findings, experiment runs and
results). Layout (interactive/timeline.md): a vertical axis, a pill for each new group (year, month or day), flags
alternating left and right, topic filter buttons with counts, a verdict legend, a closing section with the checking
levels, the items found but not placed, and the claims with no source. Topic names, verdict labels and checking-level
labels are data. Fails fast on any missing field, unknown key, unresolved reference, unordered date, over-long text,
wrong link scheme or external resource. The page is written by this script, never by the Write tool.
--text-out writes the visible text in page order (for the cold read by a fresh subagent).
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rr_visuals import MAX_CAPTION  # noqa: E402

ASSETS = Path(__file__).resolve().parent.parent / "assets"
MAX_TOPICS = 8                      # one colour token per topic (--tl-t0 .. --tl-t7 in timeline.css)
MAX_HEADING = 90
TONES = ("good", "mixed", "bad", "theory", "none")
GROUP_LEN = {"year": 4, "month": 7, "day": 10}
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
URL_RE = re.compile(r"^https?://\S+$")
LABEL_KEYS = ("filter", "verdict", "scale_note", "real", "made", "origin", "check_levels_title", "unplaced_title", "unsourced_title")
ITEM_KEYS = ("date", "topic", "statement", "qualification", "source", "verdict", "check", "link")


def esc(s):
    return html.escape(str(s), quote=True)


def need(d, keys, where, extra=()):
    if not isinstance(d, dict):
        raise ValueError(f"{where} must be a mapping")
    for k in keys:
        if k not in d:
            raise ValueError(f"{where}: missing field '{k}'")
    for k in d:
        if k not in keys and k not in extra:
            raise ValueError(f"{where}: unknown field '{k}'")


def text(v, where, limit=None):
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"{where} must be a non-empty string (quote dates and any value with ': ' or ' #')")
    if limit and len(v) > limit:
        raise ValueError(f"{where} has {len(v)} characters, limit {limit}: shorten the text, do not raise the limit")
    return v


def load(path):
    from ruamel.yaml import YAML
    return YAML(typ="safe").load(Path(path).read_text(encoding="utf8"))


def check(d):
    need(d, ("meta", "labels", "topics", "verdicts", "check_levels", "items", "unplaced", "unsourced"), "file")
    m = d["meta"]
    need(m, ("title", "date", "language", "group_by", "intro", "real", "origin"), "meta")
    text(m["title"], "meta.title", MAX_HEADING)
    text(m["date"], "meta.date")
    text(m["language"], "meta.language")
    text(m["origin"], "meta.origin")
    if m["group_by"] not in GROUP_LEN:
        raise ValueError(f"meta.group_by must be one of {sorted(GROUP_LEN)}")
    if not isinstance(m["real"], bool):
        raise ValueError("meta.real must be true (real data) or false (made-up data)")
    if not isinstance(m["intro"], list):
        raise ValueError("meta.intro must be a list of paragraphs (may be empty)")
    for i, p in enumerate(m["intro"]):
        text(p, f"meta.intro[{i}]")
    need(d["labels"], LABEL_KEYS, "labels")
    for k in LABEL_KEYS:
        text(d["labels"][k], f"labels.{k}")
    ids = {}
    for kind, keys in (("topics", ("id", "label")), ("verdicts", ("id", "label", "tone")), ("check_levels", ("id", "label", "definition"))):
        lst = d[kind]
        if not isinstance(lst, list) or not lst:
            raise ValueError(f"{kind} must be a non-empty list")
        seen = set()
        for i, e in enumerate(lst):
            need(e, keys, f"{kind}[{i}]")
            for k in keys:
                text(e[k], f"{kind}[{i}].{k}")
            if e["id"] in seen:
                raise ValueError(f"{kind}: duplicate id '{e['id']}'")
            seen.add(e["id"])
            if kind == "verdicts" and e["tone"] not in TONES:
                raise ValueError(f"verdicts[{i}].tone must be one of {TONES}")
        ids[kind] = seen
    if len(d["topics"]) > MAX_TOPICS:
        raise ValueError(f"{len(d['topics'])} topics, at most {MAX_TOPICS} have a colour: merge topics")
    n = GROUP_LEN[m["group_by"]]
    if not isinstance(d["items"], list) or not d["items"]:
        raise ValueError("items must be a non-empty list")
    prev = ""
    for i, it in enumerate(d["items"]):
        w = f"items[{i}]"
        need(it, ITEM_KEYS, w)
        dt = text(it["date"], w + ".date")
        if not DATE_RE.match(dt):
            raise ValueError(f"{w}.date '{dt}' must be YYYY, YYYY-MM or YYYY-MM-DD, quoted")
        if len(dt) < n:
            raise ValueError(f"{w}.date '{dt}' is coarser than meta.group_by '{m['group_by']}'")
        if dt < prev:
            raise ValueError(f"{w}.date '{dt}' is earlier than the item before it ('{prev}'): list items in chronological order")
        prev = dt
        text(it["statement"], w + ".statement", MAX_CAPTION)
        text(it["qualification"], w + ".qualification", MAX_CAPTION)
        text(it["source"], w + ".source")
        for ref, kind in (("topic", "topics"), ("verdict", "verdicts"), ("check", "check_levels")):
            if it[ref] not in ids[kind]:
                raise ValueError(f"{w}.{ref} '{it[ref]}' is not an id in {kind}")
        need(it["link"], ("label",), w + ".link", extra=("url",))
        text(it["link"]["label"], w + ".link.label")
        if "url" in it["link"] and not URL_RE.match(str(it["link"]["url"])):
            raise ValueError(f"{w}.link.url must be an http(s) URL (a navigation link only; nothing is loaded from it)")
    for k in ("unplaced", "unsourced"):
        if not isinstance(d[k], list):
            raise ValueError(f"{k} must be a list (may be empty)")
        for i, s in enumerate(d[k]):
            text(s, f"{k}[{i}]")


def body(d):
    m, lab = d["meta"], d["labels"]
    kind = "real" if m["real"] else "made"
    o = [f'<header><h1>{esc(m["title"])}</h1><p class="sub">{esc(m["date"])} · <span class="tag {kind}">{esc(lab[kind])}</span> {esc(lab["origin"])}: {esc(m["origin"])}</p>']
    o += [f"<p>{esc(p)}</p>" for p in m["intro"]]
    o.append(f'<p class="sub">{esc(lab["scale_note"])}</p></header>')
    o.append(f'<div class="tl-controls" id="tl-chips"><span class="tl-label">{esc(lab["filter"])}</span></div>')
    o.append(f'<div class="tl-legend"><span>{esc(lab["verdict"])}</span>')
    for v in d["verdicts"]:
        o.append(f'<span class="tl-badge tl-v-{v["tone"]}"><span class="tl-glyph"></span>{esc(v["label"])}</span>')
    o.append("</div>")
    o.append('<figure class="vis tl-figure" data-unit="timeline" data-uid="timeline"><main class="tl-axis" id="tl-root"></main></figure>')
    o.append(f'<footer class="tl-end"><h2>{esc(lab["check_levels_title"])}</h2><ul>')
    o += [f'<li><b>{esc(c["label"])}:</b> {esc(c["definition"])}</li>' for c in d["check_levels"]]
    o.append("</ul>")
    for k, t in (("unplaced", "unplaced_title"), ("unsourced", "unsourced_title")):
        if d[k]:
            o.append(f"<h2>{esc(lab[t])}</h2><ul>" + "".join(f"<li>{esc(s)}</li>" for s in d[k]) + "</ul>")
    o.append("</footer>")
    return "".join(o)


def dump(d):
    m, lab = d["meta"], d["labels"]
    t = {x["id"]: x["label"] for x in d["topics"]}
    v = {x["id"]: x["label"] for x in d["verdicts"]}
    c = {x["id"]: x["label"] for x in d["check_levels"]}
    out = [m["title"], f'{m["date"]} | {lab["real"] if m["real"] else lab["made"]} | {m["origin"]}', *m["intro"], lab["scale_note"], ""]
    out.append(lab["verdict"] + " " + "; ".join(v.values()))
    n, grp = GROUP_LEN[m["group_by"]], None
    for it in d["items"]:
        if it["date"][:n] != grp:
            grp = it["date"][:n]
            out += ["", f"== {grp} =="]
        lk = it["link"]["label"] + (f' <{it["link"]["url"]}>' if "url" in it["link"] else "")
        out += [f'[{t[it["topic"]]} | {it["date"]}] {it["statement"]}', f'    {it["qualification"]}', f'    {it["source"]}',
                f'    {v[it["verdict"]]} | {c[it["check"]]} | {lk}']
    out += ["", lab["check_levels_title"], *[f'  {x["label"]}: {x["definition"]}' for x in d["check_levels"]]]
    for k, tt in (("unplaced", "unplaced_title"), ("unsourced", "unsourced_title")):
        if d[k]:
            out += ["", lab[tt], *[f"  {s}" for s in d[k]]]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", required=True, type=Path, help="absolute path of the HTML file to write")
    ap.add_argument("--text-out", type=Path, help="write the visible text for the cold read")
    a = ap.parse_args()
    if not a.out.is_absolute():
        raise ValueError("--out must be an absolute path")
    d = load(a.data)
    check(d)
    data = dict(TL=dict(group_len=GROUP_LEN[d["meta"]["group_by"]], topics=d["topics"], verdicts=d["verdicts"], check_levels=d["check_levels"], items=d["items"]))
    data_json = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    css = (ASSETS / "page.css").read_text(encoding="utf8") + "\n" + (ASSETS / "timeline.css").read_text(encoding="utf8")
    js = (ASSETS / "timeline.js").read_text(encoding="utf8")
    if "</script" in js:
        raise ValueError("timeline.js contains </script")
    tpl = (ASSETS / "page.html.tmpl").read_text(encoding="utf8")
    parts = dict(LANG=esc(d["meta"]["language"]), TITLE=esc(d["meta"]["title"]), CSS=css, BODY=body(d), DATA=data_json, JS=js)
    page = re.sub(r"@@(\w+)@@", lambda mm: parts[mm.group(1)], tpl)  # single pass: inserted text is never re-substituted
    for ext in re.findall(r'(?:src|href)="(https?:[^"]+)"', page):
        raise ValueError(f"external resource not allowed (page must work offline): {ext}")
    if len(page.encode("utf8")) > 16 * 1024 * 1024:
        raise ValueError("page larger than 16 MB")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(page, encoding="utf8")
    if a.text_out:
        a.text_out.write_text(dump(d), encoding="utf8")
    counts = {t["id"]: sum(i["topic"] == t["id"] for i in d["items"]) for t in d["topics"]}
    print(f"wrote {a.out} ({a.out.stat().st_size} bytes), {len(d['items'])} items, topics {counts}")
    print("visual coverage: 1/1 (the timeline is the figure; items carry text only, no per-item figure)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
