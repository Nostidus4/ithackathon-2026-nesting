"""Cheap pairing-potential probe (single thread, shapely only).
For each piece type with quantity>=2 compute the best 'self-pair' convexity: place a copy rotated by theta (24 values, 15 deg steps,
incl. 180) next to the original, slid in along 48 directions until distance < 1.0 mm (coarse 10 mm scan + 10-step bisection), and
report hull ratio  r2 = 2A / area(hull(A U B))  versus r1 = A / area(hull(A)).  Also best with theta fixed = 180.
This is an UPPER-BOUND style probe on a pair's convexity only: it ignores that the pair must still be packed, and that sparrow already
nests neighbours into concavities (see loss_anatomy.py: 'hull_overlap').
Usage: .venv/bin/python experiments/analysis/loss_anatomy_pairs.py [--n-sets 10]"""
import argparse, json, math, os, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from shapely.geometry import Polygon
from shapely import affinity
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IN = os.path.join(ROOT, "data/official_repo/train")
OUT = os.path.join(ROOT, "results/bench/loss_anatomy/pairs.jsonl")


def best_pair(A, thetas, ndir=48, step=10.0):
    c = A.centroid
    R = 2 * max(math.hypot(x - c.x, y - c.y) for x, y in A.exterior.coords) + 5
    best = (0.0, None)
    for th in thetas:
        B0 = affinity.rotate(A, th, origin=(c.x, c.y))
        for d in range(ndir):
            a = 2 * math.pi * d / ndir
            ux, uy = math.cos(a), math.sin(a)
            far = affinity.translate(B0, ux * R, uy * R)
            if A.distance(far) < 1.0:
                continue
            lo, hi = R, R   # find first t (descending) where dist<1
            t = R
            while t > 0:
                t2 = max(0.0, t - step)
                if A.distance(affinity.translate(B0, ux * t2, uy * t2)) < 1.0:
                    lo, hi = t2, t
                    break
                t = t2
            else:
                continue
            for _ in range(10):
                mid = 0.5 * (lo + hi)
                if A.distance(affinity.translate(B0, ux * mid, uy * mid)) < 1.0:
                    lo = mid
                else:
                    hi = mid
            B = affinity.translate(B0, ux * hi, uy * hi)
            r2 = 2 * A.area / A.union(B).convex_hull.area
            if r2 > best[0]:
                best = (r2, (th, d))
    return best


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n-sets", type=int, default=15)
    a = ap.parse_args()
    sets = sorted(json.loads(l)["set"] for l in open(os.path.join(ROOT, "results/bench/loss_anatomy/per_set.jsonl")))[:: max(1, 30 // a.n_sets)][: a.n_sets]
    t0 = time.process_time()
    with open(OUT, "w") as f:
        for s in sets:
            inst = json.load(open(os.path.join(IN, s + ".json")))
            kit = sum(Polygon(p["vertices"]).area * p["quantity"] for p in inst["pieces"])
            types = []
            for p in inst["pieces"]:
                A = Polygon(p["vertices"]).simplify(0.3)
                if p["quantity"] < 2 or A.area / kit < 0.02:   # only types with >=2 copies and >2% of kit area
                    continue
                types.append((A.area, p, A))
            types.sort(key=lambda x: -x[0])
            for ar, p, A in types[:6]:
                r1 = ar / A.convex_hull.area
                rb, arg = best_pair(A, [15 * k for k in range(24)])
                r180, _ = best_pair(A, [180.0])
                row = dict(set=s, id=p["id"], q=p["quantity"], area_frac_kit=ar / kit, r1=r1, r2_best=rb, r2_rot180=r180)
                f.write(json.dumps(row) + "\n"); f.flush()
                print(row, "cpu %.0f" % (time.process_time() - t0), flush=True)
            if time.process_time() - t0 > 100:
                print("time guard"); break

if __name__ == "__main__":
    main()
