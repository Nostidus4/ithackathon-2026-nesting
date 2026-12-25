"""V5-lanes: generalisation of type_bands.py.  The sheet is split into horizontal LANES; each lane holds a sequence of
segments along x; a segment = one large type, one band option (m sub-rows of an exact valid lattice, height h <= lane
height) and an integer piece count.  Exact segment length = count-th smallest piece right end.  A type may be in several
lanes.  Lanes are 1.0005 mm apart (bbox), consecutive segments 1.0005 mm apart in x (bbox): valid and conservative.

Solve: one MILP (scipy/HiGHS) over K lane slots x candidate lane heights; length linearised conservatively
(overhead + count/rate, overhead = max over counts of the exact excess), so a MILP solution is exactly feasible; a second
"optimistic" pass (mean overhead) is tried for n+1 and accepted only if the exact integer lengths fit.  The best plan is
built with shapely and checked pairwise (large-only kit count is then a proven construction).
Output: aggregates only (stdout + results/dataset_analysis/type_lanes.csv).  No piece coordinates are written.
Run   : M2_TMP=<dir with res_*.json> python experiments/analysis/type_lanes.py --inst 596,227,232,441,295
"""
import os
import argparse, csv, json, math, sys, time
from math import gcd
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import large_density_constructive as M  # noqa: E402
from type_bands import solver_n, complete_basis, verify, L_SHEET, W_SHEET, BAND_GAP, RHO_SMALL  # noqa: E402
from shapely import affinity  # noqa: E402

SEG_GAP = 1.0005


def raw_options(P0, r, ridx, imax=4, wmax=3200.0, min_rho=0.60):
    """band options of one lattice WITHOUT the ends arrays (cheap)"""
    mo, _ = M.build_motif(P0, r["kind"], r["th"], r.get("t", (0, 0)))
    A = P0.area
    a = np.array((r["wp"], 0.0)); c = np.array((r["cx"], r["dy"]))
    ncell = len(mo.polys)
    out = []
    for i in range(-imax, imax + 1):
        for j in range(0, imax + 1):
            if gcd(abs(i), j) != 1 or (j == 0 and i != 1):
                continue
            w = i * a + j * c
            lw = float(np.hypot(*w))
            if lw > wmax or lw < 30:
                continue
            kl = complete_basis(i, j)
            if kl is None:
                continue
            z = kl[0] * a + kl[1] * c
            al = math.atan2(w[1], w[0])
            ca, sa = math.cos(-al), math.sin(-al)
            z2 = np.array([ca * z[0] - sa * z[1], sa * z[0] + ca * z[1]])
            if z2[1] < 0:
                z2 = -z2
            zy = float(z2[1]); zx = float(z2[0] % lw)
            if zy < 1.0:
                continue
            rp = [affinity.affine_transform(p_, [ca, -sa, sa, ca, 0, 0]) for p_ in mo.polys]
            bb = np.array([p_.bounds for p_ in rp])
            if float((bb[:, 3] - bb[:, 1]).max()) > W_SHEET:
                continue
            V = int(W_SHEET / zy) + 3
            sub = []
            for v in range(0, V):
                for k in range(ncell):
                    sub.append((v * zy + bb[k, 1], v * zy + bb[k, 3], v * zx + bb[k, 0], bb[k, 2] - bb[k, 0], v, k))
            for k0 in range(ncell):
                yb = bb[k0, 1]
                cand = sorted([s for s in sub if s[0] >= yb - 1e-9], key=lambda s: s[1])
                for m in range(1, len(cand) + 1):
                    h = cand[m - 1][1] - yb
                    if h > W_SHEET:
                        break
                    rho = m * A / (lw * h)
                    if rho < min_rho:
                        continue
                    S = cand[:m]
                    out.append(dict(h=float(h), lw=lw, m=m, rho=rho, rate=m / lw,
                                    ph=np.array([s[2] for s in S]), wd=np.array([s[3] for s in S]),
                                    geo=dict(ridx=ridx, yb=float(yb), zy=zy, zx=zx, al=al, S=[(s[4], s[5]) for s in S])))
    return out


def add_ends(o, jmax):
    ph, wd, lw, m = o["ph"], o["wd"], o["lw"], o["m"]
    U = int(jmax / m) + 8
    steps = lw * np.arange(U)
    best = None
    for phi in set(np.round((-ph) % lw, 6)):
        xs = (ph + phi) % lw
        xs[np.abs(xs - lw) < 1e-6] = 0.0
        ends = np.sort(((xs + wd)[:, None] + steps[None, :]).ravel())[:jmax]
        if best is None:
            best = (ends, np.full(len(ends), phi))
        else:
            better = ends < best[0]
            best = (np.where(better, ends, best[0]), np.where(better, phi, best[1]))
    o["ends"], o["phis"] = best
    cnt = np.arange(1, len(o["ends"]) + 1)
    ex = o["ends"] - cnt / o["rate"]
    o["ov_max"] = float(ex.max()); o["ov_mean"] = float(ex.mean())
    o["ov_mid"] = 0.5 * (o["ov_max"] + o["ov_mean"])


def type_stair(args):
    """Pareto staircase of one type: per integer height the best-rate option, kept only if it beats all lower heights"""
    inst, ti, jmax, tmp = args
    pcs = M.load(inst)
    P0, q = pcs[ti]
    res = json.load(open(f"{tmp}/res_{inst}_{ti}.json"))
    best = {}
    nall = 0
    for ridx, r in enumerate(res["refined"]):
        for o in raw_options(P0, r, ridx):
            nall += 1
            hc = int(math.ceil(o["h"] - 1e-9))
            if hc not in best or o["rate"] > best[hc]["rate"] + 1e-12:
                o["hc"] = hc
                best[hc] = o
    stair = []
    top = 0.0
    for hc in sorted(best):
        if best[hc]["rate"] > top * 1.002:
            top = best[hc]["rate"]
            stair.append(best[hc])
    for o in stair:
        add_ends(o, jmax)
        del o["ph"], o["wd"]
    return ti, stair, nall


def best_for(stair, h):
    """best-rate staircase option with hc <= h"""
    b = None
    for o in stair:
        if o["hc"] <= h:
            b = o
        else:
            break
    return b


def solve_milp(types, q, stairs, heights, K, ncap, ov_key, n_fix=None, tlim=120.0):
    Hn = len(heights); T = len(types)
    cmax = {t: ncap * q[t] for t in types}
    opt = {}
    for hi, h in enumerate(heights):
        for t in types:
            o = best_for(stairs[t], h)
            if o is not None:
                opt[(hi, t)] = o
    nz = K * Hn
    idx_z = lambda l, hi: l * Hn + hi
    cv = {}; yv = {}
    nv = nz
    for l in range(K):
        for (hi, t) in opt:
            cv[(l, hi, t)] = nv; nv += 1
            yv[(l, hi, t)] = nv; nv += 1
    idx_n = nv; nv += 1
    rows = []; cols = []; vals = []; lo = []; hi_ = []
    nr = 0

    def add(entries, lb, ub):
        nonlocal nr
        for c_, v_ in entries:
            rows.append(nr); cols.append(c_); vals.append(v_)
        lo.append(lb); hi_.append(ub); nr += 1

    for l in range(K):
        add([(idx_z(l, hi), 1.0) for hi in range(Hn)], -np.inf, 1.0)
    add([(idx_z(l, hi), heights[hi] + BAND_GAP) for l in range(K) for hi in range(Hn)], -np.inf, W_SHEET + BAND_GAP)
    for (l, hi, t), ci in cv.items():
        yi = yv[(l, hi, t)]
        add([(ci, 1.0), (yi, -float(cmax[t]))], -np.inf, 0.0)
        add([(ci, 1.0), (yi, -1.0)], 0.0, np.inf)
        add([(yi, 1.0), (idx_z(l, hi), -1.0)], -np.inf, 0.0)
    for l in range(K):
        e = []
        for (hi, t), o in opt.items():
            e.append((yv[(l, hi, t)], o[ov_key] + SEG_GAP))
            e.append((cv[(l, hi, t)], 1.0 / o["rate"]))
        add(e, -np.inf, L_SHEET + SEG_GAP)
    for t in types:
        e = [(cv[(l, hi, t)], 1.0) for l in range(K) for (hi, tt) in opt if tt == t]
        e.append((idx_n, -float(q[t])))
        add(e, 0.0, np.inf)
    for l in range(K - 1):
        add([(idx_z(l, hi), float(heights[hi])) for hi in range(Hn)] +
            [(idx_z(l + 1, hi), -float(heights[hi])) for hi in range(Hn)], 0.0, np.inf)
    A = coo_matrix((vals, (rows, cols)), shape=(nr, nv)).tocsr()
    lb = np.zeros(nv); ub = np.ones(nv)
    for (l, hi, t), ci in cv.items():
        ub[ci] = cmax[t]
    cobj = np.zeros(nv)
    if n_fix is None:
        ub[idx_n] = ncap
        cobj[idx_n] = -1.0
    else:
        lb[idx_n] = ub[idx_n] = n_fix
        for (l, hi, t), ci in cv.items():
            o = opt[(hi, t)]
            cobj[ci] = o["h"] / o["rate"]
            cobj[yv[(l, hi, t)]] = o["h"] * o[ov_key]
    res = milp(c=cobj, constraints=LinearConstraint(A, np.array(lo), np.array(hi_)), integrality=np.ones(nv),
               bounds=Bounds(lb, ub), options=dict(time_limit=tlim, disp=False, mip_rel_gap=1e-4))
    if res.x is None:
        return None
    x = res.x
    lanes = []
    for l in range(K):
        hs = [hi for hi in range(Hn) if x[idx_z(l, hi)] > 0.5]
        if not hs:
            continue
        hi = hs[0]
        segs = []
        for t in types:
            if (l, hi, t) in cv and round(x[cv[(l, hi, t)]]) > 0:
                segs.append((t, opt[(hi, t)], int(round(x[cv[(l, hi, t)]]))))
        if segs:
            lanes.append(dict(h=heights[hi], segs=segs))
    return dict(n=int(round(x[idx_n])), lanes=lanes, status=res.status, gap=getattr(res, "mip_gap", None))


def exact_eval(plan, types, q):
    """exact lane lengths; returns (ok, n_exact, stats)"""
    tot = {t: 0 for t in types}
    used = 0.0; waste = 0.0; lmax = 0.0; ok = True
    for ln in plan["lanes"]:
        L = 0.0
        hreal = max(o["h"] for _, o, _ in ln["segs"])
        ln["h_real"] = hreal
        for k, (t, o, c) in enumerate(ln["segs"]):
            if c > len(o["ends"]):
                return False, 0, None
            ls = float(o["ends"][c - 1])
            L += ls + (SEG_GAP if k else 0.0)
            used += ls * o["h"]
            waste += ls * (hreal - o["h"])
            tot[t] += c
        ln["L"] = L
        lmax = max(lmax, L)
        if L > L_SHEET + 1e-7:
            ok = False
    n_ex = min(tot[t] // q[t] for t in types)
    sum_h = sum(ln["h_real"] for ln in plan["lanes"])
    slack = W_SHEET - sum_h - (len(plan["lanes"]) - 1) * BAND_GAP
    if slack < -1e-7:
        ok = False
    return ok, n_ex, dict(used=used, lane_waste=waste, sum_h=sum_h, slack_h=slack, L_max=lmax, tot=tot)


def trim(plan, types, q, n):
    """drop surplus pieces (beyond n*q) from the longest lanes"""
    tot = {t: sum(c for ln in plan["lanes"] for tt, _, c in ln["segs"] if tt == t) for t in types}
    for t in types:
        sur = tot[t] - n * q[t]
        while sur > 0:
            cands = [(ln["L"] if "L" in ln else 0, li, si) for li, ln in enumerate(plan["lanes"])
                     for si, (tt, _, c) in enumerate(ln["segs"]) if tt == t and c > 0]
            if not cands:
                break
            _, li, si = max(cands)
            tt, o, c = plan["lanes"][li]["segs"][si]
            plan["lanes"][li]["segs"][si] = (tt, o, c - 1)
            sur -= 1
    for ln in plan["lanes"]:
        ln["segs"] = [s for s in ln["segs"] if s[2] > 0]
    plan["lanes"] = [ln for ln in plan["lanes"] if ln["segs"]]


def build_seg(P0, refined, o, c, x_base, y_base):
    g = o["geo"]; r = refined[g["ridx"]]
    mo, _ = M.build_motif(P0, r["kind"], r["th"], r.get("t", (0, 0)))
    ca, sa = math.cos(-g["al"]), math.sin(-g["al"])
    rp = [affinity.affine_transform(p_, [ca, -sa, sa, ca, 0, 0]) for p_ in mo.polys]
    bb = [p_.bounds for p_ in rp]
    Lm = float(o["ends"][c - 1]); phi = float(o["phis"][c - 1]); lw = o["lw"]
    out = []
    for (v, k) in g["S"]:
        xs = (v * g["zx"] + bb[k][0] + phi) % lw
        if abs(xs - lw) < 1e-6:
            xs = 0.0
        u = 0
        while xs + (bb[k][2] - bb[k][0]) + u * lw <= Lm + 1e-7:
            out.append(affinity.translate(rp[k], xs - bb[k][0] + u * lw + x_base, v * g["zy"] - g["yb"] + y_base))
            u += 1
    out.sort(key=lambda p_: p_.bounds[2])
    return out[:c]


def build_plan(plan, pcs, refined):
    y = 0.0; allp = []
    for ln in plan["lanes"]:
        x = 0.0
        for (t, o, c) in ln["segs"]:
            allp += build_seg(pcs[t][0], refined[t], o, c, x, y)
            x += float(o["ends"][c - 1]) + SEG_GAP
        y += ln["h_real"] + BAND_GAP
    return allp


def pick_heights(stairs, types, maxh):
    hs = sorted({o["hc"] for t in types for o in stairs[t]})
    if len(hs) > maxh:
        # keep per type the staircase points with the best area efficiency (rho), then fill up
        sc = {}
        for t in types:
            for o in stairs[t]:
                sc[o["hc"]] = max(sc.get(o["hc"], 0.0), o["rho"])
        hs = sorted(sorted(hs, key=lambda h: -sc[h])[:maxh])
    return hs


def run(inst, tmp, workers, K, maxh, tlim):
    t0 = time.time()
    pcs = M.load(inst)
    tot = sum(g.area * qq for g, qq in pcs)
    types = [i for i, (g, qq) in enumerate(pcs) if g.area * qq / tot >= 0.08]
    q = {t: pcs[t][1] for t in types}
    A_large = sum(pcs[t][0].area * q[t] for t in types)
    A_small = tot - A_large
    ns = solver_n(inst)
    ncap = ns + 4
    from multiprocessing import Pool
    with Pool(min(workers, len(types))) as pool:
        rs = pool.map(type_stair, [(inst, t, ncap * q[t], tmp) for t in types])
    stairs = {t: s for t, s, _ in rs}
    refined = {t: json.load(open(f"{tmp}/res_{inst}_{t}.json"))["refined"] for t in types}
    heights = pick_heights(stairs, types, maxh)
    n_all_h = len({o["hc"] for t in types for o in stairs[t]})
    notes = []
    if n_all_h > len(heights):
        notes.append(f"heights pruned {n_all_h}->{len(heights)}")

    def proven(plan, n):
        trim(plan, types, q, n)
        ok, n_ex, st = exact_eval(plan, types, q)
        return (ok and n_ex >= n), st

    # pass A: conservative overheads, maximise n
    best_n = 0
    pa = solve_milp(types, q, stairs, heights, K, ncap, "ov_max", tlim=tlim)
    if pa is not None and pa["n"] > 0:
        exact_eval(pa, types, q)
        ok, st = proven(pa, pa["n"])
        if ok:
            best_n = pa["n"]
        notes.append(f"passA n={pa['n']} exact_ok={ok} status={pa['status']}")
    # pass B: optimistic overheads for higher n, accepted only when exactly feasible
    n_try = best_n + 1
    while n_try <= ncap:
        ok = False
        for key in ("ov_mean", "ov_mid"):
            pb = solve_milp(types, q, stairs, heights, K, ncap, key, n_fix=n_try, tlim=tlim)
            if pb is None:
                notes.append(f"passB n={n_try} {key} infeasible/none")
                break
            exact_eval(pb, types, q)
            ok, st = proven(pb, n_try)
            notes.append(f"passB n={n_try} {key} exact_ok={ok} Lmax={st['L_max']:.0f} slack={st['slack_h']:.0f}")
            if ok:
                break
        if not ok:
            break
        best_n = n_try
        n_try += 1
    rows = []
    summ = dict(inst=inst, solver_n=ns, n_large_only=best_n if best_n else None)
    for n in sorted({best_n, ns, ns + 1}):
        if n <= 0 or n > best_n:
            rows.append(dict(inst=inst, n=n, solver_n=ns, feasible_large=0))
            continue
        plan = None
        for key in ("ov_mean", "ov_mid", "ov_max"):   # min used area at fixed n; keep the first exactly feasible
            p = solve_milp(types, q, stairs, heights, K, ncap, key, n_fix=n, tlim=tlim)
            if p is None:
                continue
            exact_eval(p, types, q)
            ok, st = proven(p, n)
            if ok:
                plan = (p, st, key)
                break
        if plan is None:
            rows.append(dict(inst=inst, n=n, solver_n=ns, feasible_large=0, note="area pass failed"))
            continue
        p, st, key = plan
        allp = build_plan(p, pcs, refined)
        md, bad = verify(allp)
        free = L_SHEET * W_SHEET - st["used"]
        need = n * A_small / free if A_small > 0 else 0.0
        desc = " | ".join(
            f"lane h{ln['h_real']:.0f} L{ln['L']:.0f}: " + ", ".join(f"t{t} m{o['m']} c{c} len{o['ends'][c-1]:.0f} rho{o['rho']:.3f}"
                                                                     for t, o, c in ln["segs"]) for ln in p["lanes"])
        rows.append(dict(inst=inst, n=n, solver_n=ns, feasible_large=1, n_lanes=len(p["lanes"]), sum_h=st["sum_h"],
                         slack_h=st["slack_h"], lane_waste_area=st["lane_waste"], free_area=free,
                         small_area=n * A_small, need_small_density=need, need_small_density_065=0.65 * need,
                         L_max=st["L_max"], rho_large_used=n * A_large / st["used"], share_large=A_large / tot,
                         n_pieces=len(allp), n_expected=n * sum(q.values()), min_dist=md, violations=bad,
                         ov=key, lanes=desc))
    summ.update(heights=len(heights), stair={t: len(stairs[t]) for t in types}, notes=notes, secs=round(time.time() - t0))
    return rows, summ


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", default="596,227,232,441,295")
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--lanes", type=int, default=6)
    ap.add_argument("--maxh", type=int, default=36)
    ap.add_argument("--tlim", type=float, default=90.0)
    ap.add_argument("--out", default=os.path.join(M.ROOT, "results/dataset_analysis/type_lanes.csv"))
    a = ap.parse_args()
    tmp = os.environ.get("M2_TMP") or os.path.join(M.ROOT, "results/bench/v5_bands/ld")  # same relative path on Windows and macOS
    allrows = []
    for inst in a.inst.split(","):
        rows, summ = run(inst, tmp, a.workers, a.lanes, a.maxh, a.tlim)
        allrows += rows
        for r in rows:
            if r.get("feasible_large"):
                print(f"{inst} n={r['n']} (solver {r['solver_n']}) lanes={r['n_lanes']} sum_h={r['sum_h']:.0f} slack={r['slack_h']:.0f} "
                      f"Lmax={r['L_max']:.0f} rho_large_used={r['rho_large_used']:.3f} lane_waste={r['lane_waste_area']:.0f} "
                      f"free={r['free_area']:.0f} need_small={r['need_small_density']:.3f} (x0.65 {r['need_small_density_065']:.3f}) "
                      f"pieces={r['n_pieces']}/{r['n_expected']} min_dist={r['min_dist']:.4f} viol={r['violations']}\n    {r['lanes']}", flush=True)
            else:
                print(f"{inst} n={r['n']} (solver {r['solver_n']}) not feasible large-only {r.get('note','')}", flush=True)
        print("SUMMARY", json.dumps(summ), flush=True)
    keys = []
    for r in allrows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(a.out, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys)
        wr.writeheader()
        for r in allrows:
            wr.writerow(r)
    print("wrote", a.out)
