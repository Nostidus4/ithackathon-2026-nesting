"""V5-bands: large piece types as horizontal BANDS (lanes along the 6000 mm sheet length), offline, aggregates only.

Question (not computed in V3-M2, see its section 3 "Not done: ... type bands along x"): if every large type gets its own
band [y_t, y_t + h_t] x [0, 6000] filled with a strip-commensurate (double) lattice, the ragged section ends of M2
(300-380 mm per section, added up along x) lie side by side instead of end to end.  Does that give more kits?

Input : per-type lattices of `large_density_constructive.py` (res_<inst>_<type>.json in $M2_TMP, exact valid lattices).
Method: for every lattice and every primitive horizontal period w, a band option = m consecutive sub-rows of the
        lattice (height h, exact), with the exact number of whole pieces inside [0, L] (ragged ends counted exactly).
        Per kit count n: choose one option per type, sum of heights + 1 mm between bands <= 1500, every band holds
        n*q pieces within 6000 mm, minimising the used area sum(L_t * h_t) (min-plus DP over the height budget).
        Free area = sheet - used band rectangles.  The small types (share < 8 %) must fit into it:
        need = n * A_small / free  (the packing density the small pieces would have to reach there).
Output: aggregates on stdout and results/dataset_analysis/type_bands.csv.  No piece coordinates are written.
Run   : M2_TMP=<dir with res_*.json> python experiments/analysis/type_bands.py --inst 596,227,232,441,295
"""
import os
import argparse, csv, json, math, sys, time
from math import gcd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import large_density_constructive as M  # noqa: E402
from shapely import affinity  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402

L_SHEET = 6000.0
W_SHEET = 1500.0
GAP = 1.0
BAND_GAP = 1.0005          # y distance between the bounding boxes of two bands
RHO_SMALL = 0.80           # density the small types are assumed to reach in free rectangles (decision threshold)


def solver_n(inst):
    p = os.path.join(M.ROOT, "results/dataset_analysis/upper_bounds.csv")
    for r in csv.DictReader(open(p)):
        if r["set"] == f"set_{int(inst):06d}":
            return int(r["n_best_known"])
    raise KeyError(inst)


def complete_basis(i, j):
    for k_ in range(-15, 16):
        for l_ in range(-15, 16):
            if i * l_ - j * k_ == 1:
                return k_, l_
    return None


def band_options(P0, r, n_targets, q, imax=4, wmax=3200.0, min_rho=0.60):
    """all band options of one refined lattice r.  Returns list of dicts with h, lw, m, rho, Lmin (per target), geo"""
    mo, _ = M.build_motif(P0, r["kind"], r["th"], r.get("t", (0, 0)))
    A = P0.area
    a = np.array((r["wp"], 0.0)); c = np.array((r["cx"], r["dy"]))
    ncell = len(mo.polys)
    out = []
    jmax_need = max(n_targets) * q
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
            bb = np.array([p_.bounds for p_ in rp])          # xlo, ylo, xhi, yhi
            hmax_piece = float((bb[:, 3] - bb[:, 1]).max())
            if hmax_piece > W_SHEET:
                continue
            V = int(W_SHEET / zy) + 3
            sub = []                                          # (ylo, top, xphase, width, v, k)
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
                    ph = np.array([s[2] for s in S]); wd = np.array([s[3] for s in S])
                    if wd.max() > L_SHEET:
                        continue
                    U = int(jmax_need / m) + 8
                    steps = lw * np.arange(U)
                    best = None
                    for phi in set(np.round((-ph) % lw, 6)):   # one sub-row flush with x = 0
                        xs = (ph + phi) % lw
                        xs[np.abs(xs - lw) < 1e-6] = 0.0
                        ends = np.sort(((xs + wd)[:, None] + steps[None, :]).ravel())[:jmax_need]
                        if best is None:
                            best = (ends, np.full(len(ends), phi))
                        else:
                            better = ends < best[0]
                            best = (np.where(better, ends, best[0]), np.where(better, phi, best[1]))
                    ends, phis = best
                    lmin = {}
                    for n in n_targets:
                        t = n * q
                        lmin[n] = (float(ends[t - 1]), float(phis[t - 1])) if t <= len(ends) else (1e18, 0.0)
                    out.append(dict(h=float(h), lw=lw, m=m, rho=rho, lmin=lmin,
                                    geo=dict(r=r, i=i, j=j, k0=k0, yb=float(yb), zy=zy, zx=zx, al=al,
                                             S=[(s[4], s[5]) for s in S])))
    return out


def type_options(args):
    inst, ti, n_targets, tmp = args
    pcs = M.load(inst)
    P0, q = pcs[ti]
    res = json.load(open(f"{tmp}/res_{inst}_{ti}.json"))
    opts = []
    for r in res["refined"]:
        opts += band_options(P0, r, n_targets, q)
    return ti, opts


def solve_n(types, opts, n):
    """min-plus DP over the height budget.  Returns None or dict(choice per type, used area, sum h)"""
    T = len(types)
    B = int(math.floor(W_SHEET - (T - 1) * BAND_GAP))
    INF = 1e30
    f = []; arg = []
    for ti in types:
        fa = np.full(B + 1, INF); ia = np.full(B + 1, -1, dtype=np.int64)
        for idx, o in enumerate(opts[ti]):
            Lm = o["lmin"][n][0]
            if Lm > L_SHEET + 1e-9:
                continue
            hc = int(math.ceil(o["h"] - 1e-9))
            if hc > B:
                continue
            used = Lm * o["h"]
            if used < fa[hc]:
                fa[hc] = used; ia[hc] = idx
        for hh in range(1, B + 1):                            # prefix min: any option not taller than hh
            if fa[hh - 1] < fa[hh]:
                fa[hh] = fa[hh - 1]; ia[hh] = ia[hh - 1]
        f.append(fa); arg.append(ia)
    G = f[0].copy()
    back = []
    for k in range(1, T):
        Gn = np.full(B + 1, INF); bk = np.zeros(B + 1, dtype=np.int64)
        for Ht in range(B + 1):
            v = G[:Ht + 1][::-1] + f[k][:Ht + 1]              # G[Ht-h] + f_k[h]
            hbest = int(v.argmin())
            Gn[Ht] = v[hbest]; bk[Ht] = hbest
        back.append(bk); G = Gn
    if G[B] >= INF / 2:
        return None
    choice = {}
    Ht = B
    for k in range(T - 1, 0, -1):
        hk = int(back[k - 1][Ht])
        choice[types[k]] = opts[types[k]][int(arg[k][hk])]
        Ht -= hk
    choice[types[0]] = opts[types[0]][int(arg[0][Ht])]
    return dict(choice=choice, used=float(G[B]), sum_h=sum(o["h"] for o in choice.values()))


def build_band(P0, o, n, q, y_base):
    """the n*q pieces of band option o (shapely), band bottom at y_base"""
    g = o["geo"]; r = g["r"]
    mo, _ = M.build_motif(P0, r["kind"], r["th"], r.get("t", (0, 0)))
    ca, sa = math.cos(-g["al"]), math.sin(-g["al"])
    rp = [affinity.affine_transform(p_, [ca, -sa, sa, ca, 0, 0]) for p_ in mo.polys]
    bb = [p_.bounds for p_ in rp]
    Lm, phi = o["lmin"][n]
    lw = o["lw"]
    out = []
    for (v, k) in g["S"]:
        xs = (v * g["zx"] + bb[k][0] + phi) % lw
        if abs(xs - lw) < 1e-6:
            xs = 0.0
        u = 0
        while xs + (bb[k][2] - bb[k][0]) + u * lw <= Lm + 1e-7:
            out.append(affinity.translate(rp[k], xs - bb[k][0] + u * lw, v * g["zy"] - g["yb"] + y_base))
            u += 1
    out.sort(key=lambda p_: p_.bounds[2])
    return out[:n * q]


def verify(pieces):
    tree = STRtree(pieces)
    mind = 1e9; bad = 0
    for idx, gm in enumerate(pieces):
        b = gm.bounds
        if b[0] < -1e-6 or b[1] < -1e-6 or b[2] > L_SHEET + 1e-6 or b[3] > W_SHEET + 1e-6:
            bad += 1
        for jdx in tree.query(gm.buffer(1.5)):
            if jdx <= idx:
                continue
            d = gm.distance(pieces[jdx])
            mind = min(mind, d)
            if d < GAP - 1e-6:
                bad += 1
    return mind, bad


def run(inst, tmp, workers, span):
    pcs = M.load(inst)
    tot = sum(g.area * q for g, q in pcs)
    types = [i for i, (g, q) in enumerate(pcs) if g.area * q / tot >= 0.08]
    A_large = sum(pcs[t][0].area * pcs[t][1] for t in types)
    A_small = tot - A_large
    ns = solver_n(inst)
    n_targets = list(range(max(1, ns - span), ns + span + 1))
    t0 = time.time()
    from multiprocessing import Pool
    with Pool(min(workers, len(types))) as pool:
        opts = dict(pool.map(type_options, [(inst, t, n_targets, tmp) for t in types]))
    rows = []
    for n in n_targets:
        s = solve_n(types, opts, n)
        row = dict(inst=inst, n=n, solver_n=ns, n_types_large=len(types), share_large=A_large / tot)
        if s is None:
            row.update(feasible_large=0)
            rows.append(row)
            continue
        free = L_SHEET * W_SHEET - s["used"]
        slack = W_SHEET - s["sum_h"] - (len(types) - 1) * BAND_GAP
        need = n * A_small / free
        row.update(feasible_large=1, sum_h=s["sum_h"], slack_h=slack, free_area=free,
                   end_free_area=free - slack * L_SHEET, small_area=n * A_small, need_small_density=need,
                   need_small_density_065=0.65 * need,
                   L_max=max(o["lmin"][n][0] for o in s["choice"].values()),
                   rho_large_used=n * A_large / s["used"],
                   bands=";".join(f"t{t}:m{o['m']}:h{o['h']:.0f}:L{o['lmin'][n][0]:.0f}:rho{o['rho']:.3f}"
                                  for t, o in s["choice"].items()))
        # exact check of the constructed large-only layout
        y = 0.0; allp = []
        for t in types:
            o = s["choice"][t]
            allp += build_band(pcs[t][0], o, n, pcs[t][1], y)
            y += o["h"] + BAND_GAP
        md, bad = verify(allp)
        row.update(n_pieces=len(allp), n_expected=n * sum(pcs[t][1] for t in types), min_dist=md, violations=bad)
        rows.append(row)
    ok = [r for r in rows if r.get("feasible_large") and r["violations"] == 0 and r["n_pieces"] == r["n_expected"]]
    summ = dict(inst=inst, solver_n=ns,
                n_large_only=max((r["n"] for r in ok), default=None),
                n_smalls_full=max((r["n"] for r in ok if r["need_small_density"] <= RHO_SMALL), default=None),
                n_smalls_065=max((r["n"] for r in ok if r["need_small_density_065"] <= RHO_SMALL), default=None),
                n_options={t: len(opts[t]) for t in types}, secs=round(time.time() - t0))
    return rows, summ


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", default="596,227,232,441,295")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--span", type=int, default=3, help="kit counts solver_n-span .. solver_n+span")
    ap.add_argument("--out", default=os.path.join(M.ROOT, "results/dataset_analysis/type_bands.csv"))
    a = ap.parse_args()
    tmp = os.environ.get("M2_TMP") or os.path.join(M.ROOT, "results/bench/v5_bands/ld")  # same relative path on Windows and macOS
    allrows = []; summs = []
    for inst in a.inst.split(","):
        rows, summ = run(inst, tmp, a.workers, a.span)
        allrows += rows; summs.append(summ)
        for r in rows:
            if r.get("feasible_large"):
                print(f"{inst} n={r['n']:>2} (solver {r['solver_n']}) sum_h={r['sum_h']:.0f} slack={r['slack_h']:.0f} "
                      f"Lmax={r['L_max']:.0f} rho_large_used={r['rho_large_used']:.3f} need_small={r['need_small_density']:.2f} "
                      f"(x0.65: {r['need_small_density_065']:.2f}) pieces={r['n_pieces']}/{r['n_expected']} "
                      f"min_dist={r['min_dist']:.4f} viol={r['violations']} | {r['bands']}", flush=True)
            else:
                print(f"{inst} n={r['n']:>2} (solver {r['solver_n']}) large-only bands do not fit", flush=True)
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
