"""Paired block-level report. usage: report.py SCREEN_DIR [free_arm=free]. Reads <arm>/results.jsonl (blk batch).
width ratio = arm width / free width (same set, seed); tau = first trace time with sp_width <= 1.01 * free final sp_width (T if never)."""
import json, sys, os, statistics as st
dirs = sys.argv[1].split(','); ref = sys.argv[2] if len(sys.argv) > 2 else 'free'
import random, math
def load(arm):
    r = {}
    for d in dirs:
        if not os.path.exists(f'{d}/{arm}/results.jsonl'): continue
        for l in open(f'{d}/{arm}/results.jsonl'):
            j = json.loads(l); r[(j['set'], j['seed'])] = j
    return r
arms = sorted({a for d in dirs for a in os.listdir(d)})
R = {a: load(a) for a in arms}
R = {a: r for a, r in R.items() if r}
def boot(x, f, n=4000):
    rnd = random.Random(1); v = sorted(f([rnd.choice(x) for _ in x]) for _ in range(n)); return v[int(.025*n)], v[int(.975*n)]
F = R[ref]
print('arm pairs ratio_med [95% CI] gmean W/T/L(0.5%) tau_arm/tau_free_med hit_target')
for a, r in R.items():
    ratios, taus, tf, hit, w, t_, l = [], [], [], 0, 0, 0, 0
    for k, j in r.items():
        if k not in F: continue
        f = F[k]; q = j['width'] / f['width']; ratios.append(q)
        w += q < 0.995; l += q > 1.005; t_ += 0.995 <= q <= 1.005
        tgt = 1.01 * f['sp_width']; T = j['T']
        ta = next((t for t, x in j['trace'] if x <= tgt), None); tfree = next((t for t, x in f['trace'] if x <= tgt), T)
        hit += ta is not None; taus.append(ta if ta is not None else T); tf.append(tfree)
    if ratios:
        gm = lambda x: math.exp(st.mean(math.log(v) for v in x)); lo, hi = boot(ratios, st.median)
        print(a, len(ratios), round(st.median(ratios), 4), f'[{lo:.4f},{hi:.4f}]', round(gm(ratios), 4), f'{w}/{t_}/{l}', round(st.median(taus), 1), '/', round(st.median(tf), 1), f'{hit}/{len(ratios)}')
print('per set (median ratio over seeds):')
sets = sorted({k[0] for k in F})
print('set', *R.keys())
for s in sets:
    row = []
    for a, r in R.items():
        v = [r[k]['width'] / F[k]['width'] for k in r if k[0] == s and k in F]
        row.append(f'{st.mean(v):.4f}' if v else '-')
    print(s, *row)
