"""validate (shapely pairwise distance >=1, inside strip, counts) + render official block outputs.
usage: vr.py validate FILE.json SET  |  vr.py render OUT.png FILE1 SET [FILE2 ...]"""
import json, sys, math
from shapely.geometry import Polygon
from shapely.strtree import STRtree
import numpy as np
TRAIN = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
def polys(f):
    d = json.load(open(f))
    return [(p['piece_id'], p['set_id'], Polygon(p['vertices'])) for p in d['placements']]
def validate(f, s):
    inst = json.load(open(f'{TRAIN}/{s}.json')); H = inst['W']; L = inst['L']
    P = polys(f); n_exp = {}
    for p in inst['pieces']: n_exp[p['id']] = p['quantity']
    sets = {}
    for pid, sid, g in P: sets.setdefault(sid, {}).setdefault(pid, 0); sets[sid][pid] += 1
    ok_cnt = all(sets[sid] == n_exp for sid in sets)
    geoms = [g for _, _, g in P]
    mind = 1e9; viol = 0
    tree = STRtree(geoms)
    for i, g in enumerate(geoms):
        for j in tree.query(g.buffer(5)):
            if j <= i: continue
            d = g.distance(geoms[j]); mind = min(mind, d)
            if d < 1.0 - 1e-6: viol += 1
    xs = [g.bounds for g in geoms]
    inside = min(b[0] for b in xs) >= -1e-6 and min(b[1] for b in xs) >= -1e-6 and max(b[3] for b in xs) <= H + 1e-6
    w = max(b[2] for b in xs) - min(b[0] for b in xs)
    return dict(file=f, kits=len(sets), counts_ok=ok_cnt, n_pieces=len(P), min_dist=round(mind, 3), n_viol=viol, inside=inside, width=round(w, 1), within_L=max(b[2] for b in xs) <= L)
def render(out, items):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(len(items), 1, figsize=(14, 3.6 * len(items)))
    axs = np.atleast_1d(axs); rng = np.random.RandomState(1)
    for ax, (f, s, title) in zip(axs, items):
        P = polys(f); cols = {}
        for pid, sid, g in P:
            c = cols.setdefault(pid, rng.rand(3) * 0.7 + 0.3)
            x, y = g.exterior.xy; ax.fill(x, y, color=c, ec='k', lw=0.4)
        ax.set_aspect('equal'); ax.set_ylim(0, 1500); ax.set_title(title, fontsize=9)
    plt.tight_layout(); plt.savefig(out, dpi=80)
if __name__ == '__main__':
    if sys.argv[1] == 'validate': print(json.dumps(validate(sys.argv[2], sys.argv[3])))
    else:
        a = sys.argv[3:]; render(sys.argv[2], [(a[i], a[i+1], a[i+2]) for i in range(0, len(a), 3)])
