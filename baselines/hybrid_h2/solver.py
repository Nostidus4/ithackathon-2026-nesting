"""H2: large pieces structured first (periodic module), small pieces fill the holes afterwards.

1. split piece instances of one kit into LARGE (top area ranks until cum. area >= thr) and SMALL
2. module search (B's periodic cylinder BL-NFP search) on the LARGE items of m kits -> pitch P
3. small pieces of m kits are packed INTO the holes of the periodic large layout (cylinder, K shifts),
   criterion 'bl' (min x) or 'contact' (max enclosure = area of buffered piece overlapping obstacles)
4. tile c copies along x; whole-kit top-up in the tail; kit identity is arbitrary: N = min_t floor(cnt_t/q_t)
5. exact shapely verification per piece, recompute N, assign set ids.
"""
from __future__ import annotations
import json, math, os, random, time
from dataclasses import dataclass
import numpy as np
from shapely.geometry import Polygon
from shapely import STRtree

from nesting import Solution
from nesting.solution import materialise
from module_tiling.engine import Engine, SC
from module_tiling.solver import (search_module, pack_cyl, build_tile, _score_pick, _bounds_rect, _seq,
                                  ANGLES4)

ANGLES8 = [k * math.pi / 4 for k in range(8)]
INFO = {}


@dataclass
class Cfg:
    thr: float = 0.8
    ms: tuple = (1, 2, 3)
    fs: tuple = (1.0, 1.025, 1.05, 1.08)
    crit: str = "bl"            # small-piece criterion: bl | contact
    search_frac: float = 0.75
    name: str = "h2"
    small_angles: int = 8
    mix_crit: bool = True
    mode: str = "two_phase"
    f0: float = 1.25
    max_fill: int = 30


def split_items(inst, thr):
    types = sorted(inst.pieces, key=lambda t: -t.area)
    tot = sum(t.area * t.quantity for t in types)
    cum, large = 0.0, []
    for t in types:
        if cum >= thr * tot - 1e-9 and large:
            break
        large.append(t.index)
        cum += t.area * t.quantity
    return set(large)


def _polyf(sh, tx, ty):
    return Polygon(sh.poly / SC + np.array([tx, ty]) / SC)


def pick_small(eng, it, angles, rect_fn, obstacles, crit, rng, okf, obs_polys):
    """Best (score, shape, tx, ty) for a small piece."""
    best = None
    for phi in angles:
        sh = eng.shape(it, phi)
        if okf is not None and not okf(sh):
            continue
        pts = eng.free_points(sh, rect_fn(sh), obstacles)
        if pts is None:
            continue
        if crit == "bl":
            sc = pts[:, 0] + 0.1 * pts[:, 1]
            k = int(np.argmin(sc))
            v = float(sc[k])
            cand = (v, sh, int(pts[k, 0]), int(pts[k, 1]))
        else:
            n = len(pts)
            order = np.argsort(pts[:, 0] + 0.1 * pts[:, 1])
            idx = list(order[:3])
            if n > 3:
                idx += list(rng.sample(range(n), min(12, n)))
            cand = None
            for k in idx:
                tx, ty = int(pts[k, 0]), int(pts[k, 1])
                g = _polyf(sh, tx, ty)
                buf = g.buffer(4.0)
                bx = buf.bounds
                con = 0.0
                for og in obs_polys:
                    ob = og.bounds
                    if ob[0] > bx[2] or ob[2] < bx[0] or ob[1] > bx[3] or ob[3] < bx[1]:
                        continue
                    con += buf.intersection(og).area
                # edges of sheet
                v = -con + 0.02 * (tx / SC)
                if cand is None or v < cand[0]:
                    cand = (v, sh, tx, ty)
        if cand is not None and (best is None or cand[0] < best[0]):
            best = cand
    return best


def period_fill(eng, large_pl, P, H, smalls, angles, crit, rng, deadline):
    """smalls: list of items (to place). Returns list of placed (sh,tx,ty,0) added into periodic strip."""
    maxw = max([sh.w for sh, *_ in large_pl] + [eng.shape(s, angles[0]).w for s in smalls] + [0])
    K = int(maxw // P) + 1
    shifts = range(-K, K + 1)
    obstacles = []
    obs_polys = []
    for sh, tx, ty, j in large_pl:
        for s in shifts:
            obstacles.append((sh, tx + s * P, ty))
            if crit != "bl":
                obs_polys.append(_polyf(sh, tx + s * P, ty))
    added = []
    for it in smalls:
        if time.time() > deadline:
            break
        def rect_fn(sh):
            return (0, int(math.ceil(0 - sh.bb[1])), P, int(math.floor(H - sh.bb[3])))
        okf = lambda sh: eng.self_ok(sh, P)
        b = pick_small(eng, it, angles, rect_fn, obstacles, crit, rng, okf, obs_polys)
        if b is None:
            continue
        _, sh, tx, ty = b
        added.append((sh, tx, ty, 0))
        for s in shifts:
            obstacles.append((sh, tx + s * P, ty))
            if crit != "bl":
                obs_polys.append(_polyf(sh, tx + s * P, ty))
    return added


def counts_of(pl):
    c = {}
    for sh, tx, ty in pl:
        t = sh.item.comps[0][0]
        c[t] = c.get(t, 0) + 1
    return c


def n_kits(inst, cnt):
    return min(cnt.get(t.index, 0) // t.quantity for t in inst.pieces)


def topup(eng, inst, obs, angles_l, angles_s, large, deadline, rng, attempts=2):
    """Add pieces needed for kits N+1, N+2, ... (BL-NFP, window behind the front). obs: list (sh,tx,ty).
    Returns best list of added (sh,tx,ty)."""
    Lum, Wum = int(inst.L * SC), int(inst.W * SC)
    WIN = 700 * SC
    cnt0 = counts_of(obs)
    front0 = max((tx + sh.ob[2] for sh, tx, ty in obs), default=0)
    best_added, best_n = [], n_kits(inst, cnt0)
    for att in range(attempts):
        if time.time() > deadline:
            break
        wy = [0.1, 0.3][att % 2]
        cur = list(obs)
        added = []
        cnt = dict(cnt0)
        front = front0
        while time.time() < deadline:
            N = n_kits(inst, cnt)
            need = []
            for t in inst.pieces:
                d = (N + 1) * t.quantity - cnt.get(t.index, 0)
                for _ in range(max(d, 0)):
                    need.append(t)
            need.sort(key=lambda t: -t.area * (1 + 0.3 * rng.random() * att))
            rect_fn = _bounds_rect(max(0, front - WIN), Lum, 0, Wum)
            tmp, ok = [], True
            cc = list(cur)
            for t in need:
                if time.time() > deadline:
                    ok = False
                    break
                it = eng.single_item(t.index)
                angs = angles_l if t.index in large else angles_s
                b = _score_pick(eng, it, angs, rect_fn, cc, wy, 0.0)
                if b is None:
                    ok = False
                    break
                _, sh, tx, ty = b
                tmp.append((sh, tx, ty))
                cc.append((sh, tx, ty))
            if not ok:
                break
            added += tmp
            cur = cc
            for sh, tx, ty in tmp:
                tt = sh.item.comps[0][0]
                cnt[tt] = cnt.get(tt, 0) + 1
            front = max(front, max(tx + sh.ob[2] for sh, tx, ty in tmp))
        n = n_kits(inst, cnt)
        if n > best_n:
            best_n, best_added = n, added
    return best_added, best_n


def verify_pieces(inst, plist):
    """plist: list of (type, phi, tx_mm, ty_mm). Drop violators (one per bad pair). returns kept list."""
    from nesting.solution import Placement
    polys = [Polygon(materialise(inst, Placement(0, t, phi, tx, ty))) for t, phi, tx, ty in plist]
    bad = set()
    for i, g in enumerate(polys):
        x0, y0, x1, y1 = g.bounds
        if x0 < -1e-7 or y0 < -1e-7 or x1 > inst.L + 1e-7 or y1 > inst.W + 1e-7:
            bad.add(i)
    tree = STRtree(polys)
    a, b = tree.query(polys, predicate="dwithin", distance=1.0)
    for i, j in zip(a, b):
        if i < j and i not in bad and j not in bad:
            if polys[i].distance(polys[j]) < 0.9999995:
                bad.add(j)
    return [p for k, p in enumerate(plist) if k not in bad], len(bad)


def finalize(inst, items):
    """items: list of (sh,tx,ty) -> Solution with arbitrary set assignment, verified."""
    pl = [(sh.item.comps[0][0], sh.phi, tx / SC, ty / SC) for sh, tx, ty in items]
    pl, nd = verify_pieces(inst, pl)
    cnt = {}
    for t, *_ in pl:
        cnt[t] = cnt.get(t, 0) + 1
    N = n_kits(inst, cnt)
    sol = Solution()
    seen = {}
    for t, phi, tx, ty in pl:
        k = seen.get(t, 0)
        seen[t] = k + 1
        q = inst.pieces[t].quantity
        if k < N * q:
            sol.add(k // q + 1, t, phi, tx, ty)
    return sol.complete_sets(inst), nd


def search_h2(eng, lit, sit, m, H, A4, A_small, crit, t_budget, rng, noise=0.35, P_start=None):
    """Two-phase periodic module search: large items by BL-NFP at pitch Pt, then small items hole-filled in
    the same periodic strip; accept Pt only if ALL small items of the m kits are placed."""
    t_end = time.time() + t_budget
    best = None
    smalls = []
    for _ in range(m):
        smalls += sit
    att = succ = 0
    # phase 0: find a feasible start pitch
    Pt = P_start
    WYS = [0.02, 0.1, 0.4, 1.0, 3.0, -0.1, -0.4, -1.0]
    tries = 0
    def attempt(Pt, seq, wy, wr):
        pl = pack_cyl(eng, seq, Pt, H, A4, wy, wr, t_end + 5)
        if pl is None:
            return None
        sm = sorted(smalls, key=lambda i: -i.area * math.exp(noise * 0.5 * rng.gauss(0, 1)))
        added = period_fill(eng, pl, Pt, H, sm, A_small, crit, rng, t_end + 5)
        if len(added) < len(smalls):
            return None
        return dict(P=Pt, placed=pl + added, large=pl, wy=wy)
    while best is None and time.time() < t_end:
        tries += 1
        seq = _seq(lit, m, rng, 0.0 if tries == 1 else noise)
        r = attempt(Pt, seq, rng.choice([0.02, 0.1, 0.4]), 0.0)
        att += 1
        if r is not None:
            best = r
            succ += 1
        elif tries % 3 == 0:
            Pt = int(Pt * 1.05)
    if best is None:
        return None
    best["P0"] = best["P"]
    delta = 0.02
    while time.time() < t_end:
        Pt = int(best["P"] * (1 - delta * rng.uniform(0.3, 1.5)))
        wy = rng.choice(WYS)
        wr = rng.choice([0.0, 0.0, 1.0])
        if rng.random() < 0.4:
            order = sorted(best["large"], key=lambda z: (z[1], z[2], -z[2])[rng.choice([0, 1, 2])] + rng.gauss(0, 0.03 * best["P"] * 0.3))
            seq = [(sh.item, j, [sh.phi]) for sh, tx, ty, j in order]
        else:
            seq = _seq(lit, m, rng, noise * rng.choice([0, 0.5, 1, 1.5]))
        att += 1
        r = attempt(Pt, seq, wy, wr)
        if r is not None:
            r["P0"] = best["P0"]
            best = r
            succ += 1
            delta = min(delta * 1.2, 0.04)
        else:
            delta = max(delta * 0.85, 0.002)
    best["att"], best["succ"] = att, succ
    return best


def _run(inst, T, seed, cfg):
    t0 = time.time()
    rng = random.Random(seed)
    eng = Engine(inst)
    INFO.clear()
    deadline = t0 + T * 0.86 - 1.0
    large = split_items(inst, cfg.thr)
    INFO["large_types"] = sorted(large)
    lit = [eng.single_item(t.index) for t in inst.pieces if t.index in large for _ in range(t.quantity)]
    sit = [eng.single_item(t.index) for t in inst.pieces if t.index not in large for _ in range(t.quantity)]
    lit.sort(key=lambda i: -i.area)
    sit.sort(key=lambda i: -i.area)
    Wum = int(inst.W * SC)
    Lum = int(inst.L * SC)
    A4 = ANGLES4
    A8 = ANGLES8[:cfg.small_angles] if cfg.small_angles <= 8 else ANGLES8
    A_small = A8 if cfg.small_angles >= 8 else A4
    # ---- phase 1: large-only module search -> pitch P_L (lower bound); phase 2: two-phase search
    mods = []
    if cfg.mode == "two_phase":
        t_pre = (deadline - time.time()) * 0.08
        t_two = (deadline - time.time()) * cfg.search_frac
        w = [1.0 + 0.5 * (m - 1) for m in cfg.ms]
        for m, wi in zip(cfg.ms, w):
            pre = search_module(eng, lit, m, Wum, A4, t_pre * wi / sum(w), rng, 0.35)
            if pre is None:
                continue
            mod = search_h2(eng, lit, sit, m, Wum, A4, A_small, cfg.crit, t_two * wi / sum(w), rng,
                            P_start=int(pre["P"] * cfg.f0))
            if mod is not None:
                mods.append((m, mod))
        INFO["modules"] = [dict(m=m, P=mod["P"] / SC, P0=mod["P0"] / SC, att=mod.get("att"), succ=mod.get("succ"),
                                dens=inst.A_set * m / (mod["P"] / SC * inst.W)) for m, mod in mods]
        cands = [(m, mod, 1.0) for m, mod in mods]
    else:
        t_search = (deadline - time.time()) * cfg.search_frac
        w = [1.0 + 0.5 * (m - 1) for m in cfg.ms]
        for m, wi in zip(cfg.ms, w):
            mod = search_module(eng, lit, m, Wum, A4, t_search * wi / sum(w), rng, 0.35)
            if mod is not None:
                mods.append((m, mod))
        INFO["modules"] = [dict(m=m, P=mod["P"] / SC) for m, mod in mods]
        cands = [(m, mod, f) for m, mod in mods for f in cfg.fs]
    best = (-1, None, "none")
    t_eval = max(deadline - time.time(), 1.0)
    evs = []
    ang16 = [k * math.pi / 8 for k in range(16)]
    for ci, (m, mod, f) in enumerate(cands):
        rem = deadline - time.time()
        if rem < 1:
            break
        slot = min(rem, t_eval / (len(cands) - ci))
        te = time.time() + slot
        if cfg.mode == "two_phase":
            mp2 = dict(P=mod["P"], placed=mod["placed"])
            P = mod["P"]
            nfill = 0
            added = mod["placed"][len(mod["large"]):]
            smalls = added
            bestf = ((m, 0), added)
        else:
            Pbase = mod["P"]
            if f == 1.0:
                mp = mod
            else:
                Pt = int(Pbase * f)
                order = sorted(mod["placed"], key=lambda z: (z[1], z[2]))
                seq = [(sh.item, j, [sh.phi]) for sh, tx, ty, j in order]
                pl = pack_cyl(eng, seq, Pt, Wum, A4, 0.1, 0.0, te)
                if pl is None:
                    continue
                mp = dict(P=Pt, placed=pl)
            P = mp["P"]
            smalls = []
            for j in range(m):
                smalls += sit
            smalls.sort(key=lambda i: -i.area)
            t_fill_end = time.time() + slot * 0.5
            bestf, nfill = None, 0
            while True:
                nfill += 1
                if nfill == 1:
                    angs, crit, sm = A_small, cfg.crit, smalls
                else:
                    angs = rng.choice([A_small, ang16])
                    crit = rng.choice(["bl", "contact"]) if cfg.mix_crit else cfg.crit
                    sm = sorted(smalls, key=lambda i: -i.area * math.exp(0.3 * rng.gauss(0, 1)))
                added = period_fill(eng, mp["placed"], P, Wum, sm, angs, crit, rng, t_fill_end)
                cs = counts_of([(a[0], 0, 0) for a in added])
                sets = min([cs.get(t.index, 0) // t.quantity for t in inst.pieces if t.index not in large] + [m])
                ar = sum(a[0].item.area for a in added)
                key = (sets, ar)
                if bestf is None or key > bestf[0]:
                    bestf = (key, added)
                if sets >= m or time.time() > t_fill_end or nfill >= cfg.max_fill:
                    break
            added = bestf[1]
            mp2 = dict(P=P, placed=list(mp["placed"]) + added)
        tile, c, shx = build_tile(eng, inst, mp2, m, 1, Wum)
        res = None
        for drop in (0, 1):
            cc = c - drop
            if cc < 0:
                continue
            tl = [(sh, tx, ty) for (r, ci_, j), sh, tx, ty in tile if ci_ < cc]
            n0 = n_kits(inst, counts_of(tl))
            add2, n2 = topup(eng, inst, tl, A4, A_small, large, min(deadline, time.time() + max(te - time.time(), 0.5) / 2), rng, 2)
            if res is None or n2 > res[0]:
                res = (n2, tl + add2, dict(m=m, f=f, c=cc, P=P / SC, n_tile=n0, n=n2, nfill=nfill, fill_sets=bestf[0][0],
                                           small_in_period=len(added), small_per_period_needed=len(smalls)))
        if res is not None:
            evs.append(res[2])
            if res[0] > best[0]:
                best = (res[0], res[1], res[2])
    INFO["evals"] = evs
    if best[1] is None:
        best = (0, [], {})
    sol, nd = finalize(inst, best[1])
    INFO["chosen"] = best[2]
    INFO["dropped"] = nd
    INFO["time"] = time.time() - t0
    INFO["_best_items"] = None
    return sol


def make_solver(**kw):
    cfg = Cfg(**kw)

    def solve(instance, time_limit_s, seed):
        sol = _run(instance, time_limit_s, seed, cfg)
        d = os.environ.get("H2_INFO_DIR")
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


solve = make_solver(name="t80_bl")
solve_t70 = make_solver(thr=0.7, name="t70_bl")
solve_t90 = make_solver(thr=0.9, name="t90_bl")
solve_contact = make_solver(crit="contact", name="t80_contact")
