"""Write one level of a pipeline.json as a result-report `diagram:` spec, so result-report can make a video or slides.

    python export_uml_spec.py <pipeline.json> --level <node id> --out <spec.json>

The file is `{"diagram": {canvas, boxes, layout, edges, bands}}` (JSON is valid YAML). Boxes get a `desc` (the one-line
text plus badge and check). result-report's `uml_build.py <spec.json> --check-only` accepts it, and rr_uml_mpl.py draws it
(including vertical fork/join bars). Badge circles and check tags are not part of result-report's notation and are
left out. No video or slide code lives in pipeline-map.
"""
import argparse
import json
import sys
from pathlib import Path

from pm_common import add_result_report_path

add_result_report_path()
import layout_uml  # noqa: E402


def export(nodes, level):
    res = layout_uml.layout_level(level, nodes)
    spec = json.loads(json.dumps(res["spec"]))
    for k, b in spec["boxes"].items():
        n = nodes[k]
        bits = [n.get("oneLine") or n.get("title") or n["kind"]]
        if n.get("badge", "none") != "none":
            bits.append(f"Status: {n['badge']}: {n.get('badgeNote', '')}")
        if n.get("check", "none") != "none":
            bits.append(f"Checked by: {n['check']}")
        b["desc"] = " ".join(x for x in bits if x)
    return {"diagram": spec}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path)
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    data = json.loads(a.path.read_text(encoding="utf-8"))
    nodes = data["nodes"]
    if a.level not in nodes or not nodes[a.level].get("children"):
        raise ValueError(f"{a.level!r} is not a parent node")
    out = export(nodes, a.level)
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {a.out.resolve()} ({len(out['diagram']['boxes'])} boxes, {len(out['diagram']['edges'])} edges)")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
