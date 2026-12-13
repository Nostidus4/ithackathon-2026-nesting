"""Global Hole-Filling Insertion (GHFI): add kit n+1 (n+2 ...) by placing its pieces into internal holes + tail slack of an H3a layout.
Free region F = box(0,0,6000,1500) - union(pieces.buffer(1+margin)); a new piece (rotated polygon) must be contained in F.
usage: ghfi.py <set> [--tb 35] [--maxkits 2]"""
from __future__ import annotations
import argparse, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import Polygon, box, MultiPolygon
from shapely.ops import unary_union
from lnslib import (ROOT, load_instance, inst_path, Solution, Placement, materialise, pl_poly, fix_y, finalize, GAP)

L = 6000.0
MARGIN = 0.004
BUF = GAP + MARGIN


def rotated(inst, ti, th):
    t = inst.pieces[ti]
    c, s = math.cos(th), math.sin(th)
    d = t.polygon - t.centroid
    return np.column_stack([c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]])


def build_free(inst, pls, W=1500.0, Lx=L):
    ps = [pl_poly(inst, p) for p in pls]
    occ = unary_union([q.buffer(BUF, quad_segs=4) for q in ps])
    F = box(0, 0, Lx, W).difference(occ)
    return F


def comps_of(F):
    gs = list(F.geoms) if isinstance(F, MultiPolygon) else [F]
    return [g for g in gs if not g.is_empty]


class Filler:
    def __init__(self, inst, pls, nang=36, tail_step=8.0, Lx=L):
        self.inst = inst
        self.pls = list(pls)
        self.F = build_free(inst, pls, Lx=Lx)
        self.comps = [c for c in comps_of(self.F)]
        self.angs = [2 * math.pi * k / nang for k in range(nang)]
        self.tail_step = tail_step
        self.rot_cache = {}

    def rot(self, ti, th):
        k = (ti, round(th, 9))
        if k not in self.rot_cache:
            self.rot_cache[k] = rotated(self.inst, ti, th)
        return self.rot_cache[k]

    def candidates(self, ti, comp_idx):
        """yield (score, th, tx, ty) containing placements of piece type ti in comp."""
        comp = self.comps[comp_idx]
        pa = self.inst.pieces[ti].area
        if comp.area < pa:
            return None
        minx, miny, maxx, maxy = comp.bounds
        best = None
        prep = comp
        shapely.prepare(prep)
        for th in self.angs:
            R = self.rot(ti, th)
            bx0, by0 = R.min(0); bx1, by1 = R.max(0)
            w, h = bx1 - bx0, by1 - by0
            if w > maxx - minx or h > maxy - miny:
                continue
            xr = (minx - bx0, maxx - bx1); yr = (miny - by0, maxy - by1)
            nx = max(1, min(60, int((xr[1] - xr[0]) / self.tail_step) + 1)) if xr[1] > xr[0] else 1
            ny = max(1, min(80, int((yr[1] - yr[0]) / self.tail_step) + 1)) if yr[1] > yr[0] else 1
            xs = np.linspace(xr[0], xr[1], nx) if nx > 1 else np.array([xr[0]])
            ys = np.linspace(yr[0], yr[1], ny) if ny > 1 else np.array([yr[0]])
            gx, gy = np.meshgrid(xs, ys)
            T = np.column_stack([gx.ravel(), gy.ravel()])
            # cheap prefilter: centroid (origin) inside comp
            ok = shapely.contains_xy(prep, T[:, 0], T[:, 1])
            T = T[ok]
            if len(T) == 0:
                continue
            polys = shapely.polygons(np.broadcast_to(R, (len(T),) + R.shape) + T[:, None, :])
            c = shapely.contains(prep, polys)
            if c.any():
                idx = np.nonzero(c)[0]
                # leftmost position
                j = idx[np.argmin(T[idx, 0])]
                cand = (T[j, 0], th, T[j, 0], T[j, 1])
                if best is None or cand[0] < best[0]:
                    best = cand
        return best

    def place(self, ti, setid):
        """best-fit: smallest component that fits, leftmost position.  Returns placement or None."""
        order = sorted(range(len(self.comps)), key=lambda i: self.comps[i].area)
        for ci in order:
            if self.comps[ci].area < self.inst.pieces[ti].area:
                continue
            r = self.candidates(ti, ci)
            if r is not None:
                _, th, tx, ty = r
                pl = Placement(setid, ti, th, float(tx), float(ty))
                poly = pl_poly(self.inst, pl)
                grown = poly.buffer(BUF, quad_segs=4)
                # update comps: only component ci changes
                new = comps_of(self.comps[ci].difference(grown))
                self.comps = self.comps[:ci] + new + self.comps[ci + 1:]
                self.pls.append(pl)
                return pl
        return None


def fill_kits(inst, pls, maxkits=2, deadline=1e18, log=None, Lx=L):
    """returns (new_pls, n_added, info)."""
    f = Filler(inst, pls, Lx=Lx)
    kit_types = []
    for t in inst.pieces:
        kit_types += [t.index] * t.quantity
    kit_types.sort(key=lambda ti: -inst.pieces[ti].area)
    n_added = 0
    info = dict(placed_area_frac=[], unplaced=[])
    base_n = max(p.set_id for p in pls) + 1 if pls else 0
    for k in range(maxkits):
        placed = []
        snap_pls, snap_comps = list(f.pls), list(f.comps)
        miss = 0
        for ti in kit_types:
            if time.time() > deadline:
                miss += 1; continue
            pl = f.place(ti, base_n + k)
            if pl is None:
                miss += 1
            else:
                placed.append(pl)
        A = sum(inst.pieces[p.type_index].area for p in placed)
        info["placed_area_frac"].append(round(A / inst.A_set, 3)); info["unplaced"].append(miss)
        if miss == 0:
            n_added += 1
        else:
            f.pls, f.comps = snap_pls, snap_comps
            break
    return f.pls, n_added, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("--tb", type=float, default=300); ap.add_argument("--maxkits", type=int, default=2)
    ap.add_argument("--src", default="results/bench/h3/p3")
    a = ap.parse_args()
    inst = load_instance(inst_path(a.set))
    sol0 = Solution.read_json(inst, f"{ROOT}/{a.src}/{a.set}/solution_ours.json")
    pls = list(sol0.placements)
    n0 = sol0.n_sets
    t0 = time.time()
    # per-set kit ids: set_id may be arbitrary ints -> normalise
    ids = {s: i for i, s in enumerate(sorted({p.set_id for p in pls}))}
    pls = [Placement(ids[p.set_id], p.type_index, p.theta, p.tx, p.ty) for p in pls]
    F = build_free(inst, pls)
    hole_area = F.area
    xmax = max(pl_poly(inst, p).bounds[2] for p in pls)
    tail_area = (L - xmax) * inst.W
    new, nadd, info = fill_kits(inst, pls, a.maxkits, deadline=t0 + a.tb)
    rec = dict(set=a.set, n0=n0, UB=inst.UB_area, free_area_kits=hole_area / inst.A_set, tail_kits=tail_area / inst.A_set,
               n_added=nadd, **info, t=round(time.time() - t0, 1))
    if nadd:
        s = fix_y(inst, Solution(new).complete_sets(inst))
        fc = finalize(inst, s)
        rec["final"] = fc
        if fc["valid"]:
            os.makedirs(f"{ROOT}/results/bench/lns_ghfi/{a.set}", exist_ok=True)
            s.write_json(inst, f"{ROOT}/results/bench/lns_ghfi/{a.set}/solution_ghfi.json")
    print(json.dumps(rec), flush=True)
    with open(f"{ROOT}/results/bench/lns_ghfi.jsonl", "a") as fo:
        fo.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
