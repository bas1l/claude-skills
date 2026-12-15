"""Turn the localised content into an ordered list of beats shared by the video builder and the slides outline.
One beat = one frame / one slide, and every beat except the title carries a visual (its main element) plus a caption.

Order: title, definitions, fixed decisions, derived properties, question, pipeline overview, one beat per stage, results,
conjectures.

A beat: dict(id, section, heading, caption, tags[], visual (id | None for the title only), say, notes)
  heading  the unit's title (unique per beat)
  caption  the on-screen sentence(s), at most rr_visuals.MAX_CAPTION characters
  tags     short chips shown beside the caption: status words (proven, plausible, measured, conjecture), real or made-up data
  say      narration (video) = the detail; an item's own `say` overrides the default (caption + text)
  notes    speaker notes (slides) = narration plus the source/basis lines that are not on screen
"""
import re

import rr_visuals


def src_text(src):
    k = src["kind"]
    if k == "file":
        return src["path"]
    if k == "config":
        return f"{src['path']}: {src['key']}"
    return f"commit {str(src['sha'])[:10]}"


def speak(text, lab):
    """Default narration only: spell common units so the voice does not read 'mm2' or 'mm/s' badly. An item's own `say` is never touched."""
    for pat, rep in lab["units_say"]:
        text = re.sub(pat, rep, text)
    return text


def beats(c, lab, tables):
    out = []
    p = c["premises"]
    vis = c["visuals"]
    n_of = lambda sid: len(next(iter(tables[sid].values())))
    tag_real = lambda real: lab["real" if real else "made"]

    def add(bid, section, heading, caption, visual, say=None, default_say=None, tags=(), meta=()):
        """`say` is an explicit narration (kept as given); otherwise `default_say` with unit spelling applied."""
        if len(heading) > rr_visuals.MAX_TITLE:
            raise ValueError(f"beat {bid}: heading of {len(heading)} characters (budget {rr_visuals.MAX_TITLE}): {heading[:60]!r}")
        spoken = say if say else speak(default_say, lab)
        notes = " ".join([spoken] + [m for m in meta if m])
        out.append(dict(id=bid, section=section, heading=heading, caption=caption, tags=list(tags), visual=visual, say=spoken, notes=notes))

    add("title", "title", c["meta"]["title"], c["meta"]["date"], None, default_say=c["meta"]["title"] + ".")
    for it in p["definitions"]:
        add(it["id"], "definitions", f"{it['id']} {it['term']}", it["caption"], it["visual"], it.get("say"),
            f"{it['term']}: {it['caption']} {it['text']}", meta=[f"{lab['source']}: {src_text(it['source'])}."])
    for it in p["fixed_decisions"]:
        add(it["id"], "fixed_decisions", f"{lab['fixed_decisions']} {it['id']}", it["caption"], it["visual"], it.get("say"),
            f"{lab['fixed_decisions']}: {it['caption']} {it['text']}", meta=[f"{lab['source']}: {src_text(it['source'])}."])
    for it in p["derived"]:
        add(it["id"], "derived", f"{lab['derived']} {it['id']}", it["caption"], it["visual"], it.get("say"),
            f"{lab[it['status']]}: {it['caption']} {lab['basis']}: {it['basis']}", tags=[lab[it["status"]]],
            meta=[f"{lab['basis']}: {it['basis']}", f"{lab['source']}: {src_text(it['source'])}."])
    add("question", "question", lab["question"], c["question"]["caption"], c["question"]["visual"], c["question"].get("say"), f"{lab['question']}: {c['question']['text']}")
    add("pipeline", "pipeline", lab["pipeline"], c["pipeline"]["caption"], c["pipeline"].get("visual", rr_visuals.RESERVED_DIAGRAM), c["pipeline"].get("say"),
        c["pipeline"]["caption"])
    for s in c["stages"]:
        final = f" ({lab['final_outcome']})" if s.get("final") else ""
        add(s["id"], "stages", s["title"] + final, s["caption"], s["visual"], s.get("say"), f"{s['title']}: {s['caption']} {s['purpose']}",
            tags=[tag_real(s["real"])], meta=[f"{lab['rows']}: {n_of(s['id'])}.", s["origin"]])
    for r in c["results"]:
        ex = r["example"]
        tag = tag_real(ex["real"])
        add(r["id"], "results", f"{lab['results']} {r['id']}", r["claim"], r["visual"], r.get("say"),
            f"{r['claim']} {lab['worked_example']}: {ex['text']} ({tag}).", tags=[lab[r["status"]], tag],
            meta=[f"{lab['worked_example']} ({tag}): {ex['text']}", f"{lab['source']}: {r['source_file']}"])
    for k in c.get("conjectures", []):
        add(k["id"], "conjectures", f"{lab['conjecture']} {k['id']}", k["text"], k["visual"], k.get("say"),
            f"{lab['conjecture']}: {k['text']} {lab['why_unproven']}: {k['why_unproven']}", tags=[lab["conjecture"]],
            meta=[f"{lab['why_unproven']}: {k['why_unproven']}"])
    for b in out:
        if b["id"] != "title":
            if not b["visual"]:
                raise ValueError(f"beat {b['id']} has no visual")
            if b["visual"] != rr_visuals.RESERVED_DIAGRAM and b["visual"] not in vis:
                raise ValueError(f"beat {b['id']}: unknown visual {b['visual']!r}")
    return out
