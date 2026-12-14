#!/usr/bin/env python
"""Reference bounds for data/synthetic_circles -> results/bench/circles/bounds.jsonl.
Run from repo root:  PYTHONPATH=src:baselines .venv/bin/python experiments/circles/bounds.py
Fields: ub_area, ub_offset_circles (circle area pi(r+.5)^2, polygons as is), ub_offset_all (shapely buffer .5 on polygons too),
hex_n (circle-only: greedy gravity-drop hex-row packing, largest first, binary search on n), shelf_n (baselines/trivial_shelf, validated).
"""
import json, math, os, sys, glob
import numpy as np
import shapely
from shapely.geometry import Polygon
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "src"), os.path.join(ROOT, "baselines")]
from nesting.instance import load_instance
from nesting.validate import validate
import trivial_shelf

D = os.path.join(ROOT, "data", "synthetic_circles")
OUT = os.path.join(ROOT, "results", "bench", "circles")
HEX_DENSITY = math.pi / (2 * math.sqrt(3))  # 0.9069


def hex_pack(circles, L, W):
    """circles: list of radii (any order). Largest-first rows; each circle dropped (gravity) onto previous ones.
    Rows alternate a start offset of R_first so equal radii nest hexagonally. Returns list of (r,x,y) or None if some don't fit."""
    rs = sorted(circles, reverse=True)
    X = np.empty(len(rs)); Y = np.empty(len(rs)); R = np.empty(len(rs)); k = 0  # R = r+0.5 (gap/2)
    res = []
    i, row = 0, 0
    while i < len(rs):
        r0 = rs[i]
        x = r0 + (0.5 * 0 if row % 2 == 0 else (r0 + 0.5))   # odd rows shifted by one effective radius
        placed_row = 0
        while i < len(rs):
            r = rs[i]; Re = r + 0.5
            if row % 2 == 1 and placed_row == 0:
                x = r              # first circle of an odd row: try to nest between previous row
                x = max(r, r0 + 0.5 + r0 - r0)  # = r0+0.5 shift
            if placed_row > 0:
                x = X[k - 1] + R[k - 1] + Re
            if x + r > L + 1e-9:
                break
            y = r
            if k:
                dx = np.abs(X[:k] - x); m = dx < (R[:k] + Re)
                if m.any():
                    y = max(y, float((Y[:k][m] + np.sqrt((R[:k][m] + Re) ** 2 - dx[m] ** 2)).max()))
            if y + r > W + 1e-9:
                if placed_row == 0:
                    return None  # row cannot even start: sheet full
                break
            X[k], Y[k], R[k] = x, y, Re
            res.append((r, x, y)); k += 1; placed_row += 1; i += 1
        if placed_row == 0:
            return None
        row += 1
    return res


def hex_reference(inst):
    types = inst.pieces
    q = [t.quantity for t in types]

    def attempt(n):
        cs = [int(t.radius) for t in types for _ in range(t.quantity * n)]
        return hex_pack(cs, inst.L, inst.W)
    lo, hi = 0, inst.UB_area
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if attempt(mid) is not None:
            lo = mid
        else:
            hi = mid - 1
    n = lo
    sol = None
    if n:
        pk = attempt(n)
        # assign kit ids per type
        pool = {}
        for t in types:
            pool[int(t.radius)] = pool.get(int(t.radius), []) + [t.id]
        cnt = {t.id: 0 for t in types}
        pl = []
        by_r = {}
        for t in types:
            by_r.setdefault(int(t.radius), []).append(t)
        idx = {}
        for r, x, y in pk:
            # radii may collide between types: round-robin over types with that radius
            ts = by_r[r]; j = idx.get(r, 0)
            # choose type with remaining capacity
            for t in ts:
                if cnt[t.id] < t.quantity * n:
                    break
            cnt[t.id] += 1
            sid = (cnt[t.id] - 1) // t.quantity + 1
            pl.append({"set_id": sid, "piece_id": t.id, "center": [x, y]})
        sol = {"placements": pl}
    return n, sol


def main():
    os.makedirs(OUT, exist_ok=True)
    man = {m["name"]: m for m in json.load(open(os.path.join(D, "manifest.json")))}
    rows = []
    for f in sorted(glob.glob(os.path.join(D, "c*.json"))):
        name = os.path.basename(f)[:-5]
        if name not in man:
            continue
        inst = load_instance(f)
        A = inst.A_set
        A_off_c = sum(t.quantity * (math.pi * (t.radius + .5) ** 2 if t.is_circle else t.area) for t in inst.pieces)
        A_off_all = sum(t.quantity * (math.pi * (t.radius + .5) ** 2 if t.is_circle else
                                      Polygon(t.polygon).buffer(0.5, 64).area) for t in inst.pieces)
        ub = lambda a: int(math.floor(inst.L * inst.W / a + 1e-9))
        row = dict(name=name, circle_share=man[name]["actual_circle_area_share"], regime=man[name]["regime"],
                   pieces_per_kit=inst.pieces_per_set, A_kit=A, ub_area=ub(A), ub_offset_circles=ub(A_off_c),
                   ub_offset_all=ub(A_off_all), hex_n=None, hex_valid=None, hex_over_ub=None)
        circle_only = all(t.is_circle for t in inst.pieces)
        if circle_only:
            n, sol = hex_reference(inst)
            row["hex_n"] = n
            if sol:
                v = validate(inst, sol)
                row["hex_valid"] = v["valid"]; row["hex_validator_n"] = v["n"]
                if not v["valid"]:
                    row["hex_errors"] = v["errors"][:3]
                    row["hex_n"] = None
            row["hex_over_ub"] = (row["hex_n"] / row["ub_area"]) if row["hex_n"] is not None and row["ub_area"] else None
            row["density_ceiling_n"] = int(math.floor(HEX_DENSITY * inst.L * inst.W / A_off_c))  # hex ceiling on inflated area
        # shelf baseline (bbox shelf, no rotation); validated
        s = trivial_shelf.solve(inst, 1, 0)
        out = s.to_json_dict(inst)
        v = validate(inst, out)
        row["shelf_n"] = v["n"] if v["valid"] else None
        row["shelf_valid"] = v["valid"]
        rows.append(row); print(row, flush=True)
    with open(os.path.join(OUT, "bounds.jsonl"), "w") as fo:
        for r in rows:
            fo.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
