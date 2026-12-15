"""Review chain: split an A -> Z revision into Word documents that each carry one type of change.

    python review_chain.py init  --chain <chain folder> --a A.docx --z Z.docx [--overrides overrides.json]
                                 [--keep-a-comments]
    python review_chain.py next  --chain <chain folder> [reviewed.docx]
    python review_chain.py rebuild --chain <chain folder> [--tag TEXT]
    python review_chain.py status --chain <chain folder>

init     Copies A and Z into <chain>/initial/ (A_start.docx, Z_frozen.docx; Z is taken in its
         accept-all state), builds the plan and the first layer, B_minor.docx.
next     Reads the author's review of the current layer and builds the next layer. With no file
         argument the current layer file itself is read (the author reviews in place). The file is
         first copied to backup/ (a plain copy works while Word holds it open). Tracked changes the
         author left under another name are accepted as the author's own; open chain changes
         (author "<prefix> <letter>") make it refuse.
rebuild  Rebuilds the layer waiting for review after a rule change (overrides.json), from the
         previous reviewed file, without touching any recorded decision. Refuses once the waiting
         layer differs from its untouched copy in initial/.
status   Prints the current layer and the decision counts.
removals Prints every planned removal with its similarity candidates and lost numbers (JSON), for a
         meaning-level judgement per removal. Write the verdicts to
         <chain>/provenance_judgements.json as {"A12": {"verdict": "superseded" | "partly" | "dropped",
         "z": "Z30" or null, "lost": "claims not carried"}}, then rebuild the waiting layer.

Folder layout: <chain>/<layer>.docx (the layer under review), initial/ (untouched copy of every
generated layer, plus A and Z), backup/ (snapshots and replaced files, time-stamped, never deleted),
state/ (plan.json, chain_state.json, <letter>.layer.json, decisions.json), overrides.json (optional),
provenance_judgements.json (optional), FOLLOW-UPS.md (optional; printed when the chain finishes).

Provenance link comments (author "<prefix> <letter> links") are informational only: they are
stripped from every reviewed file and rebuilt for the next layer, so they never accumulate.
"""
import argparse, filecmp, os, shutil, sys, time
from collections import Counter
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chainlib as L
from chainlib import q
import overrides as OV
import chain as C
import plan as BP


def stamp():
    return time.strftime('%Y-%m-%d_%H%M%S')


def sdir_of(chain_dir, state):
    return os.path.join(chain_dir, state)


def load_config(chain_dir, st=None):
    path = (st or {}).get('overrides') or os.path.join(chain_dir, 'overrides.json')
    cfg = OV.configure(path if os.path.exists(path) else None)
    if cfg.get('author_prefix'):
        L.AUTHOR_PREFIX = cfg['author_prefix']
    return cfg


def keep_initial(path, chain_dir):
    """keep an untouched copy of every generated layer in initial/ (the author reviews in place)"""
    d = os.path.join(chain_dir, 'initial')
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, os.path.splitext(os.path.basename(path))[0] + '_generated.docx')
    if os.path.exists(dst):
        os.makedirs(os.path.join(chain_dir, 'backup'), exist_ok=True)
        shutil.move(dst, os.path.join(chain_dir, 'backup', os.path.basename(dst)[:-5] + '_' + stamp() + '.docx'))
    shutil.copy2(path, dst)
    return dst


def new_report():
    return dict(unplaced=[], notes=[], warnings=[])


def print_report(rep, out=sys.stdout):
    for k, title in (('unplaced', 'Could not place or decide (reported, never applied blindly)'), ('notes', 'Notes')):
        if rep[k]:
            print('%s (%d):' % (title, len(rep[k])), file=out)
            for x in rep[k]:
                print('  - ' + x, file=out)
    w = sorted(set(rep['warnings']))
    if w:
        print('Warnings: ' + '; '.join(w), file=out)


def chain_author(a):
    return (a or '').startswith(L.AUTHOR_PREFIX + ' ')


def clean_review(path, chain_dir, quiet=False, snapshot=True):
    """snapshot the reviewed file into backup/, accept the author's own tracked changes, refuse open
    chain changes; returns (package, path of the cleaned snapshot)"""
    bdir = os.path.join(chain_dir, 'backup')
    stem = os.path.splitext(os.path.basename(path))[0]
    src = path
    if snapshot:
        os.makedirs(bdir, exist_ok=True)
        src = os.path.join(bdir, '%s_reviewed-snapshot_%s.docx' % (stem, stamp()))
        shutil.copyfile(path, src)
    pkg = L.Pkg(src)
    n_links = C.strip_link_comments(pkg)
    revs = [e for e in pkg.body.iter(q('ins'), q('del'), q('moveFrom'), q('moveTo'), q('rPrChange'), q('pPrChange'))
            if e.get(q('author')) is not None or L.ln(e) in ('rPrChange', 'pPrChange')]
    open_chain = [e for e in revs if chain_author(e.get(q('author')))]
    if open_chain:
        raise SystemExit('%s still holds %d open tracked changes of the chain. Accept or reject every one, save, '
                         'and run again.' % (os.path.basename(path), len(open_chain)))
    own = [e for e in revs if not chain_author(e.get(q('author')))]
    if own:
        authors = Counter(e.get(q('author')) for e in own)
        L.resolve(pkg.body)          # no chain change is open, so every remaining revision is the author's
        if not quiet:
            print('accepted %d tracked changes left by the author as their own: %s' % (len(own), dict(authors)))
    left = L.count_revisions(pkg.body)
    if left:
        raise SystemExit('%d tracked changes could not be resolved; open the file in Word and resolve them.' % left)
    clean = src
    if own or n_links:
        clean = (os.path.join(bdir, '%s_reviewed-clean_%s.docx' % (stem, stamp())) if snapshot
                 else src[:-5] + '_clean.docx')
        pkg.save(clean)
        pkg = L.Pkg(clean)
    return pkg, clean


def init(a_path, z_path, chain_dir, state='state', prefix='', overrides=None, keep_a_comments=False,
         quiet=False, frozen=True):
    sdir = sdir_of(chain_dir, state)
    if os.path.exists(os.path.join(sdir, 'decisions.json')):
        raise SystemExit('%s holds recorded decisions: a review is in progress. Not starting over.' % sdir)
    os.makedirs(sdir, exist_ok=True)
    ini = os.path.join(chain_dir, 'initial')
    os.makedirs(ini, exist_ok=True)
    if frozen:
        a_f, z_f = os.path.join(ini, 'A_start.docx'), os.path.join(ini, 'Z_frozen.docx')
        for src, dst in ((a_path, a_f), (z_path, z_f)):
            if os.path.abspath(src) != os.path.abspath(dst):
                if os.path.exists(dst):
                    os.makedirs(os.path.join(chain_dir, 'backup'), exist_ok=True)
                    shutil.move(dst, os.path.join(chain_dir, 'backup', os.path.basename(dst)[:-5] + '_' + stamp() + '.docx'))
                shutil.copyfile(src, dst)
        a_path, z_path = a_f, z_f
    if overrides and os.path.abspath(overrides) != os.path.abspath(os.path.join(chain_dir, 'overrides.json')):
        shutil.copyfile(overrides, os.path.join(chain_dir, 'overrides.json'))
    load_config(chain_dir)
    plan, _, _ = BP.build(a_path, z_path)
    C.jdump(plan, os.path.join(sdir, 'plan.json'))
    st = C.init_state(plan)
    st.update(a_path=os.path.abspath(a_path), z_path=os.path.abspath(z_path), prefix=prefix,
              judgements_path=os.path.abspath(os.path.join(chain_dir, 'provenance_judgements.json')))
    ctx = C.Ctx(plan, st, z_path)
    rep = new_report()
    base = L.Pkg(a_path)
    if not keep_a_comments:
        L.strip_comments(base)       # A's comments are stale review threads: not carried into the chain
    first = C.ORDER[0]
    out, ls = C.build_layer(ctx, base, C.initial_idents(plan), first, rep)
    path = os.path.join(chain_dir, prefix + C.NAMES[first] + '.docx')
    out.save(path)
    if state == 'state':
        keep_initial(path, chain_dir)
    C.jdump(ls, os.path.join(sdir, '%s.layer.json' % first))
    st['layers'][first] = dict(file=os.path.abspath(path), changes=len(ls['changes']))
    st['current'] = first
    C.jdump(st, os.path.join(sdir, 'chain_state.json'))
    if not quiet:
        print('plan: %d hunks, %d additions (%d replacing removed text), %d removals (%d superseded), %d moves'
              % (len(plan['hunks']), len(plan['adds']), len(plan['replaces']), len(plan['removes']),
                 len(plan['supersede']), len(plan['moves'])))
        print('built %s with %d tracked changes' % (path, len(ls['changes'])))
        print_report(rep)
    return path


def step(chain_dir, reviewed=None, state='state', quiet=False, snapshot=True):
    sdir = sdir_of(chain_dir, state)
    plan = C.jload(os.path.join(sdir, 'plan.json'))
    st = C.jload(os.path.join(sdir, 'chain_state.json'))
    if st.get('finished'):
        raise SystemExit('the chain is finished')
    load_config(chain_dir, st)
    cur = st['current']
    lstate = C.jload(os.path.join(sdir, '%s.layer.json' % cur))
    reviewed = reviewed or st['layers'][cur]['file']
    pkg, clean = clean_review(reviewed, chain_dir, quiet=quiet, snapshot=snapshot)
    ctx = C.Ctx(plan, st, st['z_path'])
    if ctx.plan_migrated:
        C.jdump(plan, os.path.join(sdir, 'plan.json'))
    rep = new_report()
    idents, decisions = C.read_review(ctx, pkg, lstate, rep)
    ledger_p = os.path.join(sdir, 'decisions.json')
    ledger = C.jload(ledger_p) if os.path.exists(ledger_p) else []
    ledger = [d for d in ledger if d['layer'] != cur] + decisions
    C.jdump(ledger, ledger_p)
    st['layers'][cur]['reviewed'] = os.path.abspath(clean)
    cnt = Counter(d['decision'] for d in decisions)
    if not quiet:
        print('%s: %d changes read: %s' % (C.NAMES[cur], len(decisions), dict(cnt)))
        for d in decisions:
            if d['decision'] != 'accepted':
                print('  %s %s: %s' % (d['decision'], d['change_id'], d['text']))
    nxt = None
    if cur != C.ORDER[-1]:
        nxt = C.ORDER[C.ORDER.index(cur) + 1]
        out, ls2 = C.build_layer(ctx, pkg, idents, nxt, rep)
        path = os.path.join(chain_dir, st.get('prefix', '') + C.NAMES[nxt] + '.docx')
        if os.path.exists(path):
            os.makedirs(os.path.join(chain_dir, 'backup'), exist_ok=True)
            shutil.move(path, os.path.join(chain_dir, 'backup', os.path.basename(path)[:-5] + '_' + stamp() + '.docx'))
        out.save(path)
        if state == 'state':
            keep_initial(path, chain_dir)
        C.jdump(ls2, os.path.join(sdir, '%s.layer.json' % nxt))
        st['layers'][nxt] = dict(file=os.path.abspath(path), changes=len(ls2['changes']))
        st['current'] = nxt
        if not quiet:
            print('built %s with %d tracked changes' % (path, len(ls2['changes'])))
            if not ls2['changes']:
                print('  (no change of this type is left; save it unchanged and run next again)')
    else:
        st['finished'] = True
        if not quiet:
            print('Chain finished. The final text is Z minus the rejected changes plus the author\'s hand edits.')
            fu = os.path.join(chain_dir, 'FOLLOW-UPS.md')
            if os.path.exists(fu):
                print()
                print(open(fu, encoding='utf8').read())
    C.jdump(st, os.path.join(sdir, 'chain_state.json'))
    if not quiet:
        print_report(rep)
    return nxt, rep, decisions


def rebuild(chain_dir, tag='', state='state'):
    sdir = sdir_of(chain_dir, state)
    st = C.jload(os.path.join(sdir, 'chain_state.json'))
    load_config(chain_dir, st)
    cur = st['current']
    if C.ORDER.index(cur) == 0:
        raise SystemExit('the first layer is rebuilt with init')
    prev = C.ORDER[C.ORDER.index(cur) - 1]
    doc = st['layers'][cur]['file']
    ini = os.path.join(chain_dir, 'initial', os.path.splitext(os.path.basename(doc))[0] + '_generated.docx')
    if not (os.path.exists(doc) and os.path.exists(ini) and filecmp.cmp(doc, ini, shallow=False)):
        raise SystemExit('%s differs from its initial copy: the review has started, not rebuilding.' % doc)
    reviewed = st['layers'][prev].get('reviewed')
    if not reviewed or not os.path.exists(reviewed):
        raise SystemExit('no reviewed file recorded for %s' % C.NAMES[prev])
    s = stamp()
    bdir = os.path.join(chain_dir, 'backup')
    sb = os.path.join(bdir, 'state_%s' % s)
    os.makedirs(sb, exist_ok=True)
    suf = ('_' + tag) if tag else ''
    name = os.path.splitext(os.path.basename(doc))[0]
    shutil.move(doc, os.path.join(bdir, '%s_%s%s.docx' % (name, s, suf)))
    shutil.move(ini, os.path.join(bdir, '%s_generated_%s%s.docx' % (name, s, suf)))
    for f in os.listdir(sdir):
        if f.endswith('.json'):
            shutil.copy2(os.path.join(sdir, f), os.path.join(sb, f))
    plan = C.jload(os.path.join(sdir, 'plan.json'))
    layer_of = {h['id']: h['layer'] for h in plan['hunks']}
    for hid, h in st['hunks'].items():
        if h['st'] in ('proposed', 'unplaced', 'blocked') and (layer_of.get(hid) == cur or (h.get('late') and cur == C.RESID)):
            h['st'] = 'pending'
    for kind in ('adds', 'moves', 'removes'):
        for k, v in st[kind].items():
            if v == 'proposed':
                st[kind][k] = 'pending'
    for rid in [r for r, v in st.get('rules', {}).items() if v['st'] == 'proposed']:
        del st['rules'][rid]
    st['layers'].pop(cur, None)
    st['current'] = prev
    ctx = C.Ctx(plan, st, st['z_path'])
    if ctx.plan_migrated:
        C.jdump(plan, os.path.join(sdir, 'plan.json'))
    rep = new_report()
    pkg = L.Pkg(reviewed)
    idents, _ = C.match_units(pkg, C.jload(os.path.join(sdir, '%s.layer.json' % prev)), rep)
    rep.pop('_fuzzy', None)
    out, ls = C.build_layer(ctx, pkg, idents, cur, rep)
    out.save(doc)
    keep_initial(doc, chain_dir)
    C.jdump(ls, os.path.join(sdir, '%s.layer.json' % cur))
    st['layers'][cur] = dict(file=os.path.abspath(doc), changes=len(ls['changes']))
    st['current'] = cur
    C.jdump(st, os.path.join(sdir, 'chain_state.json'))
    print('rebuilt %s with %d tracked changes; old files in backup/ (%s)' % (doc, len(ls['changes']), s))
    print_report(rep)


def removals(chain_dir, state='state'):
    """print every planned removal with its similarity candidates and lost numbers, as JSON, for a
    meaning-level judgement per removal (is this content now expressed elsewhere, where, what is lost?).
    The verdicts go to <chain>/provenance_judgements.json; run rebuild to refresh the waiting layer."""
    import json
    sdir = sdir_of(chain_dir, state)
    plan = C.jload(os.path.join(sdir, 'plan.json'))
    Z = {x['id']: x for x in plan['Z']}
    out = []
    for x in plan['A']:
        if x['id'] not in plan['removes'] or not x['text'].strip():
            continue
        sup = plan.get('supersede', {}).get(x['id'])
        cand = ([sup['z']] + sup.get('also', [])) if sup else []
        out.append(dict(a=x['id'], section=x.get('sec'), text=L.display(x['text']),
                        similarity_verdict=sup['verdict'] if sup else 'dropped',
                        candidates=[dict(z=z, section=Z[z].get('sec'), text=L.display(Z[z]['text'])) for z in cand],
                        lost_numbers=C.lost_numbers(x['text'], [Z[z]['text'] for z in cand])))
    print(json.dumps(out, indent=1, ensure_ascii=False))


def status(chain_dir, state='state'):
    sdir = sdir_of(chain_dir, state)
    st = C.jload(os.path.join(sdir, 'chain_state.json'))
    print('current layer: %s%s' % (C.NAMES[st['current']], ' (finished)' if st.get('finished') else ''))
    led = os.path.join(sdir, 'decisions.json')
    if os.path.exists(led):
        for lay, c in sorted(Counter((d['layer'], d['decision']) for d in C.jload(led)).items()):
            print('  %s %s: %d' % (lay[0], lay[1], c))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['init', 'next', 'rebuild', 'status', 'removals'])
    ap.add_argument('reviewed', nargs='?')
    ap.add_argument('--chain', required=True, help='the chain folder')
    ap.add_argument('--a'); ap.add_argument('--z')
    ap.add_argument('--overrides', help='optional overrides JSON (copied into the chain folder)')
    ap.add_argument('--keep-a-comments', action='store_true', help="carry A's comments into the chain")
    ap.add_argument('--tag', default='', help='rebuild: tag added to the backup names')
    ar = ap.parse_args()
    if ar.command == 'init':
        if not (ar.a and ar.z):
            ap.error('init needs --a and --z')
        init(ar.a, ar.z, ar.chain, overrides=ar.overrides, keep_a_comments=ar.keep_a_comments)
    elif ar.command == 'next':
        step(ar.chain, ar.reviewed)
    elif ar.command == 'rebuild':
        rebuild(ar.chain, ar.tag)
    elif ar.command == 'removals':
        removals(ar.chain)
    else:
        status(ar.chain)
