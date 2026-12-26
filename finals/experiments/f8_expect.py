"""Expected order-level gain of chains from measured seam gains (upper-bound model, see issue #52).
python experiments/f8_expect.py COLS_DIR SEAM_JSONL [fraction-column: aa|best]"""
import sys, json, math, collections
sys.path.insert(0, "."); sys.path.insert(0, "experiments")
from f8_seam import load
import numpy as np
from server.planner import Column
cd, js = sys.argv[1], sys.argv[2]; sel = sys.argv[3] if len(sys.argv) > 3 else "best"
R = collections.defaultdict(dict)
for l in open(js):
    r = json.loads(l)
    if r.get("seam"): R[r["name"]][r["kind"]] = (r["base"] - r["seam"]) / r["base"]
tot = collections.defaultdict(lambda: [0.0, 0.0])
for nm in sorted(R):
    o, P = load(nm, cd); g = max(R[nm].get(k, 0) for k in ("aa", "aA", "Aa")) if sel == "best" else R[nm].get("aa", 0)
    g = max(g, 0)
    for cap in (None, 8000, 6000):
        base = {n: c for n, c in P.cols.items() if cap is None or c.L <= cap}
        def fab(cols):
            P.lim["max_length"] = cap; v, sol = P.ip(list(cols), [c.L for c in cols.values()], limit=3, gap=1e-5); return v
        f0 = fab(base)
        for K in ((1,), (1, 2), (1, 2, 3, 4), (1, 2, 3, 4, 6, 8)):
            cols = {}
            for n, c in base.items():
                for k in K:
                    L = k * c.L * (1 - g * (k - 1) / k * 2) if k > 1 else c.L   # saving per seam = g*2L, (k-1) seams
                    if k > 1: L = k * c.L - (k - 1) * g * 2 * c.L
                    nn = tuple(k * v for v in n)
                    if any(v > q for v, q in zip(nn, P.q)) or (cap and L > cap): continue
                    if nn not in cols or cols[nn].L > L: cols[nn] = Column(nn, L)
            f1 = fab(cols); u0 = P.total_area / (f0 * o.W); u1 = P.total_area / (f1 * o.W)
            print(f"{nm:8s} cap {cap or 'inf':>5} chains<= {max(K)} seam g={g*100:.3f}% util {u0:.4f} -> {u1:.4f}  ({(u1-u0)*100:+.3f} pts)")
            t = tot[(cap, max(K))]; t[0] += P.total_area; t[1] += f1 * o.W; tot[(cap, max(K), "b")][0] += P.total_area; tot[(cap, max(K), "b")][1] += f0 * o.W
for k, v in sorted(tot.items(), key=str):
    if len(k) == 2: b = tot[k + ("b",)]; print("TOTAL", k, "base %.4f chain %.4f diff %+.3f pts" % (b[0] / b[1], v[0] / v[1], (v[0] / v[1] - b[0] / b[1]) * 100))
