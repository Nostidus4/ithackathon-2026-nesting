"""Regenerate all data figures and computed statistics from raw result files.
Run from repo root:  PYTHONPATH=src .venv/bin/python docs/proposal/make_figs.py
Writes docs/proposal/fig/*.png and updates the 'computed' block of docs/proposal/numbers.json."""
import json, shutil
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly
from nesting.instance import load_instance

B = "results/bench/"; R = "docs/proposal/"; F = R + "fig/"
SRC = "Nguồn: mini_30, 120 s/instance, Apple M1 Pro, 1 seed."
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
GRAY, BLUE, ORANGE, RED = "#9a9993", "#2a78d6", "#d9822b", "#c2452d"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 100})
def src(fig, extra=""):
    fig.text(0.01, 0.005, SRC + extra, fontsize=8, color=INK2, ha="left", va="bottom")

def load(f): return pd.read_csv(B + f).set_index("set")
sp = pd.DataFrame([{"set": j["set"], "UB": j["UB"], "n": j["best_n"]} for j in map(json.loads, open(B + "sparrow_ref/a120_summary.jsonl"))]).set_index("set")
sp["nub"] = sp.n / sp.UB
meth = [("Xếp kệ tầm thường", load("trivial_shelf.csv"), GRAY), ("A: NFP + BLF", load("nfp_blf_c_R4_area_ls.csv"), GRAY),
        ("B: module tiling", load("module_tiling_best120.csv"), GRAY), ("C: overlap-min (tự cài)", load("overlap_min_d4_t120.csv"), GRAY)]
kasa, kase = load("kas_h3a_p3.csv"), load("kas_h3e.csv")
def nub(d): return (d.n / d.UB_area).mean()
rows = [(n, nub(d), c) for n, d, c in meth] + [("sparrow (SOTA, 120 s)", sp.nub.mean(), ORANGE),
        ("KAS-H3a", nub(kasa), BLUE), ("KAS-H3e", nub(kase), BLUE)]
comp = {"nub": {n: round(v, 3) for n, v, _ in rows}}

# ---- Fig A: n/UB by method
fig, ax = plt.subplots(figsize=(8.2, 4.0))
y = np.arange(len(rows))
ax.barh(y, [r[1] for r in rows], color=[r[2] for r in rows], height=0.62)
ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows]); ax.invert_yaxis()
for i, r in enumerate(rows): ax.text(r[1] + 0.01, i, f"{r[1]:.3f}", va="center", fontsize=9, color=INK)
ax.set_xlim(0, 1); ax.set_xlabel("n/UB trung bình (30 instance)"); ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig); fig.savefig(F + "figA_method_bar.png", dpi=170); plt.close(fig)

# ---- Fig B: dumbbell sparrow vs KAS-H3e per instance
d = pd.DataFrame({"UB": kase.UB_area, "sp": sp.n, "kas": kase.n}).sort_values(["UB", "kas"])
diff = d.kas - d.sp
comp["h3e_vs_sparrow"] = {"win": int((diff > 0).sum()), "tie": int((diff == 0).sum()), "loss": int((diff < 0).sum()), "mean_gain_sets": round(diff.mean(), 2)}
da = pd.DataFrame({"sp": sp.n, "kas": kasa.n}); dd = da.kas - da.sp
comp["h3a_vs_sparrow"] = {"win": int((dd > 0).sum()), "tie": int((dd == 0).sum()), "loss": int((dd < 0).sum())}
fig, ax = plt.subplots(figsize=(8.2, 6.4))
yy = np.arange(len(d))
for i, (_, r) in enumerate(d.iterrows()):
    ax.plot([r.sp / r.UB, r.kas / r.UB], [i, i], color=GRID if r.kas == r.sp else "#b9d3f2", lw=2.5, zorder=1)
ax.scatter(d.sp / d.UB, yy, s=28, color=ORANGE, zorder=3, label="sparrow (120 s)")
ax.scatter(d.kas / d.UB, yy, s=28, color=BLUE, zorder=3, label="KAS-H3e")
ax.set_yticks(yy); ax.set_yticklabels([f"{s[-3:]} (UB={u})" for s, u in zip(d.index, d.UB)], fontsize=7)
ax.set_xlabel("n/UB của từng instance"); ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
ax.legend(loc="lower left", frameon=False)
ax.set_title(f"KAS-H3e so với sparrow: hơn {comp['h3e_vs_sparrow']['win']}, hòa {comp['h3e_vs_sparrow']['tie']}, kém {comp['h3e_vs_sparrow']['loss']} instance", fontsize=10.5, color=INK, loc="left")
fig.tight_layout(rect=(0, 0.03, 1, 1)); src(fig, " Sắp theo UB."); fig.savefig(F + "figB_paired.png", dpi=170); plt.close(fig)

# ---- Fig C: gain by UB bucket
bins = [("UB ≤ 12", 0, 12), ("13–20", 13, 20), ("21–30", 21, 30), ("> 30", 31, 999)]
bk = []
for lab, lo, hi in bins:
    m = (d.UB >= lo) & (d.UB <= hi); g = diff[m]
    bk.append({"bucket": lab, "count": int(m.sum()), "mean_gain_sets": round(g.mean(), 2), "mean_nub_kas": round((d.kas[m] / d.UB[m]).mean(), 3), "mean_nub_sparrow": round((d.sp[m] / d.UB[m]).mean(), 3)})
comp["gain_by_ub"] = bk
fig, ax = plt.subplots(figsize=(7.2, 3.8))
ax.bar(range(4), [b["mean_gain_sets"] for b in bk], color=BLUE, width=0.55)
for i, b in enumerate(bk): ax.text(i, b["mean_gain_sets"] + 0.04, f"+{b['mean_gain_sets']:.2f}", ha="center", fontsize=10, color=INK)
ax.set_xticks(range(4)); ax.set_xticklabels([f"{b['bucket']}\n(n={b['count']} instance)" for b in bk])
ax.set_ylabel("Số bộ tăng thêm trung bình\nso với sparrow"); ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
ax.set_xlabel("Quy mô instance (cận trên UB)"); ax.set_ylim(0, max(b["mean_gain_sets"] for b in bk) * 1.2)
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig); fig.savefig(F + "figC_gain_by_ub.png", dpi=170); plt.close(fig)

# ---- Fig D: waste decomposition (share of the whole sheet)
w = pd.read_csv(B + "waste_decomposition.csv")
labs = {"A": "A: NFP + BLF", "B": "B: module tiling", "C": "C: overlap-min", "sparrow": "sparrow"}
segs = []
for fam in labs:
    g = w[w.fam == fam]
    tail = g.tail_frac.mean(); pieces = (g.dens * (1 - g.tail_frac)).mean(); kerf = (g.gapcost * g.dens * (1 - g.tail_frac)).mean()
    segs.append((labs[fam], pieces, kerf, tail, 1 - pieces - kerf - tail, len(g)))
comp["waste_share_of_sheet"] = {s[0]: {"pieces": round(s[1], 3), "kerf": round(s[2], 3), "tail": round(s[3], 3), "voids": round(s[4], 3), "n_sets": s[5]} for s in segs}
fig, ax = plt.subplots(figsize=(8.2, 3.8))
cols = [("Mảnh rập (diện tích có ích)", 1, BLUE), ("Mật độ chưa lấp (khoảng trống giữa các mảnh)", 4, "#d6d4cc"), ("Khe cắt 1 mm (ước lượng)", 2, RED), ("Đuôi vải trống", 3, ORANGE)]
left = np.zeros(len(segs))
for lab, k, col in cols:
    v = np.array([s[k] for s in segs]); ax.barh(range(len(segs)), v, left=left, color=col, label=lab, height=0.6, edgecolor="white", lw=1.2)
    for i, (l, x) in enumerate(zip(left, v)):
        if x > 0.045: ax.text(l + x / 2, i, f"{x*100:.1f}%", ha="center", va="center", fontsize=8.5, color="white" if col in (BLUE, RED) else INK)
    left += v
ax.set_yticks(range(len(segs))); ax.set_yticklabels([f"{s[0]} (n={s[5]})" for s in segs]); ax.invert_yaxis()
ax.set_xlim(0, 1); ax.set_xlabel("Tỉ lệ diện tích tấm vải"); ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False, fontsize=8.5)
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig, " Khe = chu vi × 0.5 mm."); fig.savefig(F + "figD_waste.png", dpi=170); plt.close(fig)

# ---- Fig F: demo-checker rejections before / after repair
o = pd.read_csv(B + "oracle_repair_summary.csv")
order = [("nfp_blf_c_R4_area_ls", "A: NFP + BLF"), ("overlap_min_d4_t120", "C: overlap-min"), ("sparrow_ref/a120", "sparrow"), ("h3/p3", "KAS-H3a"), ("hybrid_h2_t80_bl", "H2"), ("module_tiling_best120", "B: module tiling")]
ov = []
for k, lab in order:
    g = o[o.run == k]; ov.append((lab, int((g.oracle_before.astype(str) != "True").sum()), int((g.oracle_repair.astype(str) != "True").sum()),
                                    int((g.exact_before.astype(str) != "True").sum()), len(g)))
comp["demo_checker_rejections"] = {a: {"before_repair": b, "after_repair": c, "exact_validator_rejections": e, "n_sets": n} for a, b, c, e, n in ov}
fig, ax = plt.subplots(figsize=(8.2, 3.6)); yv = np.arange(len(ov))
ax.barh(yv, [x[1] for x in ov], height=0.55, color=RED)
for i, x in enumerate(ov):
    ax.text(x[1] + 0.5, i, f"{x[1]}/{x[4]} bị loại  →  sau sửa: {x[2]}/{x[4]}", va="center", fontsize=9, color=INK)
ax.set_yticks(yv); ax.set_yticklabels([x[0] for x in ov]); ax.invert_yaxis(); ax.set_xlim(0, 48)
ax.set_xlabel("Số nghiệm bị checker demo loại trước khi sửa (mini_30)"); ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig, " Validator chính xác: 0 lỗi ở mọi hàng."); fig.savefig(F + "figF_validity.png", dpi=170); plt.close(fig)

# ---- ceiling figure (existing PNG from the sparrow_s1 experiment)
shutil.copy(B + "sparrow_s1/ceiling_density_vs_time.png", F + "fig1_ceiling_density_vs_time.png")

# ---- KAS layout figure
inst = load_instance("data/official_repo/train/set_000278.json")
sol = json.load(open(B + "kas_h3e/set_000278.json"))["placements"]
ids = sorted({p["piece_id"] for p in sol}); cmap = plt.get_cmap("tab20")
fig, ax = plt.subplots(figsize=(14, 14 * inst.W / inst.L + 0.6))
ax.add_patch(plt.Rectangle((0, 0), inst.L, inst.W, fill=False, ec="k", lw=1))
for p in sol: ax.add_patch(MPoly(p["vertices"], closed=True, fc=cmap(ids.index(p["piece_id"]) % 20), ec="k", lw=0.3, alpha=0.9))
n = len({p["set_id"] for p in sol})
ax.set_xlim(-20, inst.L + 20); ax.set_ylim(-20, inst.W + 20); ax.set_aspect("equal")
ax.set_title(f"set_000278 (KAS-H3e): n = {n} bộ, UB = {inst.UB_area}, n/UB = {n/inst.UB_area:.3f}", fontsize=13)
ax.set_xlabel("chiều dài (mm)"); ax.set_ylabel("chiều rộng (mm)")
fig.tight_layout(); fig.savefig(F + "fig2_kas_layout_set_000278.png", dpi=110); plt.close(fig)

# ---- sync numbers.json
J = json.load(open(R + "numbers.json"))
J["computed"] = comp
name = {"Trivial shelf": "Xếp kệ tầm thường", "A: NFP + BLF (tự cài)": "A: NFP + BLF", "B: module tiling (tự cài)": "B: module tiling",
        "C: overlap-min (tự cài)": "C: overlap-min (tự cài)", "sparrow (SOTA, 120 s)": "sparrow (SOTA, 120 s)", "KAS-H3a": "KAS-H3a", "KAS-H3e": "KAS-H3e"}
for r in J["results_table"]:
    if r["name"] in name: r["nub"] = comp["nub"][name[r["name"]]]
json.dump(J, open(R + "numbers.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(comp, ensure_ascii=False, indent=1))
