"""End-to-end self-test on synthetic A and Z documents (needs python-docx and Pillow).

    python selftest.py <empty work folder> [--word]

Builds a synthetic A.docx and Z.docx covering every change type (copy-edits, wording, a rewrite, a
replacement, a genuinely new paragraph, moves, a heading rename, a dropped paragraph, a citation
turned superscript, a figure, a table, comments in A and Z, a caption-label override and a
caption-key rule), then runs:
  1. accept-all chain: final == Z with overrides; reject-all of every layer == previous reviewed text
  2. five rejections spread over the layers: final == expected text computed from the plan alone,
     and no rejected change is proposed again
  3. a partial acceptance, a hand edit overlapping a later change (dropped and reported, hand edit
     kept), and a tracked change left by the author under their own name (accepted as theirs)
  4. provenance link comments: the replacement names where the content went and where it came from,
     the dropped paragraph says so, a meaning-level judgement file overrides the similarity verdict,
     and the links never change accept-all or reject-all (checks 1 to 3 run with them present)
  5. with --word: every generated layer opened in a hidden, separate Word instance, and Word's own
     accept-all and reject-all text compared with the engine's
Exit status 0 when every check passes.
"""
import json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

T = dict(
    title='Synthetic survey samples',
    intro1='Synthetic samples are used to test survey weighting, and they must match the real marginal distributions (see Figure 1).',
    intro2='We measure how closely generated samples follow the census margins of one region.',
    new_intro='This study asks whether the sampling design matters more than the sample size.',
    meth1='The reference sample holds ten thousand individuals drawn from a public census extract.',
    meth2_a='The model generated ten thousand individuals per design. Each individual had twelve attributes. Generation used a fixed random seed for every run.',
    meth2_z='Each individual had twelve attributes. The model produced ten thousand individuals per design and run, with one fixed seed.',
    meth3_a='We compared the generated sample against the reference using the total variation distance for each attribute separately, and we averaged the distances.',
    meth3_z='Averaged distances: separately for every attribute, generated distributions were compared to the reference by one minus their total variation.',
    data='Data and code are available from the public repository of the study.',
    res1_a='The best design reached a mean similarity of 0.74 across all attributes.',
    res1_z='The best design reached a mean similarity of 0.74 over all twelve attributes.',
    cap_a='Fig. 1. Distribution of ages in the generated and reference samples. LLM, large language model.',
    cap_z='Fig. 1 | Distribution of ages by TV similarity in the generated and reference samples. LLM, large language model.',
    disc1_a='Sampling design matters more than sample size in this benchmark [2].',
    disc1_z='Sampling design matters more than sample size in this benchmark',
    lim='A single country limits how far these findings generalise to other populations and registers.',
)
OVERRIDES = {
    "author_prefix": "Review chain",
    "z_text_rules": [{"name": "caption_label_period",
                      "pattern": "^((?:Fig\\.|Figure|Table)\\s*\\d+[A-Za-z]?)\\s*\\|",
                      "replace": "\\1."}],
    "caption_keys": {"label": "^(?:Fig\\.|Figure)\\s*(\\d+)\\.",
                     "expansions": {"LLM": "large language model", "TV": "total variation"},
                     "plural": {"LLM": "large language models"},
                     "artwork": {"1": ["LLM"]}},
    "replacement": {"enabled": True, "sentence_reuse": 0.3, "word_containment": 0.6},
}


def make_docs(work):
    from docx import Document
    from docx.shared import Inches
    from PIL import Image
    png = os.path.join(work, 'fig.png')
    Image.new('RGB', (40, 30), (40, 90, 160)).save(png)

    def head(d, t):
        d.add_paragraph().add_run(t).bold = True

    def table(d):
        tb = d.add_table(rows=2, cols=2)
        for i, row in enumerate([('Attribute', 'Similarity'), ('Age', '0.90')]):
            for j, v in enumerate(row):
                tb.cell(i, j).text = v

    a = Document()
    head(a, T['title']); head(a, 'Introduction')
    a.add_paragraph(T['intro1']); p = a.add_paragraph(T['intro2'])
    a.add_comment(p.runs, text='Old review thread from an earlier round.', author='Earlier reviewer', initials='ER')
    head(a, 'Methods'); a.add_paragraph(T['meth1']); a.add_paragraph(T['meth2_a']); a.add_paragraph(T['meth3_a'])
    table(a)
    head(a, 'Results'); a.add_paragraph(T['res1_a']); a.add_paragraph().add_run().add_picture(png, width=Inches(1))
    a.add_paragraph(T['cap_a'])
    head(a, 'Limitations'); a.add_paragraph(T['lim'])
    head(a, 'Discussion'); a.add_paragraph(T['disc1_a'])
    a.add_paragraph(T['data'])
    a.save(os.path.join(work, 'A.docx'))

    z = Document()
    head(z, T['title']); head(z, 'Introduction')
    z.add_paragraph(T['intro1'].replace('models, and', 'models and').replace('Figure 1', 'Fig. 1'))
    z.add_paragraph(T['intro2'].replace('how closely', 'how well'))
    z.add_paragraph(T['new_intro'])
    head(z, 'Results'); z.add_paragraph(T['res1_z']); z.add_paragraph().add_run().add_picture(png, width=Inches(1))
    z.add_paragraph(T['cap_z'])
    head(z, 'Discussion'); p = z.add_paragraph(T['disc1_z']); r = p.add_run('2'); r.font.superscript = True
    p.add_run('.')
    z.add_comment(p.runs[0], text='Please check this claim against the tests.', author='Co-author', initials='CA')
    head(z, 'Methods and data'); z.add_paragraph(T['meth1']); z.add_paragraph(T['meth2_z']); z.add_paragraph(T['meth3_z'])
    table(z)
    z.add_paragraph(T['data'])
    z.save(os.path.join(work, 'Z.docx'))
    with open(os.path.join(work, 'overrides.json'), 'w', encoding='utf-8') as f:
        json.dump(OVERRIDES, f, indent=1)
    return os.path.join(work, 'A.docx'), os.path.join(work, 'Z.docx'), os.path.join(work, 'overrides.json')


def expected_final(chain_dir, chosen, hand_units=()):
    """Z minus every rejected change, computed from the plan only (no layer files)"""
    import chain as C
    import chainlib as L
    import overrides as OV
    sdir = os.path.join(chain_dir, 'state')
    plan = C.jload(os.path.join(sdir, 'plan.json'))
    H = {h['id']: h for h in plan['hunks']}
    Zi = {x['id']: x for x in plan['Z']}
    Ai = {x['id']: x for x in plan['A']}
    zt = {z: list(x['slots']) for z, x in Zi.items()}
    rej = [c for lay in chosen for c in chosen[lay]['reject']]
    part = [c for lay in chosen for c in chosen[lay]['partial']]
    rev = {}
    for c in rej:
        if c['type'] == 'hunk':
            h = H[c['ref']]
            rev.setdefault((h['z'], h['slot']), []).append((h['z0'], h['z1'], h['old']))
    for c in part:
        if c['type'] == 'hunk':
            h = H[c['ref']]
            rev.setdefault((h['z'], h['slot']), []).append((h['z0'], h['z1'], ''))
    for (z, s), lst in rev.items():
        t = zt[z][s]
        for z0, z1, old in sorted(lst, reverse=True):
            t = t[:z0] + old + t[z1:]
        zt[z][s] = t
    dropped = set(c['ref'] for c in rej if c['type'] in ('add', 'replace'))
    extra = [Ai[c['ref']]['text'] for c in rej if c['type'] == 'remove']
    for c in rej:
        if c['type'] == 'replace':
            extra += [Ai[k.split('|')[0]]['text'] for k in c['removes']]
    moved_back = set(c['ref'] for c in rej if c['type'] == 'move')
    exp = [(z, OV.caption_target('\n'.join(zt[z]))) for z in sorted(Zi, key=lambda z: Zi[z]['idx']) if z not in dropped]
    return exp, extra, moved_back


def compare_final(final_path, exp, extra, moved_back, skip_units=()):
    import chainlib as L
    from difflib import SequenceMatcher
    fp = L.Pkg(final_path)
    fin = [L.unit_text(e, fp) for e in L.body_units(fp.body)]
    f2 = [t for t in fin if not any(s in t for s in skip_units)]
    missing = []
    for t in extra:
        if t in f2:
            f2.remove(t)
        else:
            missing.append(t[:60])
    for z, t in exp:
        if z in moved_back and t in f2:
            f2.remove(t)
    e2 = [t for z, t in exp if z not in moved_back and not any(s in t for s in skip_units)]
    mism = [dict(final=[L.display(x)[:90] for x in f2[i1:i2]], expected=[L.display(x)[:90] for x in e2[j1:j2]])
            for tag, i1, i2, j1, j2 in SequenceMatcher(None, f2, e2, autojunk=False).get_opcodes() if tag != 'equal']
    return dict(equal=not mism and not missing, mismatches=mism, rejected_removals_missing=missing)


def reproposed(chain_dir, chosen):
    import chain as C
    refs = {}
    for lay in chosen:
        for c in chosen[lay]['reject']:
            refs[c['ref']] = lay
    out = []
    for lay in C.ORDER:
        p = os.path.join(chain_dir, 'state', '%s.layer.json' % lay)
        if os.path.exists(p):
            for c in C.jload(p)['changes']:
                if c['ref'] in refs and C.ORDER.index(lay) > C.ORDER.index(refs[c['ref']]):
                    out.append((lay, c['cid']))
    return out


def main(work, word=False):
    import simulate as SM, verify as V, chain as C, chainlib as L
    from chainlib import q
    os.makedirs(work, exist_ok=True)
    a, z, ov = make_docs(work)
    ok = True
    results = {}

    # 1. accept everything
    d1 = os.path.join(work, 'run_accept_all')
    docs, chosen = SM.run_chain(d1, a, z, overrides=ov)
    v = V.check_chain(d1, docs=docs)
    plan = C.jload(os.path.join(d1, 'state', 'plan.json'))
    links = {k: V.link_comments(L.Pkg(docs[k])) for k in C.ORDER}
    r1 = dict(links={k: x for k, x in links.items() if x}, changes={k: v[k]['changes'] for k in C.ORDER}, kinds={k: v[k]['kinds'] for k in C.ORDER},
              reject_equals_base={k: v[k]['reject_equals_base'] for k in C.ORDER},
              bad_kinds={k: v[k]['bad_kinds'] for k in C.ORDER if v[k]['bad_kinds']},
              foreign_hunks={k: v[k]['foreign_hunks'] for k in C.ORDER if v[k]['foreign_hunks']},
              comments={k: v[k]['comments'] for k in C.ORDER}, final_vs_Z=v['final_vs_Z'], drawings=v['drawings'],
              drawings_accept_last=v[C.ORDER[-1]]['drawings_accept'],
              supersede=plan['supersede'], replaces=plan['replaces'])
    r1['pass'] = (v['final_vs_Z']['equal'] and all(r1['reject_equals_base'].values()) and not r1['bad_kinds']
                  and not r1['foreign_hunks'] and r1['drawings_accept_last'] == v['drawings']['Z']
                  and not any(a_ for k in C.ORDER[:-1] for a_ in v[k]['comment_authors'] if not a_.endswith(' links'))
                  and 'Co-author' in v[C.ORDER[-1]]['comment_authors']
                  and any(t.startswith(('Content now in', 'Partly carried to')) for t in links[C.REPL])
                  and any(t.startswith('Takes over content from') for t in links[C.REPL])
                  and any(t.startswith('Dropped, no replacement') for t in links[C.REMOVE])
                  and len(plan['replaces']) == 1 and any(s['kind'] == 'new' for s in plan['supersede'].values()))
    results['accept_all'] = r1; ok &= r1['pass']

    # 2. five rejections spread over the layers
    rnd = random.Random(5)
    budget = [5]

    def pick(layer, ls):
        cands = [c for c in ls['changes'] if c['type'] in ('hunk', 'add', 'remove', 'move', 'replace')]
        if not cands or budget[0] == 0:
            return []
        k = 2 if layer in (C.ORDER[0], C.ORDER[1]) else 1
        r = rnd.sample(cands, min(k, len(cands), budget[0]))
        budget[0] -= len(r)
        return [c['cid'] for c in r]
    d2 = os.path.join(work, 'run_5_rejections')
    docs2, chosen2 = SM.run_chain(d2, a, z, overrides=ov, rejects=pick)
    exp, extra, mb = expected_final(d2, chosen2)
    cmp2 = compare_final(docs2['final'], exp, extra, mb)
    rp = reproposed(d2, chosen2)
    led = C.jload(os.path.join(d2, 'state', 'decisions.json'))
    nrej = sum(len(chosen2[l]['reject']) for l in chosen2)
    r2 = dict(rejected=[(l, c['cid']) for l in chosen2 for c in chosen2[l]['reject']], final=cmp2, reproposed=rp,
              ledger_rejected=sum(1 for d in led if d['decision'] == 'rejected'))
    r2['pass'] = cmp2['equal'] and not rp and nrej == 5 and r2['ledger_rejected'] == 5
    results['five_rejections'] = r2; ok &= r2['pass']

    # 3. partial acceptance, hand edit over a later change, and an own tracked change
    d3 = os.path.join(work, 'run_mixed')
    os.makedirs(d3, exist_ok=True)
    # a meaning-level verdict written after an LLM pass: the limitations paragraph is partly carried
    with open(os.path.join(d3, 'provenance_judgements.json'), 'w', encoding='utf-8') as f:
        json.dump({"A14": {"verdict": "partly", "z": "Z10", "lost": "the single-country caveat"}}, f)
    first_wording = {}

    def partial(layer, ls):
        if layer != C.ORDER[1]:
            return []
        c = next((c for c in ls['changes'] if c['type'] == 'hunk' and c['old'] and c['new']), None)
        first_wording['c'] = c
        return [c['cid']] if c else []

    def hand_edit(pkg):
        # the author renames a heading by hand where a later layer (structure) renames it too
        for t in pkg.body.iter(q('t')):
            if t.text == 'Methods':
                t.text = 'Methods used'

    def own_change(pkg):
        # the author's own tracked insertion, under their own name, left unaccepted
        from lxml import etree
        p = next(p for p in pkg.body.iter(q('p')) if 'census margins' in ''.join(x.text or '' for x in p.iter(q('t'))))
        ins = etree.SubElement(p, q('ins')); ins.set(q('id'), '99001'); ins.set(q('author'), 'The author')
        ins.set(q('date'), L.DATE)
        r = etree.SubElement(ins, q('r')); t = etree.SubElement(r, q('t')); t.text = ' Own addition.'
    docs3, chosen3 = SM.run_chain(d3, a, z, overrides=ov, partial=partial,
                                  edits={C.ORDER[0]: hand_edit, C.ORDER[2]: own_change})
    exp, extra, mb = expected_final(d3, chosen3)
    cmp3 = compare_final(docs3['final'], exp, extra, mb, skip_units=('Methods used', 'Methods and data', 'census margins'))
    fp = L.Pkg(docs3['final'])
    fin = [L.unit_text(e, fp) for e in L.body_units(fp.body)]
    unplaced = [x for l in chosen3 for x in chosen3[l]['report']['unplaced']]
    l3 = V.link_comments(L.Pkg(docs3[C.REMOVE]))
    r3 = dict(links_removals=l3, judgement_used=any('single-country caveat' in t for t in l3), final=cmp3, hand_edit_kept=any(t == 'Methods used' for t in fin),
              own_change_kept=any('Own addition.' in t for t in fin), unplaced_reported=unplaced,
              partial=first_wording['c']['cid'] if first_wording.get('c') else None)
    r3['pass'] = r3['judgement_used'] and cmp3['equal'] and r3['hand_edit_kept'] and r3['own_change_kept'] and len(unplaced) >= 1
    results['mixed'] = r3; ok &= r3['pass']

    # 4. Word
    if word:
        import word_open_check as W
        paths = [docs[k] for k in C.ORDER]
        wr = W.check(paths, compare=True)
        results['word'] = {os.path.basename(k): v for k, v in wr.items()}
        wpass = all(v.get('opened') and v.get('word_accept_equals_engine') and v.get('word_reject_equals_engine')
                    for v in wr.values())
        results['word_pass'] = wpass; ok &= wpass
    print(json.dumps(results, indent=1, ensure_ascii=False, default=str))
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], word='--word' in sys.argv))
