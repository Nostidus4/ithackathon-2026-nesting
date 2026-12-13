"""Module tiling ("cluster-then-pack") nesting solver — research prototype.

Pipeline
  1. optional pairwise clustering of the pieces of ONE kit (cluster = super piece)
  2. module search: pack m kits into a PERIODIC strip (cylinder in x, period P, height H):
     a randomised greedy BL-NFP packer is run for decreasing P  -> minimal pitch P*
     (the pitch automatically accounts for interlocking of consecutive modules)
  3. tile the module c times along x (and k rows along y), then greedily fill the ragged
     end with whole kits using the same NFP engine with the tile as obstacles
  4. exact verification with shapely on the ORIGINAL polygons; offending kits are dropped.
"""
from __future__ import annotations

import json
import math
import os
import random
import time
import functools
from dataclasses import dataclass, field, replace
from typing import List

import numpy as np
from shapely.geometry import Polygon
from shapely import STRtree

from nesting import Solution
from nesting.solution import materialise, Placement
from .engine import Engine, SC

ANGLES4 = [0.0, math.pi / 2, math.pi, 3 * math.pi / 2]
ANGLES2 = [0.0, math.pi]
ANGLES8 = [k * math.pi / 4 for k in range(8)]
ROW_GAP = 1010  # um between stacked rows


@dataclass
class Cfg:
    ms: tuple = (1, 2, 3)          # module sizes to try
    rows: tuple = (1,)             # number of stacked rows per module column
    cluster: bool = False
    angles: tuple = tuple(ANGLES4)
    tile: bool = True              # False => plain greedy kit-by-kit (no module)
    search_frac: float = 0.55      # fraction of the time spent in module search
    name: str = "mt"
    # module-search knobs
    noise: float = 0.35
    clu_thresh: float = 0.7
    clu_gain: float = 500.0
    clu_max: int = 99


INFO = {}   # diagnostics of the last solve()


# ---------------------------------------------------------------------------------- helpers
def _score_pick(eng, item, angles, rect_fn, obstacles, wy, wr, extra_ok=None):
    """Best (score, shape, tx, ty) over the item's rotations (BL-like score)."""
    best = None
    for phi in angles:
        sh = eng.shape(item, phi)
        if extra_ok is not None and not extra_ok(sh):
            continue
        rect = rect_fn(sh)
        pts = eng.free_points(sh, rect, obstacles)
        if pts is None:
            continue
        sc = pts[:, 0] + wr * sh.bb[2] + wy * pts[:, 1]
        k = int(np.argmin(sc))
        v = float(sc[k])
        if best is None or v < best[0]:
            best = (v, sh, int(pts[k, 0]), int(pts[k, 1]))
    return best


def _bounds_rect(x0, x1, y0, y1):
    """Reference-point rect so that ORIGINAL bbox lies inside [x0,x1]x[y0,y1] (um)."""
    def f(sh):
        return (int(math.ceil(x0 - sh.bb[0])), int(math.ceil(y0 - sh.bb[1])),
                int(math.floor(x1 - sh.bb[2])), int(math.floor(y1 - sh.bb[3])))
    return f


def _seq(items_per_kit, m, rng, noise):
    """Randomised descending-area order over m kits (item-major mixing)."""
    lst = []
    for j in range(m):
        for it in items_per_kit:
            lst.append((it, j))
    keyed = [(it.area * math.exp(noise * rng.gauss(0, 1)) if noise > 0 else it.area, rng.random(), it, j)
             for it, j in lst]
    keyed.sort(key=lambda z: (-z[0], z[1]))
    return [(it, j) for _, _, it, j in keyed]


# ---------------------------------------------------------------------------------- cyl pack
def pack_cyl(eng, seq, P, H, angles, wy, wr, deadline):
    """Greedy BL packing of seq into periodic strip (period P um, height H um).
    Returns list of (shape, tx, ty, kit) or None."""
    placed = []
    obstacles = []
    maxw = max(eng.shape(e[0], angles[0]).w for e in seq) if seq else 0
    K = int(maxw // P) + 1 if P < 10**8 else 0
    shifts = range(-K, K + 1)
    for e in seq:
        it, j = e[0], e[1]
        angs = e[2] if len(e) > 2 else angles
        if time.time() > deadline:
            return None
        def rect_fn(sh, P=P):
            return (0, int(math.ceil(0 - sh.bb[1])), P, int(math.floor(H - sh.bb[3])))
        okf = (lambda sh: eng.self_ok(sh, P)) if P < 10**8 else None
        b = _score_pick(eng, it, angs, rect_fn, obstacles, wy, wr, okf)
        if b is None:
            return None
        _, sh, tx, ty = b
        placed.append((sh, tx, ty, j))
        for s in shifts:
            obstacles.append((sh, tx + s * P, ty))
    return placed


def module_extent(placed):
    x0 = min(tx + sh.ob[0] for sh, tx, ty, j in placed)
    x1 = max(tx + sh.ob[2] for sh, tx, ty, j in placed)
    return x0, x1


def P_scale(b):
    return b['P'] * 0.3


def search_module(eng, kit_items, m, H, angles, t_budget, rng, noise, resort_p=0.4):
    """Return dict(P, placed, history)."""
    t_end = time.time() + t_budget
    BIG = 10 ** 9
    best = None
    # initial strip packing (non periodic) with a few orders
    tries = 0
    while best is None or (time.time() < t_end and tries < 3):
        seq = _seq(kit_items, m, rng, 0.0 if tries == 0 else noise)
        wy = rng.choice([0.02, 0.1, 0.4])
        pl = pack_cyl(eng, seq, BIG, H, angles, wy, 0.0, t_end + 30)
        tries += 1
        if pl is not None:
            x0, x1 = module_extent(pl)
            P = x1 - x0
            if best is None or P < best["P"]:
                best = dict(P=P, placed=pl, wy=wy)
        if tries > 20 and best is None:
            return None
    best["P0"] = best["P"]
    att = succ = 0
    delta = 0.02
    WYS = [0.02, 0.1, 0.4, 1.0, 3.0, -0.1, -0.4, -1.0]
    while time.time() < t_end:
        Pt = int(best["P"] * (1 - delta * rng.uniform(0.3, 1.5)))
        wy = rng.choice(WYS)
        wr = rng.choice([0.0, 0.0, 1.0])
        if rng.random() < resort_p:
            # re-pack in the order of the current best layout (position-sorted), same rotations (+- 180)
            pl = best["placed"]
            kx = rng.choice([0, 1, 2])
            def key(z):
                sh, tx, ty, j = z
                v = (tx, ty, -ty)[kx] + rng.gauss(0, 0.03 * P_scale(best))
                return v
            order = sorted(pl, key=key)
            seq = [(sh.item, j, [sh.phi]) for sh, tx, ty, j in order]
        else:
            seq = _seq(kit_items, m, rng, noise * rng.choice([0, 0.5, 1, 1.5]))
        att += 1
        pl = pack_cyl(eng, seq, Pt, H, angles, wy, wr, t_end + 20)
        if pl is not None:
            best = dict(P=Pt, placed=pl, wy=wy, P0=best["P0"])
            succ += 1
            delta = min(delta * 1.2, 0.04)
        else:
            delta = max(delta * 0.85, 0.002)
    best["att"], best["succ"] = att, succ
    return best


# ---------------------------------------------------------------------------------- tile + fill
def build_tile(eng, inst, module, m, k_rows, H):
    """-> list of (setkey, shape, tx, ty) for all full copies, and (xend)."""
    placed, P = module["placed"], module["P"]
    xmin = min(tx + sh.bb[0] for sh, tx, ty, j in placed)
    shx = int(math.ceil(-xmin))
    xmax = max(tx + shx + sh.bb[2] for sh, tx, ty, j in placed)
    Lum = int(inst.L * SC)
    if Lum - math.ceil(xmax) < 0:
        return [], 0, 0
    c = int((Lum - math.ceil(xmax)) // P) + 1
    out = []
    for r in range(k_rows):
        for ci in range(c):
            for sh, tx, ty, j in placed:
                out.append(((r, ci, j), sh, tx + shx + ci * P, ty + r * (H + ROW_GAP)))
    return out, c, shx


def fill_greedy(eng, inst, kit_items, obstacles, x_front, angles, deadline, rng, max_attempts=10 ** 9):
    """Greedily add whole kits (BL-NFP). obstacles = list of (shape,tx,ty); x_front = right extent (um)
    of what is already placed.  Only the window [front-WIN, L] is searched.  Returns the kits (each a
    list of (shape,tx,ty)) of the best attempt."""
    Lum, Wum = int(inst.L * SC), int(inst.W * SC)
    WIN = 700 * SC
    best_kits = []
    attempt = 0
    base_obs = list(obstacles)
    while attempt < max_attempts and time.time() < deadline:
        attempt += 1
        wy = [0.1, 0.3, 1.0, 0.05][(attempt - 1) % 4]
        wr = 1.0 if attempt % 3 == 0 else 0.0
        noise = 0.0 if attempt == 1 else 0.3
        obs = list(base_obs)
        kits = []
        front = x_front
        while time.time() < deadline:
            ok = False
            for retry in range(3):
                seq = _seq(kit_items, 1, rng, noise if retry == 0 else 0.4)
                tmp, cur = [], list(obs)
                good = True
                rect_fn = _bounds_rect(max(0, front - WIN), Lum, 0, Wum)
                for it, _ in seq:
                    if time.time() > deadline:
                        good = False
                        break
                    b = _score_pick(eng, it, angles, rect_fn, cur, wy, wr)
                    if b is None:
                        good = False
                        break
                    _, sh, tx, ty = b
                    tmp.append((sh, tx, ty))
                    cur.append((sh, tx, ty))
                if good:
                    ok = True
                    break
            if not ok:
                break
            kits.append(tmp)
            obs = cur
            front = max(front, max(tx + sh.ob[2] for sh, tx, ty in tmp))
        if len(kits) > len(best_kits):
            best_kits = kits
    return best_kits


# ---------------------------------------------------------------------------------- clustering
def build_clusters(eng, inst, time_budget, rng, wasted_thresh=0.7, gain_min=500.0, max_pairs=99):
    """Pairwise clustering of the pieces of one kit. Returns list of items (clusters + singles)."""
    from shapely.geometry import MultiPoint
    t_end = time.time() + time_budget
    types = [t for t in inst.pieces if not t.is_circle]
    # hull waste per type
    info = {}
    for t in types:
        P, Q = eng.base[t.index]
        hull = MultiPoint(Q).convex_hull.area
        info[t.index] = (hull, t.area)
    cand = []
    ang_list = [k * math.pi / 6 for k in range(12)]
    # restrict pairs: first by big hull waste
    order = sorted(types, key=lambda t: -(info[t.index][0] - t.area))
    tops = [t.index for t in order[:6]]
    pairs = set()
    for i in tops:
        for t in types:
            a, b = (i, t.index) if i <= t.index else (t.index, i)
            if a == b and inst.pieces[a].quantity < 2:
                continue
            pairs.add((a, b))
    for (i, j) in sorted(pairs):
        if time.time() > t_end:
            break
        itA, itB = eng.single_item(i), eng.single_item(j)
        shA = eng.shape(itA, 0.0)
        best = None
        for ang in ang_list:
            shB = eng.shape(itB, ang)
            paths, _ = eng.nfp(shA, shB)
            outer = max(paths, key=lambda p: len(p)) if paths else None
            if outer is None:
                continue
            sel = outer[:: max(1, len(outer) // 40)]
            A = shA.poly / SC
            Bp = shB.poly / SC
            for tx, ty in sel:
                pts = np.concatenate([A, Bp + [tx / SC, ty / SC]])
                hull = MultiPoint(pts).convex_hull.area
                if best is None or hull < best[0]:
                    best = (hull, ang, tx / SC, ty / SC)
        if best is None:
            continue
        hull = best[0]
        w_cl = hull - (info[i][1] + info[j][1])
        w_ind = (info[i][0] - info[i][1]) + (info[j][0] - info[j][1])
        cand.append((w_cl / max(w_ind, 1e-9), i, j, best, w_ind - w_cl))
    cand.sort(key=lambda z: z[0])
    left = {t.index: t.quantity for t in inst.pieces}
    items = []
    used = []
    for ratio, i, j, best, gain in cand:
        if ratio > wasted_thresh or gain < gain_min or len(set(used)) >= max_pairs:
            continue
        need = {i: 1}
        need[j] = need.get(j, 0) + 1
        if any(left[k] < v for k, v in need.items()):
            continue
        for k, v in need.items():
            left[k] -= v
        _, ang, dx, dy = best
        comps = [(i, 0.0, 0.0, 0.0), (j, ang, dx, dy)]
        # reference of the cluster = G of first comp
        items.append(eng.cluster_item(comps, ("c", i, j, round(ang, 4), round(dx, 3), round(dy, 3))))
        used.append((i, j, round(ratio, 3)))
        # repeat the same pair while quantities allow
        while all(left[k] >= v for k, v in need.items()):
            for k, v in need.items():
                left[k] -= v
            items.append(items[-1])
            used.append((i, j, round(ratio, 3)))
    for t in inst.pieces:
        for _ in range(left[t.index]):
            items.append(eng.single_item(t.index))
    INFO["clusters"] = used
    return items


# ---------------------------------------------------------------------------------- output
def assemble(inst, placed_sets):
    """placed_sets: list of (setid, shape, tx, ty) -> Solution"""
    sol = Solution()
    for sid, sh, tx, ty in placed_sets:
        cs, sn = math.cos(sh.phi), math.sin(sh.phi)
        for ti, ang, dx, dy in sh.item.comps:
            ox, oy = cs * dx - sn * dy, sn * dx + cs * dy
            sol.add(sid, ti, ang + sh.phi, tx / SC + ox, ty / SC + oy)
    return sol


def verify(inst, sol):
    """Exact check on original polygons; drop offending sets. Returns (sol, n_dropped)."""
    pls = sol.placements
    polys = []
    for p in pls:
        v = materialise(inst, p)
        polys.append(Polygon(v))
    bad = set()
    for p, g in zip(pls, polys):
        x0, y0, x1, y1 = g.bounds
        if x0 < -1e-7 or y0 < -1e-7 or x1 > inst.L + 1e-7 or y1 > inst.W + 1e-7:
            bad.add(p.set_id)
    tree = STRtree(polys)
    a, b = tree.query(polys, predicate="dwithin", distance=1.0)
    for i, j in zip(a, b):
        if i < j:
            if polys[i].distance(polys[j]) < 0.9999995:
                bad.add(pls[i].set_id)
                bad.add(pls[j].set_id)
    if bad:
        sol = Solution([p for p in pls if p.set_id not in bad])
    return sol, len(bad)


# ---------------------------------------------------------------------------------- driver
def _run(inst, T, seed, cfg: Cfg):
    t0 = time.time()
    rng = random.Random(seed)
    eng = Engine(inst)
    INFO.clear()
    INFO["cfg"] = cfg.name
    deadline = t0 + T * 0.86 - 1.0
    angles = list(cfg.angles)
    # --- kit items
    if cfg.cluster:
        kit_items = build_clusters(eng, inst, min(0.1 * T, 15), rng, cfg.clu_thresh, cfg.clu_gain, cfg.clu_max)
    else:
        kit_items = [eng.single_item(t.index) for t in inst.pieces for _ in range(t.quantity)]
    kit_items.sort(key=lambda it: -it.area)
    INFO["n_items"] = len(kit_items)
    Wum = int(inst.W * SC)
    results = []   # (n, tile list, fills, desc)
    best = (0, [], [], "none")
    if not cfg.tile:
        kits = fill_greedy(eng, inst, kit_items, [], 0, angles, deadline, rng)
        ps = []
        for ki, kit in enumerate(kits):
            for sh, tx, ty in kit:
                ps.append((("g", ki), sh, tx, ty))
        INFO["desc"] = "greedy"
        sol, nd = verify(inst, assemble(inst, ps))
        INFO["dropped"] = nd
        return sol.complete_sets(inst)
    configs = [(m, k) for k in cfg.rows for m in cfg.ms]
    n_cfg = len(configs)
    t_search_total = (deadline - time.time()) * cfg.search_frac
    # weight: bigger modules cost more
    w = [1.0 + 0.5 * (m - 1) for m, k in configs]
    mods = []
    for (m, k), wi in zip(configs, w):
        tb = t_search_total * wi / sum(w)
        H = int((Wum - (k - 1) * ROW_GAP) // k)
        mod = search_module(eng, kit_items, m, H, angles, tb, rng, cfg.noise)
        if mod is None:
            continue
        mods.append((m, k, H, mod))
        INFO.setdefault("modules", []).append(dict(m=m, k=k, P=mod["P"] / SC, P0=mod["P0"] / SC,
                                                   att=mod.get("att"), succ=mod.get("succ"),
                                                   dens=inst.A_set * m / (mod["P"] / SC * inst.W)))
    # --- evaluate tile + quick fill
    t_eval_total = max(deadline - time.time(), 1.0)
    evals = []
    for idx, (m, k, H, mod) in enumerate(mods):
        tile, c, shx = build_tile(eng, inst, mod, m, k, H)
        n_tile = c * m * k
        # choose how many copies to keep: c or c-1 (and the fill takes the rest)
        tb_each = t_eval_total * 0.6 / max(len(mods), 1)
        cand_best = None
        for drop in (0, 1):
            cc = c - drop
            if cc < 0:
                continue
            tl = [z for z in tile if z[0][1] < cc]
            obs = [(sh, tx, ty) for _, sh, tx, ty in tl]
            xfront = max((tx + sh.ob[2] for sh, tx, ty in obs), default=0)
            if cc == 0:
                xfront = 0
            kits = fill_greedy(eng, inst, kit_items, obs, xfront, angles,
                               min(deadline, time.time() + tb_each / 2), rng, max_attempts=2)
            n = cc * m * k + len(kits)
            if cand_best is None or n > cand_best[0]:
                cand_best = (n, tl, kits)
        n, tl, kits = cand_best
        evals.append((n, idx, tl, kits))
        INFO.setdefault("evals", []).append(dict(m=m, k=k, c=c, n_tile=n_tile, n=n,
                                                 fill=len(kits)))
        if n > best[0]:
            best = (n, tl, kits, "m%d_k%d" % (m, k), idx)
    # --- extra fill attempts on best
    if best[0] > 0 and time.time() < deadline - 1:
        n0, tl, kits0, desc, idx = best
        obs = [(sh, tx, ty) for _, sh, tx, ty in tl]
        xfront = max((tx + sh.ob[2] for sh, tx, ty in obs), default=0)
        kits = fill_greedy(eng, inst, kit_items, obs, xfront, angles, deadline, rng)
        if len(kits) > len(kits0):
            best = (n0 - len(kits0) + len(kits), tl, kits, desc, idx)
    INFO["desc"] = best[3] if len(best) > 3 else "none"
    ps = [(("t",) + sk, sh, tx, ty) for sk, sh, tx, ty in best[1]]
    for ki, kit in enumerate(best[2]):
        for sh, tx, ty in kit:
            ps.append((("f", ki), sh, tx, ty))
    # map set keys to ints
    ids, ps2 = {}, []
    for sk, sh, tx, ty in ps:
        ps2.append((ids.setdefault(sk, len(ids) + 1), sh, tx, ty))
    sol, nd = verify(inst, assemble(inst, ps2))
    INFO["dropped"] = nd
    INFO["time"] = time.time() - t0
    return sol.complete_sets(inst)


def make_solver(**kw):
    cfg = Cfg(**kw)
    def solve(instance, time_limit_s, seed):
        sol = _run(instance, time_limit_s, seed, cfg)
        d = os.environ.get("MT_INFO_DIR")
        if d:
            try:
                os.makedirs(d, exist_ok=True)
                INFO["n"] = sol.n_sets
                with open(os.path.join(d, "%s__%s.json" % (instance.name, cfg.name)), "w") as f:
                    json.dump(INFO, f, default=float)
            except Exception:
                pass
        return sol
    solve.cfg = cfg
    return solve


# default / named configurations --------------------------------------------------------
solve = make_solver(ms=(1, 2, 3), rows=(1,), cluster=False, name="best")
solve_m1 = make_solver(ms=(1,), rows=(1,), name="m1")
solve_m2 = make_solver(ms=(2,), rows=(1,), name="m2")
solve_m3 = make_solver(ms=(3,), rows=(1,), name="m3")
solve_m4 = make_solver(ms=(4,), rows=(1,), name="m4")
solve_m1_clu = make_solver(ms=(1,), rows=(1,), cluster=True, name="m1_clu")
solve_m2_clu = make_solver(ms=(2,), rows=(1,), cluster=True, name="m2_clu")
solve_m1_cluf = make_solver(ms=(1,), rows=(1,), cluster=True, clu_thresh=1.5, clu_gain=-1e12, clu_max=3, name="m1_cluf")
solve_m2_cluf = make_solver(ms=(2,), rows=(1,), cluster=True, clu_thresh=1.5, clu_gain=-1e12, clu_max=3, name="m2_cluf")
solve_rows2 = make_solver(ms=(1, 2), rows=(2,), name="rows2")
solve_greedy = make_solver(tile=False, name="greedy")
