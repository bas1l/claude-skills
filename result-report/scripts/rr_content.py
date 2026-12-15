"""Shared content layer: load the content file, validate it, check premises against the project's code, run the
stage loaders, resolve {{expr ## fmt}} tokens. Every renderer (page, video, slides outline, explorer) goes through
this module so they cannot disagree. Fail-fast: any missing input, premise, file or loader raises.

Run directly to validate a content file:  python rr_content.py content.yaml [--lang en] [--skip-premises]
"""
import argparse
import copy
import datetime
import importlib.util
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import rr_map
import rr_visuals
from rr_lang import KNOWN_LANGS, labels

STATUS_DERIVED = ("proven", "plausible")
STATUS_RESULT = ("proven", "plausible", "measured")
STAGE_KEYS = ("id", "title", "purpose", "caption", "origin", "real", "loader")
TOKEN = re.compile(r"\{\{([\s\S]+?)##([\s\S]+?)\}\}")
ANY_TOKEN = re.compile(r"\{\{|\}\}")
# An unquoted YAML scalar ends at ' #': a token delimiter ' ##' outside quotes (and outside a block scalar) silently
# truncates the text, so load_yaml refuses it.
QUOTED = re.compile(r'"(?:[^"\\]|\\.)*"' + r"|'[^']*'")
BLOCK_START = re.compile(r":\s*[|>][+-]?\d*\s*$|^\s*-\s*[|>][+-]?\d*\s*$")


def need_ruamel():
    try:
        from ruamel.yaml import YAML
    except ImportError as e:
        raise ImportError("ruamel.yaml is required: python -m pip install ruamel.yaml") from e
    return YAML


def plain(o):
    """ruamel round-trip objects -> plain dict/list/str/number."""
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [plain(v) for v in o]
    if isinstance(o, (datetime.date, datetime.datetime)):
        return o.isoformat()[:10]
    if isinstance(o, bool) or o is None:
        return o
    if isinstance(o, int):
        return int(o)
    if isinstance(o, float):
        return float(o)
    return str(o)


def load_yaml(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"file not found: {path}")
    YAML = need_ruamel()
    text = path.read_text(encoding="utf8")
    block_indent = None
    for no, line in enumerate(text.splitlines(), 1):
        indent = len(line) - len(line.lstrip())
        if block_indent is not None:
            if not line.strip() or indent > block_indent:
                continue
            block_indent = None
        if BLOCK_START.search(line):
            block_indent = indent
            continue
        bare = QUOTED.sub('""', line)
        if "{{" in bare and re.search(r"\s##", bare) and not bare.lstrip().startswith("#"):
            raise ValueError(f"{path}:{no}: a value holding a token ' ## ' must be quoted (an unquoted ' #' starts a YAML comment "
                             f"and silently cuts the text): {line.strip()[:100]}")
    return plain(YAML(typ="rt").load(text))


def parse_date(s, where):
    try:
        d = datetime.date.fromisoformat(str(s))
    except ValueError as e:
        raise ValueError(f"{where}: date {s!r} is not YYYY-MM-DD") from e
    if d > datetime.date.today():
        raise ValueError(f"{where}: date {s} is in the future")
    return d


def collapse(o, lang):
    """Replace every mapping whose keys are all language codes by its text for `lang` (a missing language raises)."""
    if isinstance(o, dict):
        if o and set(o) <= KNOWN_LANGS:
            if lang not in o:
                raise ValueError(f"text has no {lang!r} version: {json.dumps(o, ensure_ascii=False)[:120]}")
            return o[lang]
        return {k: collapse(v, lang) for k, v in o.items()}
    if isinstance(o, list):
        return [collapse(v, lang) for v in o]
    return o


class Content:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.dir = self.path.parent
        self.raw = load_yaml(self.path)
        self.notices = []
        self.validate_structure()
        self.tables = None
        for n in self.notices:
            print(n, file=sys.stderr)

    # ------------------------------------------------------------------ structure
    def need(self, d, key, where, typ=None):
        if not isinstance(d, dict) or key not in d or d[key] in (None, "", []):
            raise ValueError(f"{where}: required field {key!r} missing or empty")
        if typ and not isinstance(d[key], typ):
            raise ValueError(f"{where}.{key}: expected {typ.__name__}")
        return d[key]

    def validate_structure(self):
        r = self.raw
        for k in ("meta", "premises", "question", "pipeline", "stages", "results", "visuals"):
            self.need(r, k, "content")
        m = r["meta"]
        for k in ("title", "date", "languages", "project_root"):
            self.need(m, k, "meta")
        parse_date(m["date"], "meta.date")
        self.languages = list(m["languages"])
        for lg in self.languages:
            labels(lg)
        self.root = (self.dir / str(m["project_root"])).resolve()  # an absolute project_root (another drive) is used as is
        if not self.root.is_dir():
            raise FileNotFoundError(f"meta.project_root does not exist: {self.root}")
        self.banned = [re.compile(p, re.I) for p in m.get("banned_terms", [])]
        seen = set()
        p = r["premises"]
        for cat in ("definitions", "fixed_decisions", "derived"):
            self.need(p, cat, "premises", list)
            for it in p[cat]:
                where = f"premises.{cat}"
                iid = self.need(it, "id", where)
                if iid in seen:
                    raise ValueError(f"duplicate id {iid}")
                seen.add(iid)
                where = f"premise {iid}"
                self.need(it, "text", where)
                self.need(it, "caption", where)
                self.need(it, "visual", where)
                if cat == "definitions":
                    self.need(it, "term", where)
                parse_date(self.need(it, "date", where), where + ".date")
                src = self.need(it, "source", where, dict)
                kind = self.need(src, "kind", where + ".source")
                if kind not in ("file", "config", "commit"):
                    raise ValueError(f"{where}.source.kind {kind!r} not in file/config/commit")
                if kind == "commit" and not isinstance(src.get("sha"), str):
                    raise ValueError(f"{where}.source.sha must be a quoted string (an all-digit sha such as 9690556 is read by YAML as a number): write sha: \"{src.get('sha')}\"")
                if cat == "derived":
                    st = self.need(it, "status", where)
                    if st not in STATUS_DERIVED:
                        raise ValueError(f"{where}.status {st!r} not in {STATUS_DERIVED}")
                    self.need(it, "basis", where)
        self.need(r["question"], "text", "question")
        self.need(r["question"], "caption", "question")
        self.need(r["question"], "visual", "question")
        self.need(r["pipeline"], "caption", "pipeline")
        ids = []
        for s in r["stages"]:
            for k in STAGE_KEYS:
                self.need(s, k, f"stage {s.get('id', '?')}")
            if not isinstance(s["real"], bool):
                raise ValueError(f"stage {s['id']}.real must be true or false")
            ld = s["loader"]
            for k in ("file", "function"):
                self.need(ld, k, f"stage {s['id']}.loader")
            if s["id"] in ids or s["id"] in seen:
                raise ValueError(f"duplicate id {s['id']}")
            ids.append(s["id"])
        for s in r["stages"]:
            for i in s.get("inputs", []):
                if i not in ids:
                    raise ValueError(f"stage {s['id']}: input {i!r} is not a stage id")
        finals = [s["id"] for s in r["stages"] if s.get("final")]
        if len(finals) != 1:
            raise ValueError(f"exactly one stage needs final: true (the outcome); found {finals}")
        self.stage_ids = ids
        self.final_id = finals[0]
        for res in r["results"]:
            rid = self.need(res, "id", "results")
            if rid in seen or rid in ids:
                raise ValueError(f"duplicate id {rid}")
            seen.add(rid)
            w = f"result {rid}"
            self.need(res, "claim", w)
            if "figure" in res:
                raise ValueError(f"{w}: the field 'figure' was replaced by 'visual' (an id under `visuals:`); a chart from stage data is a visual with a `chart:` spec")
            self.need(res, "visual", w)
            if self.need(res, "status", w) not in STATUS_RESULT:
                raise ValueError(f"{w}.status not in {STATUS_RESULT}")
            ex = self.need(res, "example", w, dict)
            self.need(ex, "text", w + ".example")
            if not isinstance(ex.get("real"), bool):
                raise ValueError(f"{w}.example.real must be true or false")
            sf = self.need(res, "source_file", w)
            if not self.source_path(sf).is_file():
                raise FileNotFoundError(f"{w}.source_file does not exist: {self.source_path(sf)} (relative paths start at project_root, absolute paths may lie anywhere)")
        for c in r.get("conjectures", []):
            cid = self.need(c, "id", "conjectures")
            if cid in seen:
                raise ValueError(f"duplicate id {cid}")
            seen.add(cid)
            self.need(c, "text", f"conjecture {cid}")
            self.need(c, "why_unproven", f"conjecture {cid}")
            self.need(c, "visual", f"conjecture {cid}")
        self.map = None
        if r.get("pipeline_map") is not None:
            if r.get("diagram") is not None:
                raise ValueError("content has both `pipeline_map:` and `diagram:`; give the pipeline map only (`diagram:` is deprecated, core/uml.md)")
            if self.languages != ["en"]:
                raise ValueError(f"pipeline_map: the map's text is English only, so meta.languages must be [en] (found {self.languages})")
            self.map = rr_map.load(r["pipeline_map"], self.dir, self.root)
            self.notices += [f"note: pipeline_map: {w}" for w in self.map["warnings"]]
        elif r.get("diagram"):
            self.notices.append("DEPRECATED: the hand-written `diagram:` key still builds, but a pipeline map replaces it. Build one with the pipeline-map "
                                "skill and point `pipeline_map: {file: .../pipeline.json}` at it (core/uml.md, core/content-model.md).")
        rr_visuals.validate_specs(r["visuals"], set(ids), bool(r.get("diagram") or self.map))
        rr_visuals.unit_visuals(r)  # every unit has a visual that exists; raises otherwise
        # multi-language: every human text field must be a language mapping carrying every declared language
        if len(self.languages) > 1:
            for where, v in self.text_fields():
                if not (isinstance(v, dict) and set(self.languages) <= set(v)):
                    raise ValueError(f"{where}: must give text in every declared language {self.languages}")
        d = r.get("diagram")
        if d:
            for k, b in d["boxes"].items():
                if b.get("stage") and b["stage"] not in ids:
                    raise ValueError(f"diagram box {k}: stage {b['stage']!r} unknown")

    def source_path(self, sf):
        """A result's source_file: an absolute path as is, a relative one from project_root."""
        return (self.root / str(sf)).resolve()

    def text_fields(self):
        r = self.raw
        yield "meta.title", r["meta"]["title"]
        for cat, items in r["premises"].items():
            for it in items:
                yield f"premise {it['id']}.text", it["text"]
                yield f"premise {it['id']}.caption", it["caption"]
                if cat == "definitions":
                    yield f"premise {it['id']}.term", it["term"]
        yield "question.text", r["question"]["text"]
        yield "question.caption", r["question"]["caption"]
        yield "pipeline.caption", r["pipeline"]["caption"]
        for vid, v in r["visuals"].items():
            yield f"visual {vid}.alt", v["alt"]
        for s in r["stages"]:
            yield f"stage {s['id']}.title", s["title"]
            yield f"stage {s['id']}.purpose", s["purpose"]
            yield f"stage {s['id']}.caption", s["caption"]
        for x in r["results"]:
            yield f"result {x['id']}.claim", x["claim"]
            yield f"result {x['id']}.example.text", x["example"]["text"]
        for c in r.get("conjectures", []):
            yield f"conjecture {c['id']}.text", c["text"]
            yield f"conjecture {c['id']}.why_unproven", c["why_unproven"]
        for k, b in (r.get("diagram") or {}).get("boxes", {}).items():
            yield f"diagram box {k}.name", b["name"]

    # ------------------------------------------------------------------ premises
    def git(self, *args):
        out = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, encoding="utf8")
        return out.returncode, out.stdout.strip(), out.stderr.strip()

    def check_premises(self):
        """Every premise must still hold in the current code. Returns a list of 'checked' strings; raises on the first stale one."""
        notes = []
        for cat, items in self.raw["premises"].items():
            for it in items:
                src, w = it["source"], f"premise {it['id']}"
                kind = src["kind"]
                if kind == "file":
                    f = self.root / self.need(src, "path", w + ".source")
                    if not f.is_file():
                        raise FileNotFoundError(f"{w}: source file missing: {f}")
                    if src.get("contains") and src["contains"] not in f.read_text(encoding="utf8"):
                        raise ValueError(f"{w}: STALE, {f} no longer contains {src['contains']!r}")
                elif kind == "config":
                    f = self.root / self.need(src, "path", w + ".source")
                    key = self.need(src, "key", w + ".source")
                    if "expect" not in src:
                        raise ValueError(f"{w}.source needs expect")
                    if not f.is_file():
                        raise FileNotFoundError(f"{w}: config file missing: {f}")
                    cfg = json.loads(f.read_text(encoding="utf8")) if f.suffix == ".json" else load_yaml(f)
                    cur = cfg
                    for part in str(key).split("."):
                        if not isinstance(cur, dict) or part not in cur:
                            raise ValueError(f"{w}: STALE, key {key!r} not found in {f}")
                        cur = cur[part]
                    if cur != src["expect"]:
                        raise ValueError(f"{w}: STALE, {f} key {key} is {cur!r}, premise expects {src['expect']!r}")
                else:  # commit
                    sha = self.need(src, "sha", w + ".source")
                    rc, _, err = self.git("cat-file", "-e", f"{sha}^{{commit}}")
                    if rc:
                        raise ValueError(f"{w}: commit {sha} not found in {self.root}: {err}")
                    rc, _, err = self.git("merge-base", "--is-ancestor", sha, "HEAD")
                    if rc:
                        raise ValueError(f"{w}: STALE, commit {sha} is not an ancestor of the current HEAD")
                    paths = src.get("paths")
                    if not paths:
                        raise ValueError(f"{w}.source needs paths (files whose change since the commit makes the premise stale)")
                    rc, out, err = self.git("diff", "--name-only", sha, "--", *paths)
                    if rc:
                        raise RuntimeError(f"{w}: git diff failed: {err}")
                    if out:
                        raise ValueError(f"{w}: STALE, changed since {sha}: {out.replace(chr(10), ', ')}")
                notes.append(f"{it['id']} ok ({kind})")
        return notes

    def head(self):
        rc, out, err = self.git("rev-parse", "--short", "HEAD")
        if rc:
            raise RuntimeError(f"git rev-parse HEAD failed in {self.root}: {err}")
        return out

    # ------------------------------------------------------------------ stage data
    def load_tables(self):
        if self.tables is not None:
            return self.tables
        tables = {}
        for s in self.raw["stages"]:
            ld = s["loader"]
            f = (self.dir / ld["file"]).resolve()
            if not f.is_file():
                raise FileNotFoundError(f"stage {s['id']}: loader file missing: {f}")
            spec = importlib.util.spec_from_file_location(f"rr_loader_{s['id']}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, ld["function"]):
                raise AttributeError(f"stage {s['id']}: {f} has no function {ld['function']}")
            tab = getattr(mod, ld["function"])(**ld.get("args", {}))
            tables[s["id"]] = check_table(tab, f"stage {s['id']}")
        self.tables = tables
        return tables

    # ------------------------------------------------------------------ tokens
    def namespace(self):
        t = self.load_tables()

        def col(stage, name):
            if stage not in t or name not in t[stage]:
                raise KeyError(f"token refers to unknown {stage}.{name}")
            return t[stage][name]

        def mean(stage, name):
            v = col(stage, name)
            return sum(v) / len(v)

        def std(stage, name):
            v = col(stage, name)
            m = sum(v) / len(v)
            return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))

        def n(stage):
            if stage not in t:
                raise KeyError(f"token refers to unknown stage {stage}")
            return len(next(iter(t[stage].values())))

        def count(stage, name, value):
            return sum(1 for x in col(stage, name) if x == value)

        return dict(col=col, mean=mean, std=std, n=n, count=count, minv=lambda s, c: min(col(s, c)), maxv=lambda s, c: max(col(s, c)),
                    len=len, sum=sum, min=min, max=max, abs=abs, round=round, math=math,
                    sorted=sorted, set=set, list=list, range=range, float=float, int=int, any=any, all=all, zip=zip)

    def resolve_text(self, s, lang):
        ns = self.namespace()
        dec = labels(lang)["decimal"]

        def sub(m):
            expr, fmt = m.group(1).strip(), m.group(2).strip()
            try:
                val = eval(expr, {"__builtins__": {}, **ns})  # one namespace: comprehensions inside a token see col, n, ...
            except Exception as e:
                raise ValueError(f"token {{{{{expr}}}}} failed: {e}") from e
            out = format(val, fmt)
            return out.replace(".", dec) if dec != "." else out

        out = TOKEN.sub(sub, s)
        if ANY_TOKEN.search(out):
            raise ValueError(f"unresolved or malformed token (every token needs 'expr ## fmt'): {s[:120]}")
        return out

    def localized(self, lang):
        """The whole content with language mappings collapsed, tokens resolved and banned terms checked."""
        if lang not in self.languages:
            raise ValueError(f"language {lang!r} is not declared in meta.languages {self.languages}")
        c = collapse(copy.deepcopy(self.raw), lang)

        def walk(o, path):
            if isinstance(o, dict):
                return {k: walk(v, f"{path}.{k}") for k, v in o.items()}
            if isinstance(o, list):
                return [walk(v, f"{path}[{i}]") for i, v in enumerate(o)]
            if isinstance(o, str):
                if "{{" in o or "}}" in o:
                    try:
                        return self.resolve_text(o, lang)
                    except ValueError as e:
                        raise ValueError(f"{path}: {e}") from e
                return o
            return o

        c = walk(c, "content")
        if self.map:  # the chosen level of the pipeline map as the `diagram:` spec that video and slides draw (rr_uml_mpl)
            c["diagram"] = copy.deepcopy(self.map["spec"])
        for r in c["results"]:  # shown to the reader as an absolute path
            r["source_file"] = str(self.source_path(r["source_file"]))
        rr_visuals.check_budgets(c)
        for where, text in prose_fields(c):
            for pat in self.banned:
                if pat.search(text):
                    raise ValueError(f"banned wording /{pat.pattern}/ in {where}: {text[:120]}")
        return c


def prose_fields(c):
    """(where, text) of every sentence the reader sees, in a localised content dict. Banned terms are checked here only:
    never meta.banned_terms itself, project_root, paths, sources, origins, code quotes (source.contains), file names, ids."""
    yield "meta.title", c["meta"]["title"]
    for cat, items in c["premises"].items():
        for it in items:
            yield f"premise {it['id']}.text", it["text"]
            yield f"premise {it['id']}.caption", it["caption"]
            if cat == "definitions":
                yield f"premise {it['id']}.term", it["term"]
            if cat == "derived":
                yield f"premise {it['id']}.basis", it["basis"]
            if it.get("say"):
                yield f"premise {it['id']}.say", it["say"]
    yield "question.text", c["question"]["text"]
    yield "question.caption", c["question"]["caption"]
    yield "pipeline.caption", c["pipeline"]["caption"]
    for vid, v in c["visuals"].items():
        yield f"visual {vid}.alt", v["alt"]
        for k in ("x_label", "y_label"):
            if v.get("chart", {}).get(k):
                yield f"visual {vid}.chart.{k}", v["chart"][k]
    for s in c["stages"]:
        for k in ("title", "purpose", "caption", "drops"):
            if s.get(k):
                yield f"stage {s['id']}.{k}", s[k]
    for x in c["results"]:
        yield f"result {x['id']}.claim", x["claim"]
        yield f"result {x['id']}.example.text", x["example"]["text"]
        if x.get("say"):
            yield f"result {x['id']}.say", x["say"]
    for k in c.get("conjectures", []):
        yield f"conjecture {k['id']}.text", k["text"]
        yield f"conjecture {k['id']}.why_unproven", k["why_unproven"]
        if k.get("say"):
            yield f"conjecture {k['id']}.say", k["say"]
    for key, b in (c.get("diagram") or {}).get("boxes", {}).items():
        if b["kind"] != "datastore":  # a datastore name is a real file name
            for t in strings(b.get("name")):
                yield f"diagram box {key}.name", t
        for f in ("desc", "lines", "detail"):
            for t in strings(b.get(f)):
                yield f"diagram box {key}.{f}", t


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


def check_table(tab, where):
    if not isinstance(tab, dict) or not tab:
        raise ValueError(f"{where}: loader must return a non-empty dict column -> list")
    n = None
    for k, v in tab.items():
        if not isinstance(v, list) or not v:
            raise ValueError(f"{where}: column {k!r} must be a non-empty list")
        n = len(v) if n is None else n
        if len(v) != n:
            raise ValueError(f"{where}: column {k!r} has {len(v)} rows, expected {n}")
    return tab


def snapshot(tab, cap):
    """Schema, row count, per-column summary and an evenly spaced sample of at most `cap` rows."""
    n = len(next(iter(tab.values())))
    cols = []
    for name, v in tab.items():
        vals = [x for x in v if x is not None]
        nums = [x for x in vals if isinstance(x, (int, float)) and not isinstance(x, bool)]
        c = dict(name=name, missing=n - len(vals))
        if vals and len(nums) == len(vals):
            c.update(type="float" if any(isinstance(x, float) for x in nums) else "int", min=min(nums), max=max(nums), mean=sum(nums) / len(nums))
        else:
            c.update(type="str", unique=len(set(map(str, vals))))
        cols.append(c)
    step = max(1, math.ceil(n / cap))
    idx = list(range(0, n, step))
    rows = [[tab[k][i] for k in tab] for i in idx]
    return dict(n=n, columns=cols, names=list(tab), rows=rows, step=step)


def main():
    p = argparse.ArgumentParser(description="Validate a result-report content file (structure, premises against the code, stage loaders, tokens).")
    p.add_argument("content", type=Path)
    p.add_argument("--lang", default=None, help="language to resolve tokens in (default: every declared language)")
    p.add_argument("--skip-premises", action="store_true", help="skip the premise check (never for a final build)")
    a = p.parse_args()
    c = Content(a.content)
    if not a.skip_premises:
        for line in c.check_premises():
            print("premise", line)
    for s in c.raw["stages"]:
        print(f"stage {s['id']}: {len(next(iter(c.load_tables()[s['id']].values())))} rows")
    for lg in ([a.lang] if a.lang else c.languages):
        c.localized(lg)
        print(f"language {lg}: tokens resolved, banned terms clear, text budgets met")
    if c.map:
        m = c.map
        print(f"pipeline map: {len(m['nodes'])} nodes, validated; passive level {m['level']!r}; highlight {m['highlight'] or 'none'}")
    n, total = rr_visuals.coverage(c.raw)
    print(f"visual coverage: {n}/{total} units have a visual ({100 * n // total}%)")
    print("OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
