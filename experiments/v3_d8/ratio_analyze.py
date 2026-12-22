"""usage: ratio_analyze.py DIR_with_results.jsonl DEFAULT_results.jsonl OUT.md [title]  -- paired width ratio arm/default per (set,k,seed)."""
import json, sys, random, statistics as st, collections
arm = [json.loads(l) for l in open(sys.argv[1])]
dflt = {(r['set'], r['k'], r['seed']): r['width'] for r in map(json.loads, open(sys.argv[2]))}
rng = random.Random(1)
def boot(x, B=10000):
    ms = sorted(st.median(rng.choices(x, k=len(x))) for _ in range(B)); return ms[int(.025 * B)], ms[int(.975 * B)]
L = ['| set | k | seed | default w/kit | arm w/kit | ratio | viol | min gap |', '|---|---|---|---|---|---|---|---|']
R = collections.defaultdict(list)
for r in sorted(arm, key=lambda r: (r['set'], r['k'], r['seed'])):
    key = (r['set'], r['k'], r['seed'])
    if key not in dflt: continue
    q = r['width'] / dflt[key]; R[r['k']].append(q); R['all'].append(q)
    L.append(f"| {r['set']} | {r['k']} | {r['seed']} | {dflt[key]/r['k']:.1f} | {r['width']/r['k']:.1f} | {q:.4f} | {r['n_viol']} | {r['min_gap']:.3f} |")
L.append('')
for k in ['all'] + sorted(x for x in R if x != 'all'):
    x = R[k]
    if not x: continue
    lo, hi = boot(x) if len(x) > 1 else (x[0], x[0])
    m = st.median(x)
    L.append(f"{'k=' + str(k) if k != 'all' else 'all'}: n={len(x)}, median ratio {m:.4f} (95% CI {lo:.4f}..{hi:.4f}), mean {st.mean(x):.4f}, narrower in {sum(v < 1 for v in x)}/{len(x)}; "
             + ('GO' if m <= 0.98 else 'KILL' if m >= 0.995 else 'inconclusive'))
L.append(f"invalid layouts: {sum(r['n_viol'] > 0 or not r.get('counts_ok', True) for r in arm)} of {len(arm)}")
open(sys.argv[3], 'w').write('\n'.join(L)); print('\n'.join(L))
