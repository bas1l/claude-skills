"""Validate a pipeline.json (schema 2) against references/validator_rules.md (stdlib only).

    python validate_pipeline.py <pipeline.json> --repo <repo root> [--forbid PATTERN ...] [--nolines GLOB ...]
                                [--allow-stubs]

Prints each error, then `RESULT PASS|FAIL (n errors)`; exit 0 on pass, 1 on fail. Source files are read only to
count lines and to find cited numbers; a forbidden path is refused by name and never opened. Never relax a rule to
pass: fix the content.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from pm_common import (ABS_RE, BADGES, BARS, CHECKS, CONTENT_KINDS, DEFAULT_FORBIDDEN, ID_RE, KINDS, MAX_COLS, MAX_CONTENT_CHILDREN,
                       MAX_ROWS, MAX_TOTAL_CHILDREN, NUM_RE, RESERVED_IDS, STRUCTURAL_KINDS, is_forbidden, numbers_missing,
                       parse_ref, rollup_of, sentences, words)


class Ctx:
    def __init__(self, repo, forbid, nolines):
        self.repo, self.forbid, self.nolines = repo, forbid, nolines
        self.errs = []
        self.warns = []
        self._lines = {}

    def E(self, msg):
        self.errs.append(msg)

    def lines_of(self, path):
        if path not in self._lines:
            self._lines[path] = path.read_text(encoding="utf-8", errors="replace").splitlines()
        return self._lines[path]

    def check_ref(self, ref, where, need_lines=False):
        """Validate a path[:a[-b]] reference; returns (file, a, b) or None."""
        try:
            p, a, b = parse_ref(ref)
        except ValueError:
            self.E(f"{where}: unparseable source reference {ref!r}")
            return None
        pp = p.replace("\\", "/")
        if re.match(r"^([A-Za-z]:|/)", pp) or ".." in pp.split("/"):
            self.E(f"{where}: source must be repo-relative, got {ref!r}")
            return None
        if is_forbidden(pp, self.forbid):
            self.E(f"{where}: forbidden source path {pp!r} (refused, not opened)")
            return None
        if a is not None and is_forbidden(pp, self.nolines):
            self.E(f"{where}: {pp!r} drifts (log or notes with newest entries first): cite it without line numbers")
            return None
        f = self.repo / pp
        if not f.exists():
            self.E(f"{where}: source file does not exist: {pp}")
            return None
        if a is None:
            if need_lines:
                self.E(f"{where}: {ref!r} needs line numbers")
                return None
            return f, None, None
        if not f.is_file():
            self.E(f"{where}: line numbers on a directory: {ref!r}")
            return None
        n = len(self.lines_of(f))
        if a < 1 or b < a or b > n:
            self.E(f"{where}: line range {a}-{b} outside {pp} ({n} lines)")
            return None
        return f, a, b


def check_meta(c, meta, nodes):
    for k in ("title", "subtitle", "generated", "repo"):
        if not isinstance(meta.get(k), str) or not meta[k].strip():
            c.E(f"meta.{k}: required non-empty string")
    if meta.get("schema") != 2:
        c.E("meta.schema must be 2 (run migrate_v1.py on a v1 file)")
    st = meta.get("status")
    if not isinstance(st, list) or not (1 <= len(st) <= 4) or not all(isinstance(s, str) and s.strip() for s in st):
        c.E("meta.status: list of 1 to 4 non-empty lines")
    for k, enum in (("badges", BADGES), ("checks", CHECKS)):
        v = meta.get(k)
        if not isinstance(v, dict) or set(v) != set(enum) or not all(isinstance(x, str) and x.strip() for x in v.values()):
            c.E(f"meta.{k}: legend texts needed for exactly {sorted(enum)}")
    if not isinstance(meta.get("roots", {}), dict):
        c.E("meta.roots must be an object")
    for i, cd in enumerate((meta.get("candidates") or {}).get("list", []) or []):
        for k in ("name", "status", "node", "what"):
            if not isinstance(cd.get(k), str) or not cd[k].strip():
                c.E(f"meta.candidates[{i}].{k}: required")
        if cd.get("node") not in nodes:
            c.E(f"meta.candidates[{i}].node {cd.get('node')!r} does not resolve")
        fol = cd.get("folder", "")
        if fol:
            if is_forbidden(fol, c.forbid):
                c.E(f"meta.candidates[{i}].folder forbidden path {fol!r}")
            elif "{" not in fol and not (c.repo / fol).exists():
                c.E(f"meta.candidates[{i}].folder does not exist: {fol}")
    for s in meta.get("sources", []) or []:
        c.check_ref(s, "meta.sources")


def check_node_shape(c, nid, n, nodes, parent_of):
    w = f"node {nid}"
    if n.get("id") != nid:
        c.E(f"{w}: id field {n.get('id')!r} differs from key")
    if not ID_RE.match(nid):
        c.E(f"{w}: id must match [a-z][a-z0-9_]*")
    elif nid in RESERVED_IDS:
        c.E(f"{w}: id {nid!r} is used by an element of the page itself (the URL hash is a node id); pick another id")
    kind = n.get("kind")
    if kind not in KINDS:
        c.E(f"{w}: kind {kind!r} not in {list(KINDS)}")
        return
    t, o = str(n.get("title", "")), str(n.get("oneLine", ""))
    if kind in CONTENT_KINDS:
        if not t.strip() or words(t) > 4 or len(t) > 30:
            c.E(f"{w}: title must be 1-4 words and at most 30 characters (got {words(t)} words, {len(t)} characters)")
        if not o.strip() or words(o) > 12:
            c.E(f"{w}: oneLine must be 1-12 words, got {words(o)}")
        b = n.get("badge")
        if b not in BADGES:
            c.E(f"{w}: badge {b!r} invalid")
        elif b != "none" and not str(n.get("badgeNote", "")).strip():
            c.E(f"{w}: badgeNote required when badge is {b}")
        ch = n.get("check")
        if ch not in CHECKS:
            c.E(f"{w}: check {ch!r} invalid")
        elif ch in ("claude", "mixed") and not str(n.get("checkNote", "")).strip():
            c.E(f"{w}: checkNote required when check is {ch}")
        if not isinstance(n.get("checkUnsure"), bool):
            c.E(f"{w}: checkUnsure must be boolean")
        if kind == "decision" and len(t) > 48:
            c.E(f"{w}: decision title over 48 characters")
        if kind == "decision" and t.split() and max(len(x) for x in t.split()) > 15:
            c.E(f"{w}: a decision title word is longer than 15 characters (does not fit the diamond)")
    else:
        if n.get("children") or n.get("details"):
            c.E(f"{w}: a {kind} has no children or details")
        if n.get("badge", "none") != "none" or n.get("check", "none") != "none":
            c.E(f"{w}: a {kind} carries no badge or check")
        if kind == "note":
            if not o.strip() or words(o) > 20 or len(o) > 140:
                c.E(f"{w}: note text (oneLine) must be 1-20 words and at most 140 characters")
            if not n.get("attach"):
                c.E(f"{w}: a note needs attach (the sibling id it comments on)")
        elif kind in ("start", "final"):
            if len(t) > 18 or words(t) > 3:
                c.E(f"{w}: {kind} label (title) at most 3 words and 18 characters")
        elif t.strip() and len(t) > 18:
            c.E(f"{w}: bar title at most 18 characters")
    ch = n.get("children", [])
    if not isinstance(ch, list):
        c.E(f"{w}: children must be a list")
        return
    for x in ch:
        if x not in nodes:
            c.E(f"{w}: child {x!r} does not resolve")
        elif x in parent_of:
            c.E(f"{x}: has more than one parent ({parent_of[x]} and {nid})")
        else:
            parent_of[x] = nid
    if len(set(ch)) != len(ch):
        c.E(f"{w}: duplicate child ids")
    for l in n.get("links", []):
        if l.get("target") not in nodes:
            c.E(f"{w}: link target {l.get('target')!r} does not resolve")
        if not str(l.get("reason", "")).strip():
            c.E(f"{w}: link to {l.get('target')} needs a reason")


def check_tree(c, root, nodes, parent_of):
    if root in parent_of:
        c.E(f"root {root} has a parent")
    for nid in nodes:
        if nid != root and nid not in parent_of:
            c.E(f"node {nid}: has no parent (unreachable)")
    seen, stack = set(), [(root, ())]
    while stack:
        nid, path = stack.pop()
        if nid in path:
            c.E(f"cycle through {nid}")
            continue
        seen.add(nid)
        for x in nodes[nid].get("children", []):
            if x in nodes:
                stack.append((x, path + (nid,)))
    for nid in nodes:
        if nid not in seen and nid in parent_of:
            c.E(f"node {nid}: not reachable from root")


def check_level(c, nid, n, nodes, allow_stub):
    """Grid, lanes, edges, bars, roll-up of one parent."""
    ch = n["children"]
    w = f"level {nid}"
    if not isinstance(ch, list):
        return
    kids = [x for x in ch if x in nodes]
    kidset = set(kids)
    content = [x for x in kids if nodes[x].get("kind") in CONTENT_KINDS]
    if not (2 <= len(content) <= MAX_CONTENT_CHILDREN):
        c.E(f"{w}: needs 2 to {MAX_CONTENT_CHILDREN} content boxes (action, object, datastore, decision), has {len(content)}")
    if len(ch) > MAX_TOTAL_CHILDREN:
        c.E(f"{w}: at most {MAX_TOTAL_CHILDREN} children in total (has {len(ch)})")
    ls = n.get("levelSummary")
    if not ls or not str(ls).strip():
        c.E(f"{w}: levelSummary required for a parent")
    elif words(ls) > 30:
        c.E(f"{w}: levelSummary over 30 words ({words(ls)})")
    grid = n.get("grid", {})
    if not isinstance(grid, dict):
        c.E(f"{w}: grid must be an object {{child: {{col, row}}}}")
        grid = {}
    if set(grid) != set(ch):
        c.E(f"{w}: grid keys must equal children (missing {sorted(set(ch) - set(grid))}, extra {sorted(set(grid) - set(ch))})")
    cells, pos = {}, {}
    for k, v in grid.items():
        if k not in kidset:
            continue  # reported above (grid keys must equal children); never used for edges
        if not isinstance(v, dict):
            c.E(f"{w}: grid cell of {k} must be an object with col and row")
            continue
        col, row = v.get("col"), v.get("row")
        if not (isinstance(col, int) and isinstance(row, int)) or not (0 <= col < MAX_COLS and 0 <= row < MAX_ROWS):
            c.E(f"{w}: grid cell of {k} outside {MAX_COLS} columns x {MAX_ROWS} rows: {v}")
            continue
        if (col, row) in cells:
            c.E(f"{w}: {k} and {cells[(col, row)]} share cell {(col, row)}")
        cells[(col, row)] = k
        pos[k] = (col, row)
    # lanes
    lanes = {k: nodes[k].get("lane") for k in kids}
    if any(lanes.values()):
        if not all(lanes.values()):
            c.E(f"{w}: lanes are all-or-none; no lane for {sorted(k for k, v in lanes.items() if not v)}")
        else:
            rows_of = {}
            for k, ln in lanes.items():
                if len(str(ln)) > 24:
                    c.E(f"{w}: lane name {ln!r} over 24 characters")
                if k in pos:
                    rows_of.setdefault(pos[k][1], set()).add(ln)
            for r, s in rows_of.items():
                if len(s) > 1:
                    c.E(f"{w}: row {r} mixes lanes {sorted(s)}")
            by_lane = {}
            for r, s in rows_of.items():
                for ln in s:
                    by_lane.setdefault(ln, []).append(r)
            spans = sorted((min(rs), max(rs), ln) for ln, rs in by_lane.items())
            for ln, rs in by_lane.items():
                if sorted(rs) != list(range(min(rs), max(rs) + 1)):
                    c.E(f"{w}: lane {ln!r} rows {sorted(rs)} are not contiguous")
            for (a1, b1, l1), (a2, b2, l2) in zip(spans, spans[1:]):
                if a2 <= b1:
                    c.E(f"{w}: lanes {l1!r} and {l2!r} interleave")
    # edges
    touched, seen_e, seen_n, gaps = set(), set(), set(), {}
    out_deg, in_deg = {k: 0 for k in kids}, {k: 0 for k in kids}
    exits = {}
    edge_list = n.get("edges", [])
    if not isinstance(edge_list, list):
        c.E(f"{w}: edges must be a list")
        edge_list = []
    edge_list = [e for e in edge_list if isinstance(e, dict)]
    for e in edge_list:
        fa, to = e.get("from"), e.get("to")
        label, guard = str(e.get("label", "")), str(e.get("guard", ""))
        fb = e.get("feedback", False)
        ew = f"{w} edge {fa}->{to}"
        if not isinstance(fb, bool):
            c.E(f"{ew}: feedback must be boolean")
            fb = False
        if fa not in kidset or to not in kidset:
            c.E(f"{ew}: both ends must be children of this level (got {[x for x in (fa, to) if x not in kidset]} that are not)")
            continue
        if fa not in pos or to not in pos:
            c.E(f"{ew}: endpoints must have a valid grid cell")
            continue
        if fa == to:
            c.E(f"{ew}: self edge")
            continue
        if (fa, to) in seen_e:
            c.E(f"{ew}: duplicate edge")
        seen_e.add((fa, to))
        ka, kb = nodes[fa].get("kind"), nodes[to].get("kind")
        if ka == "note" or kb == "note":
            c.E(f"{ew}: a note is attached with its `attach` field, not with an edge")
            continue
        structural_end = ka in STRUCTURAL_KINDS or kb in STRUCTURAL_KINDS
        if len(label) > 30:
            c.E(f"{ew}: label over 30 characters ({len(label)})")
        if ka == "decision":
            if not guard.strip():
                c.E(f"{ew}: an exit of a decision needs a guard")
            elif len(guard) > 14:
                c.E(f"{ew}: guard over 14 characters")
            exits.setdefault(fa, []).append(guard.strip())
        elif guard.strip():
            c.E(f"{ew}: a guard is only for exits of a decision")
        if not label.strip() and not structural_end and not (ka == "decision" and guard.strip()):
            c.E(f"{ew}: label required (what is passed on, at most 30 characters)")
        text = (f"[{guard}] " if guard else "") + label
        if len(text.strip()) > 36:
            c.E(f"{ew}: arrow text '{text.strip()}' over 36 characters (shorten the guard or the label)")
        (c1, r1), (c2, r2) = pos[fa], pos[to]
        out_deg[fa] += 1
        in_deg[to] += 1
        if fb:
            if not (c2 < c1 or (c2 == c1 and r2 < r1)):
                c.E(f"{ew}: marked feedback but it points forward; drop feedback or reverse it")
            if ka in BARS or kb in BARS:
                c.E(f"{ew}: a feedback edge cannot end at a fork or join bar")
            continue
        touched.update((fa, to))
        if (to, fa) in seen_n:
            c.E(f"{ew}: the reverse edge {to}->{fa} also exists as a normal edge, so the two would be drawn on top of each other; "
                f"make the return path a feedback edge or drop one")
        seen_n.add((fa, to))
        bar_edge = ka in BARS or kb in BARS
        if c2 < c1:
            c.E(f"{ew}: points left (col {c1} -> {c2}) and is not a feedback edge")
        elif c2 - c1 > 1 or (abs(r2 - r1) > 1 and not bar_edge):  # a bar edge is drawn straight at the other end's height
            c.E(f"{ew}: cells are not neighbours ({(c1, r1)} -> {(c2, r2)})")
        elif c2 == c1:
            if bar_edge:
                c.E(f"{ew}: a fork or join bar takes edges from the neighbouring columns, not from its own column")
        else:
            # a bar edge is horizontal at the height of its non-bar end: use that row for the crossing test
            re1 = r2 if ka in BARS and kb not in BARS else r1
            re2 = r1 if kb in BARS and ka not in BARS else r2
            if ka in BARS and kb in BARS:
                re1 = re2 = r1
            gaps.setdefault(c1, []).append((re1, re2, fa, to))
    for g, lst in gaps.items():
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                a, b = lst[i], lst[j]
                if (a[0] - b[0]) * (a[1] - b[1]) < 0:
                    c.E(f"{w}: edges {a[2]}->{a[3]} and {b[2]}->{b[3]} cross in the gap after column {g}")
    for d, gs in exits.items():
        if len(gs) < 2:
            c.E(f"{w}: decision {d} needs at least two exits")
        if len(set(gs)) != len(gs):
            c.E(f"{w}: decision {d} has two exits with the same guard")
    for k in kids:
        kd = nodes[k].get("kind")
        if kd == "note":
            att = nodes[k].get("attach")
            if att not in kids or att == k:
                c.E(f"{w}: note {k} attaches to {att!r}, which is not a sibling")
            elif k in pos and att in pos:
                (a1, b1), (a2, b2) = pos[k], pos[att]
                if abs(a1 - a2) + abs(b1 - b2) != 1:
                    c.E(f"{w}: note {k} must sit in the cell right next to {att} (left, right, above or below)")
            continue
        if k in pos and k not in touched:
            c.E(f"{w}: child {k} is not touched by any normal (non-feedback) edge")
        if kd == "decision" and out_deg[k] < 2:
            c.E(f"{w}: decision {k} needs at least two exits")
        if kd == "fork" and (out_deg[k] < 2 or in_deg[k] < 1):
            c.E(f"{w}: fork {k} needs 1+ input and 2+ outputs")
        if kd == "join" and (in_deg[k] < 2 or out_deg[k] < 1):
            c.E(f"{w}: join {k} needs 2+ inputs and 1+ output")
        if kd == "start" and (in_deg[k] or out_deg[k] < 1):
            c.E(f"{w}: start {k} needs no input and 1+ output")
        if kd == "final" and (out_deg[k] or in_deg[k] < 1):
            c.E(f"{w}: final {k} needs 1+ input and no output")
    # bars span the rows of their neighbours; nothing else may sit in that part of the column
    for k in kids:
        if nodes[k].get("kind") in BARS and k in pos:
            col, row = pos[k]
            rows = [row]
            for e in edge_list:
                if e.get("feedback"):
                    continue
                other = e.get("to") if e.get("from") == k else e.get("from") if e.get("to") == k else None
                if other in pos:
                    rows.append(pos[other][1])
            for r in range(min(rows), max(rows) + 1):
                o = cells.get((col, r))
                if o and o != k:
                    c.E(f"{w}: bar {k} spans rows {min(rows)}-{max(rows)} of column {col}, but {o} sits in row {r}")
    # roll-up over content children
    want = rollup_of([nodes[x].get("check", "none") for x in content])
    if n.get("check") != want and not allow_stub:
        c.E(f"{w}: check {n.get('check')!r} but the roll-up of its children gives {want!r}")


def check_numbers(c, w, items):
    for it in items:
        lab, val = str(it.get("label", "")).strip(), str(it.get("value", "")).strip()
        if not lab or not val:
            c.E(f"{w}: numbers entries need label and value")
            continue
        if it.get("derived"):
            if not str(it["derived"]).strip():
                c.E(f"{w}: number {lab!r}: derived needs an explanation")
            continue
        if not str(it.get("src", "")).strip():
            c.E(f"{w}: number {lab!r}: no src (cite path:line where the value appears, or mark it derived with an explanation)")
            continue
        if not NUM_RE.search(val):
            c.E(f"{w}: number {lab!r} value {val!r} has no digits (a number entry holds a number; put words in issues)")
            continue
        r = c.check_ref(it.get("src", ""), f"{w} number {lab!r} src", need_lines=True)
        if not r:
            continue
        f, a, b = r
        text = "\n".join(c.lines_of(f)[a - 1:b])
        for t in numbers_missing(val, text):
            c.E(f"{w}: number {lab!r}: {t!r} is not on the cited lines {it['src']} as a whole number "
                f"(not part of 18, utf-8, libx264 or 127.0.0.1; cite the line that shows it, or mark it derived)")


def check_leaf(c, nid, n, roots):
    w = f"leaf {nid}"
    d = n.get("details")
    if not isinstance(d, dict):
        c.E(f"{w}: details missing")
        return
    pur = d.get("purpose", "")
    ns = len(sentences(pur)) if isinstance(pur, str) else 0
    if not (2 <= ns <= 3):
        c.E(f"{w}: purpose must be 2-3 sentences (found {ns})")
    for k in ("inputs", "outputs"):
        lst = d.get(k)
        if not isinstance(lst, list):
            c.E(f"{w}: details.{k} must be a list")
            continue
        for it in lst:
            if not str(it.get("name", "")).strip() or not str(it.get("location", "")).strip():
                c.E(f"{w}: details.{k} entries need name and location")
                continue
            for key in re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", it["location"]):
                if key not in roots:
                    c.E(f"{w}: location {it['location']!r} uses unknown root {{{key}}}")
    for it in d.get("scripts", []) or []:
        if not str(it.get("note", "")).strip():
            c.E(f"{w}: details.scripts entry {it.get('path')!r} needs a note")
        c.check_ref(str(it.get("path", "")), w + " scripts")
    for it in d.get("config", []) or []:
        f_ = str(it.get("file", ""))
        if not f_.strip() or not isinstance(it.get("keys"), list) or not it["keys"]:
            c.E(f"{w}: details.config entries need file and keys")
            continue
        r = c.check_ref(f_, w + " config")
        if r and r[0].is_file():
            text = "\n".join(c.lines_of(r[0]))
            for key in it["keys"]:
                last = str(key).split(".")[-1]
                if last not in text:
                    c.warns.append(f"{w}: config key {key!r} not found in {f_}")
    check_numbers(c, w, d.get("numbers", []) or [])
    if not isinstance(d.get("issues"), list):
        c.E(f"{w}: details.issues must be a list")
    src = d.get("sources")
    if not isinstance(src, list) or not src:
        c.E(f"{w}: at least one source required")
    else:
        for s in src:
            c.check_ref(s, w + " sources")
    if not isinstance(d.get("verified"), bool):
        c.E(f"{w}: details.verified must be boolean")
    elif not d["verified"] and not str(d.get("missing", "")).strip():
        c.E(f"{w}: unverified leaf needs details.missing")


def scan_abs(c, o, where):
    if isinstance(o, str):
        if ABS_RE.search(o):
            c.E(f"{where}: looks like an absolute machine path: {o[:60]!r}")
    elif isinstance(o, dict):
        for k, v in o.items():
            scan_abs(c, v, f"{where}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            scan_abs(c, v, f"{where}[{i}]")


def validate(data, repo, forbid=(), nolines=(), allow_stubs=False):
    meta0 = data.get("meta", {}) if isinstance(data, dict) else {}
    patterns = list(DEFAULT_FORBIDDEN) + list(meta0.get("forbidden_paths", []) or []) + list(forbid)
    nl = list(meta0.get("no_line_paths", []) or []) + list(nolines)
    c = Ctx(Path(repo).resolve(), patterns, nl)
    if not isinstance(data, dict):
        c.E("top level must be an object")
        return c
    for k in ("meta", "root", "nodes"):
        if k not in data:
            c.E(f"top level: missing {k!r}")
    if c.errs:
        return c
    meta, root, nodes = data["meta"], data["root"], data["nodes"]
    if root not in nodes:
        c.E(f"root {root!r} not in nodes")
        return c
    check_meta(c, meta, nodes)
    parent_of = {}
    for nid, n in nodes.items():
        check_node_shape(c, nid, n, nodes, parent_of)
    check_tree(c, root, nodes, parent_of)
    for nid, n in nodes.items():
        if n.get("children"):
            check_level(c, nid, n, nodes, allow_stubs)
    roots = meta.get("roots", {}) if isinstance(meta.get("roots", {}), dict) else {}
    for nid, n in nodes.items():
        if n.get("kind") in CONTENT_KINDS and not n.get("children"):
            if allow_stubs and parent_of.get(nid) == root:
                continue
            check_leaf(c, nid, n, roots)
    scan_abs(c, data, "pipeline.json")
    if not allow_stubs and not (60 <= len(nodes) <= 150):
        c.warns.append(f"{len(nodes)} nodes (aim 60-150)")
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=Path, help="pipeline.json")
    ap.add_argument("--repo", type=Path, required=True, help="repository root that the sources are relative to")
    ap.add_argument("--forbid", action="append", default=[], help="extra forbidden path pattern (folder: 'x/', or a glob); repeatable")
    ap.add_argument("--nolines", action="append", default=[], help="glob of files that must be cited WITHOUT line numbers; repeatable")
    ap.add_argument("--allow-stubs", action="store_true", help="staged build: level-0 nodes may still lack children and details")
    a = ap.parse_args()
    try:
        data = json.loads(a.path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"cannot load {a.path}: {e}")
        print("RESULT FAIL (1 errors)")
        return 1
    c = validate(data, a.repo, a.forbid, a.nolines, a.allow_stubs)
    for w in c.warns:
        print("WARN " + w)
    for e in c.errs:
        print("ERROR " + e)
    print(f"RESULT {'PASS' if not c.errs else 'FAIL'} ({len(c.errs)} errors)")
    return 0 if not c.errs else 1


if __name__ == "__main__":
    sys.exit(main())
