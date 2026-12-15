"""Convert a v1 pipeline.json (kinds process/artefact/external/decision; no guards, lanes or cited numbers) to schema 2.

    python migrate_v1.py <v1 pipeline.json> --repo <repo root> --out <pipeline.json (v2)>
                         [--emit-modules <src dir>] [--override ID=KIND ...] [--demote-bad-decisions]

Kind mapping (documented in references/schema.md):
  process  -> action
  artefact -> datastore when its title/one-line/locations look like a saved file (extension, path, "file", "yaml",
              "json", "csv", "log", "clip", "sheet"), else object (passed in memory or a queue); --override ID=KIND wins
  external -> action with stereotype "external"
  decision -> decision; its exits get PLACEHOLDER guards "exit 1", "exit 2" (the old labels stay as labels) that you
              must replace with real guards. A decision that has children or fewer than two exits cannot be a UML
              decision: without --demote-bad-decisions the validator reports it; with it, it becomes an action with
              stereotype "check" (its badge, check and children are kept).
Numbers: v1 numbers had no source. Each one gets `src` = the line of its cited source files that shows all its digits as whole
  numbers (18 does not show 1; utf-8 does not show 8), preferring the line that also shares words with the label;
  when none does, `src` stays empty and validate_pipeline.py FAILS on it (fix the citation or mark it derived; the
  migration never invents a citation). Everything else is copied. meta.kinds is dropped, meta.schema = 2.
--emit-modules writes content_meta.py, content_top.py and one content_<level-0 id>.py per level-0 node (N/D calls, ready for
make_pipeline.py), so the map can be maintained as code afterwards. Prints a list of what needs a human.
"""
import argparse
import json
import pprint
import re
import sys
from pathlib import Path

from pm_common import DEFAULT_FORBIDDEN, NUM_RE, is_forbidden, numbers_missing, parse_ref

FILELIKE = re.compile(r"(\.[A-Za-z0-9]{2,5}\b)|/|\b(file|yaml|json|csv|log|clip|sheet|png|wav|mp4|npy|sidecar|report|table)\b", re.I)


def map_kind(n, overrides):
    k = n["kind"]
    if n["id"] in overrides:
        return overrides[n["id"]], None
    if k == "process":
        return "action", None
    if k == "external":
        return "action", "external"
    if k == "artefact":
        d = n.get("details") or {}
        text = " ".join([n["title"], n["oneLine"]] + [x.get("location", "") for x in d.get("inputs", []) + d.get("outputs", [])])
        return ("datastore" if FILELIKE.search(text) else "object"), None
    if k == "decision":
        return "decision", None
    raise ValueError(f"node {n['id']}: unknown v1 kind {k!r}")


def label_words(label):
    """Lower-case words (3+ letters) of a number's label, used to prefer the line that talks about the same thing."""
    return {w for w in re.findall(r"[^\W\d_]{3,}", str(label).lower())}


def resolve_number(repo, forbid, n, num, cache, nolines=()):
    """First cited line (in the cited range, or anywhere in a whole-file citation) that shows every digit token of the
    value as a whole number; among such lines the one sharing most words with the label wins (earliest on a tie).
    Files that must be cited without line numbers (meta.no_line_paths, handoffs) are skipped, not given up on."""
    val = str(num["value"])
    if not NUM_RE.search(val):
        return None
    lw = label_words(num.get("label", ""))
    d = n.get("details") or {}
    refs = list(d.get("sources", [])) + [s["path"] for s in d.get("scripts", [])] + [c["file"] for c in d.get("config", [])]
    for ref in refs:
        try:
            p, a, b = parse_ref(ref)
        except ValueError:
            continue
        if is_forbidden(p, forbid) or ".." in p.split("/"):
            continue
        if is_forbidden(p, nolines) or (a is None and p.lower().endswith((".md", ".log", ".txt")) and "handoff" in p.lower()):
            continue
        f = repo / p
        if not f.is_file():
            continue
        if f not in cache:
            cache[f] = f.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = cache[f]
        lo, hi = (a, b) if a else (1, len(lines))
        best = None
        for i in range(lo, min(hi, len(lines)) + 1):
            t = lines[i - 1]
            if not numbers_missing(val, t):
                score = len(lw & label_words(t))
                if best is None or score > best[0]:
                    best = (score, i)
        if best:
            return f"{p}:{best[1]}"
    return None


def migrate(data, repo, overrides, demote):
    meta = dict(data["meta"])
    meta.pop("kinds", None)
    meta["schema"] = 2
    forbid = list(DEFAULT_FORBIDDEN) + list(meta.get("forbidden_paths", []) or [])
    nolines = list(meta.get("no_line_paths", []) or [])
    nodes = json.loads(json.dumps(data["nodes"]))
    report = {"guards": [], "demoted": [], "numbers_unresolved": [], "numbers_resolved": 0, "kinds": {}}
    cache = {}
    for nid, n in nodes.items():
        kind, stereo = map_kind(n, overrides)
        n["kind"] = kind
        if stereo:
            n["stereotype"] = stereo
        report["kinds"][kind] = report["kinds"].get(kind, 0) + 1
        for e in n.get("edges", []):
            e.setdefault("guard", "")
            e.setdefault("feedback", False)
        d = n.get("details")
        if d:
            for num in d.get("numbers", []):
                src = resolve_number(repo, forbid, n, num, cache, nolines)
                num["src"] = src or ""
                if src:
                    report["numbers_resolved"] += 1
                else:
                    report["numbers_unresolved"].append(f"{nid}: {num['label']} = {num['value']}")
    # guards on decision exits (edges of a parent that start at a decision child)
    for nid, n in nodes.items():
        out = {}
        for e in n.get("edges", []):
            if nodes[e["from"]]["kind"] == "decision":
                out.setdefault(e["from"], []).append(e)
        for dec, es in out.items():
            for i, e in enumerate(es, 1):
                e["guard"] = f"exit {i}"
                report["guards"].append(f"{nid}: {dec} -> {e['to']} (placeholder guard 'exit {i}')")
    if demote:
        for nid, n in nodes.items():
            if n["kind"] != "decision":
                continue
            par = next((p for p in nodes.values() if nid in p.get("children", [])), None)
            exits = [e for e in (par or {}).get("edges", []) if e["from"] == nid]
            if n.get("children") or len(exits) < 2:
                n["kind"] = "action"
                n["stereotype"] = "check"
                for e in exits:
                    e["guard"] = ""
                report["demoted"].append(nid)
        report["guards"] = [g for g in report["guards"] if nodes[g.split(": ")[1].split(" -> ")[0]]["kind"] == "decision"]
    return {"meta": meta, "root": data["root"], "nodes": nodes}, report


def pf(o):
    return pprint.pformat(o, width=118, sort_dicts=False)


def emit_node(n):
    kw = [f"id={n['id']!r}", f"title={n['title']!r}", f"oneLine={n['oneLine']!r}", f"kind={n['kind']!r}"]
    for k in ("badge", "badgeNote", "check", "checkNote"):
        if n.get(k):
            kw.append(f"{k}={n[k]!r}")
    if n.get("checkUnsure"):
        kw.append("checkUnsure=True")
    if n.get("children"):
        kw.append(f"children={n['children']!r}")
        kw.append(f"levelSummary={n['levelSummary']!r}")
        kw.append("grid=" + repr({k: (v["col"], v["row"]) for k, v in n["grid"].items()}))
        kw.append("edges=" + pf(n["edges"]).replace("\n", "\n      "))
    if n.get("links"):
        kw.append("links=" + pf(n["links"]).replace("\n", "\n      "))
    for k in ("lane", "nudge", "stereotype", "type", "file", "attach"):
        if n.get(k) is not None:
            kw.append(f"{k}={n[k]!r}")
    out = "N(" + ",\n  ".join(kw) + ")\n"
    d = n.get("details")
    if d:
        dk = [f"{n['id']!r}", f"purpose={d['purpose']!r}",
              "inputs=" + pf([(x["name"], x["location"]) for x in d["inputs"]]),
              "outputs=" + pf([(x["name"], x["location"]) for x in d["outputs"]]),
              "scripts=" + pf([(x["path"], x["note"]) for x in d["scripts"]]),
              "config=" + pf([(x["file"], x["keys"]) for x in d["config"]]),
              "numbers=" + pf(d["numbers"]), "issues=" + pf(d["issues"]), "sources=" + pf(d["sources"]),
              f"verified={d['verified']!r}", f"missing={d['missing']!r}"]
        out += "D(" + ",\n  ".join(dk) + ")\n"
    return out


def emit_modules(data, outdir):
    nodes, root = data["nodes"], data["root"]
    outdir.mkdir(parents=True, exist_ok=True)

    def subtree(nid):
        out = [nid]
        for c in nodes[nid].get("children", []):
            out += subtree(c)
        return out

    parts = ["content_top"]
    (outdir / "content_top.py").write_text('"""Root node (migrated from v1)."""\nfrom content_base import D, N\n\n' + emit_node(nodes[root]), encoding="utf-8")
    for c in nodes[root]["children"]:
        name = f"content_{c}"
        parts.append(name)
        body = "\n".join(emit_node(nodes[i]) for i in subtree(c))
        (outdir / f"{name}.py").write_text(f'"""Subtree of {c} (migrated from v1)."""\nfrom content_base import D, N\n\n' + body, encoding="utf-8")
    meta = {k: v for k, v in data["meta"].items() if k != "schema"}
    (outdir / "content_meta.py").write_text('"""Meta and module list (migrated from v1)."""\n\nPARTS = ' + pf(parts) + "\nROOT = " + repr(root) + "\nMETA = " + pf(meta) + "\n", encoding="utf-8")
    return parts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("v1", type=Path)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="v2 pipeline.json to write")
    ap.add_argument("--emit-modules", type=Path, help="also write content modules into this folder")
    ap.add_argument("--override", action="append", default=[], metavar="ID=KIND", help="force the v2 kind of a node (object or datastore, usually)")
    ap.add_argument("--demote-bad-decisions", action="store_true")
    a = ap.parse_args()
    data = json.loads(a.v1.read_text(encoding="utf-8"))
    if data.get("meta", {}).get("schema") == 2:
        raise ValueError("this file is already schema 2")
    ov = {}
    for o in a.override:
        k, _, v = o.partition("=")
        if v not in ("action", "object", "datastore", "decision"):
            raise ValueError(f"--override {o!r}: kind must be action, object, datastore or decision")
        ov[k] = v
    new, rep = migrate(data, a.repo.resolve(), ov, a.demote_bad_decisions)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {a.out.resolve()} ({len(new['nodes'])} nodes); kinds {rep['kinds']}")
    print(f"numbers: {rep['numbers_resolved']} located on a cited line, {len(rep['numbers_unresolved'])} unresolved (validator will fail on them)")
    for u in rep["numbers_unresolved"][:40]:
        print("  UNRESOLVED NUMBER", u)
    print(f"decision exits with placeholder guards: {len(rep['guards'])}; decisions demoted to action/check: {len(rep['demoted'])}")
    for g in rep["guards"][:40]:
        print("  PLACEHOLDER GUARD", g)
    if a.emit_modules:
        parts = emit_modules(new, a.emit_modules)
        print(f"wrote {len(parts) + 1} content modules to {a.emit_modules.resolve()}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
