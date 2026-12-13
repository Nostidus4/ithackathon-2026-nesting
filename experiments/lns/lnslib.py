"""Gap-targeted LNS prototype: block re-solve engine (sparrow on a window's pieces, warm start) + rigid re-glue."""
from __future__ import annotations
import json, math, os, shutil, subprocess, sys, time, random
import numpy as np
import shapely
from shapely import STRtree, affinity
from shapely.ops import unary_union

ROOT = "/Users/mac/Documents/ITHackathon"
sys.path.insert(0, f"{ROOT}/experiments/h3"); sys.path.insert(0, f"{ROOT}/src")
from h3lib import (BIN, GAP, YS, SEP, inst_path, load_instance, Solution, Placement, materialise,
                   slide_left, fix_y, finalize, xrange_)  # noqa

TGT = GAP + 0.003


def pl_poly(inst, p):
    return shapely.Polygon(materialise(inst, p))


def sub_sparrow(inst, pls, extra_types, tlim, wd, seed=0, workers=2):
    """pls: list of Placement (window pieces, any x).  extra_types: list of type_index appended (placed to the right of
    the layout, feasible).  Warm-starts sparrow on strip of fixed height; returns list of Placement normalised so min x=0 (+wall time)."""
    os.makedirs(wd, exist_ok=True)
    allt = [p.type_index for p in pls] + list(extra_types)
    types = sorted(set(allt))
    rid = {t: i for i, t in enumerate(types)}
    cnt = {t: allt.count(t) for t in types}
    items = []
    for t in types:
        pt = inst.pieces[t]
        items.append({"id": rid[t], "demand": cnt[t], "orientation": {"rotation": {"mode": "continuous"}},
                      "shape": {"type": "simple_polygon", "data": pt.polygon.tolist()}})
    H = inst.W + 2 * SEP - 2 * YS
    # init layout (our frame): window pieces shifted so min x = 0; extras appended right (row packing on the right is
    # not feasible in general -> place them far right in a simple column grid)
    polys = [pl_poly(inst, p) for p in pls]
    x0 = min(q.bounds[0] for q in polys)
    placed = []
    xr = max(q.bounds[2] for q in polys) - x0
    for p in pls:
        placed.append((p.type_index, p.theta, p.tx - x0, p.ty))
    # extras: simple shelf layout to the right (disjoint, may be high; sparrow compresses)
    cx, cy, rowh = xr + 5.0, 0.0, 0.0
    for t in extra_types:
        b = inst.pieces[t].polygon
        g = inst.pieces[t].centroid
        w, h = b[:, 0].max() - b[:, 0].min(), b[:, 1].max() - b[:, 1].min()
        if cy + h > inst.W:
            cx += rowh + 3.0; cy = 0.0; rowh = 0.0
        placed.append((t, 0.0, cx + (g[0] - b[:, 0].min()) + 1.5, cy + (g[1] - b[:, 1].min()) + 1.5))
        cy += h + 3.0; rowh = max(rowh, w)
    width0 = max(max(shapely.Polygon(materialise(inst, Placement(0, t, th, tx, ty))).bounds[2] for t, th, tx, ty in placed), 1) + 2 * SEP
    pitems = []
    for t, th, tx, ty in placed:
        c, s = math.cos(th), math.sin(th)
        g = inst.pieces[t].centroid
        pitems.append({"item_id": rid[t], "transformation": {"rotation": math.degrees(th) % 360.0,
                       "translation": [tx + SEP - (c * g[0] - s * g[1]), ty + SEP - YS - (s * g[0] + c * g[1])]}})
    name = "sub"
    d = {"name": name, "min_item_separation": SEP, "items": items, "strip_height": H,
         "solution": {"strip_width": float(width0), "layout": {"container_id": 0, "placed_items": pitems, "density": 0.5},
                      "density": 0.5, "run_time_sec": 0}}
    inp = f"{wd}/input.json"
    json.dump(d, open(inp, "w"))
    outd = f"{wd}/output"
    shutil.rmtree(outd, ignore_errors=True)
    t0 = time.time()
    p = subprocess.run([BIN, "-i", inp, "-t", str(max(1, int(tlim))), "--workers", str(workers), "-s", str(seed)],
                       cwd=wd, capture_output=True, text=True)
    wall = time.time() - t0
    outp = f"{outd}/final_{name}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        return None, wall
    out = json.load(open(outp))
    res = []
    for pi in out["solution"]["layout"]["placed_items"]:
        t = types[int(pi["item_id"])]
        tr = pi["transformation"]
        th = math.radians(tr["rotation"])
        c, s = math.cos(th), math.sin(th)
        g = inst.pieces[t].centroid
        tx = tr["translation"][0] + c * g[0] - s * g[1] - SEP
        ty = tr["translation"][1] + s * g[0] + c * g[1] - SEP + YS
        res.append(Placement(0, t, th, tx, ty))
    shutil.rmtree(outd, ignore_errors=True)
    return res, wall


def xb(inst, pls):
    b = [pl_poly(inst, p).bounds for p in pls]
    return min(x[0] for x in b), max(x[2] for x in b)


def shift(pls, dx):
    return [Placement(p.set_id, p.type_index, p.theta, p.tx + dx, p.ty) for p in pls]


def glue(inst, left, mid, right, orig_mid_x1, filt=700.0):
    """left: placements kept (fixed); mid: new window placements (normalised x0 = 0); right: rigid group to its current x.
    Returns (mid_shifted, right_shifted, xmax)  where mid slid left against left, right slid left against left+mid."""
    lp = [pl_poly(inst, p) for p in left]
    mp = [pl_poly(inst, p) for p in mid]
    mw = max(q.bounds[2] for q in mp) - min(q.bounds[0] for q in mp)
    if lp:
        lx1 = max(q.bounds[2] for q in lp)
        sel = [q for q in lp if q.bounds[2] > lx1 - (mw + filt)]
        fu = unary_union(sel)
        mx0 = min(q.bounds[0] for q in mp)
        dx = slide_left(fu, mp, lx1 + GAP + 0.01 - mx0, floor=lx1 - 2 * mw - 100, target=TGT)
    else:
        dx = 0.0
    mid2 = shift(mid, dx)
    mp2 = [affinity.translate(q, dx, 0) for q in mp]
    if not right:
        allx = max(q.bounds[2] for q in mp2 + lp)
        return mid2, [], allx
    rp = [pl_poly(inst, p) for p in right]
    rx0 = min(q.bounds[0] for q in rp)
    fixed = lp + mp2
    mx1 = max(q.bounds[2] for q in mp2)
    # start: right group at current position if it is clear of fixed, else push right until clear
    start = 0.0
    fu_all = unary_union([q for q in fixed if q.bounds[2] > rx0 - 400])
    ru = unary_union(rp)
    while fu_all.distance(ru) < TGT and start < 3000:
        start += 10.0
        ru = affinity.translate(unary_union(rp), start, 0)
    # slide left from `start` (rp at original positions + start)
    near = [q for q in fixed if q.bounds[2] > rx0 - 400]
    fu_near = unary_union(near)
    dxr = slide_left(fu_near, rp, start, step=3.0, target=TGT, floor=start - 1200)
    right2 = shift(right, dxr)
    xm = max(max(q.bounds[2] for q in rp) + dxr, mx1)
    return mid2, right2, xm


def min_gap_changed(inst, groups_a, groups_b):
    """min distance between pieces of group a and pieces of b (+ within a)."""
    pa = [pl_poly(inst, p) for p in groups_a]
    pb = [pl_poly(inst, p) for p in groups_b]
    tree = STRtree(pb)
    m = 1e9
    i, j = tree.query(pa, predicate="dwithin", distance=GAP + 0.0005)
    if len(i):
        m = min(shapely.distance(np.array(pa, dtype=object)[i], np.array(pb, dtype=object)[j]))
    ta = STRtree(pa)
    i, j = ta.query(pa, predicate="dwithin", distance=GAP + 0.0005)
    for a, b in zip(i, j):
        if a < b:
            m = min(m, pa[a].distance(pa[b]))
    return m


# ======================================================================= pinned engine (patched sparrow, external/sparrow_lns)
BIN2 = f"{ROOT}/external/sparrow_lns/target/release/sparrow"
SEP2 = 1.0015   # sparrow separation in pinned mode (existing interface gaps are 1.003 => must be >= SEP2 + f32 noise)


def sub_sparrow_pin(inst, left, mid, right, tlim, wd, seed=0, extra=(), workers=int(os.environ.get('LNS_WORKERS', 2))):
    """Re-solve `mid` (+ extra kit pieces) with left and right pieces PINNED (fixed obstacles; right group is shifted
    rigidly left by the shrinking strip).  Returns (new_mid_placements, right_delta) or (None, wall)."""
    os.makedirs(wd, exist_ok=True)
    SEPX = SEP2
    movable = list(mid)
    mtypes = sorted(set([p.type_index for p in mid] + list(extra)))
    rid = {t: i for i, t in enumerate(mtypes)}
    cnt = {t: 0 for t in mtypes}
    for p in mid: cnt[p.type_index] += 1
    for t in extra: cnt[t] += 1
    items = [{"id": rid[t], "demand": cnt[t], "orientation": {"rotation": {"mode": "continuous"}},
              "shape": {"type": "simple_polygon", "data": inst.pieces[t].polygon.tolist()}} for t in mtypes]
    m = len(mtypes)
    pinned = list(left) + list(right)
    for j, p in enumerate(pinned):
        items.append({"id": m + j, "demand": 1, "orientation": {"rotation": {"mode": "continuous"}},
                      "shape": {"type": "simple_polygon", "data": inst.pieces[p.type_index].polygon.tolist()}})
    H = inst.W + 2 * SEPX - 2 * YS

    def pitem(iid, t, th, tx, ty):
        c, s = math.cos(th), math.sin(th)
        g = inst.pieces[t].centroid
        return {"item_id": iid, "transformation": {"rotation": math.degrees(th) % 360.0,
                "translation": [tx + SEPX - (c * g[0] - s * g[1]), ty + SEPX - YS - (s * g[0] + c * g[1])]}}

    pitems = [pitem(rid[p.type_index], p.type_index, p.theta, p.tx, p.ty) for p in mid]
    pitems += [pitem(m + j, p.type_index, p.theta, p.tx, p.ty) for j, p in enumerate(pinned)]
    allp = list(left) + list(mid) + list(right)
    xr = max(pl_poly(inst, p).bounds[2] for p in allp)
    # extras: shelf layout right of everything
    cx, cy, rowh = xr + 5.0, 0.0, 0.0
    for t in extra:
        b = inst.pieces[t].polygon; g = inst.pieces[t].centroid
        w, h = b[:, 0].max() - b[:, 0].min(), b[:, 1].max() - b[:, 1].min()
        if cy + h > inst.W:
            cx += rowh + 3.0; cy = 0.0; rowh = 0.0
        pitems.append(pitem(rid[t], t, 0.0, cx + (g[0] - b[:, 0].min()) + 1.5, cy + (g[1] - b[:, 1].min()) + 1.5))
        cy += h + 3.0; rowh = max(rowh, w)
    xr_all = cx + rowh + 3.0 if extra else xr
    width0 = xr_all + 2 * SEPX
    cxs = [pl_poly(inst, p).centroid.x for p in mid]
    lo = (min(cxs) if cxs else xr) + SEPX - 3.0
    lo = max(lo, max([pl_poly(inst, p).centroid.x for p in left] + [0.0]) + SEPX + 0.01)
    hi = (max(cxs) if cxs else xr) + SEPX + (xr_all - xr)
    if right:
        hi = min(pl_poly(inst, p).centroid.x for p in right) + SEPX
    name = "pin"
    d = {"name": name, "min_item_separation": SEPX, "items": items, "strip_height": H,
         "solution": {"strip_width": float(width0), "layout": {"container_id": 0, "placed_items": pitems, "density": 0.5},
                      "density": 0.5, "run_time_sec": 0}}
    inp = f"{wd}/input.json"
    json.dump(d, open(inp, "w"))
    outd = f"{wd}/output"
    shutil.rmtree(outd, ignore_errors=True)
    env = dict(os.environ, SPARROW_LNS=f"{m},{lo},{hi},{width0}")
    t0 = time.time()
    p = subprocess.run([BIN2, "-i", inp, "-e", "1", "-c", str(max(1, int(tlim) - 1)), "--workers", str(workers), "-s", str(seed)],
                       cwd=wd, capture_output=True, text=True, env=env)
    wall = time.time() - t0
    open(f"{wd}/log.txt", "w").write(f"env={env['SPARROW_LNS']}\n" + p.stdout[-6000:] + p.stderr[-3000:])
    outp = f"{outd}/final_{name}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        return None, wall, p.stderr[-300:]
    out = json.load(open(outp))
    new_mid = []
    deltas = []
    pin_in = {m + j: q for j, q in enumerate(pinned)}
    pin_right_ids = {m + len(left) + j for j in range(len(right))}
    for pi in out["solution"]["layout"]["placed_items"]:
        iid = int(pi["item_id"]); tr = pi["transformation"]
        if iid >= m:
            if iid in pin_right_ids:
                q = pin_in[iid]; th = q.theta; c, s = math.cos(th), math.sin(th); g = inst.pieces[q.type_index].centroid
                tx = tr["translation"][0] + c * g[0] - s * g[1] - SEPX
                deltas.append(tx - q.tx)
            continue
        t = mtypes[iid]
        th = math.radians(tr["rotation"]); c, s = math.cos(th), math.sin(th); g = inst.pieces[t].centroid
        new_mid.append(Placement(0, t, th, tr["translation"][0] + c * g[0] - s * g[1] - SEPX,
                                 tr["translation"][1] + s * g[0] + c * g[1] - SEPX + YS))
    shutil.rmtree(outd, ignore_errors=True)
    dr = float(np.median(deltas)) if deltas else 0.0
    spread = (max(deltas) - min(deltas)) if deltas else 0.0
    return new_mid, wall, dict(dr=dr, spread=spread, width_out=out["solution"]["strip_width"], width0=width0)


# ======================================================================= extra kit via blk1 + rigid glue
def load_blk1(inst, setname):
    from convert import from_sparrow
    fn = f"{ROOT}/results/bench/h3/p3/{setname}/blk1/output/final_{inst.name}_n1.json"
    out = json.load(open(fn))
    sol, _ = from_sparrow(inst, 1, out)
    sol = Solution([Placement(p.set_id, p.type_index, p.theta, p.tx, p.ty + YS) for p in sol.placements])
    return list(sol.placements)


def append_block(inst, pls, blk, filt=900.0):
    """rigidly slide block (list Placement) in from the right against pls; returns new full list, xmax."""
    bp = [pl_poly(inst, p) for p in blk]
    bx0 = min(q.bounds[0] for q in bp); bx1 = max(q.bounds[2] for q in bp)
    P = [pl_poly(inst, p) for p in pls]
    xm = max(q.bounds[2] for q in P)
    near = unary_union([q for q in P if q.bounds[2] > xm - (bx1 - bx0) - filt])
    dx = slide_left(near, bp, xm + GAP + 0.01 - bx0, floor=xm - 2 * (bx1 - bx0) - filt, target=TGT)
    nb = shift(blk, dx)
    return pls + nb, max(q.bounds[2] for q in [pl_poly(inst, p) for p in nb])
