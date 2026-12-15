"""Assemble pipeline.json from a project's content modules (stdlib only).

    python make_pipeline.py <src_dir> [--out <src_dir>/pipeline.json]

<src_dir> holds `content_meta.py` (META dict, PARTS list of module names, optional ROOT = "pipeline") and the part
modules named in PARTS. The part modules do `from content_base import N, D, set_children`; this script puts the skill's
scripts folder and <src_dir> on sys.path. The check roll-up of every parent is computed here, never typed by hand.
Fails fast: a missing module, an import error, or a root that is not in NODES raises.
"""
import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pm_common import SCRIPTS, STRUCTURAL_KINDS, rollup_of  # noqa: E402


def rollup(nodes, nid):
    n = nodes[nid]
    kids = [c for c in n["children"] if c in nodes and nodes[c]["kind"] not in STRUCTURAL_KINDS]
    if not n["children"]:
        return n["check"]
    vals = [rollup(nodes, c) for c in kids]
    res = rollup_of(vals)
    n["check"] = res
    n["checkUnsure"] = any(nodes[c]["checkUnsure"] for c in kids)
    if res in ("claude", "mixed"):
        if not n["checkNote"]:
            cnt = {k: vals.count(k) for k in ("claude", "mixed", "script")}
            n["checkNote"] = "Rolled up from the steps below: %d Claude, %d script plus Claude, %d script." % (cnt["claude"], cnt["mixed"], cnt["script"])
    elif res == "none":
        n["checkNote"] = ""
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, help="folder with content_meta.py and the part modules")
    ap.add_argument("--out", type=Path, help="default: <src>/pipeline.json")
    a = ap.parse_args()
    src = a.src.resolve()
    if not (src / "content_meta.py").is_file():
        raise FileNotFoundError(f"{src / 'content_meta.py'} not found (it defines META and PARTS)")
    sys.path.insert(0, str(src))
    sys.path.insert(0, str(SCRIPTS))
    import content_base
    meta_mod = importlib.import_module("content_meta")
    for need in ("META", "PARTS"):
        if not hasattr(meta_mod, need):
            raise AttributeError(f"content_meta.py must define {need}")
    for name in meta_mod.PARTS:
        importlib.import_module(name)
    nodes = content_base.NODES
    root = getattr(meta_mod, "ROOT", "pipeline")
    if root not in nodes:
        raise KeyError(f"root node {root!r} was not registered by any part module")
    rollup(nodes, root)
    meta = dict(meta_mod.META)
    meta["schema"] = 2
    out = {"meta": meta, "root": root, "nodes": nodes}
    path = a.out or (src / "pipeline.json")
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {path} ({len(nodes)} nodes)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
