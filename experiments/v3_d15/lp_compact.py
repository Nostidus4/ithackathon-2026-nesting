#!/usr/bin/env python3
"""V3-D15 LP variant: Li-Milenkovic style translation-only compaction by linear programming.

For every pair of convex parts (constrained-Delaunay triangles) of different pieces closer than R, the separating
plane through their closest points gives a constraint that is LINEAR in the two pieces' translations and valid for any
translation (the planes stay separating):  n . (tB - tA) >= T - d0.   Variables: (tx_i, ty_i) per piece + extent E;
minimise E (+ tiny left-push term) with trust region |t| <= trust, y inside the sheet, x >= 0.  Re-linearise,
apply, repeat until the gain per iteration < 0.05 mm or the time budget ends.  Exact distance check after each step.

usage: lp_compact.py INSTANCE LAYOUT OUT [--trust 4] [--time 60] [--tg 1.0005]
prints one JSON line.  Run with the repo .venv python (shapely 2.x, scipy/HiGHS).
"""
import json, sys, time, argparse
import numpy as np, shapely
from shapely.geometry import Polygon
from shapely.strtree import STRtree
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

ap = argparse.ArgumentParser()
ap.add_argument("instance"); ap.add_argument("layout"); ap.add_argument("out")
ap.add_argument("--trust", type=float, default=4.0)
ap.add_argument("--time", type=float, default=60.0)
ap.add_argument("--tg", type=float, default=1.0005)
ap.add_argument("--min-gain", type=float, default=0.05)
a = ap.parse_args()
t0 = time.time()
inst = json.load(open(a.instance)); W = inst["W"]
doc = json.load(open(a.layout)); pl = doc["placements"]
polys = [Polygon(p["vertices"]) for p in pl]
n = len(polys)
YM = 0.003
tris, owner = [], []
for i, p in enumerate(polys):
    ts = list(shapely.constrained_delaunay_triangles(p).geoms)
    tris += ts; owner += [i] * len(ts)
owner = np.array(owner)
tris0 = np.array(tris, dtype=object)
tot = np.zeros((n, 2))          # accumulated translation per piece

def shift_all(g, dx, dy):
    return shapely.transform(g, lambda c: c + np.array([0.0, 0.0]))  # placeholder, unused

def cur_tris():
    # translated triangles (vectorised via shapely.transform per piece offsets)
    off = tot[owner]
    out = np.empty(len(tris0), dtype=object)
    for k in range(len(tris0)):
        out[k] = shapely.affinity.translate(tris0[k], off[k, 0], off[k, 1])
    return out

def piece_bounds():
    b = np.array([p.bounds for p in polys])  # xmin ymin xmax ymax of ORIGINAL
    return b + np.hstack([tot, tot])

def exact_ok(cur_polys):
    tree = STRtree(cur_polys)
    i, j = tree.query(cur_polys, predicate="dwithin", distance=1.0)
    m = i < j
    if not m.any():
        return True, None
    d = shapely.distance(np.array(cur_polys, dtype=object)[i[m]], np.array(cur_polys, dtype=object)[j[m]])
    return bool(d.min() >= 1.0), float(d.min())

b0 = piece_bounds()
ext0 = b0[:, 2].max()
ext = ext0
iters = 0
hist = []
while time.time() - t0 < a.time:
    R = 2 * a.trust * 1.5 + a.tg + 0.5
    ct = cur_tris()
    tree = STRtree(ct)
    ii, jj = tree.query(ct, predicate="dwithin", distance=R)
    m = owner[ii] < owner[jj]
    ii, jj = ii[m], jj[m]
    ln = shapely.shortest_line(ct[ii], ct[jj])
    co = shapely.get_coordinates(ln).reshape(-1, 2, 2)
    v = co[:, 1] - co[:, 0]
    d0 = np.hypot(v[:, 0], v[:, 1])
    ok = d0 > 1e-9
    ii, jj, v, d0 = ii[ok], jj[ok], v[ok], d0[ok]
    nv = v / d0[:, None]
    A, B = owner[ii], owner[jj]
    rhs = d0 - np.minimum(a.tg, d0)       # n.tA - n.tB <= d0 - T'
    ncon = len(d0)
    r = np.arange(ncon)
    rows = np.concatenate([r, r, r, r]); cols = np.concatenate([2 * A, 2 * A + 1, 2 * B, 2 * B + 1])
    vals = np.concatenate([nv[:, 0], nv[:, 1], -nv[:, 0], -nv[:, 1]])
    pb = piece_bounds()
    crit = np.where(pb[:, 2] >= ext - 2 * a.trust - 1e-6)[0]
    rr = np.arange(len(crit)) + ncon
    rows = np.concatenate([rows, rr, rr]); cols = np.concatenate([cols, 2 * crit, np.full(len(crit), 2 * n)])
    vals = np.concatenate([vals, np.ones(len(crit)), -np.ones(len(crit))])
    rhs = np.concatenate([rhs, -pb[crit, 2]])
    Aub = coo_matrix((vals, (rows, cols)), shape=(ncon + len(crit), 2 * n + 1)).tocsr()
    c = np.zeros(2 * n + 1); c[2 * n] = 1.0; c[0:2 * n:2] = 1e-4 / n
    lo = np.empty(2 * n + 1); hi = np.empty(2 * n + 1)
    lo[0:2 * n:2] = np.maximum(-a.trust, -pb[:, 0]); hi[0:2 * n:2] = a.trust
    lo[1:2 * n:2] = np.maximum(-a.trust, YM - pb[:, 1]); hi[1:2 * n:2] = np.minimum(a.trust, W - YM - pb[:, 3])
    lo[2 * n] = 0; hi[2 * n] = 1e9
    res = linprog(c, A_ub=Aub, b_ub=rhs, bounds=np.column_stack([lo, hi]), method="highs")
    if res.status != 0:
        hist.append(("lp_status", res.status)); break
    t = res.x[:2 * n].reshape(n, 2)
    old = tot.copy()
    tot += t
    newpolys = [shapely.affinity.translate(polys[i], tot[i, 0], tot[i, 1]) for i in range(n)]
    good, md = exact_ok(newpolys)
    newext = piece_bounds()[:, 2].max()
    iters += 1
    if not good:
        tot[:] = old; hist.append(("invalid", md)); break
    gain = ext - newext
    ext = newext
    hist.append(round(gain, 3))
    if gain < a.min_gain:
        break
# write
for i, p in enumerate(pl):
    p["vertices"] = [[x + tot[i, 0], y + tot[i, 1]] for x, y in p["vertices"]]
json.dump(doc, open(a.out, "w"))
print(json.dumps({"extent_before": ext0, "extent_after": ext, "gain_mm": ext0 - ext, "iters": iters, "secs": time.time() - t0, "hist": hist, "n_pieces": n}))
