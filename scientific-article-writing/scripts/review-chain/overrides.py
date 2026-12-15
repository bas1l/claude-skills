"""Author overrides of Z: durable rules applied wherever the chain takes text from Z.

Configured by an optional JSON file (default <chain folder>/overrides.json, example in
overrides.example.json). Two kinds of rule:

z_text_rules   Regex substitutions applied to every paragraph of Z when it is loaded, and to the plan,
               so insertions, added paragraphs, the residual layer and the checks all see the same
               corrected target. Example: keep the caption label "Fig. 1." where Z wrote "Fig. 1 |".
caption_keys   A rule applied to the CURRENT text of each figure caption (not to Z): the closing key
               lists exactly the abbreviations visible in that figure's artwork, alphabetically, as
               "ABC, expansion."; any other listed abbreviation is spelled out in the caption text.
               Its edits are proposed once, in the additions layer; later layers refuse any change
               that would alter a caption key.

Without a config file both are no-ops.
"""
import json, os, re
from difflib import SequenceMatcher

CFG = {}
RULES = []          # [(name, compiled pattern, replacement)]
CAP = None          # caption-key settings or None


def configure(path_or_dict=None):
    """load the overrides; None or a missing file disables every rule"""
    global CFG, RULES, CAP
    cfg = {}
    if isinstance(path_or_dict, dict):
        cfg = path_or_dict
    elif path_or_dict and os.path.exists(path_or_dict):
        with open(path_or_dict, encoding='utf-8') as f:
            cfg = json.load(f)
    CFG = cfg
    RULES = [(r['name'], re.compile(r['pattern']), r['replace']) for r in cfg.get('z_text_rules', [])]
    ck = cfg.get('caption_keys')
    if ck:
        exp = ck['expansions']
        ab = '|'.join(re.escape(a) for a in sorted(exp, key=len, reverse=True))
        CAP = dict(label=re.compile(ck.get('label', r'^(?:Fig\.|Figure)\s*(\d+)\.')), exp=exp,
                   plural=ck.get('plural', {}), art={int(k): v for k, v in ck['artwork'].items()},
                   entry=re.compile(r'\s*(?:%s), [^.]*?(?:\([^)]*\))?\.$' % ab))
    else:
        CAP = None
    return cfg


def rule_names():
    return [n for n, _, _ in RULES]


# ---------------------------------------------------------------- Z text rules as character edits
def text_edits(s, names=None):
    """{position: replacement} edits ('' deletes, longer strings insert) that apply the rules to s"""
    t = s
    for n, pat, rep in RULES:
        if names is None or n in names:
            t = pat.sub(rep, t, count=1)
    if t == s:
        return {}
    ed = {}
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, s, t, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        if i2 > i1:
            ed[i1] = t[j1:j2]
            for k in range(i1 + 1, i2):
                ed[k] = ''
        elif i1 > 0:
            ed[i1 - 1] = ed.get(i1 - 1, s[i1 - 1]) + t[j1:j2]
        elif s:
            ed[0] = t[j1:j2] + ed.get(0, s[0])
    return ed


def apply_edits(s, ed):
    return ''.join(ed.get(i, ch) for i, ch in enumerate(s))


def edit_pos(ed, p):
    """new position of boundary p (before character p) after the edits"""
    return p + sum(len(v) - 1 for k, v in ed.items() if k < p)


# ---------------------------------------------------------------- caption-key rule
def fig_number(text):
    if CAP is None:
        return None
    m = CAP['label'].match(text)
    return int(m.group(1)) if m else None


def has_rule(n):
    return CAP is not None and n in CAP['art']


def split_caption_key(text):
    """(body, [entries]) with the trailing key entries removed"""
    body, entries = text, []
    while True:
        m = CAP['entry'].search(body)
        if not m:
            break
        entries.insert(0, body[m.start():].strip())
        body = body[:m.start()]
    return body, entries


def _spell_out(body, keep):
    for a in sorted(CAP['exp'], key=len, reverse=True):
        if a in keep:
            continue
        if a in CAP['plural']:
            body = re.sub(r'(?<![\w/])%ss(?![\w/])' % re.escape(a), CAP['plural'][a], body)
        body = re.sub(r'(?<![\w/])%s(?![\w/])' % re.escape(a), CAP['exp'][a], body)
    return body


def caption_target(text, n=None):
    """the caption text that obeys the caption-key rule (unchanged when the rule is off)"""
    n = n if n is not None else fig_number(text)
    if not has_rule(n):
        return text
    art = CAP['art'][n]
    body, _ = split_caption_key(text)
    body = _spell_out(body, set(art))
    key = ' '.join('%s, %s.' % (a, CAP['exp'][a]) for a in sorted(art))
    return body.rstrip() + (' ' + key if key else '')


def caption_violations(text, n=None):
    """what a later change must not alter: the key entries and the abbreviations spelled out"""
    n = n if n is not None else fig_number(text)
    if not has_rule(n):
        return None
    body, entries = split_caption_key(text)
    stray = sorted(a for a in CAP['exp'] if a not in CAP['art'][n] and
                   re.search(r'(?<![\w/])%ss?(?![\w/])' % re.escape(a), body))
    return tuple(entries), tuple(stray)
