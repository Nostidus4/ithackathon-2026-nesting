import sys, json, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/experiments/v3_d30')
from d30run import *
import chainlib
O = R + '/results/bench/v3_d30'
sid, tag, start, xc, k = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5])
arms = [float(a) for a in sys.argv[6].split(',')]   # delta values; negative = relax
margins = ['1e-4', '5e-4', '1e-3'] if len(sys.argv) < 8 else chainlib.MARGINS
inst = Inst(sid, start); items = inst.items; X = extent_of(items)
instp = f'{R}/data/official_repo/train/set_{sid}.json'
def nbr_pairs(its):
    P = [Polygon(i['V']) for i in its]; t = STRtree(P); q, r = t.query(P, predicate='dwithin', distance=3.0)
    return {(int(a), int(b)) for a, b in zip(q, r) if a < b}
nb0 = nbr_pairs(items)
for d in arms:
    rng = random.Random(3)
    rec_out = dict(tag=tag, xc=xc, k=k, delta=d, X0=X)
    # control (i): relax / shrink by d via rigid shift of the right part, no discrete step
    grp, right = make_group_slab(inst, items, xc, k)
    if d < 0:
        ctl = [dict(it, V=it['V'] + np.array([-d, 0.0]), cx=it['cx'] - d) if i in right else it for i, it in enumerate(items)]
        cp = f'{O}/runs/diag_{tag}_ctl_{d}.json'; write_layout(ctl, cp)
        best, e, secs, _ = chainlib.chain(instp, cp, f'{O}/runs/diag_{tag}_ctl_{d}_ch', margins=margins, log=print)
        rec_out['ctl_relax_chain_extent'] = e
    new, rec = d30_step(inst, items, X, xc, k, d, rng, 25, 2, print, nfar=2)
    rec_out.update(status=rec['status'], rounds=[x[0] for x in rec.get('rounds', [])], gsize=rec.get('gsize'), ncand=rec.get('ncand'))
    if new is not None:
        fp = f'{O}/runs/diag_{tag}_d30_{d}.json'; write_layout(new, fp)
        v = chainlib.validate(instp, fp); codes = set((v.get('codes') or {}).keys())
        rec_out['valid_pre'] = bool(codes <= {'OUT_OF_SHEET'} and (v.get('min_gap') or 0) >= 1.0); rec_out['min_gap'] = v.get('min_gap')
        g = rec['grp']
        changed = sum(1 for i in g if np.hypot(new[i]['cx'] - items[i]['cx'], new[i]['cy'] - items[i]['cy']) > 2.0 or abs((new[i]['th'] - items[i]['th'] + math.pi) % (2 * math.pi) - math.pi) > math.radians(1))
        nb1 = nbr_pairs(new)
        rec_out['pieces_changed'] = changed; rec_out['nbr_removed'] = len(nb0 - nb1); rec_out['nbr_added'] = len(nb1 - nb0)
        rec_out['extent_pre_chain'] = extent_of(new)
        best, e, secs, _ = chainlib.chain(instp, fp, f'{O}/runs/diag_{tag}_d30_{d}_ch', margins=margins, log=print)
        rec_out['d30_chain_extent'] = e
        v = chainlib.validate(instp, best); codes = set((v.get('codes') or {}).keys())
        rec_out['valid_final'] = bool(codes <= {'OUT_OF_SHEET'} and (v.get('min_gap') or 0) >= 1.0)
    print('DIAG', json.dumps(rec_out, default=str), flush=True)
