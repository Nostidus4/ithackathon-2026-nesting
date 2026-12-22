"""LP / column-generation 'cutting stock' ceiling over band configurations (rows of one type stacked to <= 1500)."""
import sys, json, math
import numpy as np
from scipy.optimize import linprog
sys.path.insert(0, '.')
from composer import *
from ceiling import band_table, GAPY

RHO_SMALL = 0.83


def items_for(inst, d6, ltypes, Lsec=None, kappa=1.0):
    items = []   # (type, Heff, rate, meta)
    for t in ltypes:
        r = d6[t]; Pv = np.array(r['centered_vertices'])
        lats = [dict(l, cell=l['cell']) for l in r['double']] + [dict(l, cell=l['cell']) for l in r['single']]
        its = []
        for lat in lats:
            for b in band_table(Pv, r['area'], lat):
                rr = b['rate'] * (max(0.0, 1 - kappa * b['alen'] / Lsec) if Lsec else 1.0)
                if rr > 0: its.append((int(math.ceil(b['H'] + GAPY)), rr, b))
        # Pareto prune per type: for each Heff keep max rate, then drop dominated
        its.sort(key=lambda x: (x[0], -x[1]))
        keep, best = [], -1
        for h, rate, b in its:
            if rate > best + 1e-12: keep.append((t, h, rate, b)); best = rate
        items += keep
    return items


def price(items, pi, Hmax=1500):
    """unbounded knapsack: max sum pi[t]*rate over sum H <= Hmax. returns value, list of item idx"""
    H = np.array([it[1] for it in items]); v = np.array([pi[it[0]] * it[2] for it in items])
    dp = np.zeros(Hmax + 1); arg = np.full(Hmax + 1, -1)
    for h in range(1, Hmax + 1):
        ok = H <= h
        if ok.any():
            cand = np.where(ok, dp[np.clip(h - H, 0, None)] + v, -1)
            j = int(np.argmax(cand))
            if cand[j] > dp[h - 1] + 1e-15: dp[h] = cand[j]; arg[h] = j
            else: dp[h] = dp[h - 1]; arg[h] = -2
    sel, h = [], Hmax
    while h > 0:
        a = arg[h]
        if a == -2: h -= 1; continue
        if a == -1: break
        sel.append(a); h -= H[a]
    return dp[Hmax], sel


def lp_length(inst, d6, ltypes, q, A_small, rho_small=RHO_SMALL, Lsec=None, kappa=1.0):
    """min total length per kit for lattice types via CG; returns (L_lat, configs[(len, [items])], resid_height_mean)"""
    items = items_for(inst, d6, ltypes, Lsec, kappa)
    tix = {t: i for i, t in enumerate(ltypes)}
    # init: single-type configs
    configs = []
    for t in ltypes:
        pi = {u: (1.0 if u == t else 0.0) for u in ltypes}
        v, sel = price(items, pi); configs.append(sel)
    for it in range(60):
        R = np.zeros((len(ltypes), len(configs)))
        for c, sel in enumerate(configs):
            for j in sel: R[tix[items[j][0]], c] += items[j][2]
        res = linprog(np.ones(len(configs)), A_ub=-R, b_ub=-np.array([q[t] for t in ltypes], float), bounds=(0, None), method='highs')
        pi = {t: -res.ineqlin.marginals[tix[t]] for t in ltypes}
        v, sel = price(items, pi)
        if v <= 1.0 + 1e-7: break
        configs.append(sel)
    x = res.x
    out = []
    for c, sel in enumerate(configs):
        if x[c] > 1e-9: out.append((x[c], [(items[j][0], items[j][1], items[j][2], items[j][3]) for j in sel]))
    return res.fun, out


if __name__ == '__main__':
    base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
    SETS = ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
    U = []
    for s in SETS:
        inst, d6 = load_types(s); A = inst.A_set
        lt = [t.index for t in inst.pieces if t.index in d6 and d6[t.index]['double'] and t.area * t.quantity / A >= 0.03]
        q = {t: inst.pieces[t].quantity for t in lt}
        a_small = sum(t.area * t.quantity for t in inst.pieces if t.index not in lt)
        Ll, cfg = lp_length(inst, d6, lt, q, a_small)
        Ls = a_small / (RHO_SMALL * H)
        Lk = Ll + Ls
        util = A / (Lk * H)
        nmax = int(6000 // Lk)
        U.append((base[s]['util'], util))
        print(s, 'L_lat/kit %.1f L_small/kit %.1f -> util_ceiling_LP %.4f  n_max(no end loss) %d  n_base %d ub %d  configs %d' % (Ll, Ls, util, nmax, base[s]['n'], base[s]['ub'], len(cfg)), flush=True)
        for x, sel in sorted(cfg, key=lambda z: -z[0])[:3]:
            print('     len/kit %.1f: ' % x, [(t, h, b['m']) for t, h, rate, b in sel], 'sumH', sum(h for t, h, r, m in sel))
    print('mean base %.4f mean LP ceiling %.4f' % (np.mean([u[0] for u in U]), np.mean([u[1] for u in U])))
