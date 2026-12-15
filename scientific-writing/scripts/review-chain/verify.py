"""Checks for a built chain: layer purity, reject-all of each layer == previous reviewed text, accept-all
of the last layer == target, drawings and comments.

    python verify.py <chain folder> [--docx-validator PATH/validate.py]

The target is Z (with the overrides) when every change was accepted. With rejections, compare the
final text against the expected text instead (selftest.py does this from the plan).
"""
import os, sys, json, subprocess
from collections import Counter
from difflib import SequenceMatcher
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chainlib as L
from chainlib import q
import chain as C
import plan as BP
import overrides as OV

KIND = {BP.MINOR: {'hunk'}, BP.WORDING: {'hunk'}, BP.REWRITES: {'hunk'}, BP.REPL: {'replace'},
        BP.ADD: {'add', 'rule'}, BP.STRUCT: {'move', 'hunk', 'ppr', 'rfmt'}, BP.REMOVE: {'remove'},
        BP.RESID: {'hunk', 'ppr', 'rfmt'}}


def texts_of(path, accept=None):
    p = L.Pkg(path)
    if accept is not None:
        L.resolve(p.body, lambda e: accept)
        L.prune_comments(p)
    return [L.unit_text(e, p) for e in L.body_units(p.body)], p


def revision_authors(pkg):
    c = Counter()
    for e in pkg.body.iter():
        if L.ln(e) in ('ins', 'del', 'moveFrom', 'moveTo', 'rPrChange', 'pPrChange') and e.get(q('author')):
            c[e.get(q('author'))] += 1
    return c


def comment_authors(pkg):
    cx = pkg.part('word/comments.xml')
    return Counter(c.get(q('author')) for c in cx) if cx is not None else Counter()


def link_comments(pkg):
    """texts of the chain's provenance link comments"""
    cx = pkg.part('word/comments.xml')
    if cx is None:
        return []
    return [''.join(t.text or '' for t in c.iter(q('t'))) for c in cx if (c.get(q('author')) or '').endswith(' links')]


def diff_lists(a, b, label_a, label_b, limit=15):
    out = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        out.append('%s %s[%d:%d] %s[%d:%d]: %s | %s' % (tag, label_a, i1, i2, label_b, j1, j2,
                   ' / '.join(L.display(x)[:60] for x in a[i1:i2]), ' / '.join(L.display(x)[:60] for x in b[j1:j2])))
    return out[:limit], len(out)


def moveto_nested_deletions(pkg):
    """deletions nested in a moveTo vanish with the move on reject-all (a parsing trap): count them"""
    return sum(1 for m in pkg.body.iter(q('moveTo')) for _ in m.iter(q('del')))


def check_chain(chain_dir, state='state', docs=None, validator=None):
    sdir = os.path.join(chain_dir, state)
    plan = C.jload(os.path.join(sdir, 'plan.json'))
    st = C.jload(os.path.join(sdir, 'chain_state.json'))
    L.reg_load(st['registry'])
    cfgp = st.get('overrides') or os.path.join(chain_dir, 'overrides.json')
    OV.configure(cfgp if os.path.exists(cfgp) else None)
    layer_of = {h['id']: h['layer'] for h in plan['hunks']}
    docs = docs or {k: v['file'] for k, v in st['layers'].items()}
    res = {}
    A_t, Ap = texts_of(st['a_path'])
    zp = BP.load_z(st['z_path'])
    Z_t = [OV.caption_target(t) for t in (L.unit_text(e, zp) for e in L.body_units(zp.body))]
    prev = A_t
    for lay in C.ORDER:
        if lay not in docs:
            break
        path = docs[lay]
        ls = C.jload(os.path.join(sdir, '%s.layer.json' % lay))
        kinds = Counter(c['type'] for c in ls['changes'])
        foreign = Counter(layer_of[c['ref']] for c in ls['changes'] if c['type'] == 'hunk'
                          and layer_of[c['ref']] != lay and not st['hunks'][c['ref']].get('late'))
        rej, _ = texts_of(path, False)
        acc, accp = texts_of(path, True)
        d1, n1 = diff_lists(prev, rej, 'base', 'reject')
        pk = L.Pkg(path)
        line = dict(changes=len(ls['changes']), kinds=dict(kinds),
                    bad_kinds=[k for k in kinds if k not in KIND[lay]], foreign_hunks=dict(foreign),
                    authors=dict(revision_authors(pk)), reject_equals_base=(n1 == 0), reject_diffs=d1,
                    drawings_in_file=L.drawings_count(pk.body), drawings_accept=L.drawings_count(accp.body),
                    comments=L.comment_count(pk), comment_authors=dict(comment_authors(pk)),
                    moveto_nested_deletions=moveto_nested_deletions(pk))
        if validator:
            v = subprocess.run([sys.executable, validator, path], capture_output=True, text=True,
                               encoding='utf-8', errors='replace')
            line['validator'] = (v.returncode, (v.stdout + v.stderr).strip()[-300:])
        res[lay] = line
        # the next layer starts from the reviewed file when there is one
        rv = st['layers'][lay].get('reviewed')
        prev = texts_of(rv)[0] if rv and os.path.exists(rv) else acc
    d2, n2 = diff_lists(prev, Z_t, 'final', 'Z')
    res['final_vs_Z'] = dict(equal=(n2 == 0), n_diff=n2, diffs=d2)
    res['drawings'] = dict(A=L.drawings_count(Ap.body), Z=L.drawings_count(zp.body))
    return res


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('chain'); ap.add_argument('--docx-validator')
    ar = ap.parse_args()
    print(json.dumps(check_chain(ar.chain, validator=ar.docx_validator), indent=1, ensure_ascii=False))
