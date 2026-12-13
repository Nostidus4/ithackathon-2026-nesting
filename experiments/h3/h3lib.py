"""H3 kit-aware sparrow: helpers (sparrow runner w/ warm start, block replication with sliding compaction).

Frame: our frame (x in [0,6000], y in [0,1500]).  Sparrow frame conventions as in experiments/sparrow_ref/convert.py.
"""
from __future__ import annotations
import json, math, os, subprocess, sys, time, shutil
import numpy as np
import shapely
from shapely.ops import unary_union
from shapely import affinity

ROOT = "/Users/mac/Documents/ITHackathon"
sys.path.insert(0, f"{ROOT}/src")
sys.path.insert(0, f"{ROOT}/experiments/sparrow_ref")
from convert import SEP, from_sparrow, to_sparrow  # noqa: E402
from nesting.instance import load_instance  # noqa: E402
from nesting.solution import Solution, Placement, materialise  # noqa: E402
from nesting.validate import validate  # noqa: E402

BIN = f"{ROOT}/external/sparrow_h3/sparrow"
GAP = 1.0
WORKERS = 2
YS = 0.003   # y-slack: container height shrunk by 2*YS (f32 round-off in sparrow can exceed edge by ~1e-3)


def inst_path(s):
    return f"{ROOT}/data/official_repo/train/{s}.json"


# ---------------------------------------------------------------- sparrow runner
def to_sparrow_placed(inst, sol: Solution, sep=SEP):
    """our placements -> sparrow placed_items (inverse of from_sparrow)."""
    items = []
    for pl in sol.placements:
        t = inst.pieces[pl.type_index]
        c, s = math.cos(pl.theta), math.sin(pl.theta)
        g = t.centroid
        trx = pl.tx + sep - (c * g[0] - s * g[1])
        try_ = pl.ty + sep - YS - (s * g[0] + c * g[1])
        items.append({"item_id": t.index,
                      "transformation": {"rotation": math.degrees(pl.theta) % 360.0, "translation": [trx, try_]}})
    return items


def sp_run(inst, m, tlim, wd, seed=0, init: Solution | None = None, init_width=None, workers=WORKERS):
    """Run sparrow on m kits. Returns dict(sol, xmax, wall, sp_width). init: warm-start Solution (our frame) with m kits
    (sets may overlap), init_width = sparrow strip width to start at."""
    os.makedirs(wd, exist_ok=True)
    d = to_sparrow(inst, m)
    d["strip_height"] -= 2 * YS
    if init is not None:
        d = dict(d)
        d["solution"] = {"strip_width": float(init_width),
                         "layout": {"container_id": 0, "placed_items": to_sparrow_placed(inst, init), "density": 0.5},
                         "density": 0.5, "run_time_sec": 0}
    inp = f"{wd}/input.json"
    json.dump(d, open(inp, "w"))
    outd = f"{wd}/output"
    shutil.rmtree(outd, ignore_errors=True)
    t0 = time.time()
    p = subprocess.run([BIN, "-i", inp, "-t", str(int(tlim)), "--workers", str(workers), "-s", str(seed)],
                       cwd=wd, capture_output=True, text=True)
    wall = time.time() - t0
    outp = f"{outd}/final_{d['name']}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        return dict(ok=False, wall=wall, err=p.stderr[-400:] + p.stdout[-400:])
    out = json.load(open(outp))
    sol, xmax = from_sparrow(inst, m, out)
    sol = Solution([Placement(p.set_id, p.type_index, p.theta, p.tx, p.ty + YS) for p in sol.placements])
    shutil.rmtree(f"{outd}/sols_{d['name']}", ignore_errors=True)
    return dict(ok=True, sol=sol, xmax=xmax, wall=wall, sp_width=out["solution"]["strip_width"])


# ---------------------------------------------------------------- geometry
def polys(inst, sol, dx=0.0):
    return [shapely.Polygon(materialise(inst, pl) + np.array([dx, 0.0])) for pl in sol.placements]


def shifted(sol: Solution, dx, kit_off=0):
    return Solution([Placement(p.set_id + kit_off, p.type_index, p.theta, p.tx + dx, p.ty) for p in sol.placements])


def xrange_(inst, sol):
    b = [shapely.Polygon(materialise(inst, pl)).bounds for pl in sol.placements]
    return min(x[0] for x in b), max(x[2] for x in b)


def slide_left(fixed_geom, mov_polys, start_dx, step=3.0, target=GAP + 0.003, floor=-1e9):
    """Slide a rigid group (list of polygons already at x-offset 0) to the left from start_dx until contact.
    Returns the smallest dx with dist >= target (scan with `step`, then bisection)."""
    mov = unary_union(mov_polys)
    ok = start_dx
    dx = start_dx - step
    bad = None
    while dx > floor:
        if fixed_geom.distance(affinity.translate(mov, dx, 0)) < target:
            bad = dx
            break
        ok = dx
        dx -= step
    if bad is None:
        return ok
    lo, hi = bad, ok   # lo bad, hi ok
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        if fixed_geom.distance(affinity.translate(mov, mid, 0)) >= target:
            hi = mid
        else:
            lo = mid
    return hi


def period(inst, block: Solution):
    """Smallest dx such that block and block+dx are >= GAP apart (sliding from separated position)."""
    ps = polys(inst, block)
    u = unary_union(ps)
    x0, x1 = u.bounds[0], u.bounds[2]
    start = (x1 - x0) + GAP + 0.01
    return slide_left(u, ps, start), x0, x1


def replicate(inst, block: Solution, r, p, nk):
    """r copies of a block of nk kits, spaced p apart (block assumed at its own coordinates)."""
    out = Solution()
    for i in range(r):
        out.placements += shifted(block, i * p, i * nk).placements
    return out


def extent(inst, sol):
    return xrange_(inst, sol)


def fix_y(inst, sol):
    """f32 round-off in sparrow can leave pieces ~1e-4 outside [0,W]; rigidly shift all y if there is room."""
    b = [shapely.Polygon(materialise(inst, pl)).bounds for pl in sol.placements]
    if not b:
        return sol
    ymin, ymax = min(x[1] for x in b), max(x[3] for x in b)
    dy = 0.0
    if ymin < 0:
        dy = -ymin + 1e-6
    elif ymax > inst.W:
        dy = inst.W - ymax - 1e-6
    if dy == 0.0:
        return sol
    return Solution([Placement(p.set_id, p.type_index, p.theta, p.tx, p.ty + dy) for p in sol.placements])


def finalize(inst, sol, label=None):
    """validate exactly; return dict."""
    sol = fix_y(inst, sol.complete_sets(inst))
    j = sol.to_json_dict(inst)
    v = validate(inst, j)
    lo, hi = xrange_(inst, sol) if sol.placements else (0, 0)
    return dict(n=sol.n_sets, valid=v["valid"], min_gap=v["min_gap_found"], xmax=hi, xmin=lo,
                fits=(hi <= inst.L and lo >= 0), errors=v["errors"][:3])
