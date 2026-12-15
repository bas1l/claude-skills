"""Global A -> Z plan: paragraph alignment, moves, supersession, and every hunk with its layer.

Alignment: word-sequence ratio between paragraphs (reused at 0.50), sentence reuse at 0.50 for
sentences of 4+ words, REWRITTEN at 0.30 to 0.49. Rewritten paragraphs are paired (their change is a
rewrite, not a removal plus an addition), renamed headings are paired by the section they govern,
and a figure whose artwork was replaced is paired with its successor by image file name. Moves are
the paired paragraphs outside the longest common order of A and Z.

Supersession (the replacement fix): every removed A paragraph is compared with every Z paragraph by
sentence reuse and content-word containment. A removed paragraph whose content went into a NEW Z
paragraph is planned as one "replacement" change (deletion directly next to its insertion, in the
replacements layer); the others are labelled "superseded by <Z paragraph>" or "dropped" in the
removals layer.

    python plan.py A.docx Z.docx plan.json [overrides.json]
"""
import re, sys, json
from difflib import SequenceMatcher
import chainlib as L
from chainlib import q
import overrides as OV

PARA_THR, SENT_THR, SENT_MIN_WORDS, REWRITE_THR = 0.5, 0.5, 4, 0.3
# supersession thresholds (overridable in the overrides config under "replacement")
SUP_SENT, SUP_CONTAIN, SUP_MIN_WORD_LEN = 0.3, 0.6, 5

# layer letter, role, file stem, title; simplest first
LAYER_TABLE = [
    ('B', 'minor', 'B_minor', 'minor copy-edits'),
    ('C', 'wording', 'C_wording', 'substantive wording edits'),
    ('D', 'rewrites', 'D_rewrites', 'rewritten paragraphs'),
    ('E', 'replacements', 'E_replacements', 'removed paragraphs next to the new paragraph that supersedes them'),
    ('F', 'additions', 'F_additions', 'genuinely new paragraphs'),
    ('G', 'structure', 'G_structure', 'moves and heading changes'),
    ('H', 'removals', 'H_removals', 'paragraphs removed (dropped, or superseded by kept text)'),
    ('I', 'residual', 'I_residual', 'formatting, figures, references and Z comments'),
]
LAYERS = [x[0] for x in LAYER_TABLE]
LAYER_NAMES = {x[0]: x[2] for x in LAYER_TABLE}
LAYER_TITLES = {x[0]: x[3] for x in LAYER_TABLE}
ROLE = {x[1]: x[0] for x in LAYER_TABLE}
MINOR, WORDING, REWRITES, REPL, ADD, STRUCT, REMOVE, RESID = (ROLE[r] for r in (
    'minor', 'wording', 'rewrites', 'replacements', 'additions', 'structure', 'removals', 'residual'))
ABBR = {'al', 'e', 'g', 'i', 'Fig', 'Figs', 'Eq', 'Eqs', 'vs', 'etc', 'cf', 'approx', 'No', 'Ref', 'Refs'}


# ---------------------------------------------------------------- author overrides of Z
# Z is the target, except where the author has decided otherwise. Each rule (overrides.py) is applied
# to Z itself (load_z) and to the plan (apply_z_overrides). Hunk ids never change; only their Z
# offsets and new text are remapped. A rule edit on text that A and Z share gets a hunk of its own.
def override_z_doc(z):
    for p in z.body.iter(q('p')):
        s = L.astr(L.atoms_of_p(p, z))
        ed = OV.text_edits(s)
        if not ed:
            continue
        pos = 0
        for r in p.iter(q('r')):
            for c in r:
                n = L.ln(c)
                if n == 't':
                    t = c.text or ''
                    c.text = ''.join(ed.get(pos + i, ch) for i, ch in enumerate(t))
                    if c.text != t:
                        c.set(q('space', L.XMLNS), 'preserve')
                    pos += len(t)
                elif n in ('tab', 'br', 'cr', 'drawing', 'pict', 'object', 'sym', 'noBreakHyphen', 'softHyphen'):
                    pos += 1
        if L.astr(L.atoms_of_p(p, z)) != OV.apply_edits(s, ed):
            raise SystemExit('a Z text rule could not be applied at run level: "%s"' % L.display(s)[:80])


def apply_z_overrides(plan):
    """remap a plan built on the original Z to the overridden Z; each rule is applied once (idempotent)"""
    done = plan.setdefault('overrides', [])
    changed = False
    for name in OV.rule_names():
        if name in done:
            continue
        nxt = max([int(h['id'][1:]) for h in plan['hunks']] + [0]) + 1
        pa = {p['z']: p['a'] for p in plan['pairs']}
        for x in plan['Z']:
            for s, txt in enumerate(x['slots']):
                ed = OV.text_edits(txt, {name})
                if not ed:
                    continue
                new = OV.apply_edits(txt, ed)
                mine = sorted((h for h in plan['hunks'] if h['z'] == x['id'] and h['slot'] == s), key=lambda h: h['z0'])
                outside = [k for k in sorted(ed) if x['id'] in pa and not any(h['z0'] <= k < h['z1'] for h in mine)]
                runs = []
                for k in outside:
                    if runs and runs[-1][1] == k:
                        runs[-1][1] = k + 1
                    else:
                        runs.append([k, k + 1])
                extra = []
                for k0, k1 in runs:
                    prev = [h for h in mine if h['z1'] <= k0]
                    delta = (prev[-1]['z1'] - prev[-1]['a1']) if prev else 0
                    extra.append(dict(id='h%04d' % nxt, a=pa[x['id']], z=x['id'], slot=s, a0=k0 - delta,
                                      a1=k1 - delta, z0=k0, z1=k1, layer=MINOR, why='author rule: ' + name,
                                      old=txt[k0:k1], new=''))
                    nxt += 1
                for h in mine + extra:
                    h['z0'], h['z1'] = OV.edit_pos(ed, h['z0']), OV.edit_pos(ed, h['z1'])
                    h['new'] = new[h['z0']:h['z1']]
                plan['hunks'].extend(extra)
                x['slots'][s] = new
            x['text'] = chr(10).join(x['slots'])
        done.append(name)
        changed = True
    # a hunk the rule turned into a no-op (old == new) cannot be told accepted from rejected: drop it
    noop = [h for h in plan['hunks'] if h['old'] == h['new']]
    if noop:
        plan.setdefault('noop_hunks', []).extend(h['id'] for h in noop)
        plan['hunks'] = [h for h in plan['hunks'] if h['old'] != h['new']]
    return changed


def load_z(path, override=True):
    z = L.Pkg(path)
    L.resolve(z.body)          # Z is taken in its accept-all state
    if override:
        override_z_doc(z)
    return z


def unit_info(pkg, prefix):
    out = []
    sec = '(start)'; in_refs = False
    for i, e in enumerate(L.body_units(pkg.body)):
        slots = [L.astr(L.atoms_of_p(s, pkg)) for s in L.unit_slots(e)]
        head = L.is_heading_p(e)
        txt = '\n'.join(slots)
        if head:
            sec = txt.strip()
            in_refs = sec.lower() == 'references'
        hw = None
        if head:
            hw = L.words(re.sub(r'^\s*(Appendix\s+)?([A-Z]\.)?\d+(\.\d+)*\.?\s+', '', txt))
        out.append(dict(id='%s%d' % (prefix, i), idx=i, kind=L.ln(e), slots=slots, text=txt, heading=head,
                        sec=sec, ref=in_refs and not head, words=hw if hw is not None else L.words(txt),
                        img_only=bool(txt) and all(L.is_private(c) for c in txt.strip()) and
                        any(k.startswith('drawing:') and v in txt for k, v in L.REG.items())))
    return out


def split_sents(s):
    """sentence spans (start, end) on the string"""
    toks = L.tokenize(s)
    spans = []; start = 0
    for k, (a, b, t) in enumerate(toks):
        if t.isspace() and k >= 1:
            prev = toks[k - 1][2]
            before = toks[k - 2][2] if k >= 2 else ''
            if prev in ('.', '?', '!'):
                if prev == '.' and (before in ABBR or (len(before) == 1 and before.isalpha())):
                    continue
                spans.append((start, b)); start = b
    if start < len(s):
        spans.append((start, len(s)))
    return spans


def tok_ops(sa, sz, a_off=0, z_off=0):
    ta = L.tokenize(sa); tz = L.tokenize(sz)
    ops = SequenceMatcher(None, [t for *_, t in ta], [t for *_, t in tz], autojunk=False).get_opcodes()
    out = []
    for tag, i1, i2, j1, j2 in ops:
        a0 = ta[i1][0] if i1 < len(ta) else len(sa)
        a1 = ta[i2 - 1][1] if i2 > i1 else a0
        z0 = tz[j1][0] if j1 < len(tz) else len(sz)
        z1 = tz[j2 - 1][1] if j2 > j1 else z0
        out.append([tag, a0 + a_off, a1 + a_off, z0 + z_off, z1 + z_off])
    return out


def raw_hunks(sa, sz, by_sentence):
    if not by_sentence:
        ops = tok_ops(sa, sz)
    else:
        A_ = split_sents(sa); Z_ = split_sents(sz)
        wa = [L.words(sa[a:b]) for a, b in A_]; wz = [L.words(sz[a:b]) for a, b in Z_]
        n, m = len(A_), len(Z_)
        sc = [[0.0] * m for _ in range(n)]
        for i in range(n):
            for j in range(m):
                r = L.ratio(wa[i], wz[j])
                if r >= SENT_THR:
                    sc[i][j] = r * (len(wa[i]) + len(wz[j]))
        D = [[0.0] * (m + 1) for _ in range(n + 1)]
        for i in range(n - 1, -1, -1):
            for j in range(m - 1, -1, -1):
                D[i][j] = max(D[i + 1][j], D[i][j + 1], sc[i][j] + D[i + 1][j + 1] if sc[i][j] > 0 else 0)
        al = []; i = j = 0
        while i < n and j < m:
            if sc[i][j] > 0 and abs(D[i][j] - sc[i][j] - D[i + 1][j + 1]) < 1e-9:
                al.append((i, j)); i += 1; j += 1
            elif abs(D[i][j] - D[i + 1][j]) < 1e-9:
                i += 1
            else:
                j += 1
        ops = []; pa = pz = 0
        for i, j in al + [(n, m)]:
            a0 = A_[i][0] if i < n else len(sa); z0 = Z_[j][0] if j < m else len(sz)
            if a0 > pa or z0 > pz:
                ops.append(['replace', pa, a0, pz, z0])
            if i < n:
                ops += tok_ops(sa[A_[i][0]:A_[i][1]], sz[Z_[j][0]:Z_[j][1]], A_[i][0], Z_[j][0])
                pa, pz = A_[i][1], Z_[j][1]
    hunks = []
    for tag, a0, a1, z0, z1 in ops:
        if tag == 'equal':
            continue
        if hunks:
            h = hunks[-1]
            if h[1] == a0 and h[3] == z0:
                h[1], h[3] = a1, z1
                continue
        hunks.append([a0, a1, z0, z1])
    return hunks


CITE = re.compile(r'^[\s\[\]\d,–\-]*$')


def norm_minor(s):
    s = re.sub(r'\bFigures\b', 'Figs', s, flags=re.I); s = re.sub(r'\bFigure\b', 'Fig', s, flags=re.I)
    return re.sub(r'[\W_]+', '', s, flags=re.U).lower()


BRACKET_CITE = re.compile(r'\s*\[\d+(?:\s*[,–\-]\s*\d+)*\]')


def lev(a, b):
    if abs(len(a) - len(b)) > 1:
        return 2
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def classify(old, new, supmask):
    """layer of one in-place hunk: residual for citation numbers and figures, minor for copy-edits, else wording"""
    if any(L.is_private(c) for c in old + new):
        return RESID, 'figure or object'
    o2 = BRACKET_CITE.sub('', old)
    n2 = ''.join(ch for ch, s in zip(new, supmask) if not (s and (ch.isdigit() or ch in ',–-')))
    if o2 != old or n2 != new:
        if norm_minor(o2) == norm_minor(n2):
            return RESID, 'citation number'
        return WORDING, 'wording'
    if norm_minor(old) == norm_minor(new):
        return MINOR, 'copy-edit'
    o, n = norm_minor(old), norm_minor(new)
    if o and n and not re.search(r'\d', old + new) and len(old.split()) <= 1 and len(new.split()) <= 1 \
            and min(len(o), len(n)) >= 3 and lev(o, n) <= 1:
        return MINOR, 'single-character change'
    return WORDING, 'wording'


def merge_same(hunks, sa, layer_ok, sz):
    """join neighbouring hunks of the same layer: across pure whitespace for every layer, and across
    one short word for the layers whose changes are read as phrases"""
    out = []
    for h in hunks:
        if out and out[-1]['layer'] == h['layer']:
            p = out[-1]
            gap, gapz = sa[p['a1']:h['a0']], sz[p['z1']:h['z0']]
            ws = L.words(gap)
            if (gap == gapz and gap.strip() == '') or (h['layer'] in layer_ok and (len(ws) == 0 or (len(ws) == 1 and len(ws[0]) <= 3))):
                p['a1'] = h['a1']; p['z1'] = h['z1']
                continue
        out.append(dict(h))
    return out


def build(a_path, z_path):
    L.REG.clear()
    a = L.Pkg(a_path); z = load_z(z_path, override=False)
    A_ = unit_info(a, 'A'); Z_ = unit_info(z, 'Z')
    n, m = len(A_), len(Z_)
    pa, pz, kind = {}, {}, {}

    def pair(i, j, k):
        pa[i] = j; pz[j] = i; kind[j] = k

    # tables in order
    ta = [x['idx'] for x in A_ if x['kind'] == 'tbl']; tz = [x['idx'] for x in Z_ if x['kind'] == 'tbl']
    if len(ta) != len(tz):
        raise SystemExit('A has %d tables and Z has %d: the chain pairs tables one to one, in order, and never adds or removes one' % (len(ta), len(tz)))
    for i, j in zip(ta, tz):
        pair(i, j, 'table')

    def pr(i, j):
        x, y = A_[i], Z_[j]
        if x['kind'] != 'p' or y['kind'] != 'p' or x['heading'] or y['heading']:
            return 0.0
        if x['img_only'] or y['img_only']:
            return 1.0 if x['text'] == y['text'] and x['img_only'] else 0.0
        return L.ratio(x['words'], y['words'])
    RR = [[pr(i, j) for j in range(m)] for i in range(n)]
    cands = sorted(((round(RR[i][j], 3), -abs(i / n - j / m), i, j) for i in range(n) for j in range(m)
                    if RR[i][j] >= PARA_THR), reverse=True)
    for r, _d, i, j in cands:
        if i not in pa and j not in pz:
            pair(i, j, 'para')

    # sentence level
    def sents(x):
        return [L.words(x['text'][s:e]) for s, e in split_sents(x['text'])]
    SA = {i: sents(A_[i]) for i in range(n)}; SZ = {j: sents(Z_[j]) for j in range(m)}
    sc = []
    for j in range(m):
        if j in pz or Z_[j]['kind'] != 'p' or Z_[j]['heading'] or not Z_[j]['text'].strip():
            continue
        for i in range(n):
            if i in pa or A_[i]['kind'] != 'p' or A_[i]['heading'] or not A_[i]['text'].strip():
                continue
            cnt = tot = 0
            for sb in SZ[j]:
                if len(sb) < SENT_MIN_WORDS:
                    continue
                best = max((L.ratio(s, sb) for s in SA[i] if len(s) >= SENT_MIN_WORDS), default=0)
                if best >= SENT_THR:
                    cnt += 1; tot += len(sb)
            if cnt:
                sc.append((tot, cnt, i, j))
    for tot, cnt, i, j in sorted(sc, reverse=True):
        if i not in pa and j not in pz:
            pair(i, j, 'sent')
    # rewritten
    rw = sorted(((RR[i][j], i, j) for i in range(n) for j in range(m)
                 if REWRITE_THR <= RR[i][j] < PARA_THR and not A_[i]['heading'] and not Z_[j]['heading']), reverse=True)
    for r, i, j in rw:
        if i not in pa and j not in pz:
            pair(i, j, 'rewrite')
    # replaced artwork: same media file name
    def media_names(pkg, idx):
        e = L.body_units(pkg.body)[idx]
        rels = pkg.rels()
        return tuple(rels.get(b.get(q('embed', L.R))) for b in e.iter(q('blip', L.A)))
    for j in range(m):
        if j in pz or not Z_[j]['img_only']:
            continue
        for i in range(n):
            if i not in pa and A_[i]['img_only'] and media_names(a, i) == media_names(z, j):
                pair(i, j, 'image'); break
    # headings: pair by the section they govern, then by text
    def hratio(i, j):
        return L.ratio(A_[i]['words'], Z_[j]['words'])

    def governing(i):
        for k in range(i, -1, -1):
            if A_[k]['heading']:
                return k
        return None
    for j in range(m):
        if j in pz or not Z_[j]['heading']:
            continue
        k = j + 1
        if k >= m or Z_[k]['heading'] or k not in pz:
            continue
        g = governing(pz[k])
        if g is None:
            continue
        chain = [g]
        while chain[-1] - 1 >= 0 and A_[chain[-1] - 1]['heading']:
            chain.append(chain[-1] - 1)
        chain = [c for c in chain if c not in pa]
        if not chain:
            continue
        c = max(chain, key=lambda c: (hratio(c, j), c))
        pair(c, j, 'heading' if hratio(c, j) >= PARA_THR else 'rename')
    hc = sorted(((round(hratio(i, j), 3), -abs(i / n - j / m), i, j) for i in range(n) for j in range(m)
                 if A_[i]['heading'] and Z_[j]['heading'] and i not in pa and j not in pz), reverse=True)
    for r, _d, i, j in hc:
        if r >= PARA_THR and i not in pa and j not in pz:
            pair(i, j, 'heading')

    # in place vs moved: weighted LIS over pairs sorted by A index
    pairs = sorted((i, j) for j, i in pz.items())

    def weight(i, j):
        return 1e6 if kind[j] == 'table' else max(1, len(set(A_[i]['words']) & set(Z_[j]['words'])))
    best = [0.0] * len(pairs); prev = [-1] * len(pairs)
    for x in range(len(pairs)):
        best[x] = weight(*pairs[x])
        for y in range(x):
            if pairs[y][1] < pairs[x][1] and best[y] + weight(*pairs[x]) > best[x]:
                best[x] = best[y] + weight(*pairs[x]); prev[x] = y
    k = max(range(len(pairs)), key=lambda x: best[x]); inplace = set()
    while k >= 0:
        inplace.add(pairs[k]); k = prev[k]
    for i, j in pairs:
        if kind[j] == 'table':
            assert (i, j) in inplace

    # hunks
    hunks = []
    hid = 0
    zunits = L.body_units(z.body)
    for i, j in pairs:
        x, y = A_[i], Z_[j]
        k = kind[j]
        for s, (sa, sz) in enumerate(zip(x['slots'], y['slots'])):
            if sa == sz:
                continue
            zat = L.atoms_of_p(L.unit_slots(zunits[j])[s], z)
            zch = [a_ for a_ in zat if a_['ch']]
            raw = raw_hunks(sa, sz, by_sentence=k in ('sent', 'rewrite'))
            hs = []
            for a0, a1, z0, z1 in raw:
                old, new = sa[a0:a1], sz[z0:z1]
                sup = [c['rpr'] is not None and c['rpr'].find(q('vertAlign')) is not None and
                       c['rpr'].find(q('vertAlign')).get(q('val')) == 'superscript' for c in zch[z0:z1]]
                if x['heading'] or y['heading'] or k == 'rename':
                    lay, why = STRUCT, 'heading text'
                elif x['ref'] or y['ref']:
                    lay, why = RESID, 'reference list entry'
                elif k in ('sent', 'rewrite'):
                    lay, why = REWRITES, 'partly reused' if k == 'sent' else 'rewritten'
                elif k == 'image':
                    lay, why = RESID, 'figure artwork'
                else:
                    lay, why = classify(old, new, sup)
                hs.append(dict(a0=a0, a1=a1, z0=z0, z1=z1, layer=lay, why=why))
            hs = merge_same(hs, sa, (WORDING, REWRITES, STRUCT, RESID), sz)
            for h in hs:
                h.update(id='h%04d' % hid, a=x['id'], z=y['id'], slot=s,
                         old=sa[h['a0']:h['a1']], new=sz[h['z0']:h['z1']])
                hid += 1
                hunks.append(h)

    plan = dict(
        registry=L.REG.copy(),
        A=[dict((k_, v) for k_, v in x.items() if k_ != 'words') for x in A_],
        Z=[dict((k_, v) for k_, v in x.items() if k_ != 'words') for x in Z_],
        pairs=[dict(a=A_[i]['id'], z=Z_[j]['id'], kind=kind[j], inplace=(i, j) in inplace,
                    ratio=round(L.ratio(A_[i]['words'], Z_[j]['words']), 3)) for i, j in pairs],
        hunks=hunks,
        adds=[Z_[j]['id'] for j in range(m) if j not in pz],
        removes=[A_[i]['id'] for i in range(n) if i not in pa],
        moves=[Z_[j]['id'] for i, j in pairs if (i, j) not in inplace],
    )
    sup, repl, prov = supersession(A_, Z_, plan['removes'], pa, pz, SA, SZ)
    plan['supersede'] = sup
    plan['replaces'] = repl
    plan['provenance'] = prov
    apply_z_overrides(plan)
    return plan, a, z


def supersession(A_, Z_, removes, pa, pz, SA, SZ):
    """the provenance ledger: where the content of each A paragraph went, apart from its own pair.

    Returns (sup, repl, prov):
      sup   {removed A id: {z, also, kind, verdict, sent, contain}}: the best superseding Z paragraph
            ('new' when it is an addition, 'kept' when it is paired), further destinations in 'also',
            verdict 'superseded' (sentence reuse >= 0.5 or containment >= 0.8) or 'partly'
      repl  {added Z id: [A ids]}: removals planned as one replacement change with that addition
      prov  [{a, z, kind, sent, contain}] with kind superseded / partly / split; 'split' is a paired A
            paragraph some of whose sentences were reused in another Z paragraph
    Text similarity only; a meaning-level judgement (provenance_judgements.json) is merged in chain.py."""
    rc = OV.CFG.get('replacement', {})
    pair_repl = rc.get('enabled', True) is not False
    t_sent, t_cont = rc.get('sentence_reuse', SUP_SENT), rc.get('word_containment', SUP_CONTAIN)
    removed = set(removes)

    def content(ws):
        return set(w.lower() for w in ws if len(w) >= SUP_MIN_WORD_LEN and w.isalpha())

    def usable(x):
        return x['kind'] == 'p' and not x['heading'] and not x['ref'] and not x['img_only'] and x['text'].strip()
    zc = {j: content(Z_[j]['words']) for j in range(len(Z_))}
    sup, repl, prov = {}, {}, []
    for i, x in enumerate(A_):
        if not usable(x) or len(x['words']) < SENT_MIN_WORDS:
            continue
        aid = x['id']
        long_s = [s_ for s_ in SA[i] if len(s_) >= SENT_MIN_WORDS]
        tot = sum(len(s_) for s_ in long_s) or 1
        own = pa.get(i)

        def reused_in(j):
            return [s_ for s_ in long_s
                    if max((L.ratio(s_, t_) for t_ in SZ[j] if len(t_) >= SENT_MIN_WORDS), default=0) >= SENT_THR]
        own_reused = set(map(tuple, reused_in(own))) if own is not None else set()
        cx = content(x['words'])
        hits = []
        for j, y in enumerate(Z_):
            if j == own or not usable(y):
                continue
            ru = reused_in(j)
            fs = sum(len(s_) for s_ in ru) / tot
            fc = len(cx & zc[j]) / len(cx) if cx else 0.0
            if aid in removed:
                if fs >= t_sent or fc >= t_cont:
                    hits.append(((round(max(fs, fc), 4), fs, -abs(i / len(A_) - j / len(Z_))), j, fs, fc))
            elif [s_ for s_ in ru if tuple(s_) not in own_reused]:
                prov.append(dict(a=aid, z=Z_[j]['id'], kind='split', sent=round(fs, 3), contain=round(fc, 3)))
        if aid in removed and hits:
            hits.sort(reverse=True)
            _, j, fs, fc = hits[0]
            new = j not in pz
            verdict = 'superseded' if fs >= 0.5 or fc >= 0.8 else 'partly'
            sup[aid] = dict(z=Z_[j]['id'], also=[Z_[h[1]]['id'] for h in hits[1:4]], kind='new' if new else 'kept',
                            verdict=verdict, sent=round(fs, 3), contain=round(fc, 3))
            for h in hits[:4]:
                prov.append(dict(a=aid, z=Z_[h[1]]['id'], kind=verdict if h is hits[0] else 'partly',
                                 sent=round(h[2], 3), contain=round(h[3], 3)))
            if new and pair_repl:
                repl.setdefault(Z_[j]['id'], []).append(aid)
    return sup, repl, prov

if __name__ == '__main__':
    if len(sys.argv) > 4:
        OV.configure(sys.argv[4])
    plan, _, _ = build(sys.argv[1], sys.argv[2])
    json.dump(plan, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    from collections import Counter
    print('pairs', Counter(p['kind'] for p in plan['pairs']))
    print('hunks', Counter(h['layer'] for h in plan['hunks']))
    print('adds', len(plan['adds']), 'removes', len(plan['removes']), 'moves', len(plan['moves']),
          'replacements', len(plan['replaces']), 'superseded removals', len(plan['supersede']))
