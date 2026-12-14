"""Aggregate results/bench/loss_anatomy/per_set.jsonl -> tables (stdout + results/bench/loss_anatomy/tables.json).
Run:  .venv/bin/python experiments/analysis/loss_anatomy_agg.py
All 'pts' are in n/UB points = area / (A_kit * UB) * 100 (so  n/UB + clearance + free + tail = c/UB, c = L*W/A_kit);
'rho-pts' are percent of the used strip."""
import json, os, collections
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, "results/bench/loss_anatomy")
R = [json.loads(l) for l in open(os.path.join(D, "per_set.jsonl")) if l.strip()]
out = {}
def mean(x): return float(np.mean(x))
f = [r["S"] / (r["A_kit"] * r["UB"]) * 100 for r in R]          # strip-fraction -> n/UB pts
print("sets", len(R))
print("mean n/UB %.4f  mean rho %.4f  mean xmax %.0f  mean UB %.1f" % (mean([r["nUB"] for r in R]), mean([r["rho"] for r in R]), mean([r["xmax"] for r in R]), mean([r["UB"] for r in R])))
print("mean raster P %.4f (exact rho %.4f) ; clear %.4f ; free %.4f" % (mean([r["P_raster"] for r in R]), mean([r["rho"] for r in R]), mean([r["clear_raster"] for r in R]), mean([r["free_raster"] for r in R])))
c_ub = [r["L"] if "L" in r else 6000 for r in R]
tailpts = mean([(r["tail"] * 1500) / (r["A_kit"] * r["UB"]) * 100 for r in R])
cub = mean([6000 * 1500 / (r["A_kit"] * r["UB"]) * 100 for r in R])
print("tail pts %.2f ; c/UB %.2f => rounding %.2f" % (tailpts, cub, cub - 100))

# scale so that P+clear+free = 1 with exact rho
def scaled(r):
    free_tot = 1 - r["rho"] - r["clear_raster"]
    sc = free_tot / r["free_raster"]
    return sc
rows = collections.defaultdict(list)
for r, ff in zip(R, f):
    sc = scaled(r)
    rows["P (=n/UB)"].append(r["rho"] * ff)
    rows["clearance (0.5 mm kerf ring)"].append(r["clear_raster"] * ff)
    rows["free total"].append((1 - r["rho"] - r["clear_raster"]) * ff)
    acc = collections.defaultdict(float)
    for k, v in r["cross"].items():
        loc, size, hull = k.split("|")
        x = v * sc * ff
        for key in ("loc:" + loc, "size:" + size, "hull:" + hull, "loc*size:" + loc + "/" + size, "hull*size:" + hull + "/" + size, "loc*hull:" + loc + "/" + hull):
            acc[key] += x
    for k, v in acc.items():
        rows[k].append(v)
print("\n== Mean over sets, n/UB pts ==")
for k in ["P (=n/UB)", "clearance (0.5 mm kerf ring)", "free total"]:
    print("%-34s %6.2f" % (k, mean(rows[k])))
for pre in ["hull:", "size:", "loc:", "hull*size:", "loc*size:", "loc*hull:"]:
    print("--", pre)
    for k in sorted(k for k in rows if k.startswith(pre)):
        print("   %-40s %6.2f" % (k, mean(rows[k])))
out["anatomy_pts"] = {k: mean(v) for k, v in rows.items()}
# loc area shares & emptiness density
print("\n== Location emptiness (free fraction of the location's own area; interior as reference) ==")
fl = collections.defaultdict(list)
for r in R:
    for k in r["area_loc"]:
        fl[k].append(r["free_loc"][k] / max(r["area_loc"][k], 1e-9)); fl[k + "_area"].append(r["area_loc"][k])
sc_free = mean([scaled(r) for r in R])
for k in ["edge_y", "left", "seam", "interior"]:
    print("%-9s area share %.3f  free frac %.3f (raster, unscaled)" % (k, mean(fl[k + "_area"]), mean(fl[k])))
exc = {}
for k in ["edge_y", "left", "seam"]:
    ex = [(r["free_loc"][k] / max(r["area_loc"][k], 1e-9) - r["free_loc"]["interior"] / r["area_loc"]["interior"]) * r["area_loc"][k] * sc for r, sc in [(r, scaled(r)) for r in R]]
    exc[k] = ex
    print("excess free vs interior, %-7s: %.2f rho-pts  = %.2f n/UB pts" % (k, 100 * mean(ex), mean([e * ff for e, ff in zip(ex, f)])))
out["excess_rho_pts"] = {k: 100 * mean(v) for k, v in exc.items()}
# seam / blocks
print("\n== Blocks ==")
nb = [r["n_blocks"] for r in R]
k2 = sum(1 for r in R for b in r["blocks"] if b["k"] == 2); k1 = sum(1 for r in R for b in r["blocks"] if b["k"] == 1)
print("blocks per set mean %.1f ; k1 %d k2 %d" % (mean(nb), k1, k2))
rb = [sum(b["rho"] * b["w"] for b in r["blocks"]) / r["sum_w"] for r in R]
print("standalone block density (width-weighted) mean %.4f vs composed rho %.4f ; diff %.2f rho-pts" % (mean(rb), mean([r["rho"] for r in R]), 100 * (mean(rb) - mean([r["rho"] for r in R]))))
print("seam_net_mm per boundary (xmax - sum widths)/(nblocks-1): mean %.2f mm" % mean([r["seam_net_mm"] / max(1, r["n_blocks"] - 1) for r in R]))
print("   total seam_net per set mean %.1f mm; sum w mean %.0f" % (mean([r["seam_net_mm"] for r in R]), mean([r["sum_w"] for r in R])))
bw = [b["w"] for r in R for b in r["blocks"] if b["k"] == 1]; bw2 = [b["w"] for r in R for b in r["blocks"] if b["k"] == 2]
print("k1 block width mean %.0f ; k2 %.0f" % (mean(bw), mean(bw2) if bw2 else 0))
rho1 = [b["rho"] for r in R for b in r["blocks"]]
print("block-level standalone density: mean %.4f  sd %.4f  min %.3f max %.3f" % (mean(rho1), np.std(rho1), min(rho1), max(rho1)))
# hull / concavity
print("\n== Concavity ==")
hc = [r["hull_conc_total"] for r in R]; ho = [r["hull_overlap"] for r in R]
print("sum(hull - piece)/S = %.4f ; hull overlap (neighbour inside hull) /S = %.4f ; hull union frac %.4f" % (mean(hc), mean(ho), mean([r["hull_union_frac"] for r in R])))
print("piece/hull area ratio (area-weighted) %.3f" % mean([r["rho"] / (r["rho"] + r["hull_conc_total"]) for r in R]))
# holes
print("\n== Holes (opened >=20 mm wide pockets; area in mm^2) ==")
allh = []
for r in R:
    sm = min(v["area"] for v in r["fits"].values())
    allh.append((r["set"], len(r["holes20_areas"]), sum(r["holes20_areas"]), sum(a >= sm for a in r["holes20_areas"]), sm, r["S"]))
print("per set mean #holes20 %.1f, total area %.0f mm2 (%.2f%% of strip)" % (mean([h[1] for h in allh]), mean([h[2] for h in allh]), 100 * mean([h[2] / h[5] for h in allh])))
print("mean #holes20 with area >= smallest piece area %.1f" % mean([h[3] for h in allh]))
sizes = np.array([a for r in R for a in r["holes20_areas"]])
akit = {r["set"]: r["A_kit"] for r in R}
print("hole20 area quantiles (mm2): ", {q: round(float(np.quantile(sizes, q))) for q in [.5, .75, .9, .99]}, "N", len(sizes))
rel = np.array([a / r["A_kit"] * 100 for r in R for a in r["holes20_areas"]])
print("hole20 area as %% of one kit: median %.3f p90 %.3f max %.3f" % (np.median(rel), np.quantile(rel, .9), rel.max()))
print("total hole20 area in kits (mean/set) %.3f ; pocket8+ area in kits %.3f" % (mean([sum(r["holes20_areas"]) / r["A_kit"] for r in R]), mean([sum(r["holes8_areas"]) / r["A_kit"] for r in R])))
print("\n== Fit test: smallest two piece types (nominal / conservative +2 mm) fit-regions per set ==")
for rank in (0, 1):
    nom, con, arel = [], [], []
    for r in R:
        v = sorted(r["fits"].values(), key=lambda x: x["area"])[rank]
        nom.append(v["nominal_regions"]); con.append(v["cons_regions"]); arel.append(v["area"] / r["A_kit"] * 100)
    print("rank %d: area %% kit mean %.3f; fit-regions nominal mean %.1f median %.0f; conservative mean %.1f median %.0f; sets with 0 conservative: %d" % (rank, mean(arel), mean(nom), np.median(nom), mean(con), np.median(con), sum(1 for c in con if c == 0)))
# piece types
print("\n== Waste attribution per piece type (free area attributed to nearest piece; ratio = attr/(piece area)) ==")
recs = []
for r in R:
    for pid, t in r["per_type"].items():
        recs.append(dict(set=r["set"], pid=pid, area=t["area"], attr=t["attr"] * r["S"], hull=t["hull"], cnt=t["cnt"], akf=t["area_frac_kit"], conc=1 - t["area"] / t["hull"], attr_hull=t["attr_hull"] * r["S"]))
def table(name, keyf, bins):
    print("-- by", name)
    print("   %-16s %6s %8s %8s %8s %9s" % ("bin", "nTypes", "areaShr%", "wasteShr%", "waste/A%", "inHull/A%"))
    ta = sum(x["area"] for x in recs); tw = sum(x["attr"] for x in recs)
    for lo, hi, lab in bins:
        s = [x for x in recs if lo <= keyf(x) < hi]
        if not s: continue
        a = sum(x["area"] for x in s); w = sum(x["attr"] for x in s); wh = sum(x["attr_hull"] for x in s)
        print("   %-16s %6d %8.1f %8.1f %8.1f %9.1f" % (lab, len(s), 100 * a / ta, 100 * w / tw, 100 * w / a, 100 * wh / a))
table("piece area as fraction of kit", lambda x: x["akf"], [(0, .01, "<1%"), (.01, .03, "1-3%"), (.03, .08, "3-8%"), (.08, .15, "8-15%"), (.15, 1.01, ">=15%")])
table("concavity 1-A/hull", lambda x: x["conc"], [(0, .05, "<5%"), (.05, .12, "5-12%"), (.12, .25, "12-25%"), (.25, 1, ">=25%")])
# mini correlation
conc = np.array([x["conc"] for x in recs]); wr = np.array([x["attr"] / x["area"] for x in recs]); w_ = np.array([x["area"] for x in recs])
print("corr(concavity, waste/area) across types %.2f (n=%d)" % (np.corrcoef(conc, wr)[0, 1], len(conc)))
akfa = np.array([x["akf"] for x in recs]); print("corr(area frac, waste/area) %.2f" % np.corrcoef(akfa, wr)[0, 1])
# per-set correlation
print("\n== Per-set: rho vs #types, mean concavity ==")
pc = []
for r in R:
    pt = r["per_type"]; ta = sum(t["area"] for t in pt.values())
    cc = 1 - ta / sum(t["hull"] for t in pt.values())
    pc.append((r["rho"], cc, len(pt), r["UB"], r["n_blocks"]))
pc = np.array(pc)
print("corr(rho, set concavity) %.2f ; corr(rho, #types) %.2f ; corr(rho, UB) %.2f" % (np.corrcoef(pc[:, 0], pc[:, 1])[0, 1], np.corrcoef(pc[:, 0], pc[:, 2])[0, 1], np.corrcoef(pc[:, 0], pc[:, 3])[0, 1]))
json.dump(out, open(os.path.join(D, "tables.json"), "w"), indent=1)

# ---------- gain model: continuous per-kit length e = xmax/n ; a density gain d (rho-pts) shortens e by factor rho/(rho+d) ----------
import math
print("\n== Regression rho ~ set concavity (1-A/hull) over 30 sets ==")
sl, ic = np.polyfit(pc[:, 1], pc[:, 0], 1)
print("rho = %.3f %+.3f * concavity  (r=%.2f); at concavity 0.116 -> %.3f; at 0.05 -> %.3f; at 0 -> %.3f" % (ic, sl, np.corrcoef(pc[:, 0], pc[:, 1])[0, 1], ic + sl * .116, ic + sl * .05, ic))
print("\n== Tail (6000-xmax) distribution mm (sorted):", sorted(round(r["tail"]) for r in R))
print("\n== Kits gained vs uniform density gain d (rho-pts) ==")
print("   smooth  model: n' = n*(1+d/rho)  (expected value if the integer phase is random; consistent with H3e: k1-only width -1.6% => +1.62 n/UB pts)")
print("   floor   model: n' = min(UB, floor(n*6000/(xmax*rho/(rho+d)))) (pessimistic: assumes the observed leftover is the only phase)")
tab = []
nb = mean([r["nUB"] for r in R])
for d in (0.5, 1, 1.5, 2, 3, 4, 5):
    gs = sum(r["n"] * d / 100 / r["rho"] for r in R)
    ns = mean([min(1.0, r["n"] * (1 + d / 100 / r["rho"]) / r["UB"]) for r in R])
    g = 0; nu = []
    for r in R:
        xm2 = r["xmax"] * r["rho"] / (r["rho"] + d / 100)
        n2 = min(r["UB"], int(math.floor(r["n"] * 6000 / xm2 + 1e-9)))
        g += n2 - r["n"]; nu.append(n2 / r["UB"])
    tab.append((d, gs, ns, g, mean(nu)))
    print("d=%.1f: smooth +%.1f kits, n/UB %.4f (+%.2f pts) | floor +%d kits, n/UB %.4f (+%.2f pts)" % (d, gs, ns, 100 * (ns - nb), g, mean(nu), 100 * (mean(nu) - nb)))
out["gain_model"] = tab
json.dump(out, open(os.path.join(D, "tables.json"), "w"), indent=1)
