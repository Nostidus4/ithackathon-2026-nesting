import json, glob, sys, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
sys.path.insert(0, 'experiments/v3_d6')
from layout import strip_layout, check_layout
from shapely.geometry import Polygon
OUT = 'results/bench/v3_d6'
S = json.load(open(OUT + '/summary.json'))
tinfo = {t['name']: t for t in S['types']}
res = {}
for f in glob.glob(OUT + '/types/*.json'):
    r = json.load(open(f)); res[r['name']] = r
# choose: largest-share type of 3 sets, crescent-like (lowest convexity w/ share>=3%), bar (highest aspect), concave panel
def feat(r):
    P = Polygon(r['centered_vertices']); mr = P.minimum_rotated_rectangle
    x, y = mr.exterior.coords.xy; e = sorted([np.hypot(x[1]-x[0], y[1]-y[0]), np.hypot(x[2]-x[1], y[2]-y[1])])
    return P.area / P.convex_hull.area, e[1] / e[0], P.area / mr.area
F = {n: feat(r) for n, r in res.items()}
sets = sorted({r['set'] for r in res.values()})
pick = []
for s in sets[1:9:3]:
    c = [r for r in res.values() if r['set'] == s]
    pick.append(max(c, key=lambda r: r['share'])['name'])
big = [n for n in res if res[n]['share'] >= 0.03 and n not in pick]
pick.append(min(big, key=lambda n: F[n][0]))                    # crescent-like: lowest convexity
pick.append(max(big, key=lambda n: F[n][1] if F[n][0] > 0.95 else 0))   # bar: highest aspect, convex
mid = [n for n in big if n not in pick and 0.75 < F[n][0] < 0.92 and F[n][1] < 3]
pick.append(max(mid, key=lambda n: res[n]['share']) if mid else big[0])  # panel with concave curve
fig, axs = plt.subplots(2, 3, figsize=(15, 9))
for ax, n in zip(axs.ravel(), pick):
    r = res[n]; A = r['area']
    cands = [(l['strip']['600']['n'], k, l) for k in ('single', 'double') for l in r[k]]
    cnt, kind, lat = max(cands, key=lambda x: x[0])
    pcs = strip_layout(r, lat, 600)
    md, ins = check_layout(pcs, 600)
    for g in pcs:
        ax.add_patch(MP(np.array(g.exterior.coords), fc='#8fb8de' if kind == 'single' else '#e8a27c', ec='k', lw=0.4))
    ax.plot([0, 600, 600, 0, 0], [0, 0, 1500, 1500, 0], 'r-', lw=0.8)
    ax.set_xlim(-20, 620); ax.set_ylim(-20, 1520); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
    t = tinfo[n]
    ax.set_title(f"{n.replace('v3d1_','')} share {r['share']:.2f} {kind}\nlattice inf {max(l['dens'] for l in r['single']+r['double']):.3f} | strip600 {len(pcs)*A/(600*1500):.3f} (n={len(pcs)})\nsparrow D1 {r['rho']:.3f}  min dist {md:.3f}  inside={ins}", fontsize=8)
plt.tight_layout(); plt.savefig(OUT + '/strips.png', dpi=70)
print(pick)
