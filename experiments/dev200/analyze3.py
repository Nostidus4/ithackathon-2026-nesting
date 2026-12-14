"""Density-based view (rho = n*kitA/(xmax*W)) and near-miss conversion value. Single-threaded."""
import json, sys, numpy as np
from scipy import stats
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/dev200")
from common import OUT
R = json.load(open(f"{OUT}/per_set.json")); S = sorted(R)
out = []; P = lambda *a: out.append(" ".join(str(x) for x in a))
UB = np.array([R[s]["UB"] for s in S]); A = np.array([R[s]["kitA"] for s in S])
best = np.array([max(R[s]["new"]["n"], R[s]["base"]["n"]) for s in S])
cfgb = ["new" if R[s]["new"]["n"] >= R[s]["base"]["n"] else "base" for s in S]
xm = np.array([R[s][c]["xmax"] for s, c in zip(S, cfgb)])
rho = best * A / (xm * 1500); rho6 = best * A / (6000 * 1500)
P("density rho=n*A/(xmax*1500) best-of-two: mean %.4f sd %.4f ; n*A/(6000*1500) mean %.4f ; UB-ceiling mean %.4f" % (rho.mean(), rho.std(), rho6.mean(), (UB * A / 9e6).mean()))
conc = np.array([R[s]["concav"] for s in S])
for nm, x in (("concav", conc), ("UB", UB), ("kit_frac", np.array([R[s]["kit_frac"] for s in S])), ("maxpiece_area_share", np.array([R[s]["maxpiece_area_share"] for s in S])), ("types", np.array([R[s]["types"] for s in S])), ("Q", np.array([R[s]["Q"] for s in S]))):
    r, p = stats.spearmanr(x, rho); P("Spearman rho(density) vs %-20s %+.3f p=%.2g" % (nm, r, p))
P("density by concavity tercile:", [round(float(rho[(conc >= lo) & (conc <= hi)].mean()), 4) for lo, hi in zip(np.quantile(conc, [0, 1/3, 2/3]), np.quantile(conc, [1/3, 2/3, 1]))], "edges", np.round(np.quantile(conc, [0, 1/3, 2/3, 1]), 3))
nuw = best / UB
P("share of sets with best n/UB < 0.80: %d ; <0.82: %d ; >=0.88: %d" % ((nuw < 0.8).sum(), (nuw < 0.82).sum(), (nuw >= 0.88).sum()))
for lo, hi in ((0, 12), (12, 20), (20, 30), (30, 1000)):
    m = (UB >= lo) & (UB < hi); P("UB[%d,%d): sets %d mean best n/UB %.4f sd %.4f ; mean density %.4f ; mean granularity 1/UB %.4f" % (lo, hi, m.sum(), nuw[m].mean(), nuw[m].std(), rho[m].mean(), (1 / UB[m]).mean()))
# bottom-20 density
order = np.argsort(nuw + 1e-6 * rho)[:20]
P("bottom-20 by best n/UB: mean density %.4f vs all %.4f ; median UB %d ; #UB<=16: %d ; mean concav %.3f (all %.3f)" % (rho[order].mean(), rho.mean(), np.median(UB[order]), (UB[order] <= 16).sum(), conc[order].mean(), conc.mean()))
# bottom-20 by density (true packing weakness)
od = np.argsort(rho)[:20]
P("-- 20 lowest-DENSITY sets (best config): set UB n rho Q types concav kit% maxpiece%")
for i in od: s = S[i]; P(s, UB[i], best[i], "%.3f" % rho[i], R[s]["Q"], R[s]["types"], "%.3f" % conc[i], "%.1f" % (100 * R[s]["kit_frac"]), "%.1f" % (100 * R[s]["maxpiece_area_share"]))
P("20 lowest-density: mean concav %.3f UB %.1f Q %.1f maxpiece%% %.1f ; all: %.3f %.1f %.1f %.1f" % (conc[od].mean(), UB[od].mean(), np.mean([R[S[i]]["Q"] for i in od]), 100*np.mean([R[S[i]]["maxpiece_area_share"] for i in od]), conc.mean(), UB.mean(), np.mean([R[s]["Q"] for s in S]), 100*np.mean([R[s]["maxpiece_area_share"] for s in S])))
# value of converting near misses (new excess)
ex = np.array([R[s]["new"]["excess"] for s in S]); nn = np.array([R[s]["new"]["n"] for s in S])
for lo, hi in ((0, 30), (30, 120), (120, 240)):
    m = (ex > lo) & (ex <= hi) & (nn < UB); P("excess (%d,%d] mm: %d sets, value of 1 kit each = +%.4f n/UB (avg over 200 sets)" % (lo, hi, m.sum(), (1 / UB[m]).sum() / 200))
open(f"{OUT}/report3.txt", "w").write("\n".join(out)); print("\n".join(out))
