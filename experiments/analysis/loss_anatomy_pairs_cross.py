"""Cross-type pairing probe: for the 6 largest piece types of a set, every unordered pair (A,B) (A!=B), B rotated by 24 angles, slid in along 48
directions to first contact (gap 1 mm).  Reports best hull ratio of the pair  (a_A+a_B)/hull(A U B)  vs the baseline  (a_A+a_B)/(h_A+h_B)
(= what the two pieces have as stand-alone convex hulls) and vs best self-pairs.  Single thread; ~7 s/set.
Usage: .venv/bin/python experiments/analysis/loss_anatomy_pairs_cross.py [--n-sets 10]"""
import argparse, itertools, json, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from shapely.geometry import Polygon
sys.path.insert(0, os.path.dirname(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import math
from shapely import affinity

def best_cross(A, B, thetas, ndir=48, step=10.0):
    cA = A.centroid; cB = B.centroid
    B = affinity.translate(B, cA.x - cB.x, cA.y - cB.y)
    c = A.centroid
    R = max(math.hypot(x - c.x, y - c.y) for x, y in A.exterior.coords) + max(math.hypot(x - c.x, y - c.y) for x, y in B.exterior.coords) + 5
    best = 0.0
    for th in thetas:
        B0 = affinity.rotate(B, th, origin=(c.x, c.y))
        for d in range(ndir):
            a = 2 * math.pi * d / ndir; ux, uy = math.cos(a), math.sin(a)
            if A.distance(affinity.translate(B0, ux * R, uy * R)) < 1.0:
                continue
            t = R; lo = hi = None
            while t > 0:
                t2 = max(0.0, t - step)
                if A.distance(affinity.translate(B0, ux * t2, uy * t2)) < 1.0:
                    lo, hi = t2, t; break
                t = t2
            if lo is None: continue
            for _ in range(10):
                m = 0.5 * (lo + hi)
                if A.distance(affinity.translate(B0, ux * m, uy * m)) < 1.0: lo = m
                else: hi = m
            U = A.union(affinity.translate(B0, ux * hi, uy * hi))
            best = max(best, (A.area + B.area) / U.convex_hull.area)
    return best

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n-sets", type=int, default=10); a = ap.parse_args()
    sets = sorted(json.loads(l)["set"] for l in open(os.path.join(ROOT, "results/bench/loss_anatomy/per_set.jsonl")))[:: max(1, 30 // a.n_sets)][: a.n_sets]
    rows = []; t0 = time.process_time()
    for s in sets:
        inst = json.load(open(os.path.join(ROOT, "data/official_repo/train", s + ".json")))
        kit = sum(Polygon(p["vertices"]).area * p["quantity"] for p in inst["pieces"])
        T = sorted([(Polygon(p["vertices"]).simplify(0.3), p["id"]) for p in inst["pieces"]], key=lambda x: -x[0].area)[:6]
        for (A, ia), (B, ib) in itertools.combinations(T, 2):
            base = (A.area + B.area) / (A.convex_hull.area + B.convex_hull.area)
            r = best_cross(A, B, [15 * k for k in range(24)])
            rows.append(dict(set=s, a=ia, b=ib, w=(A.area + B.area) / kit, base=base, pair=r))
        print(s, "cpu %.0f" % (time.process_time() - t0), flush=True)
        if time.process_time() - t0 > 100: break
    json.dump(rows, open(os.path.join(ROOT, "results/bench/loss_anatomy/pairs_cross.json"), "w"))
    w = np.array([r["w"] for r in rows]); b = np.array([r["base"] for r in rows]); p = np.array([r["pair"] for r in rows])
    print("pairs", len(rows), "area-wtd single-hull ratio %.3f ; best cross-pair %.3f ; best-of %.3f ; pairs improving by >1pt: %.0f%% ; max gain %.3f" % ((w*b).sum()/w.sum(), (w*p).sum()/w.sum(), (w*np.maximum(b,p)).sum()/w.sum(), 100*np.mean(p > b + 0.01), (p-b).max()))
if __name__ == "__main__": main()
