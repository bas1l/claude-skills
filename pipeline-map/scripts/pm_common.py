"""Constants and helpers shared by the pipeline-map scripts (stdlib only)."""
import fnmatch
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
RESULT_REPORT_SCRIPTS = (SCRIPTS.parent.parent / "result-report" / "scripts").resolve()

CONTENT_KINDS = ("action", "object", "datastore", "decision")
STRUCTURAL_KINDS = ("fork", "join", "start", "final", "note")
KINDS = CONTENT_KINDS + STRUCTURAL_KINDS
BADGES = ("approved", "candidate", "in_progress", "open_issue", "none")
CHECKS = ("claude", "script", "mixed", "none")
MAX_COLS, MAX_ROWS = 5, 4
MAX_CONTENT_CHILDREN, MAX_TOTAL_CHILDREN = 7, 12
ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
ABS_RE = re.compile(r"(\b[A-Za-z]:[\\/])|(^|[\s(\"'`])/(Users|home|mnt|etc|var|tmp)/|\\\\[A-Za-z]|/Users/|\\Users\\")
DEFAULT_FORBIDDEN = (".git/", ".venv/", "venv/", "node_modules/", "outputs/", "*.local.*", ".env", ".env.*", "*.pem", "*.key", "id_rsa*")

BARS = ("fork", "join")
# ids of page elements that a node id could equal (the URL hash is a node id; ids with a hyphen cannot clash: node ids have none)
RESERVED_IDS = frozenset(("view", "levels", "levelhead", "key", "detail", "hits", "crumbs", "foot", "live", "q", "theme", "cands"))
NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")
THOUSANDS_RE = re.compile(r"^\d{1,3}(?:,\d{3})+$")

BADGE_MARK = {"approved": "OK", "candidate": "?", "in_progress": "..", "open_issue": "!"}
BADGE_LABEL = {"approved": "Approved", "candidate": "Candidate", "in_progress": "In progress", "open_issue": "Open issue"}


def rollup_of(kids):
    """Check roll-up of a parent from the checks of its content children (claude/script/mixed/none)."""
    checked = [k for k in kids if k != "none"]
    if not checked:
        return "none"
    if "mixed" in checked or ("claude" in checked and any(k != "claude" for k in checked)):
        return "mixed"
    if all(k == "claude" for k in checked):
        return "claude"
    return "script"


def _canon(tok):
    """'1,000' -> '1000' (thousands), '1,5' -> '1.5' (decimal comma), '600.0' -> '600' (equal numbers match)."""
    t = tok.replace(",", "") if THOUSANDS_RE.match(tok) else tok.replace(",", ".")
    return t.rstrip("0").rstrip(".") if "." in t else t


def _embedded(text, s):
    """True when the number starting at index s is part of a name (libx264, p95, utf-8, a.5, v2): a letter, digit or
    underscore directly before it, or a hyphen or dot that follows a letter or underscore."""
    if s == 0:
        return False
    p = text[s - 1]
    before = text[s - 2] if s > 1 else " "
    return p.isalnum() or p == "_" or (p in "-.−" and (before.isalpha() or before == "_"))


def number_tokens(text):
    """Whole number tokens of source `text` as a set of (sign, canonical digits).

    A token is a run like 8, 1.2, 1,000 or 127.0.0.1 (taken whole, so 1 is not found in 18 or in 127.0.0.1) that is not
    part of a name (libx264, utf-8, p95, v2). A unit may follow directly (8GB, 1.2s). A minus sign counts when it does
    not join two words (-8, but not 1-8 as a range). 600.0 and 600 are the same number."""
    out = set()
    for m in NUM_RE.finditer(text):
        s = m.start()
        if _embedded(text, s):
            continue
        sign = "-" if s > 0 and text[s - 1] in "-−" and not (s > 1 and text[s - 2].isdigit()) else ""
        out.add((sign, _canon(m.group(0))))
    return out


def numbers_missing(value, text):
    """Parts of a cited value that the cited `text` does not show (list; empty when everything is shown).
    A number in the value is a whole token (see number_tokens). A number that is part of a name in the value (p95,
    libx264, utf-8, t07) is not a quantity: the whole name must appear in the text instead."""
    v = str(value)
    have = number_tokens(text)
    low = text.lower()
    miss = []
    for m in NUM_RE.finditer(v):
        s = m.start()
        if _embedded(v, s):
            i, j = s, m.end()
            while i > 0 and (v[i - 1].isalnum() or v[i - 1] in "_.-−"):
                i -= 1
            while j < len(v) and (v[j].isalnum() or v[j] in "_"):
                j += 1
            word = v[i:j].lstrip(".-−").lower()
            if not re.search(r"(?<![a-z0-9_])" + re.escape(word) + r"(?![a-z0-9_])", low) and word not in miss:
                miss.append(word)
            continue
        sign = "-" if s > 0 and v[s - 1] in "-−" else ""
        if (sign, _canon(m.group(0))) not in have:
            miss.append(sign + m.group(0))
    return miss


def words(s):
    return len(str(s).split())


def is_structural(node):
    return node.get("kind") in STRUCTURAL_KINDS


def is_parent(node):
    return bool(node.get("children"))


def add_result_report_path():
    """Make result-report's scripts importable (uml_build, render_check, rr_lang). Raises if the skill is missing."""
    if not (RESULT_REPORT_SCRIPTS / "uml_build.py").is_file():
        raise FileNotFoundError(f"result-report scripts not found at {RESULT_REPORT_SCRIPTS} (pipeline-map reuses its UML engine)")
    if str(RESULT_REPORT_SCRIPTS) not in sys.path:
        sys.path.append(str(RESULT_REPORT_SCRIPTS))


def parse_ref(ref):
    """'path', 'path:N' or 'path:a-b' -> (path, a, b); raises ValueError."""
    m = re.match(r"^(.*?)(?::(\d+)(?:-(\d+))?)?$", str(ref).strip())
    if not m or not m.group(1):
        raise ValueError("unparseable reference")
    a = int(m.group(2)) if m.group(2) else None
    b = int(m.group(3)) if m.group(3) else a
    return m.group(1), a, b


def is_forbidden(rel, patterns):
    """True when the repo-relative path matches a forbidden pattern. A pattern ending in '/' is a folder (matched
    anywhere in the path); others are fnmatch globs on the whole path or on the file name."""
    p = rel.replace("\\", "/").lower()  # case-insensitive: Windows paths are, and a match must not depend on the spelling
    while p.startswith("./"):
        p = p[2:]
    for pat in patterns:
        pat = pat.replace("\\", "/").lower()
        if pat.endswith("/"):
            if ("/" + p + "/").find("/" + pat) >= 0 or p == pat.rstrip("/"):
                return True
        elif fnmatch.fnmatchcase(p, pat) or fnmatch.fnmatchcase(p.rsplit("/", 1)[-1], pat):
            return True
    return False


_ABBR = re.compile(r"\b(e\.g|i\.e|vs|etc|approx|fig|no|cf|incl|resp|ca)\.", re.I)


def sentences(text):
    t = _ABBR.sub(lambda m: m.group(0).replace(".", "․"), str(text).strip())
    parts, last = [], 0
    for m in re.finditer(r"(?<=[.!?])\s+(?=\S)", t):
        nxt = t[m.end()]
        if nxt.isupper() or nxt.isdigit() or nxt in "`\"'([":
            parts.append(t[last:m.start()])
            last = m.end()
    parts.append(t[last:])
    return [p for p in parts if p.strip()]


def _split_long(word, width):
    """Break a word longer than `width` after a '/', '-', '_' or '.' when possible, else hard."""
    out = []
    while len(word) > width:
        cut = max((word.rfind(c, 0, width) for c in "/-_."), default=-1)
        cut = cut + 1 if cut >= width // 3 else width
        out.append(word[:cut])
        word = word[cut:]
    return out + [word]


def wrap(text, width):
    """Greedy word wrap to at most `width` characters per line; an over-long word is broken at / - _ . or hard."""
    lines, cur = [], ""
    for w in str(text).split():
        for piece in (_split_long(w, width) if len(w) > width else [w]):
            if not cur:
                cur = piece
            elif len(cur) + 1 + len(piece) <= width:
                cur += " " + piece
            else:
                lines.append(cur)
                cur = piece
    if cur:
        lines.append(cur)
    return lines


if __name__ == "__main__":  # library module: --help only
    import argparse
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
