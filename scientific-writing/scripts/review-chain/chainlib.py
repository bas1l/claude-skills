"""Shared OOXML machinery for the review chain (generic; no project data).

Paragraph model: a paragraph is a list of atoms. Each atom carries one character `ch` of the
paragraph string (text characters, a tab, or a private-use character standing for a drawing,
an equation, a break or another run object) or is zero-width (comment marks, bookmarks).
Text comparison, diffing and hunk placement all run on that string; emission copies the atoms'
own XML back, so formatting, drawings and equations are preserved verbatim.
"""
import copy, hashlib, io, json, os, re, zipfile
from difflib import SequenceMatcher
from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
W14 = 'http://schemas.microsoft.com/office/word/2010/wordml'
W15 = 'http://schemas.microsoft.com/office/word/2012/wordml'
W16CID = 'http://schemas.microsoft.com/office/word/2016/wordml/cid'
W16CEX = 'http://schemas.microsoft.com/office/word/2018/wordml/cex'
PR = 'http://schemas.openxmlformats.org/package/2006/relationships'
XMLNS = 'http://www.w3.org/XML/1998/namespace'


def q(t, ns=W):
    return '{%s}%s' % (ns, t)


def ln(e):
    return etree.QName(e).localname if isinstance(e.tag, str) else ''


# date and author prefix of every tracked change the chain writes; review_chain.py may override both
import datetime as _dt
DATE = _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT00:00:00Z')
AUTHOR_PREFIX = 'Review chain'

# ---------------------------------------------------------------- private-character registry
REG = {}          # key -> char


def reg_load(d):
    REG.clear(); REG.update(d)


def pchar(key):
    if key not in REG:
        REG[key] = chr(0xE000 + len(REG))
    return REG[key]


def is_private(ch):
    return '' <= ch <= ''


def display(s):
    inv = {v: k for k, v in REG.items()}
    out = []
    for ch in s:
        if is_private(ch):
            k = inv.get(ch, '?')
            out.append('[%s]' % k.split(':')[0].upper())
        else:
            out.append(ch)
    return ''.join(out)


# ---------------------------------------------------------------- package
class Pkg:
    def __init__(self, path):
        self.path = path
        z = zipfile.ZipFile(path)
        self.names = [n for n in z.namelist() if not n.endswith('/') and not n.startswith('[trash]')]
        self.parts = {n: z.read(n) for n in self.names}
        self.doc = etree.fromstring(self.parts['word/document.xml'])
        self.body = self.doc.find(q('body'))
        self.rels_x = etree.fromstring(self.parts['word/_rels/document.xml.rels'])
        self.xml = {}

    def rels(self):
        return {r.get('Id'): r.get('Target') for r in self.rels_x}

    def media_md5(self, rid):
        t = self.rels().get(rid)
        if t is None:
            return 'missing'
        n = 'word/' + t.lstrip('/') if not t.startswith('word/') else t
        return hashlib.md5(self.parts.get(n, b'')).hexdigest()

    def part(self, name):
        if name not in self.xml:
            if name not in self.parts:
                return None
            self.xml[name] = etree.fromstring(self.parts[name])
        return self.xml[name]

    def save(self, path):
        ser = lambda x: etree.tostring(x, xml_declaration=True, encoding='UTF-8', standalone=True)
        self.parts['word/document.xml'] = ser(self.doc)
        self.parts['word/_rels/document.xml.rels'] = ser(self.rels_x)
        for n, x in self.xml.items():
            self.parts[n] = ser(x)
        names = sorted(self.parts, key=lambda x: 0 if x == '[Content_Types].xml' else 1)
        tmp = path + '.tmp'
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
            for n in names:
                zo.writestr(n, self.parts[n])
        os.replace(tmp, path)


def clone_pkg(pkg):
    p = copy.copy(pkg)
    p.parts = dict(pkg.parts)
    p.doc = copy.deepcopy(pkg.doc)
    p.body = p.doc.find(q('body'))
    p.rels_x = copy.deepcopy(pkg.rels_x)
    p.xml = {k: copy.deepcopy(v) for k, v in pkg.xml.items()}
    return p


# ---------------------------------------------------------------- canonical forms
def canon(e, skip=('pPrChange', 'rPrChange', 'ins', 'del', 'moveFrom', 'moveTo')):
    if e is None:
        return ''
    out = []

    def rec(x):
        if not isinstance(x.tag, str):
            return
        if x is not e and ln(x) in skip:
            return
        a = ' '.join('%s=%s' % (etree.QName(k).localname, v) for k, v in sorted(x.attrib.items())
                     if 'rsid' not in k and etree.QName(k).localname not in ('paraId', 'textId'))
        out.append(ln(x) + ('[' + a + ']' if a else '') + ('"%s"' % x.text if x.text and x.text.strip() else ''))
        for c in x:
            rec(c)
    rec(e)
    return ' '.join(out)


def canon_set(e):
    """order-insensitive canonical form of a property element (children sorted)"""
    if e is None:
        return ''
    return ln(e) + ' ' + ' | '.join(sorted(canon(c) for c in e if isinstance(c.tag, str)
                                          and ln(c) not in ('pPrChange', 'rPrChange', 'ins', 'del', 'moveFrom', 'moveTo')))


def canon_rpr(rpr):
    c = canon_set(rpr) if rpr is not None else ''
    return '' if c.strip() == 'rPr' else c


def canon_ppr(ppr):
    """paragraph properties without the paragraph-mark run properties and section properties"""
    if ppr is None:
        return ''
    c = copy.deepcopy(ppr)
    for x in c.findall(q('rPr')) + c.findall(q('sectPr')) + c.findall(q('pPrChange')):
        c.remove(x)
    return canon_set(c) if len(c) else ''      # an empty pPr equals no pPr


# ---------------------------------------------------------------- atoms
CONTAINERS = ('hyperlink', 'smartTag', 'customXml', 'fldSimple', 'dir', 'bdo')


def atoms_of_p(p, pkg, warn=None):
    out = []

    def run(r):
        rp = r.find(q('rPr'))
        for c in r:
            n = ln(c)
            if n in ('rPr', 'lastRenderedPageBreak', 'delText', 'delInstrText', 'annotationRef'):
                continue
            if n == 't':
                for ch in (c.text or ''):
                    out.append(dict(ch=ch, kind='char', rpr=rp))
            elif n == 'tab':
                out.append(dict(ch='\t', kind='tab', rpr=rp, el=c))
            elif n in ('br', 'cr'):
                out.append(dict(ch=pchar('break:%s' % c.get(q('type'))), kind='obj', rpr=rp, el=c))
            elif n in ('drawing', 'pict', 'object'):
                key = ','.join(pkg.media_md5(b.get(q('embed', R))) for b in c.iter(q('blip', A))) or \
                    hashlib.md5(etree.tostring(c)).hexdigest()
                out.append(dict(ch=pchar('drawing:' + key), kind='draw', rpr=rp, el=c))
            elif n == 'commentReference':
                out.append(dict(ch='', kind='cref', rpr=rp, el=c, cid=c.get(q('id'))))
            else:
                out.append(dict(ch=pchar('obj:%s:%s' % (n, hashlib.md5(canon(c).encode()).hexdigest()[:10])),
                                kind='obj', rpr=rp, el=c))

    def walk(parent):
        for c in parent:
            n = ln(c)
            if n == 'pPr' or not n:
                continue
            if n == 'r':
                run(c)
            elif n in ('commentRangeStart', 'commentRangeEnd'):
                out.append(dict(ch='', kind='cmark', el=c, cid=c.get(q('id')), which=n))
            elif n in ('bookmarkStart', 'bookmarkEnd'):
                out.append(dict(ch='', kind='bmark', el=c))
            elif n in ('proofErr', 'moveFromRangeStart', 'moveFromRangeEnd', 'moveToRangeStart', 'moveToRangeEnd',
                       'permStart', 'permEnd'):
                continue
            elif n in ('oMath', 'oMathPara'):
                out.append(dict(ch=pchar('math:' + hashlib.md5(canon(c).encode()).hexdigest()[:12]), kind='math', el=c))
            elif n in ('ins', 'moveTo'):
                walk(c)
            elif n in ('del', 'moveFrom'):
                continue
            elif n in CONTAINERS or n == 'sdt':
                if warn is not None:
                    warn.append('flattened <%s> in a paragraph' % n)
                walk(c.find(q('sdtContent')) if n == 'sdt' else c)
            else:
                out.append(dict(ch='', kind='opaque', el=c))
    walk(p)
    return out


def astr(atoms):
    return ''.join(a['ch'] for a in atoms)


def unit_slots(e):
    if e.tag == q('p'):
        return [e]
    if e.tag == q('tbl'):
        return list(e.iter(q('p')))
    return []


def body_units(body):
    return [e for e in body if e.tag != q('sectPr')]


def unit_text(e, pkg):
    return '\n'.join(astr(atoms_of_p(s, pkg)) for s in unit_slots(e)) if e.tag in (q('p'), q('tbl')) else \
        '<%s>' % ln(e)


def is_heading_p(p):
    if p.tag != q('p'):
        return False
    runs = [r for r in p.iter(q('r')) if ''.join(t.text or '' for t in r.iter(q('t'))).strip()]
    if not runs:
        return False

    def bold(r):
        rp = r.find(q('rPr'))
        b = rp.find(q('b')) if rp is not None else None
        return b is not None and b.get(q('val')) not in ('0', 'false')
    txt = ''.join(t.text or '' for t in p.iter(q('t')))
    return all(bold(r) for r in runs) and len(txt.split()) <= 12


# ---------------------------------------------------------------- resolve tracked changes
def resolve(root, decide=lambda e: True, only=None):
    """Accept (decide(e) True) or reject each revision; Word semantics for paragraph marks.
    only: optional set of w:id values; revisions with other ids are left untouched."""
    sel = (lambda e: True) if only is None else (lambda e: e.get(q('id')) in only)
    wrappers = [e for e in root.iter(q('ins'), q('del'), q('moveFrom'), q('moveTo'))
                if e.getparent() is not None and ln(e.getparent()) != 'rPr' and sel(e)]
    for e in reversed(wrappers):
        acc = decide(e)
        keep = acc if ln(e) in ('ins', 'moveTo') else not acc
        par = e.getparent()
        if keep:
            if ln(e) in ('del', 'moveFrom'):
                for t in e.iter(q('delText')):
                    t.tag = q('t')
                for t in e.iter(q('delInstrText')):
                    t.tag = q('instrText')
            idx = par.index(e)
            for c in list(e):
                par.insert(idx, c); idx += 1
        par.remove(e)
    for e in [x for x in root.iter(q('rPrChange')) if sel(x)]:
        rpr = e.getparent()
        if decide(e):
            rpr.remove(e)
        else:
            old = e.find(q('rPr'))
            for c in list(rpr):
                rpr.remove(c)
            if old is not None:
                for c in list(old):
                    rpr.append(c)
    for e in [x for x in root.iter(q('pPrChange')) if sel(x)]:
        ppr = e.getparent()
        if decide(e):
            ppr.remove(e)
        else:
            old = e.find(q('pPr'))
            keep = [c for c in ppr if ln(c) in ('rPr', 'sectPr')]
            for c in list(ppr):
                ppr.remove(c)
            for c in (list(old) if old is not None else []):
                ppr.append(c)
            for c in keep:
                ppr.append(c)
            sort_ppr(ppr)
    merge = []
    for p in root.iter(q('p')):
        rpr = p.find(q('pPr') + '/' + q('rPr'))
        if rpr is None:
            continue
        for m in [c for c in rpr if ln(c) in ('ins', 'del', 'moveFrom', 'moveTo') and sel(c)]:
            acc = decide(m)
            gone = (acc and ln(m) in ('del', 'moveFrom')) or (not acc and ln(m) in ('ins', 'moveTo'))
            rpr.remove(m)
            if gone:
                merge.append(p)
    for p in reversed(merge):
        par = p.getparent()
        nxt = p.getnext()
        content = [c for c in p if ln(c) != 'pPr']
        has_text = any(t.text for t in p.iter(q('t'))) or any(True for _ in p.iter(q('drawing'))) or \
            any(True for _ in p.iter(q('oMath')))
        if nxt is not None and nxt.tag == q('p'):
            nppr = nxt.find(q('pPr'))
            idx = 0 if nppr is None else nxt.index(nppr) + 1
            for c in content:
                nxt.insert(idx, c); idx += 1
            par.remove(p)
        elif not has_text:
            if not (nxt is not None and nxt.tag == q('sectPr') and par.tag == q('body')
                    and len([x for x in par if x.tag == q('p')]) <= 1):
                par.remove(p)
    for e in list(root.iter(q('moveFromRangeStart'), q('moveFromRangeEnd'), q('moveToRangeStart'), q('moveToRangeEnd'))):
        if sel(e):
            e.getparent().remove(e)
    return root


def count_revisions(root):
    n = 0
    for e in root.iter(q('ins'), q('del'), q('moveFrom'), q('moveTo'), q('rPrChange'), q('pPrChange')):
        n += 1
    return n


def prune_comments(pkg):
    """drop comments whose commentReference no longer exists; drop their range marks"""
    alive = set(e.get(q('id')) for e in pkg.body.iter(q('commentReference')))
    for e in list(pkg.body.iter(q('commentRangeStart'), q('commentRangeEnd'))):
        if e.get(q('id')) not in alive:
            e.getparent().remove(e)
    cx = pkg.part('word/comments.xml')
    if cx is None:
        return
    dead_pids = set()
    for c in list(cx):
        if c.get(q('id')) not in alive:
            dead_pids |= set(p.get(q('paraId', W14)) for p in c.iter(q('p')))
            cx.remove(c)
    ext = pkg.part('word/commentsExtended.xml')
    if ext is not None:
        for e in list(ext):
            if e.get(q('paraId', W15)) in dead_pids:
                ext.remove(e)
    ids = pkg.part('word/commentsIds.xml')
    dead_dur = set()
    if ids is not None:
        for e in list(ids):
            if e.get(q('paraId', W16CID)) in dead_pids:
                dead_dur.add(e.get(q('durableId', W16CID))); ids.remove(e)
    cex = pkg.part('word/commentsExtensible.xml')
    if cex is not None:
        for e in list(cex):
            if e.get(q('durableId', W16CEX)) in dead_dur:
                cex.remove(e)


# ---------------------------------------------------------------- tokens and diffs
TOK = re.compile(r'[^\W\d_]+|\d+|_+|\s+|[^\w\s]', re.U)


def tokenize(s):
    return [(m.start(), m.end(), m.group()) for m in TOK.finditer(s)]


def words(s):
    return [t for _, _, t in tokenize(s) if not t.isspace()]


def ratio(a, b):
    if not a or not b:
        return 0.0
    if min(len(a), len(b)) / max(len(a), len(b)) < 0.25:
        return 0.0
    sm = SequenceMatcher(None, a, b, autojunk=False)
    if sm.real_quick_ratio() < 0.25 or sm.quick_ratio() < 0.25:
        return 0.0
    return sm.ratio()


def char_map(src, dst):
    """map positions of src to positions of dst over equal blocks; returns dict"""
    if src == dst:
        return {i: i for i in range(len(src) + 1)}
    mp = {}
    sm = SequenceMatcher(None, src, dst, autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            mp[a + k] = b + k
    mp[len(src)] = len(dst)
    return mp


# ---------------------------------------------------------------- emission
PPR_ORDER = ['pStyle', 'keepNext', 'keepLines', 'pageBreakBefore', 'framePr', 'widowControl', 'numPr',
             'suppressLineNumbers', 'pBdr', 'shd', 'tabs', 'suppressAutoHyphens', 'kinsoku', 'wordWrap',
             'overflowPunct', 'topLinePunct', 'autoSpaceDE', 'autoSpaceDN', 'bidi', 'adjustRightInd',
             'snapToGrid', 'spacing', 'ind', 'contextualSpacing', 'mirrorIndents', 'suppressOverlap', 'jc',
             'textDirection', 'textAlignment', 'textboxTightWrap', 'outlineLvl', 'divId', 'cnfStyle', 'rPr',
             'sectPr', 'pPrChange']


def sort_ppr(ppr):
    kids = list(ppr)
    kids.sort(key=lambda c: PPR_ORDER.index(ln(c)) if ln(c) in PPR_ORDER else 999)
    for c in kids:
        ppr.append(c)


class Rev:
    """revision-id allocator; records which w:ids belong to which logical change"""
    def __init__(self, author, start):
        self.author = author; self.n = start; self.groups = {}; self.cur = None

    def el(self, tag, name=None):
        e = etree.Element(q(tag))
        e.set(q('id'), str(self.n))
        if self.cur is not None:
            self.groups.setdefault(self.cur, []).append(str(self.n))
        self.n += 1
        if name:
            e.set(q('name'), name)
        e.set(q('author'), self.author); e.set(q('date'), DATE)
        return e


def clean_rpr(rpr):
    if rpr is None:
        return None
    rp = copy.deepcopy(rpr)
    for x in list(rp):
        if ln(x) in ('ins', 'del', 'moveFrom', 'moveTo', 'rPrChange'):
            rp.remove(x)
    return rp


def make_run(rpr, child, fmt_old=None, rev=None):
    r = etree.Element(q('r'))
    rp = clean_rpr(rpr)
    if fmt_old is not None:
        if rp is None:
            rp = etree.Element(q('rPr'))
        ch = rev.el('rPrChange')
        old = clean_rpr(fmt_old)
        ch.append(old if old is not None else etree.Element(q('rPr')))
        rp.append(ch)
    if rp is not None:
        r.append(rp)
    r.append(child)
    return r


def strip_ids(e):
    for x in e.iter():
        if isinstance(x.tag, str):
            x.attrib.pop(q('paraId', W14), None); x.attrib.pop(q('textId', W14), None)
    return e


def wrap_math(el, tag, rev):
    el = copy.deepcopy(el)
    maths = [el] if ln(el) == 'oMath' else list(el.iter(q('oMath', M)))
    for m in maths:
        w = rev.el(tag)
        for c in list(m):
            w.append(c)
        m.append(w)
        if tag in ('del', 'moveFrom'):
            pass
    return el


def emit_items(p, items, rev, fix_drawing=None):
    """items: dicts {mode, a, fmt_old, cid}. mode in None, ins, del, delP, moveFrom, moveTo, moveToDel.
    Zero-width atoms are emitted outside wrappers, except a comment reference in a deleted paragraph
    (mode delP), which goes inside the deletion so that the comment dies with its paragraph."""
    st = dict(wrap=None, key=None, last=None)

    def container(mode, cid):
        rev.cur = cid
        if mode is None:
            st['wrap'] = None; st['key'] = None
            return p
        outer = 'moveTo' if mode == 'moveToDel' else mode
        if st['key'] == (outer, cid) and st['wrap'] is not None and len(p) and p[-1] is st['wrap']:
            o = st['wrap']
        else:
            o = rev.el(outer); p.append(o); st['wrap'] = o; st['key'] = (outer, cid)
        if mode != 'moveToDel':
            return o
        if len(o) and o[-1].tag == q('del'):
            return o[-1]
        inner = rev.el('del'); o.append(inner)
        return inner

    for it in items:
        mode, a, fmt_old, cid = it.get('mode'), it['a'], it.get('fmt_old'), it.get('cid')
        k = a['kind']
        if k in ('cmark', 'bmark', 'opaque'):
            p.append(copy.deepcopy(a['el'])); st['wrap'] = None; st['last'] = None
            continue
        if k == 'cref':
            el = copy.deepcopy(a['el'])
            c = container('del', cid) if mode == 'delP' else container(None, cid)
            c.append(make_run(a['rpr'], el)); st['last'] = None
            if mode != 'delP':
                st['wrap'] = None
            continue
        if mode == 'delP':
            mode = 'del'
        if k == 'math':
            rev.cur = cid
            if mode is None:
                p.append(copy.deepcopy(a['el']))
            else:
                tag = {'ins': 'ins', 'del': 'del', 'moveFrom': 'moveFrom', 'moveTo': 'moveTo', 'moveToDel': 'del'}[mode]
                p.append(wrap_math(a['el'], tag, rev))
            st['wrap'] = None; st['last'] = None
            continue
        c = container(mode, cid)
        rev.cur = it.get('fmt_cid') or cid
        # Word requires plain w:t inside w:moveFrom; w:delText there makes the file unreadable in Word
        # ("The file appears to be corrupted"), although the schema validator accepts it
        deleted = mode in ('del', 'moveToDel')
        if k == 'char':
            tag = 'delText' if deleted else 't'
            key = (mode, cid, etree.tostring(a['rpr']) if a['rpr'] is not None else b'')
            L_ = st['last']
            if fmt_old is None and L_ is not None and L_[0] == key and len(c) and c[-1] is L_[1]:
                L_[2].text += a['ch']
            else:
                t = etree.Element(q(tag)); t.set(q('space', XMLNS), 'preserve'); t.text = a['ch']
                r = make_run(a['rpr'], t, fmt_old, rev); c.append(r)
                st['last'] = (key, r, t) if fmt_old is None else None
            continue
        child = copy.deepcopy(a['el'])
        if k == 'draw' and fix_drawing is not None:
            child = fix_drawing(child, a)
        if k == 'obj' and deleted and ln(child) == 'instrText':
            child.tag = q('delInstrText')
        c.append(make_run(a['rpr'], child, fmt_old, rev)); st['last'] = None


def new_para(template_p, ppr_override=None, keep_attrs=True):
    p = etree.Element(q('p'))
    if keep_attrs:
        for k, v in template_p.attrib.items():
            p.set(k, v)
    ppr = ppr_override if ppr_override is not None else template_p.find(q('pPr'))
    if ppr is not None:
        ppr = copy.deepcopy(ppr)
        rp = ppr.find(q('rPr'))
        if rp is not None:
            for x in [c for c in rp if ln(c) in ('ins', 'del', 'moveFrom', 'moveTo')]:
                rp.remove(x)
        for x in ppr.findall(q('pPrChange')):
            ppr.remove(x)
        sort_ppr(ppr)
        p.append(ppr)
    return p


def mark_para(p, tag, rev):
    ppr = p.find(q('pPr'))
    if ppr is None:
        ppr = etree.Element(q('pPr')); p.insert(0, ppr)
    rpr = ppr.find(q('rPr'))
    if rpr is None:
        rpr = etree.Element(q('rPr')); ppr.append(rpr); sort_ppr(ppr)
    rpr.insert(0, rev.el(tag))


def add_ppr_change(p, old_ppr, rev):
    ppr = p.find(q('pPr'))
    if ppr is None:
        ppr = etree.Element(q('pPr')); p.insert(0, ppr)
    ch = rev.el('pPrChange')
    inner = etree.SubElement(ch, q('pPr'))
    if old_ppr is not None:
        for c in old_ppr:
            if ln(c) not in ('rPr', 'sectPr', 'pPrChange'):
                inner.append(copy.deepcopy(c))
    ppr.append(ch); sort_ppr(ppr)


def max_id(root):
    m = 0
    for e in root.iter():
        v = e.get(q('id')) if isinstance(e.tag, str) else None
        if v and v.isdigit():
            m = max(m, int(v))
    return m


def drawings_count(root):
    return sum(1 for _ in root.iter(q('drawing')))


def doc_texts(pkg):
    return [unit_text(e, pkg) for e in body_units(pkg.body)]


def accepted_copy(pkg, decide=lambda e: True):
    p = clone_pkg(pkg)
    resolve(p.body, decide)
    prune_comments(p)
    return p


# ---------------------------------------------------------------- comment parts
COMMENT_PARTS = ['word/comments.xml', 'word/commentsExtended.xml', 'word/commentsIds.xml',
                 'word/commentsExtensible.xml', 'word/people.xml']
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'


def _drop_part(pkg, name):
    pkg.parts.pop(name, None); pkg.xml.pop(name, None)
    tgt = name[len('word/'):]
    for r in list(pkg.rels_x):
        if r.get('Target') == tgt:
            pkg.rels_x.remove(r)
    ct = pkg.part('[Content_Types].xml')
    for o in list(ct):
        if o.get('PartName') == '/' + name:
            ct.remove(o)


def strip_comments(pkg):
    """remove every comment: marks, reference runs, comment parts, their rels and content types"""
    for e in list(pkg.body.iter(q('commentRangeStart'), q('commentRangeEnd'))):
        e.getparent().remove(e)
    for cr in list(pkg.body.iter(q('commentReference'))):
        r = cr.getparent()
        if r.tag == q('r') and all(ln(c) in ('rPr', 'commentReference') for c in r):
            r.getparent().remove(r)
        else:
            r.remove(cr)
    for n in COMMENT_PARTS:
        _drop_part(pkg, n)


def ensure_comment_parts(pkg, src):
    """create empty comment parts (rels and content types copied from src) where pkg has none"""
    srels = {r.get('Target'): r.get('Type') for r in src.rels_x}
    sct = {o.get('PartName'): o.get('ContentType') for o in src.part('[Content_Types].xml')}
    ct = pkg.part('[Content_Types].xml')
    for n in COMMENT_PARTS[:4]:
        if n in pkg.parts or n not in src.parts:
            continue
        root = copy.deepcopy(src.part(n))
        for c in list(root):
            root.remove(c)
        pkg.parts[n] = b''
        pkg.xml[n] = root
        ids = {r.get('Id') for r in pkg.rels_x}
        k = 1
        while 'rIdCmt%d' % k in ids:
            k += 1
        r = etree.SubElement(pkg.rels_x, '{%s}Relationship' % PR)
        r.set('Id', 'rIdCmt%d' % k); r.set('Type', srels[n[len('word/'):]]); r.set('Target', n[len('word/'):])
        o = etree.SubElement(ct, '{%s}Override' % CT)
        o.set('PartName', '/' + n); o.set('ContentType', sct['/' + n])


def comment_count(pkg):
    c = pkg.part('word/comments.xml')
    return sum(1 for _ in pkg.body.iter(q('commentReference'))), (len(c) if c is not None else 0)
