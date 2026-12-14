"""Subgroup / timing analysis on top of per_set.json (single-threaded, light)."""
import json, math, sys
import numpy as np
from scipy import stats
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/dev200")
from common import OUT
R = json.load(open(f"{OUT}/per_set.json")); S = sorted(R)
out = []; P = lambda *a: out.append(" ".join(str(x) for x in a))
UB = np.array([R[s]["UB"] for s in S]); nn = np.array([R[s]["new"]["n"] for s in S]); nb = np.array([R[s]["base"]["n"] for s in S])
dn = nn - nb; d = nn / UB - nb / UB
f34 = np.array([sum(b["k"] for b in R[s]["new"]["blocks"] if b["k"] >= 3) / nn[i] for i, s in enumerate(S)])
rng = np.random.default_rng(1)
def boot(x):
    x = np.asarray(x, float); m = x[rng.integers(0, len(x), (10000, len(x)))].mean(1); return np.percentile(m, [2.5, 97.5])
def row(name, m):
    W, T, L = int((dn[m] > 0).sum()), int((dn[m] == 0).sum()), int((dn[m] < 0).sum())
    p = stats.binomtest(W, W + L, .5).pvalue if W + L else float("nan")
    ci = boot(d[m]) if m.sum() > 1 else (float("nan"),) * 2
    P("%-34s sets=%3d mean dn/UB %+.4f CI[%+.4f,%+.4f] sum dn %+d W/T/L %d/%d/%d sign p=%.3f" % (name, m.sum(), d[m].mean(), ci[0], ci[1], dn[m].sum(), W, T, L, p))
row("all", np.ones(len(S), bool))
row("new final has no k3/k4 block", f34 == 0)
row("k3/k4 kits 0-50%", (f34 > 0) & (f34 <= .5))
row("k3/k4 kits >50%", f34 > .5)
row("k3/k4 kits >= 25%", f34 >= .25)
row("UB < 25", UB < 25); row("UB >= 25", UB >= 25); row("UB >= 30", UB >= 30)
# k34 vs k12 per-kit width inside the new layouts
r = []
for s in S:
    b = R[s]["new"]["blocks"]
    a12 = [(x["w"], x["k"]) for x in b if x["k"] <= 2]; a34 = [(x["w"], x["k"]) for x in b if x["k"] >= 3]
    if a12 and a34: r.append(sum(w for w, k in a34) / sum(k for w, k in a34) / (sum(w for w, k in a12) / sum(k for w, k in a12)) - 1)
r = np.array(r); P("new layouts using both k12 and k34 blocks: n=%d, per-kit width k34 vs k12 mean %+.2f%% (median %+.2f%%)" % (len(r), 100 * r.mean(), 100 * np.median(r)))
# per-kit width by k, as % of k1 mean (sets using it), kit-weighted
for c in ("new", "base"):
    P(c, "mean per-kit block width by k (mm):", {k: round(float(np.mean([b["w"] / b["k"] for s in S for b in R[s][c]["blocks"] if b["k"] == k])), 1) for k in (1, 2, 3, 4)})
# same-k width noise between configs for k1/k2 blocks in sets where new has no k34 (pure 1 seed vs 2 seeds)
x = []
for i, s in enumerate(S):
    if f34[i] > 0: continue
    def wm(c):
        b = R[s][c]["blocks"]; return sum(y["w"] for y in b) / sum(y["k"] for y in b)
    x.append(wm("new") / wm("base") - 1)
x = np.array(x); P("sets without k34 in new (n=%d): mean per-kit width new/base-1 = %+.3f%% (CI [%+.3f,%+.3f]) sd %.2f%%" % (len(x), 100 * x.mean(), *(100 * boot(x)), 100 * x.std(ddof=1)))
x2 = []
for i, s in enumerate(S):
    if f34[i] == 0: continue
    def wm(c):
        b = R[s][c]["blocks"]; return sum(y["w"] for y in b) / sum(y["k"] for y in b)
    x2.append(wm("new") / wm("base") - 1)
x2 = np.array(x2); P("sets with k34 in new (n=%d): mean per-kit width new/base-1 = %+.3f%% (CI [%+.3f,%+.3f]) sd %.2f%%" % (len(x2), 100 * x2.mean(), *(100 * boot(x2)), 100 * x2.std(ddof=1)))
sig = x.std(ddof=1) / math.sqrt(2); P("implied single-run sigma of per-kit width (from sd of paired diff / sqrt2): %.2f%%" % (100 * sig))
for m, e in ((2, 0.5642), (4, 1.0294), (8, 1.4236)): P("  E[best of %d seeds] narrower than 1 seed: %.2f%%  -> as n/UB pts via elasticity ~0.87 pt per 1%%: %.2f pt" % (m, 100 * sig * e, 100 * sig * e * 0.87))
# timing
for c in ("new", "base"):
    last = np.array([R[s][c]["last_commit_t"] for s in S]); P(c, "time of last commit: quantiles 10/25/50/75/90/100", np.round(np.quantile(last, [.1, .25, .5, .75, .9, 1]), 1))
    for t in (10, 20, 40, 60):
        P("   %s: sets where final n was already reached at t<=%d s: %d/200" % (c, t, int((last <= t).sum())))
# n over time: mean n/UB reached at t
def n_at(c, s, t):
    cm = R[s][c]["commits"]; v = R[s][c]["fallback"]
    for tt, n, _ in cm:
        if tt <= t: v = n
    return v
for t in (5, 10, 20, 40, 60, 80, 97):
    P("t=%3d s mean n/UB new %.4f base %.4f" % (t, np.mean([n_at("new", s, t) / R[s]["UB"] for s in S]), np.mean([n_at("base", s, t) / R[s]["UB"] for s in S])))
# phase B
gb = np.array([R[s]["new"]["n"] - R[s]["new"]["nA"] for s in S]); P("phase B: +%d kits in %d sets; excess<=30mm sets: %d, of which gained %d" % (gb.sum(), (gb > 0).sum(), sum(1 for s in S if (R[s]["new"]["excess"] or 1e9) <= 30), sum(1 for s in S if (R[s]["new"]["excess"] or 1e9) <= 30 and R[s]["new"]["n"] > R[s]["new"]["nA"])))
ex = np.array([R[s]["new"]["excess"] for s in S])
for lo, hi in ((0, 30), (30, 60), (60, 120), (120, 240), (240, 1e9)):
    m = (ex > lo) & (ex <= hi); P("excess (%d,%g] mm: %d sets, phase B gained in %d" % (lo, hi, m.sum(), int((gb[m] > 0).sum())))
# final composition share of loss sets
P("per-set at-UB-1:", int((nn == UB - 1).sum()), "sets new n = UB-1; n=UB-2:", int((nn == UB - 2).sum()))
open(f"{OUT}/report2.txt", "w").write("\n".join(out)); print("\n".join(out))
