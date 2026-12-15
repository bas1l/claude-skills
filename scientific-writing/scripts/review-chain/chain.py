"""Review-chain engine: build one layer, read the author's decisions on it, carry them forward.

Identity model. Every body unit (paragraph or table) of every chain document carries an identity
'A<i>|Z<j>' (paired), 'A<i>|' (only in A), '|Z<j>' (only in Z) or 'X<n>' (added by the author while
reviewing). Identities are never stored in the .docx: next_layer re-derives them by content, matching
the reviewed file against the accept-all and reject-all texts recorded when the layer was built, so
hand edits and Word's run splitting do not break the chain.

Layers (plan.LAYER_TABLE): minor, wording, rewrites, replacements, additions, structure, removals,
residual. A replacement is one change made of the deletion of the removed A paragraph(s) and the
insertion of the Z paragraph that supersedes them, placed directly after the first deleted one; if
that is not its Z place, the structure layer moves it.

Provenance links. Wherever content leaves one place and arrives at another, both ends carry an
informational Word comment (author "<prefix> <letter> links", never tracked text): a removal says
where its content went (or that it is dropped) and which numbers are lost; an addition, rewrite or
move that takes over content names its source and whether that source is decided earlier, in this
layer or later. The links come from the plan's provenance ledger plus an optional meaning-level
judgement file, and are stripped from every reviewed file and rebuilt for the next layer.

Text model. For a paired unit the text is the A text with a subset of the plan's hunks applied; each
hunk has a slot holding its current text (old, new, or whatever the author left). Only hunks still
'pending' are ever proposed, so a rejected change is never offered again, whichever later layer
moves or reformats its paragraph.
"""
import copy, json, os, re
from difflib import SequenceMatcher
from lxml import etree
import chainlib as L
from chainlib import q
import plan as BP
import overrides as OV
from plan import MINOR, WORDING, REWRITES, REPL, ADD, STRUCT, REMOVE, RESID

ORDER = BP.LAYERS
NAMES = BP.LAYER_NAMES
TITLE = BP.LAYER_TITLES


def key_of(a, z):
    return '%s|%s' % (a or '', z or '')


def split_key(k):
    if '|' not in k:
        return None, None
    a, z = k.split('|')
    return a or None, z or None


class Ctx:
    def __init__(self, plan, state, z_path):
        self.plan, self.st = plan, state
        L.reg_load(state['registry'])
        self.plan_migrated = BP.apply_z_overrides(plan)
        self.z = BP.load_z(z_path)
        self.A = {x['id']: x for x in plan['A']}
        self.Z = {x['id']: x for x in plan['Z']}
        self.zord = {x['id']: x['idx'] for x in plan['Z']}
        self.pz = {p['a']: p['z'] for p in plan['pairs']}
        self.pa = {p['z']: p['a'] for p in plan['pairs']}
        self.pkind = {p['z']: p['kind'] for p in plan['pairs']}
        self.inplace = set(p['z'] for p in plan['pairs'] if p['inplace'])
        self.H = {h['id']: h for h in plan['hunks']}
        # figure captions under the caption-key rule (caption_rule.py): Z id -> figure number
        self.capz = {x['id']: OV.fig_number(x['slots'][0]) for x in plan['Z']
                     if x['kind'] == 'p' and OV.has_rule(OV.fig_number(x['slots'][0]))}
        state.setdefault('rules', {})
        # hunks added to the plan after their layer was already built are proposed in the residual layer
        built = [l for l in ORDER if l in state.get('layers', {})]
        for h in plan['hunks']:
            if h['id'] not in state['hunks']:
                late = bool(built) and ORDER.index(h['layer']) <= ORDER.index(built[-1])
                state['hunks'][h['id']] = dict(st='pending', slot=h['old'], late=late)
        self.hby = {}
        for h in plan['hunks']:
            self.hby.setdefault((h['a'], h['z'], h['slot']), []).append(h)
        for v in self.hby.values():
            v.sort(key=lambda h: h['a0'])
        self.zunits = L.body_units(self.z.body)
        self._zat = {}
        for x in plan['Z']:          # the plan and the (overridden) Z must agree character for character
            got = [L.astr(L.atoms_of_p(s, self.z)) for s in L.unit_slots(self.zunits[x['idx']])]
            if got != x['slots']:
                raise SystemExit('plan and Z disagree at %s; rebuild the plan' % x['id'])

    def save_registry(self):
        self.st['registry'] = L.REG.copy()

    # ---- Z side
    def zslot(self, z, s):
        return L.unit_slots(self.zunits[self.zord[z]])[s]

    def zatoms(self, z, s):
        if (z, s) not in self._zat:
            at = L.atoms_of_p(self.zslot(z, s), self.z)
            for a in at:
                a['z'] = True
            self._zat[(z, s)] = at
        return self._zat[(z, s)]

    def zchars(self, z, s):
        return [a for a in self.zatoms(z, s) if a['ch']]

    # ---- model text of a unit slot in the current state
    def segments(self, key, s):
        a, z = split_key(key)
        if a and z:
            sa = self.A[a]['slots'][s] if s < len(self.A[a]['slots']) else ''
            E = []; segs = []; pos = 0; e = 0
            delta = 0
            for h in self.hby.get((a, z, s), []):
                eq = sa[pos:h['a0']]
                segs.append(dict(kind='eq', e0=e, e1=e + len(eq), z0=pos + delta)); E.append(eq); e += len(eq)
                slot = self.st['hunks'][h['id']]['slot']
                segs.append(dict(kind='hunk', e0=e, e1=e + len(slot), hid=h['id'],
                                 z0=h['z0'] if slot == h['new'] else None)); E.append(slot); e += len(slot)
                pos = h['a1']; delta = h['z1'] - h['a1']
            eq = sa[pos:]
            segs.append(dict(kind='eq', e0=e, e1=e + len(eq), z0=pos + delta)); E.append(eq)
            return ''.join(E), segs
        if z:
            t = self.Z[z]['slots'][s]
            return t, [dict(kind='eq', e0=0, e1=len(t), z0=0)]
        if a:
            t = self.A[a]['slots'][s]
            return t, [dict(kind='eq', e0=0, e1=len(t), z0=None)]
        return None, []


def e2z_map(segs):
    m = {}
    for g in segs:
        if g.get('z0') is None:
            continue
        for k in range(g['e0'], g['e1']):
            m[k] = g['z0'] + k - g['e0']
    return m


def map_span(emap, e0, e1):
    """E span -> R span; requires the span and its two boundaries to map contiguously"""
    if e0 == e1:
        if e0 in emap and (e0 == 0 or (e0 - 1 in emap and emap[e0 - 1] == emap[e0] - 1)):
            return emap[e0], emap[e0]
        if e0 - 1 in emap and e0 not in emap:
            return None
        return None
    rs = [emap.get(k) for k in range(e0, e1)]
    if any(r is None for r in rs) or any(rs[i + 1] != rs[i] + 1 for i in range(len(rs) - 1)):
        return None
    return rs[0], rs[-1] + 1


def revised_text(el, pkg, accept):
    w = etree.Element(q('body'))
    w.append(copy.deepcopy(el))
    L.resolve(w, lambda e: accept)
    u = L.body_units(w)
    return L.unit_text(u[0], pkg) if u else None


# ======================================================================= build one layer
def build_layer(ctx, base_pkg, idents, layer, report):
    st = ctx.st
    out = L.clone_pkg(base_pkg)
    units = L.body_units(out.body)
    assert len(units) == len(idents)
    rev = L.Rev('%s %s' % (L.AUTHOR_PREFIX, layer), L.max_id(out.doc) + 1)
    changes, slots_info = [], []
    docpr = [max([int(d.get('id')) for d in out.doc.iter(q('docPr', L.WP)) if (d.get('id') or '').isdigit()] + [0]) + 1]
    rejected_fmt = set(st.get('rejected_fmt', []))
    # comment bookkeeping for the residual layer (Z's comments are added there only)
    cmap = {}
    zcx = ctx.z.part('word/comments.xml')
    if layer == RESID and zcx is not None:
        ids = [int(c.get(q('id'))) for c in out.part('word/comments.xml')] if out.part('word/comments.xml') is not None else []
        nxt = max(ids + [L.max_id(out.doc)]) + 1
        for c in zcx:
            cmap[c.get(q('id'))] = str(nxt); nxt += 1
    placed_comments = set()

    def fix_drawing(child, a, renumber=False):
        if a.get('z'):
            for b in child.iter(q('blip', L.A)):
                zr = b.get(q('embed', L.R))
                md5 = ctx.z.media_md5(zr)
                hit = next((rid for rid in out.rels() if out.media_md5(rid) == md5 and
                            out.rels()[rid].startswith('media/')), None)
                if hit is None:
                    t = ctx.z.rels()[zr]
                    nt = 'media/chain_' + t.split('/')[-1]
                    out.parts['word/' + nt] = ctx.z.parts['word/' + t]
                    hit = 'rIdChain%d' % (len(out.rels_x) + 1)
                    r = etree.SubElement(out.rels_x, q('Relationship', L.PR))
                    r.set('Id', hit); r.set('Type', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image')
                    r.set('Target', nt)
                b.set(q('embed', L.R), hit)
            renumber = True
        if renumber:
            for d in child.iter(q('docPr', L.WP)):
                d.set('id', str(docpr[0])); docpr[0] += 1
        return child

    def fmt_layer(key):
        a, z = split_key(key)
        return STRUCT if z and ctx.pkind.get(z) in ('heading', 'rename') else RESID

    # ------------------------------------------------------------ one slot paragraph
    def emit_slot(Rp, key, s, pmode=None, pcid=None, hunk_layer=None, do_fmt=False, do_comments=False,
                  drop_ids=False, rule_ops=None):
        a, z = split_key(key)
        atoms = L.atoms_of_p(Rp, out, report['warnings'])
        Rs = L.astr(atoms)
        E, segs = ctx.segments(key, s) if a or z else (Rs, [])
        if E is None:
            E = Rs
        emap = L.char_map(E, Rs)
        dels, ins, zmarks = [], {}, {}
        props = []
        if hunk_layer and a and z:
            for h in ctx.hby.get((a, z, s), []):
                eff = RESID if st['hunks'][h['id']].get('late') else h['layer']
                if eff != hunk_layer or st['hunks'][h['id']]['st'] != 'pending':
                    continue
                g = next(g for g in segs if g.get('hid') == h['id'])
                sp = map_span(emap, g['e0'], g['e1'])
                if sp is None:
                    cl, cr = E[max(0, g['e0'] - 15):g['e0']], E[g['e1']:g['e1'] + 15]
                    if (cl + h['new'] + cr) in Rs and (cl + h['old'] + cr) not in Rs:
                        st['hunks'][h['id']].update(st='accepted', slot=h['new'])
                        report['notes'].append('%s %s: already made by hand, not proposed: "%s" -> "%s"'
                                               % (layer, h['id'], L.display(h['old']), L.display(h['new'])))
                        continue
                    st['hunks'][h['id']]['st'] = 'unplaced'
                    report['unplaced'].append('%s %s: could not place "%s" -> "%s" (paragraph was hand-edited there)'
                                              % (layer, h['id'], L.display(h['old']), L.display(h['new'])))
                    continue
                cid = '%s-%s' % (layer, h['id'])
                r0, r1 = sp
                if z in ctx.capz and ORDER.index(layer) > ORDER.index(ADD):
                    n_ = ctx.capz[z]
                    if OV.caption_violations(Rs[:r0] + h['new'] + Rs[r1:], n_) != OV.caption_violations(Rs, n_):
                        st['hunks'][h['id']]['st'] = 'blocked'
                        report['notes'].append('%s %s: not proposed, it would change the key of the Fig. %d caption '
                                               'against the caption-key rule' % (layer, h['id'], n_))
                        continue
                if r1 > r0:
                    dels.append((r0, r1, cid))
                zat = [x for x in ctx.zchars(z, s)[h['z0']:h['z1']]]
                ins.setdefault(r1, []).append((zat, cid))
                st['hunks'][h['id']]['st'] = 'proposed'
                props.append([h['id'], g['e0'], g['e1'], E[g['e0']:g['e1']], h['new']])
                changes.append(dict(cid=cid, type='hunk', layer=layer, ref=h['id'], unit=key, slot=s,
                                    old=E[g['e0']:g['e1']], new=h['new'], why=h['why']))
        if props:
            slots_info.append(dict(unit=key, slot=s, E=E, props=props))
        rprops = []
        if rule_ops:
            rch = [x for x in atoms if x['ch']]
            for r0, r1, new, rid in rule_ops:
                cid = '%s-%s' % (layer, rid)
                ref_at = rch[r0] if r1 > r0 else (rch[r0 - 1] if r0 > 0 else rch[0])
                if r1 > r0:
                    dels.append((r0, r1, cid))
                zat = [dict(ch=ch_, kind='char', rpr=ref_at.get('rpr')) for ch_ in new]
                ins.setdefault(r1, []).append((zat, cid))
                rprops.append([rid, r0, r1, Rs[r0:r1], new])
                changes.append(dict(cid=cid, type='rule', layer=layer, ref=rid, unit=key, slot=s,
                                    old=Rs[r0:r1], new=new, why='caption key rule'))
            slots_info.append(dict(unit=key, slot=s, E=Rs, props=rprops))
        # formatting
        fmt = {}
        new_ppr = None
        if do_fmt and z:
            zp = ctx.zslot(z, s)
            rp_ppr, z_ppr = Rp.find(q('pPr')), zp.find(q('pPr'))
            pk = 'ppr:%s:%d' % (z, s)
            if L.canon_ppr(rp_ppr) != L.canon_ppr(z_ppr) and pk not in rejected_fmt:
                new_ppr = (z_ppr, rp_ppr, '%s-%s' % (layer, pk))
                changes.append(dict(cid='%s-%s' % (layer, pk), type='ppr', layer=layer, ref=pk, unit=key, slot=s,
                                    old=L.canon_ppr(rp_ppr), new=L.canon_ppr(z_ppr), why='paragraph format'))
            em = e2z_map(segs)
            inv = {}
            for e_, r_ in emap.items():
                inv[r_] = e_
            zc = ctx.zchars(z, s)
            rch = [x for x in atoms if x['ch']]
            deleted = set()
            for r0, r1, _ in dels:
                deleted |= set(range(r0, r1))
            run = None
            for r_, at in enumerate(rch):
                zp_ = em.get(inv.get(r_)) if r_ in inv else None
                if zp_ is None or zp_ >= len(zc) or r_ in deleted or at['kind'] == 'math' or zc[zp_]['ch'] != at['ch']:
                    run = None; continue
                if any(lo <= zp_ < hi for (zz, ss, lo, hi) in st.get('rejected_rfmt', []) if zz == z and ss == s):
                    run = None; continue
                o, n = L.canon_rpr(at.get('rpr')), L.canon_rpr(zc[zp_].get('rpr'))
                if o == n:
                    run = None; continue
                if run is None or run['o'] != o or run['n'] != n or run['r1'] != r_:
                    cid = '%s-rfmt:%s:%d:%d' % (layer, z, s, r_)
                    run = dict(o=o, n=n, r0=r_, r1=r_, cid=cid, z0=zp_)
                    changes.append(dict(cid=cid, type='rfmt', layer=layer, ref=cid[2:], unit=key, slot=s,
                                        r0=r_, z0=zp_, z1=zp_, old=o, new=n, why='character format',
                                        text=''))
                run['r1'] = r_ + 1
                changes[-1]['z1'] = zp_ + 1
                changes[-1]['text'] += at['ch']
                fmt[r_] = (zc[zp_].get('rpr'), at.get('rpr'), run['cid'])
        # comments of Z
        if do_comments and z and cmap:
            em = e2z_map(segs)
            z2e = {v: k for k, v in em.items()}
            zpos = 0
            for at in ctx.zatoms(z, s):
                if at['ch']:
                    zpos += 1; continue
                if at['kind'] not in ('cmark', 'cref'):
                    continue
                e_ = z2e.get(zpos)
                if e_ is None and zpos == len(ctx.zchars(z, s)):
                    e_ = len(E)
                r_ = emap.get(e_) if e_ is not None else None
                approx = False
                if r_ is None:
                    cand = [z2e[k] for k in z2e if k <= zpos]
                    e2 = max(cand) if cand else 0
                    r_ = emap.get(e2, 0); approx = True
                a2 = dict(at); el = copy.deepcopy(at['el']); el.set(q('id'), cmap[at['cid']]); a2['el'] = el
                zmarks.setdefault(r_, []).append(a2)
                placed_comments.add(at['cid'])
                if approx:
                    report['notes'].append('%s: Z comment %s placed near, not exactly at, its anchor in %s' % (layer, at['cid'], key))
        changed = bool(props or rprops or fmt or new_ppr or zmarks or pmode)
        if not changed:
            return copy.deepcopy(Rp)
        base = {None: None, 'moveFrom': 'moveFrom', 'moveTo': 'moveTo', 'delP': 'delP', 'insP': 'ins'}[pmode]
        delmode = 'moveToDel' if pmode == 'moveTo' else 'del'
        p = L.new_para(Rp, ppr_override=new_ppr[0] if new_ppr else None, keep_attrs=not drop_ids)
        if new_ppr:
            rev.cur = new_ppr[2]
            L.add_ppr_change(p, new_ppr[1], rev)
        if pmode in ('moveFrom', 'moveTo'):
            rev.cur = pcid
            rs = rev.el('moveFromRangeStart' if pmode == 'moveFrom' else 'moveToRangeStart', name=report['_movename'])
            p.append(rs)
        items = []

        def dcid(c):
            for r0, r1, cid in dels:
                if r0 <= c < r1:
                    return cid
            return None

        def flush(c):
            for zat, cid in ins.pop(c, []):
                for x in zat:
                    items.append(dict(mode='ins', a=x, cid=cid))
            for x in zmarks.pop(c, []):
                items.append(dict(mode=None, a=x, cid=None))
        c = 0
        for at in atoms:
            if at['ch']:
                flush(c)
                d = dcid(c)
                mode = delmode if d else base
                cid = d or pcid
                if c in fmt and not d:
                    nr, orr, fcid = fmt[c]
                    a2 = dict(at); a2['rpr'] = nr
                    items.append(dict(mode=mode, a=a2, cid=fcid if mode is None else pcid,
                                      fmt_old=orr if orr is not None else etree.Element(q('rPr'))))
                    if mode is not None:
                        items[-1]['fmt_cid'] = fcid
                else:
                    items.append(dict(mode=mode, a=at, cid=cid))
                c += 1
            else:
                if pmode == 'moveFrom' and at['kind'] in ('cmark', 'cref', 'bmark'):
                    continue
                items.append(dict(mode='delP' if (pmode == 'delP' and at['kind'] == 'cref') else None, a=at, cid=pcid))
        flush(c)
        for k_ in sorted(ins):
            for zat, cid in ins[k_]:
                for x in zat:
                    items.append(dict(mode='ins', a=x, cid=cid))
        L.emit_items(p, items, rev, fix_drawing=lambda ch, a_: fix_drawing(ch, a_, renumber=(pmode == 'moveTo')))
        if pmode in ('moveFrom', 'moveTo'):
            re_ = etree.SubElement(p, q('moveFromRangeEnd' if pmode == 'moveFrom' else 'moveToRangeEnd'))
            re_.set(q('id'), rs.get(q('id')))
        if pmode:
            rev.cur = pcid
            tag = {'moveFrom': 'moveFrom', 'moveTo': 'moveTo', 'delP': 'del', 'insP': 'ins'}[pmode]
            if not report.get('_keepmark'):
                L.mark_para(p, tag, rev)
        return p

    def emit_unit(el, key, **kw):
        if el.tag == q('p'):
            return emit_slot(el, key, 0, **kw)
        if el.tag == q('tbl'):
            t = copy.deepcopy(el)
            for s, (old, orig) in enumerate(zip(list(t.iter(q('p'))), L.unit_slots(el))):
                np_ = emit_slot(orig, key, s, **kw)
                old.getparent().replace(old, np_)
            return t
        return copy.deepcopy(el)

    def caption_rule_ops(el, key, z):
        """tracked edits that bring a caption to the caption-key rule; rejected ones are not re-proposed"""
        R = L.astr(L.atoms_of_p(el, out))
        tgt = OV.caption_target(R, ctx.capz[z])
        if tgt == R:
            return None
        raw = [o for o in BP.tok_ops(R, tgt) if o[0] != 'equal']
        hs = []
        for _, r0, r1, t0, t1 in raw:
            if hs:
                p_ = hs[-1]
                gap = R[p_[1]:r0]
                ws = L.words(gap)
                if gap == tgt[p_[3]:t0] and (gap.strip() == '' or (len(ws) == 1 and len(ws[0]) <= 3)):
                    p_[1], p_[3] = r1, t1
                    continue
            hs.append([r0, r1, t0, t1])
        ops = []
        for k, (r0, r1, t0, t1) in enumerate(hs):
            old_, new_ = R[r0:r1], tgt[t0:t1]
            sig = '%s|%s|%s' % (z, old_, new_)
            prev = [v for v in st['rules'].values() if v.get('sig') == sig and v['st'] not in ('pending', 'proposed')]
            if prev:
                continue
            rid = 'rule:%s:%d' % (z, k)
            st['rules'][rid] = dict(st='proposed', sig=sig, z=z, old=old_, new=new_)
            ops.append((r0, r1, new_, rid))
        return ops or None

    # ------------------------------------------------------------ layer logic
    seq = []      # (element, key, role)
    report['_movename'] = None
    def add_para(z, cid):
        """a whole new paragraph from Z, as one tracked insertion"""
        assert ctx.Z[z]['kind'] == 'p'
        zp = ctx.zslot(z, 0)
        p = L.new_para(zp, keep_attrs=False)
        rev.cur = cid
        items = [dict(mode='ins', a=x, cid=cid) for x in ctx.zatoms(z, 0) if x['ch']]
        L.emit_items(p, items, rev, fix_drawing=lambda ch, a_: fix_drawing(ch, a_))
        rev.cur = cid
        L.mark_para(p, 'ins', rev)
        return p

    if layer in (MINOR, WORDING, REWRITES, RESID):
        for el, key in zip(units, idents):
            seq.append((emit_unit(el, key, hunk_layer=layer, do_fmt=(layer == RESID and fmt_layer(key) == RESID),
                                  do_comments=(layer == RESID)), key, 'keep'))
        if layer == RESID and zcx is not None:
            for c in zcx:
                if c.get(q('id')) not in placed_comments:
                    report['notes'].append('%s: Z comment %s not placed (its paragraph is not in the document)' % (layer, c.get(q('id'))))
    elif layer == REPL:
        # a removed A paragraph shown next to the new Z paragraph that supersedes it: one change
        present = {}
        for k in idents:
            a_, z_ = split_key(k)
            if a_ and not z_:
                present[a_] = k
        groups = {}
        for z, al in ctx.plan.get('replaces', {}).items():
            if st['adds'].get(z) != 'pending':
                continue
            al2 = [a_ for a_ in al if st['removes'].get(a_) == 'pending' and a_ in present
                   and ctx.A[a_]['kind'] == 'p']
            if al2:
                groups[z] = sorted(al2, key=lambda a_: idents.index(present[a_]))
        after_key, del_cid = {}, {}
        for z, al in groups.items():
            after_key.setdefault(present[al[0]], []).append(z)
            for a_ in al:
                del_cid[present[a_]] = '%s-repl:%s' % (layer, z)
        last_unit = len(units) - 1
        for i, (el, key) in enumerate(zip(units, idents)):
            if key in del_cid:
                a_ = split_key(key)[0]
                report['_keepmark'] = (i == last_unit and not after_key.get(key))
                seq.append((emit_slot(el, key, 0, pmode='delP', pcid=del_cid[key]), key, 'remove'))
                report['_keepmark'] = False
                st['removes'][a_] = 'proposed'
            else:
                seq.append((copy.deepcopy(el), key, 'keep'))
            for z in sorted(after_key.get(key, []), key=lambda z: ctx.zord[z]):
                cid = '%s-repl:%s' % (layer, z)
                k = key_of(None, z)
                seq.append((add_para(z, cid), k, 'add'))
                st['adds'][z] = 'proposed'
                rem = [present[a_] for a_ in groups[z]]
                changes.append(dict(cid=cid, type='replace', layer=layer, ref=z, unit=k, removes=rem,
                                    old='\n'.join(ctx.A[a_]['text'] for a_ in groups[z]), new=ctx.Z[z]['text'],
                                    why='new paragraph superseding %d removed paragraph(s)' % len(rem)))
    elif layer == ADD:
        order = list(zip(units, idents))
        zpresent = {split_key(k)[1]: k for k in idents if split_key(k)[1]}
        added = set(z for z, v in st['adds'].items() if v == 'accepted')

        def skippable(k):
            a, z = split_key(k)
            if a and not z and st['removes'].get(a) == 'pending':
                return True
            return bool(z) and st['moves'].get(z) == 'pending'
        newset = []
        for z in sorted((z for z, v in st['adds'].items() if v == 'pending'), key=lambda z: ctx.zord[z]):
            anchor = None
            for zz in sorted(zpresent, key=lambda x: -ctx.zord[x]):
                if ctx.zord[zz] < ctx.zord[z] and (zz in ctx.inplace or zz in added) and st['moves'].get(zz) != 'pending':
                    anchor = zpresent[zz]; break
            keys = [k for _, k in order]
            pos = keys.index(anchor) + 1 if anchor else 0
            while pos < len(order) and skippable(order[pos][1]):
                pos += 1
            k = key_of(None, z)
            order.insert(pos, (None, k)); zpresent[z] = k; added.add(z); newset.append(z)
        for el, key in order:
            if el is None:
                z = split_key(key)[1]
                cid = '%s-add:%s' % (layer, z)
                p = add_para(z, cid)
                st['adds'][z] = 'proposed'
                changes.append(dict(cid=cid, type='add', layer=layer, ref=z, unit=key, old='', new=ctx.Z[z]['text']))
                if z in ctx.capz and OV.caption_target(ctx.Z[z]['text'], ctx.capz[z]) != ctx.Z[z]['text']:
                    report['notes'].append('%s: new caption %s does not follow the caption-key rule' % (layer, z))
                seq.append((p, key, 'add'))
            else:
                z = split_key(key)[1]
                ops = caption_rule_ops(el, key, z) if (z in ctx.capz and el.tag == q('p')) else None
                seq.append((emit_slot(el, key, 0, rule_ops=ops) if ops else copy.deepcopy(el), key, 'keep'))
    elif layer == STRUCT:
        movers = [k for k in idents if split_key(k)[1] and st['moves'].get(split_key(k)[1]) == 'pending']
        movers = prune_noop_moves(ctx, idents, movers, report)
        for k in movers:
            assert units[idents.index(k)].tag == q('p'), 'a table cannot move'
        new_order = [k for k in idents if k not in movers]

        def skippable(k):
            a, z = split_key(k)
            return bool(a and not z and st['removes'].get(a) == 'pending')
        after = {}
        for k in sorted(movers, key=lambda k: ctx.zord[split_key(k)[1]]):
            z = split_key(k)[1]
            anchor = None
            for kk in new_order:
                zz = split_key(kk)[1]
                if zz and ctx.zord[zz] < ctx.zord[z] and (anchor is None or ctx.zord[zz] > ctx.zord[split_key(anchor)[1]]):
                    anchor = kk
            pos = new_order.index(anchor) + 1 if anchor else 0
            while pos < len(new_order) and skippable(new_order[pos]):
                pos += 1
            after[k] = new_order[pos - 1] if pos > 0 else None
            new_order.insert(pos, k)
        el_of = dict(zip(idents, units))
        n = 0
        seq_keys = []
        for el, key in zip(units, idents):
            if key in movers:
                n += 1
                report['_movename'] = 'chain%s%d' % (layer, n)
                cid = '%s-move:%s' % (layer, split_key(key)[1])
                p = emit_slot(el, key, 0, pmode='moveFrom', pcid=cid)
                seq.append((p, key, 'moveFrom'))
            else:
                seq.append((emit_unit(el, key, hunk_layer=layer, do_fmt=(fmt_layer(key) == STRUCT)), key, 'keep'))
        # moveTo copies, inserted after their predecessor in the accept order
        mv_n = {k: i + 1 for i, k in enumerate([k for k in idents if k in movers])}
        for k in sorted(movers, key=lambda k: ctx.zord[split_key(k)[1]]):
            z = split_key(k)[1]
            cid = '%s-move:%s' % (layer, z)
            report['_movename'] = 'chain%s%d' % (layer, mv_n[k])
            p = emit_slot(el_of[k], k, 0, pmode='moveTo', pcid=cid, hunk_layer=layer,
                          do_fmt=(fmt_layer(k) == STRUCT), drop_ids=True)
            pred = after[k]
            if pred is None:
                idx = 0
            else:
                idx = next(i for i, (e_, kk, role) in enumerate(seq) if kk == pred and role in ('keep', 'moveTo')) + 1
            seq.insert(idx, (p, k, 'moveTo'))
            st['moves'][z] = 'proposed'
            changes.append(dict(cid=cid, type='move', layer=layer, ref=z, unit=k, old='', new=ctx.Z[z]['text'],
                                after=pred))
    elif layer == REMOVE:
        last_unit = len(units) - 1
        for i, (el, key) in enumerate(zip(units, idents)):
            a, z = split_key(key)
            if a and not z and st['removes'].get(a) == 'pending':
                cid = '%s-remove:%s' % (layer, a)
                report['_keepmark'] = (i == last_unit and el.tag == q('p'))
                if report['_keepmark']:
                    report['notes'].append(layer + ': %s is the last paragraph of the document; Word cannot delete the final '
                                           'paragraph mark, so an empty paragraph remains if it is accepted' % a)
                if el.tag == q('p'):
                    p = emit_slot(el, key, 0, pmode='delP', pcid=cid)
                else:
                    p = copy.deepcopy(el)
                    report['notes'].append(layer + ': %s is a table; tables are never deleted by the chain' % a)
                report['_keepmark'] = False
                st['removes'][a] = 'proposed'
                changes.append(dict(cid=cid, type='remove', layer=layer, ref=a, unit=key, old=ctx.A[a]['text'], new='',
                                    why=removal_label(ctx, a)))
                seq.append((p, key, 'remove'))
            else:
                seq.append((copy.deepcopy(el), key, 'keep'))
    # write the body
    sect = out.body.find(q('sectPr'))
    for e in L.body_units(out.body):
        out.body.remove(e)
    for e, k, role in seq:
        if sect is not None:
            sect.addprevious(e)
        else:
            out.body.append(e)
    # comments parts for H
    if layer == RESID and placed_comments:
        L.ensure_comment_parts(out, ctx.z)
        merge_z_comments(out, ctx.z, cmap, placed_comments)
    add_links(ctx, out, seq, changes, layer, report)
    for c in changes:
        c['wids'] = rev.groups.get(c['cid'], [])
    # expected accept / reject unit lists
    ua, ur = [], []
    for e, k, role in seq:
        if role not in ('moveFrom',):
            t = revised_text(e, out, True)
            if t is not None:
                ua.append([k, t])
        if role not in ('moveTo', 'add'):
            t = revised_text(e, out, False)
            if t is not None:
                ur.append([k, t])
    lstate = dict(layer=layer, changes=changes, slots=slots_info, units_accept=ua, units_reject=ur)
    for k in ('_movename', '_keepmark'):
        report.pop(k, None)
    ctx.save_registry()
    return out, lstate


def removal_label(ctx, a):
    """why a paragraph is removed: superseded by kept text (named), or dropped without replacement"""
    sup = ctx.plan.get('supersede', {}).get(a)
    if not sup:
        return 'dropped without replacement'
    z = sup['z']
    if sup['kind'] == 'new' and ctx.st['adds'].get(z) == 'rejected':
        return 'its replacement was rejected: "%s"' % L.display(ctx.Z[z]['text'])[:60]
    return 'superseded by "%s"' % L.display(ctx.Z[z]['text'])[:60]


def prune_noop_moves(ctx, idents, movers, report):
    """a replacement paragraph already standing at its Z place needs no move"""
    st = ctx.st
    keep = []
    others = [k for k in idents if k not in movers]
    for k in movers:
        z = split_key(k)[1]
        if z not in st.get('repl_moves', []):
            keep.append(k)
            continue
        anchor = None
        for kk in others:
            zz = split_key(kk)[1]
            if zz and ctx.zord[zz] < ctx.zord[z] and (anchor is None or ctx.zord[zz] > ctx.zord[split_key(anchor)[1]]):
                anchor = kk
        i = idents.index(k)
        pred = next((idents[j] for j in range(i - 1, -1, -1) if idents[j] not in movers and split_key(idents[j])[1]), None)
        if pred == anchor:
            st['moves'][z] = 'accepted'
            report['notes'].append('replacement %s already stands at its place; no move needed' % z)
        else:
            keep.append(k)
    return keep


def merge_z_comments(out, z, cmap, placed):
    import random
    rnd = random.Random(7)
    cx = out.part('word/comments.xml'); ext = out.part('word/commentsExtended.xml')
    ids = out.part('word/commentsIds.xml'); cex = out.part('word/commentsExtensible.xml')
    used = set(x.get(q('paraId', L.W14)) for x in out.doc.iter() if x.get(q('paraId', L.W14)))
    used |= set(p.get(q('paraId', L.W14)) for p in cx.iter(q('p')))
    used_d = set(x.get(q('durableId', L.W16CID)) for x in ids) if ids is not None else set()

    def fresh(u):
        while True:
            v = '%08X' % rnd.randrange(1, 0x7FFFFFFF)
            if v not in u:
                u.add(v); return v
    pidmap, durmap = {}, {}
    for c in z.part('word/comments.xml'):
        if c.get(q('id')) not in placed:
            continue
        c = copy.deepcopy(c); c.set(q('id'), cmap[c.get(q('id'))])
        for p in c.iter(q('p')):
            op = p.get(q('paraId', L.W14))
            if op:
                np_ = fresh(used); pidmap[op] = np_; p.set(q('paraId', L.W14), np_); p.attrib.pop(q('textId', L.W14), None)
        cx.append(c)
    if ext is not None and z.part('word/commentsExtended.xml') is not None:
        for e in z.part('word/commentsExtended.xml'):
            if e.get(q('paraId', L.W15)) in pidmap:
                e = copy.deepcopy(e); e.set(q('paraId', L.W15), pidmap[e.get(q('paraId', L.W15))])
                par = e.get(q('paraIdParent', L.W15))
                if par:
                    if par in pidmap:
                        e.set(q('paraIdParent', L.W15), pidmap[par])
                    else:
                        e.attrib.pop(q('paraIdParent', L.W15))
                ext.append(e)
    if ids is not None and z.part('word/commentsIds.xml') is not None:
        for e in z.part('word/commentsIds.xml'):
            if e.get(q('paraId', L.W16CID)) in pidmap:
                e = copy.deepcopy(e); e.set(q('paraId', L.W16CID), pidmap[e.get(q('paraId', L.W16CID))])
                nd = fresh(used_d); durmap[e.get(q('durableId', L.W16CID))] = nd; e.set(q('durableId', L.W16CID), nd)
                ids.append(e)
    if cex is not None and z.part('word/commentsExtensible.xml') is not None:
        for e in z.part('word/commentsExtensible.xml'):
            if e.get(q('durableId', L.W16CEX)) in durmap:
                e = copy.deepcopy(e); e.set(q('durableId', L.W16CEX), durmap[e.get(q('durableId', L.W16CEX))])
                cex.append(e)


# ======================================================================= provenance links (comments)
NUM = re.compile(r'(?<![\w.])\d+(?:[.,]\d+)*(?:\s?%)?')


def first_words(t, n=8):
    w = L.display(t).split()
    return ' '.join(w[:n]) + (' ...' if len(w) > n else '')


def lost_numbers(a_text, z_texts):
    zs = set(m.group().replace(' ', '') for t in z_texts for m in NUM.finditer(t))
    out = []
    for m in NUM.finditer(a_text):
        v = m.group().replace(' ', '')
        if v not in zs and v not in out:
            out.append(v)
    return out


def judgements(ctx):
    """meaning-level verdicts written by the assistant after an LLM pass (optional file):
    {"A12": {"verdict": "superseded" | "partly" | "dropped", "z": "Z30" or null, "lost": "text"}}"""
    p = ctx.st.get('judgements_path')
    if p and os.path.exists(p):
        return jload(p)
    return {}


def dest_layer(ctx, z):
    """the layer where Z unit z is reviewed (added, rewritten, moved) or None when it only stays"""
    if z in ctx.st['adds']:
        return REPL if z in ctx.plan.get('replaces', {}) else ADD
    if ctx.pkind.get(z) in ('sent', 'rewrite'):
        return REWRITES
    if z in ctx.plan.get('moves', []) or z in ctx.st.get('repl_moves', []):
        return STRUCT
    return None


def status_phrase(ctx, layer, other_layer, status):
    if other_layer is None:
        return 'kept in place'
    if other_layer == layer:
        return 'in this layer'
    if ORDER.index(other_layer) > ORDER.index(layer):
        return 'reviewed later, in layer %s (%s)' % (other_layer, NAMES[other_layer])
    return 'decided earlier in layer %s: %s' % (other_layer, status or 'accepted')


def z_status(ctx, z):
    st = ctx.st
    if z in st['adds']:
        return st['adds'][z]
    if z in st['moves']:
        return 'moved' if st['moves'][z] == 'accepted' else 'move %s' % st['moves'][z]
    return 'accepted'


def removal_link_text(ctx, a, layer):
    """comment on a removed A paragraph: where its content went, what is lost"""
    st = ctx.st
    if ctx.A[a].get('heading'):
        return 'Heading removed; the paragraphs of its section carry their own links.'
    j = judgements(ctx).get(a, {})
    sup = ctx.plan.get('supersede', {}).get(a)
    verdict = j.get('verdict') or (sup['verdict'] if sup else 'dropped')
    z = j.get('z') if 'z' in j else (sup['z'] if sup else None)
    zs = [z] + ([] if 'z' in j else (sup or {}).get('also', [])) if z else []
    nums = lost_numbers(ctx.A[a]['text'], [ctx.Z[x]['text'] for x in zs if x in ctx.Z])
    lost = '; '.join(x for x in [('numbers ' + ', '.join(nums)) if nums else '', j.get('lost', '')] if x)
    if verdict == 'dropped' or not z or z not in ctx.Z:
        return 'Dropped, no replacement.' + (' Lost: %s.' % lost if lost else '')
    if st['adds'].get(z) == 'rejected':
        return ('Its replacement "%s" was rejected earlier; removing this paragraph now loses the content.'
                % first_words(ctx.Z[z]['text']))
    where = '%s; %s' % (ctx.Z[z].get('sec', ''), status_phrase(ctx, layer, dest_layer(ctx, z), z_status(ctx, z)))
    if verdict == 'superseded':
        return 'Content now in: "%s" (%s).' % (first_words(ctx.Z[z]['text']), where) + \
            (' Not carried: %s.' % lost if lost else '')
    return 'Partly carried to: "%s" (%s). %s' % (first_words(ctx.Z[z]['text']), where,
                                                  ('Not carried: %s.' % lost) if lost else 'No number lost; compare the claims.')


def sources_of(ctx, z):
    """A paragraphs (other than its own pair) whose content z takes over"""
    own = ctx.pa.get(z)
    jd = judgements(ctx)
    src = []
    for p in ctx.plan.get('provenance', []):
        if p['z'] == z and p['a'] != own and p['a'] not in src:
            if jd.get(p['a'], {}).get('verdict') == 'dropped':
                continue
            src.append(p['a'])
    for a, j in jd.items():
        if j.get('z') == z and j.get('verdict') != 'dropped' and a not in src and a != own:
            src.append(a)
    return src


def source_link_text(ctx, z, layer):
    st = ctx.st
    parts = []
    for a in sources_of(ctx, z):
        txt = first_words(ctx.A[a]['text'])
        if a in st['removes']:
            s = st['removes'][a]
            lay = REPL if any(a in v for v in ctx.plan.get('replaces', {}).values()) and s != 'pending' else REMOVE
            if s in ('accepted', 'rejected'):
                parts.append('"%s" (removal %s earlier)' % (txt, s))
            elif lay == layer or s == 'proposed':
                parts.append('"%s" (removed in this layer)' % txt)
            else:
                parts.append('"%s" (still present at its old place, in %s, until layer %s)'
                             % (txt, ctx.A[a].get('sec', ''), REMOVE))
        else:
            parts.append('"%s" (kept, in %s; sentences reused here)' % (txt, ctx.A[a].get('sec', '')))
    return ('Takes over content from: ' + '; '.join(parts) + '.') if parts else None


def add_comment(pkg, p, text, author, date, cid):
    """an informational comment over the whole paragraph p (never tracked text)"""
    from lxml import etree as ET
    name = 'word/comments.xml'
    if name not in pkg.parts:
        root = ET.Element(q('comments'), nsmap={'w': L.W})
        pkg.parts[name] = b''
        pkg.xml[name] = root
        r = ET.SubElement(pkg.rels_x, '{%s}Relationship' % L.PR)
        ids = {x.get('Id') for x in pkg.rels_x}
        k = 1
        while 'rIdLink%d' % k in ids:
            k += 1
        r.set('Id', 'rIdLink%d' % k)
        r.set('Type', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments')
        r.set('Target', 'comments.xml')
        ct = pkg.part('[Content_Types].xml')
        o = ET.SubElement(ct, '{%s}Override' % L.CT)
        o.set('PartName', '/' + name)
        o.set('ContentType', 'application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml')
    cx = pkg.part(name)
    c = ET.SubElement(cx, q('comment'))
    c.set(q('id'), cid); c.set(q('author'), author); c.set(q('date'), date)
    c.set(q('initials'), 'RC')
    cp = ET.SubElement(c, q('p')); cr = ET.SubElement(cp, q('r')); ct_ = ET.SubElement(cr, q('t'))
    ct_.text = text; ct_.set(q('space', L.XMLNS), 'preserve')
    ppr = p.find(q('pPr'))
    s = ET.Element(q('commentRangeStart')); s.set(q('id'), cid)
    if ppr is not None:
        ppr.addnext(s)
    else:
        p.insert(0, s)
    e = ET.SubElement(p, q('commentRangeEnd')); e.set(q('id'), cid)
    r = ET.SubElement(p, q('r')); ref = ET.SubElement(r, q('commentReference')); ref.set(q('id'), cid)


def add_links(ctx, out, seq, changes, layer, report):
    """provenance comments on every removal and every unit under review that takes over content"""
    if ctx.st.get('links') is False:
        return 0
    cx = out.part('word/comments.xml')
    nxt = [max([L.max_id(out.doc)] + [int(c.get(q('id'))) for c in (cx if cx is not None else [])]) + 1]
    author = '%s %s links' % (L.AUTHOR_PREFIX, layer)
    changed = set(c['unit'] for c in changes)
    n = 0
    done = set()
    for e, k, role in seq:
        if e.tag != q('p'):
            continue
        a, z = split_key(k)
        text = None
        if role == 'remove' and a:
            text = removal_link_text(ctx, a, layer)
        elif z and role != 'moveFrom' and (k in changed or role in ('add', 'moveTo')) and (k, role) not in done:
            text = source_link_text(ctx, z, layer)
        if text:
            add_comment(out, e, text, author, L.DATE, str(nxt[0]))
            nxt[0] += 1; n += 1; done.add((k, role))
    if n:
        report['notes'].append('%s: %d provenance link comments added (author "%s")' % (layer, n, author))
    return n


def strip_link_comments(pkg):
    """remove the chain's own link comments (they are rebuilt for every layer)"""
    cx = pkg.part('word/comments.xml')
    if cx is None:
        return 0
    dead = set(c.get(q('id')) for c in cx if (c.get(q('author')) or '').startswith(L.AUTHOR_PREFIX + ' ')
               and (c.get(q('author')) or '').endswith(' links'))
    if not dead:
        return 0
    for e in list(pkg.body.iter(q('commentRangeStart'), q('commentRangeEnd'))):
        if e.get(q('id')) in dead:
            e.getparent().remove(e)
    for cr in list(pkg.body.iter(q('commentReference'))):
        if cr.get(q('id')) in dead:
            r = cr.getparent()
            if r.tag == q('r') and all(L.ln(c) in ('rPr', 'commentReference') for c in r):
                r.getparent().remove(r)
            else:
                r.remove(cr)
    L.prune_comments(pkg)
    return len(dead)


# ======================================================================= read a review
def match_units(pkg, lstate, report):
    texts = [L.unit_text(e, pkg) for e in L.body_units(pkg.body)]
    exp = {}
    pos = {}
    for i, (k, t) in enumerate(lstate['units_accept']):
        exp.setdefault(k, set()).add(t); pos.setdefault(k, i)
    na = len(lstate['units_accept'])
    for i, (k, t) in enumerate(lstate['units_reject']):
        exp.setdefault(k, set()).add(t)
        pos.setdefault(k, i * na / max(1, len(lstate['units_reject'])))
    by_text = {}
    for k, ts in exp.items():
        for t in ts:
            by_text.setdefault(t, set()).add(k)
    res = [None] * len(texts); used = set()
    # unique exact
    for i, t in enumerate(texts):
        c = by_text.get(t, set())
        if len(c) == 1:
            k = next(iter(c))
            if k not in used and sum(1 for x in texts if x == t) == 1:
                res[i] = k; used.add(k)

    def expected_pos(i):
        lo = next((pos[res[j]] for j in range(i - 1, -1, -1) if res[j]), -1)
        hi = next((pos[res[j]] for j in range(i + 1, len(texts)) if res[j]), na)
        return (lo + hi) / 2
    for i, t in enumerate(texts):
        if res[i]:
            continue
        c = [k for k in by_text.get(t, set()) if k not in used]
        if c:
            ep = expected_pos(i)
            k = min(c, key=lambda k: abs(pos[k] - ep)); res[i] = k; used.add(k)
    for i, t in enumerate(texts):
        if res[i]:
            continue
        best = None
        for k, ts in exp.items():
            if k in used:
                continue
            r = max(L.ratio(L.words(t), L.words(x)) for x in ts)
            if r >= 0.5 and (best is None or r > best[0]):
                best = (r, k)
        if best:
            res[i] = best[1]; used.add(best[1])
            report.setdefault('_fuzzy', []).append((best[1], 'paragraph matched by similarity (%.2f): text differs '
                                                   'from both the accepted and the rejected version, so it was '
                                                   'edited by hand: "%s"' % (best[0], L.display(t)[:70])))
        else:
            res[i] = 'X%d' % i
            report['notes'].append('paragraph not in the layer document, kept as the author\'s own: "%s"'
                                   % L.display(t)[:70])
    return res, texts


def read_review(ctx, pkg, lstate, report):
    st = ctx.st
    n_open = L.count_revisions(pkg.body)
    if n_open:
        raise SystemExit('The reviewed file still has %d tracked changes. Accept or reject all of them first.' % n_open)
    idents, texts = match_units(pkg, lstate, report)
    units = L.body_units(pkg.body)
    where = {k: i for i, k in enumerate(idents)}
    layer = lstate['layer']
    decisions = []

    def slot_text(key, s):
        if key not in where:
            return None
        sl = L.unit_slots(units[where[key]])
        return L.astr(L.atoms_of_p(sl[s], pkg)) if s < len(sl) else None

    def slot_el(key, s):
        if key not in where:
            return None
        sl = L.unit_slots(units[where[key]])
        return sl[s] if s < len(sl) else None
    hunk_dec = {}
    explained, unexplained = set(), set()
    for si in lstate['slots']:
        R = slot_text(si['unit'], si['slot'])
        E = si['E']; props = si['props']
        if R is None:
            for hid, *_ in props:
                hunk_dec[hid] = ('unresolved', None)
            continue
        parts = []; pos = 0
        for hid, e0, e1, old, new in props:
            parts.append(re.escape(E[pos:e0]))
            alts = sorted(set([new, old, old + new, '']), key=len, reverse=True)
            parts.append('(' + '|'.join(re.escape(x) for x in alts) + ')')
            pos = e1
        parts.append(re.escape(E[pos:]))
        m = re.fullmatch(''.join(parts), R, flags=re.S)
        if m:
            explained.add(si['unit'])
        else:
            unexplained.add(si['unit'])
        for n_, (hid, e0, e1, old, new) in enumerate(props):
            if m:
                got = m.group(n_ + 1)
            else:
                lo = props[n_ - 1][2] if n_ else 0
                hi = props[n_ + 1][1] if n_ + 1 < len(props) else len(E)
                cl, cr = E[max(lo, e0 - 25):e0], E[e1:min(hi, e1 + 25)]
                got = None
                for alt in sorted(set([new, old, old + new, '']), key=len, reverse=True):
                    if (cl + alt + cr) and R.count(cl + alt + cr) == 1:
                        got = alt; break
            if got is None:
                hunk_dec[hid] = ('unresolved', None)
            elif got == new:
                hunk_dec[hid] = ('accepted', new)
            elif got == old:
                hunk_dec[hid] = ('rejected', old)
            else:
                hunk_dec[hid] = ('partial', got)
    for k, note in report.pop('_fuzzy', []):
        if not (k in explained and k not in unexplained):
            report['notes'].append(note)
    # move test
    movers = set(c['unit'] for c in lstate['changes'] if c['type'] == 'move')
    LA = [k for k, _ in lstate['units_accept']]; LR = [k for k, _ in lstate['units_reject']]
    common = set(LA) & set(LR) & set(idents) - movers

    def rank(seq, k):
        if k not in seq:
            return None
        i = seq.index(k)
        return sum(1 for x in seq[:i] if x in common)
    def present(key):
        # a removed last paragraph leaves an empty paragraph mark behind (Word keeps the final mark)
        return key in where and (texts[where[key]].strip() != '' or
                                 not any(t.strip() for k_, t in lstate['units_reject'] if k_ == key))
    for c in lstate['changes']:
        t, dec, extra = c['type'], None, {}
        if t == 'rule':
            dec, _ = hunk_dec.get(c['ref'], ('unresolved', None))
            st.setdefault('rules', {}).setdefault(c['ref'], dict(sig='%s|%s|%s' % (split_key(c['unit'])[1], c['old'], c['new'])))
            st['rules'][c['ref']]['st'] = dec
        elif t == 'hunk':
            dec, slot = hunk_dec.get(c['ref'], ('unresolved', None))
            h = st['hunks'][c['ref']]
            h['st'] = dec
            h['slot'] = slot if slot is not None else c['old']
            if dec == 'unresolved':
                report['unplaced'].append('%s %s: decision unclear (text around it was edited): "%s" -> "%s"'
                                          % (layer, c['ref'], L.display(c['old']), L.display(c['new'])))
        elif t == 'add':
            dec = 'accepted' if c['unit'] in where else 'rejected'
            st['adds'][c['ref']] = dec
        elif t == 'remove':
            dec = 'rejected' if present(c['unit']) else 'accepted'
            st['removes'][c['ref']] = dec
        elif t == 'replace':
            new_in = c['unit'] in where
            old_in = [present(k) for k in c['removes']]
            st['adds'][c['ref']] = 'accepted' if new_in else 'rejected'
            for k, there in zip(c['removes'], old_in):
                st['removes'][split_key(k)[0]] = 'rejected' if there else 'accepted'
            dec = ('accepted' if new_in and not any(old_in) else 'rejected' if not new_in and all(old_in) else 'partial')
            if new_in:
                # the new paragraph stands where the old one stood; the structure layer moves it if needed
                st['moves'][c['ref']] = 'pending'
                st.setdefault('repl_moves', []).append(c['ref'])
        elif t == 'move':
            k = c['unit']
            kr, ka, kj = rank(idents, k), rank(LA, k), rank(LR, k)
            if kr is None:
                dec = 'unresolved'
            elif kr == ka and kr != kj:
                dec = 'accepted'
            elif kr == kj and kr != ka:
                dec = 'rejected'
            elif kr == ka == kj:
                dec = 'accepted'
                report['notes'].append('%s move of %s could not be told apart from its old position; taken as accepted' % (layer, c['ref']))
            else:
                dec = 'unresolved'
                report['unplaced'].append('%s move of %s: paragraph found neither at the old nor at the new place' % (layer, c['ref']))
            st['moves'][c['ref']] = dec if dec != 'unresolved' else 'unresolved'
        elif t == 'ppr':
            el = slot_el(c['unit'], c['slot'])
            cur = L.canon_ppr(el.find(q('pPr'))) if el is not None else None
            dec = 'accepted' if cur == c['new'] else 'rejected' if cur == c['old'] else 'partial'
            if dec != 'accepted':
                st.setdefault('rejected_fmt', []).append(c['ref'])
        elif t == 'rfmt':
            el = slot_el(c['unit'], c['slot'])
            dec = 'unresolved'
            z = split_key(c['unit'])[1]
            if el is not None:
                at = [x for x in L.atoms_of_p(el, pkg) if x['ch']]
                R = L.astr(at)
                zt = ctx.Z[z]['slots'][c['slot']]
                i0 = L.char_map(zt, R).get(c['z0'])
                if i0 is not None and R[i0:i0 + len(c['text'])] == c['text']:
                    cur = L.canon_rpr(at[i0].get('rpr'))
                    dec = 'accepted' if cur == c['new'] else 'rejected' if cur == c['old'] else 'partial'
            if dec != 'accepted':
                st.setdefault('rejected_rfmt', []).append([z, c['slot'], c['z0'], c['z1']])
        decisions.append(dict(layer=layer, change_id=c['cid'], type=t, text=describe(c), decision=dec))
    return idents, decisions


def describe(c):
    t = c['type']
    if t in ('hunk', 'rule'):
        return '"%s" -> "%s" (%s)' % (L.display(c['old']), L.display(c['new']), c.get('why', ''))
    if t == 'add':
        return 'new paragraph: "%s"' % L.display(c['new'])[:120]
    if t == 'remove':
        return 'removed paragraph (%s): "%s"' % (c.get('why', ''), L.display(c['old'])[:120])
    if t == 'replace':
        return 'replacement: "%s" superseded by "%s"' % (L.display(c['old'])[:80], L.display(c['new'])[:80])
    if t == 'move':
        return 'moved paragraph: "%s"' % L.display(c['new'])[:120]
    if t == 'ppr':
        return 'paragraph format of %s' % c['unit']
    if t == 'rfmt':
        return 'character format of "%s" in %s' % (L.display(c.get('text', ''))[:60], c['unit'])
    return t


# ======================================================================= state helpers
def init_state(plan):
    return dict(registry=plan['registry'],
                hunks={h['id']: dict(st='pending', slot=h['old']) for h in plan['hunks']},
                adds={z: 'pending' for z in plan['adds']},
                moves={z: 'pending' for z in plan['moves']},
                removes={a: 'pending' for a in plan['removes']},
                rejected_fmt=[], rejected_rfmt=[], layers={}, repl_moves=[])


def initial_idents(plan):
    pz = {p['a']: p['z'] for p in plan['pairs']}
    return [key_of(x['id'], pz.get(x['id'])) for x in plan['A']]


def jdump(o, path):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def jload(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)
