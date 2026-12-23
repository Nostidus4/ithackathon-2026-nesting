import json, os, math, random, statistics as st, sys
import numpy as np
from shapely.geometry import Polygon
R = 'results/bench/v3_d8/e2'
ARM = sys.argv[1] if len(sys.argv) > 1 else 'pairs'
TR = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
def rd(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
seeded = {(r['set'], r['k'], r['seed']): r for r in rd(f'{R}/seeded_{ARM}/results.jsonl')}
default = {(r['set'], r['k'], r['seed']): r for r in rd(f'{R}/default/results.jsonl')}
keys = sorted(set(seeded) & set(default))
def boot(x, B=10000, rng=random.Random(1)):
    ms = sorted(st.median(rng.choices(x, k=len(x))) for _ in range(B))
    return ms[int(0.025 * B)], ms[int(0.975 * B)]

def pair_metric(inst, rows, meta):
    """fraction of large-type pieces whose nearest same-type neighbour is at relative rotation 180+-2 deg (a) and, in
    addition, whose centroid offset in the piece's own frame is within 5 mm of the lattice pair offset t (b)."""
    tot = a = b = 0
    for ts, m in meta['types'].items():
        ti = int(ts); t = np.array(m['t'])
        P = [(r[2], r[3], r[4]) for r in rows if r[1] == ti]
        for i, (th, x, y) in enumerate(P):
            if len(P) < 2: continue
            d = [(math.hypot(x2 - x, y2 - y), j) for j, (_, x2, y2) in enumerate(P) if j != i]
            _, j = min(d)
            th2, x2, y2 = P[j]
            rel = math.degrees(th2 - th) % 360
            tot += 1
            if abs(rel - 180) <= 2:
                a += 1
                c, s = math.cos(-th), math.sin(-th)
                off = np.array([c * (x2 - x) - s * (y2 - y), s * (x2 - x) + c * (y2 - y)])
                if np.hypot(*(off - t)) <= 5: b += 1
    return tot, a, b

def render(path, setname, rows, title, large):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MP
    inst = json.load(open(f'{TR}/{setname}.json'))
    fig, ax = plt.subplots(figsize=(14, 5))
    cm = plt.get_cmap('tab20')
    W = 0
    for _, ti, th, tx, ty in rows:
        v = np.array(inst['pieces'][ti]['vertices'], float); g = np.array(Polygon(v).centroid.coords[0])
        R_ = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
        w = (v - g) @ R_.T + [tx, ty]; W = max(W, w[:, 0].max())
        ax.add_patch(MP(w, closed=True, fc=cm(ti % 20) if ti in large else '0.8', ec='k', lw=0.3))
    ax.set_xlim(0, W + 10); ax.set_ylim(0, 1500); ax.set_aspect('equal'); ax.set_title(title, fontsize=9)
    fig.savefig(path, dpi=110, bbox_inches='tight'); plt.close(fig)

L = ['| set | k | seed | default w/kit | seeded w/kit | ratio seeded/default |', '|---|---|---|---|---|---|']
rat = {2: [], 4: []}; allr = []; pm = {'seeded': [0, 0, 0], 'default': [0, 0, 0]}
for key in keys:
    s, k, sd = key
    ws, wd = seeded[key]['width'], default[key]['width']
    r = ws / wd; rat[k].append(r); allr.append(r)
    L.append(f"| {s} | {k} | {sd} | {wd/k:.1f} | {ws/k:.1f} | {r:.4f} |")
    kk = f"{s}_k{k}_T{seeded[key]['T']}_s{sd}"
    mp = f'{R}/starts_{ARM}/{kk}.meta.json'
    if os.path.exists(mp):
        meta = json.load(open(mp)); inst = json.load(open(f'{TR}/{s}.json'))
        for arm, fn in (('seeded', f'{R}/seeded_{ARM}/blocks/{kk}_lat.json'), ('default', f'{R}/default/blocks/{kk}.json')):
            if os.path.exists(fn):
                tot, a, b = pair_metric(inst, json.load(open(fn)), meta)
                for q, v in enumerate((tot, a, b)): pm[arm][q] += v
L.append('')
def summ(name, x):
    if not x: return f'{name}: n=0'
    lo, hi = boot(x) if len(x) > 1 else (x[0], x[0])
    return f'{name}: n={len(x)}, median ratio {st.median(x):.4f} (95% bootstrap CI {lo:.4f}..{hi:.4f}), mean {st.mean(x):.4f}, seeded narrower in {sum(v<1 for v in x)}/{len(x)}'
L += [summ('all', allr), summ('k=2', rat[2]), summ('k=4', rat[4])]
if allr:
    m = st.median(allr); L.append(f"decision: median ratio {m:.4f} -> " + ('GO (<=0.98)' if m <= 0.98 else 'KILL (>=0.995)' if m >= 0.995 else 'inconclusive (0.98..0.995)'))
for arm in pm:
    t, a, b = pm[arm]
    if t: L.append(f"pair retention [{arm}] over final layouts: large-type pieces {t}; nearest same-type neighbour at rel. rot 180+-2: {a/t:.3f}; and offset within 5 mm of lattice pair offset: {b/t:.3f}")
txt = '\n'.join(L); open(f'{R}/table_{ARM}.md', 'w').write(txt); print(txt)
# renders: first key of set_000278 k=2 (or first available)
pick = [k_ for k_ in keys if k_[1] == 2 and k_[2] == 0] or keys
if pick:
    s, k, sd = pick[0]; kk = f"{s}_k{k}_T{seeded[(s,k,sd)]['T']}_s{sd}"
    meta = json.load(open(f'{R}/starts_{ARM}/{kk}.meta.json')); large = set(meta['large_types'])
    os.makedirs('results/bench/v3_d8', exist_ok=True)
    for arm, fn in (('seeded', f'{R}/seeded_{ARM}/blocks/{kk}_lat.json'), ('default', f'{R}/default/blocks/{kk}.json')):
        rows = json.load(open(fn)); w = (seeded if arm == 'seeded' else default)[(s, k, sd)]['width']
        render(f'results/bench/v3_d8/{s}_k{k}_s{sd}_{ARM}_{arm}.png', s, rows, f'{s} k={k} seed {sd} {arm}: width {w:.1f} mm ({w/k:.1f}/kit)', large)
