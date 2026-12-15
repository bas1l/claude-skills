"""Shared registry and helpers for pipeline-map content modules (stdlib only).

A project's content modules (`<out>/src/content_<part>.py`) import this file (make_pipeline.py puts the skill's
scripts folder on sys.path) and call N / D / set_children to fill NODES. Schema: references/schema.md.

    from content_base import N, D, set_children

Kinds (UML activity notation): action, object, datastore, decision, fork, join, start, final, note.
Content kinds (action, object, datastore, decision) carry badge/check/details; structural kinds do not.
"""
from __future__ import annotations

from pm_common import CONTENT_KINDS, KINDS, STRUCTURAL_KINDS  # noqa: F401  (re-exported for content modules)

NODES: dict[str, dict] = {}


def _grid(grid):
    out = {}
    for k, v in (grid or {}).items():
        if isinstance(v, dict):
            out[k] = {"col": int(v["col"]), "row": int(v["row"])}
        else:
            out[k] = {"col": int(v[0]), "row": int(v[1])}
    return out


def edge(src, dst, label="", guard="", feedback=False):
    """One edge. `guard` is the [guard] text of a decision exit; `feedback` marks a loop edge that may point left or up."""
    return {"from": src, "to": dst, "label": label, "guard": guard, "feedback": bool(feedback)}


def _edges(edges):
    out = []
    for e in edges or ():
        if isinstance(e, dict):
            out.append(edge(e["from"], e["to"], e.get("label", ""), e.get("guard", ""), e.get("feedback", False)))
        else:
            out.append(edge(*e))
    return out


def _links(links):
    out = []
    for l in links or ():
        if isinstance(l, dict):
            out.append({"target": l["target"], "reason": l.get("reason", "")})
        else:
            out.append({"target": l[0], "reason": l[1]})
    return out


def N(id, title="", oneLine="", kind="action", badge="none", badgeNote="", check="none", checkNote="",
      checkUnsure=False, children=(), levelSummary=None, grid=None, edges=(), links=(),
      lane=None, nudge=None, stereotype=None, type=None, file=None, attach=None):
    """Register a node; raises on a duplicate id.

    lane      swimlane name (all children of one parent use lanes or none do)
    nudge     [dx, dy] pixel shift applied after the automatic layout
    stereotype  e.g. "external": printed as an <<external>> line in an action box
    type      object kind: shown as `title : type` (default "data")
    file      datastore file name shown in the box (default: the title)
    attach    note only: id of the sibling the note is attached to
    """
    if id in NODES:
        raise ValueError(f"duplicate node id {id!r}")
    n = {
        "id": id, "title": title, "oneLine": oneLine, "kind": kind,
        "badge": badge, "badgeNote": badgeNote,
        "check": check, "checkNote": checkNote, "checkUnsure": bool(checkUnsure),
        "children": list(children), "levelSummary": levelSummary,
        "grid": _grid(grid), "edges": _edges(edges), "links": _links(links),
    }
    for k, v in (("lane", lane), ("nudge", nudge), ("stereotype", stereotype), ("type", type), ("file", file), ("attach", attach)):
        if v is not None:
            n[k] = list(v) if k == "nudge" else v
    NODES[id] = n
    return n


def _number(x):
    if isinstance(x, dict):
        d = {"label": x["label"], "value": str(x["value"]), "src": x.get("src", "")}
        if x.get("derived"):
            d["derived"] = str(x["derived"])
        return d
    return {"label": x[0], "value": str(x[1]), "src": x[2] if len(x) > 2 else "", **({"derived": str(x[3])} if len(x) > 3 else {})}


def D(id, purpose, inputs=(), outputs=(), scripts=(), config=(), numbers=(), issues=(),
      sources=(), verified=True, missing=""):
    """Attach leaf details to an existing content node (call after N).

    inputs/outputs  (name, location);  scripts  (path_or_path:line, note);  config  (file, [keys])
    numbers         (label, value, "path:line" or "path:a-b") or (label, value, "", "why derived")
                    -- the value's digits must appear on the cited line(s), checked by validate_pipeline.py
    """
    if id not in NODES:
        raise KeyError(f"D() before N() for {id!r}")
    NODES[id]["details"] = {
        "purpose": purpose,
        "inputs": [{"name": a, "location": b} for a, b in inputs],
        "outputs": [{"name": a, "location": b} for a, b in outputs],
        "scripts": [{"path": a, "note": b} for a, b in scripts],
        "config": [{"file": a, "keys": list(b)} for a, b in config],
        "numbers": [_number(x) for x in numbers],
        "issues": list(issues),
        "sources": list(sources),
        "verified": bool(verified),
        "missing": missing,
    }
    return NODES[id]["details"]


def set_children(id, children, levelSummary, grid, edges):
    """Fill the parent fields of an existing node (a part module fills a level-0 node declared elsewhere)."""
    if id not in NODES:
        raise KeyError(f"set_children() on unknown node {id!r}")
    n = NODES[id]
    n["children"] = list(children)
    n["levelSummary"] = levelSummary
    n["grid"] = _grid(grid)
    n["edges"] = _edges(edges)
    return n


if __name__ == "__main__":  # library module: --help only
    import argparse
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
