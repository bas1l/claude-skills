"""Simulated reviews: accept everything except the listed change ids (tests and provisional previews).

Run only in a throwaway folder, never in a chain folder where the author is reviewing.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chainlib as L
from chainlib import q
import chain as C


def review(layer_doc, out_path, lstate, reject_cids=(), partial_ins=(), edit=None):
    """resolve every chain change of the layer: rejected for reject_cids, insertion half rejected for
    partial_ins, accepted otherwise; edit(pkg) may then change the text by hand"""
    rej, half = set(), set()
    for c in lstate['changes']:
        if c['cid'] in reject_cids:
            rej |= set(c['wids'])
        if c['cid'] in partial_ins:
            half |= set(c['wids'])
    pkg = L.Pkg(layer_doc)
    L.resolve(pkg.body, lambda e: e.get(q('id')) not in rej and not (e.get(q('id')) in half and L.ln(e) == 'ins'))
    L.prune_comments(pkg)
    if edit:
        edit(pkg)
    pkg.save(out_path)
    return out_path


def run_chain(chain_dir, a_path, z_path, overrides=None, rejects=None, state='state', prefix='', quiet=True,
              partial=None, edits=None):
    """rejects / partial: {layer: [cid]} or callable(layer, lstate) -> [cid]; edits: {layer: fn(pkg)}"""
    import review_chain as RC
    sim_dir = os.path.join(chain_dir, state, 'simulated-reviews')
    os.makedirs(sim_dir, exist_ok=True)
    RC.init(a_path, z_path, chain_dir, state, prefix, overrides=overrides, quiet=quiet)
    docs, chosen = {}, {}
    while True:
        st = C.jload(os.path.join(chain_dir, state, 'chain_state.json'))
        cur = st['current']
        lstate = C.jload(os.path.join(chain_dir, state, '%s.layer.json' % cur))
        doc = st['layers'][cur]['file']
        docs[cur] = doc

        def pick(x):
            return x(cur, lstate) if callable(x) else (x or {}).get(cur, [])
        r, p = pick(rejects), pick(partial)
        chosen[cur] = dict(reject=[c for c in lstate['changes'] if c['cid'] in r],
                           partial=[c for c in lstate['changes'] if c['cid'] in p])
        rv = review(doc, os.path.join(sim_dir, '%s_reviewed.docx' % C.NAMES[cur]), lstate, r, p,
                    (edits or {}).get(cur))
        nxt, rep, dec = RC.step(chain_dir, rv, state, quiet=quiet, snapshot=False)
        chosen[cur]['report'] = rep
        if nxt is None:
            docs['final'] = rv
            return docs, chosen
