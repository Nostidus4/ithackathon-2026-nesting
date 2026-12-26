"""Analyse results/*.jsonl (issue #49): python experiments/noise_analyze.py [results_dir]   -> Markdown tables on stdout. Stdlib only."""
import json, glob, sys, statistics as st, math, collections as C
d = sys.argv[1] if len(sys.argv) > 1 else 'experiments/results'
R = [json.loads(l) for f in sorted(glob.glob(d + '/*.jsonl')) for l in open(f) if l.strip()]
PRE = [r for r in R if str(r.get('commit', '')).startswith('867d819') and r['dataset'] in ('228', 'Z80252', '44720', '232161')]
R = [r for r in R if r not in PRE]   # pre-merge dev runs duplicate seed 1 of the post-merge dev job: kept out of the statistics, compared at the end
key = lambda r: (r['mode'], json.dumps(r['limits'], sort_keys=True))
DEV = ['228', 'Z80252', '44720', '232161']
def pct(x): return f'{100*x:.2f}'
def sd(v): return st.stdev(v) if len(v) > 1 else float('nan')
free = [r for r in R if key(r) == ('free', '{}')]
print(f'Runs: {len(R)}, invalid: {sum(not r["valid"] for r in R)}, machine tags: {sorted({r["machine"] for r in R})}, cores: {sorted({r["cores"] for r in R})}, budgets: {sorted({r["budget"] for r in R})}\n')
# 1. per dataset (free, no limits)
print('### Free, no limits: per dataset (efficiency %, over seeds)\n\n| dataset | n seeds | mean | sd | min | max | valid |\n|---|---|---|---|---|---|---|')
by = C.defaultdict(list)
for r in free: by[r['dataset']].append(r)
for nm in sorted(by, key=lambda x: (x not in DEV, x)):
    v = [r['eff'] for r in by[nm]]
    print(f'| {nm}{" (dev)" if nm in DEV else ""} | {len(v)} | {pct(st.mean(v))} | {pct(sd(v))} | {pct(min(v))} | {pct(max(v))} | {all(r["valid"] for r in by[nm])} |')
sds = [sd([r['eff'] for r in by[nm]]) for nm in by if len(by[nm]) > 1]
rms = math.sqrt(st.mean(s*s for s in sds)) if sds else float('nan')
print(f'\nPooled per-dataset sd (RMS over datasets with >= 2 seeds): {pct(rms)} points\n')
# 2. pooled efficiency per seed
def pooled(rs, names):
    rs = [r for r in rs if r['dataset'] in names]; return sum(r['kit_area'] for r in rs) / sum(r['fabric_area'] for r in rs), len(rs)
allnames = sorted(by); seeds = sorted({r['seed'] for r in free})
print('### Pooled efficiency per seed (sum of kit area / sum of fabric area)\n\n| seed | dev (4) | all 10 |\n|---|---|---|')
pd, pa = {}, {}
for s in seeds:
    rs = [r for r in free if r['seed'] == s]
    dd, nd = pooled(rs, DEV); aa, na = pooled(rs, allnames)
    if nd == 4: pd[s] = dd
    if na == len(allnames) and na >= 10: pa[s] = aa
    print(f'| {s} | {pct(dd) if nd==4 else "-"} | {pct(aa) if na>=10 else "-"} ({na} datasets) |')
sdd, sda = sd(list(pd.values())), sd(list(pa.values()))
if not pa or len(pa) < 2:   # fewer than 2 complete seeds on all 10: propagate per-dataset sd (independent datasets), unmeasured ones get the RMS
    fab = {nm: st.mean(r['fabric_area'] for r in by[nm]) for nm in allnames}; tot = sum(fab.values())
    sig = {nm: (sd([r['eff'] for r in by[nm]]) if len(by[nm]) > 1 else rms) for nm in allnames}
    kit = {nm: st.mean(r['kit_area'] for r in by[nm]) for nm in allnames}; K = sum(kit.values())
    sda = math.sqrt(sum((kit[nm] / K * 0 + (fab[nm] / tot) * sig[nm]) ** 2 for nm in allnames))   # eff_i ~ weighted by fabric share
    print(f'(all 10: fewer than 2 complete seeds, sigma estimated by propagating per-dataset sd, unmeasured datasets assumed = RMS of the measured ones)\n')
print(f'\nsd of pooled efficiency between seeds: dev (n={len(pd)} seeds) {pct(sdd)} points, all 10 (n={len(pa)} seeds) {pct(sda)} points\n')
# 3. minimum detectable gain
print('### Smallest gain detectable with n seeds (percentage points of pooled efficiency)\n')
print('Model: gain = mean over n runs of new minus mean over n runs of old, runs independent, per-run sd = sigma above. '
      'MDE = (z_alpha + z_beta) * sigma * sqrt(2/n), one-sided alpha=5 %, power 80 % (z sum = 2.49). "2-sigma rule" = 2*sigma*sqrt(2/n). sigma from the few seeds measured, so itself uncertain.\n')
print('| n seeds | dev (sigma=%s) MDE | dev 2-sigma | all 10 (sigma=%s) MDE | all 10 2-sigma |\n|---|---|---|---|---|' % (pct(sdd), pct(sda)))
for n in (1, 3, 5):
    f = lambda s, z: pct(z * s * math.sqrt(2 / n))
    print(f'| {n} | {f(sdd,2.49)} | {f(sdd,2)} | {f(sda,2.49)} | {f(sda,2)} |')
print('\nSeeds needed (paired runs per arm) to detect +0.2 points: ' + '; '.join(f'{nm} MDE rule {math.ceil(2*(2.49*sg*100)**2/0.04)}, 2-sigma rule {math.ceil(2*(2*sg*100)**2/0.04)}' for nm, sg in (('dev', sdd), ('all 10', sda))))
# 4. other modes
print('\n### Other modes / limits (one seed each)\n\n| mode | limits | seed | dataset | eff % | markers | valid |\n|---|---|---|---|---|---|---|')
oth = [r for r in R if key(r) != ('free', '{}')]
for r in sorted(oth, key=lambda r: (key(r), r['seed'], r['dataset'])):
    print(f'| {r["mode"]} | {json.dumps(r["limits"])} | {r["seed"]} | {r["dataset"]} | {pct(r["eff"]) if "eff" in r else "-"} | {r.get("n_markers","-")} | {r["valid"]} |')
for k in sorted({key(r) for r in oth}):
    rs = [r for r in oth if key(r) == k and r['valid']]
    ref = [r for r in free if r['seed'] == 0 and r['dataset'] in {x['dataset'] for x in rs}]
    if rs: print(f'\nPooled {k}: {pct(pooled(rs, {r["dataset"] for r in rs})[0])} over {len(rs)} valid datasets; free seed 0 on the same datasets: {pct(pooled(ref, {r["dataset"] for r in ref})[0]) if ref else "-"}')
# 5. where fabric is lost
print('\n### Where the fabric is lost (free, no limits, all seeds; fabric = length*layers*W)\n')
M = []
for r in free:
    if not r['valid']: continue
    for m in r['markers']:
        fab = m['length'] * m['layers'] * r['width']; M.append(dict(ds=r['dataset'], fab=fab, lost=fab * (1 - m['eff']), n=m['n_sets'], layers=m['layers'], eff=m['eff'], L=m['length']))
tl = sum(m['lost'] for m in M); tf = sum(m['fab'] for m in M)
def table(title, keyf, order):
    print(f'**{title}**\n\n| group | markers | fabric share % | weighted eff % | share of lost fabric % |\n|---|---|---|---|---|')
    g = C.defaultdict(list)
    for m in M: g[keyf(m)].append(m)
    for k in sorted(g, key=order):
        v = g[k]; f = sum(x['fab'] for x in v); l = sum(x['lost'] for x in v)
        print(f'| {k} | {len(v)} | {pct(f/tf)} | {pct(1-l/f)} | {pct(l/tl)} |')
    print()
table('By number of sets in the marker', lambda m: str(m['n']) if m['n'] <= 4 else '5+', lambda k: (k == '5+', k))
lb = lambda m: '1' if m['layers'] == 1 else '2-4' if m['layers'] <= 4 else '5-9' if m['layers'] <= 9 else '10-29' if m['layers'] <= 29 else '30+'
table('By number of layers', lb, ['1', '2-4', '5-9', '10-29', '30+'].index)
table('By dataset', lambda m: m['ds'], lambda k: k)
# per-marker efficiency vs layers/sets correlation
xs = [m for m in M]
def corr(a, b):
    ma, mb = st.mean(a), st.mean(b); return sum((x-ma)*(y-mb) for x, y in zip(a, b)) / math.sqrt(sum((x-ma)**2 for x in a) * sum((y-mb)**2 for y in b))
if len(xs) > 3: print(f'Correlation of per-marker efficiency with number of sets: {corr([m["n"] for m in xs],[m["eff"] for m in xs]):.2f}, with log(layers): {corr([math.log(m["layers"]) for m in xs],[m["eff"] for m in xs]):.2f}, with length: {corr([m["L"] for m in xs],[m["eff"] for m in xs]):.2f} ({len(xs)} markers)')

if PRE:
    print('\n### Same seed (1), same dev datasets, before vs after merging origin/main (code check, not noise)\n\n| dataset | before (867d819) | after (3f78f17) |\n|---|---|---|')
    for p in sorted(PRE, key=lambda r: r['dataset']):
        q = [r for r in R if r['dataset'] == p['dataset'] and r['seed'] == 1 and key(r) == ('free', '{}') and str(r.get('commit', '')).startswith('3f78f17')]
        print(f"| {p['dataset']} | {pct(p['eff'])} | {pct(q[0]['eff']) if q else '-'} |")
