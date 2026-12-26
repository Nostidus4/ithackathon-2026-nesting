"""F34 step 2a: seam length from edge profiles only. Blocks = markers of results/records/*.json.gz.
Old orientations {id, turn180}; new adds mirror-about-x (y->W-y) and mirror-about-y (x->L-x). Mirrored outlines are the idealised
twin outlines (an upper bound of what real twin replacement gives). Paired: same pair, same profiles, orientation set is the only change."""
import gzip, json, glob, os, sys, itertools
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from server.planner import edge_profile
OR = {'id': (1, 1), 'r180': (-1, -1), 'mx': (1, -1), 'my': (-1, 1)}   # (sx for x, sy for y)
OLD = ('id', 'r180')

def blocks(path):
    d = json.load(gzip.open(path)); W = json.load(open('data/' + os.path.basename(path)[:-3]))['W']
    out = {}
    for p in d['placements']: out.setdefault(p['marker_id'], []).append(p['vertices'])
    return W, out

def prof(polys, W, o):
    sx, sy = OR[o]; L = max(x for v in polys for x, _ in v); x0 = min(x for v in polys for x, _ in v)
    P = [[[(x - x0) if sx > 0 else (L - x), y if sy > 0 else W - y] for x, y in v] for v in polys]
    return edge_profile(P, W, 1), edge_profile(P, W, -1), L - x0

def best(pa, pb, ors):
    b = None
    for oa in ors:
        for ob in ors:
            ra, _, La = pa[oa]; _, lb, Lb = pb[ob]
            s = ra + lb; off = float(np.max(s[np.isfinite(s)], initial=0.0)) + .05
            tot = max(La, off + Lb)
            if b is None or tot < b[0]: b = (tot, oa, ob)
    return b

if __name__ == '__main__':
    names = sys.argv[1:] or [os.path.basename(f)[:-8] for f in sorted(glob.glob('results/records/*.json.gz'))]
    for nm in names:
        W, B = blocks(f'results/records/{nm}.json.gz')
        P = {m: {o: prof(v, W, o) for o in OR} for m, v in B.items()}
        g = []; use = {}
        for a, b in itertools.product(B, B):
            o = best(P[a], P[b], OLD); n = best(P[a], P[b], tuple(OR))
            g.append((o[0] - n[0]) / o[0] * 100); use[(n[1], n[2])] = use.get((n[1], n[2]), 0) + (n[0] < o[0] - 1e-6)
            if a == 0 and False: pass
        g = np.array(g)
        print(f"{nm}: pairs {len(g)} mean gain {g.mean():.3f}% median {np.median(g):.3f}% max {g.max():.2f}% improved {int((g>1e-6).sum())}/{len(g)}", flush=True)
