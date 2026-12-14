"""Data figures + computed statistics for proposal v2 (reads raw result files; does NOT touch v1 outputs).
Run from repo root:  PYTHONPATH=src .venv/bin/python docs/proposal/make_figs_v2.py
Writes docs/proposal/fig_v2/fig*.png and docs/proposal/computed_v2.json (read by build_proposal_v2.js)."""
import json, re, shutil, os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

B = "results/bench/"; R = "docs/proposal/"; F = R + "fig_v2/"; os.makedirs(F, exist_ok=True)
SRC = "Nguồn: mini_30, 120 s/instance (sparrow, baseline) hoặc --time 100 (kas), Apple M1 Pro."
INK, INK2, GRID = "#1b1b1b", "#52514e", "#e4e3df"
GRAY, BLUE, ORANGE, RED, GREEN = "#9a9993", "#2a78d6", "#d9822b", "#c2452d", "#2f8f5b"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": INK2, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False})
DPI = 200
def src(fig, t=SRC): fig.text(0.01, 0.005, t, fontsize=7.6, color=INK2, ha="left", va="bottom")
def load(f): return pd.read_csv(B + f).set_index("set")
def jl(path):
    out = []
    for l in open(path):
        l = l.strip()
        if l.startswith("{"): out.append(json.loads(l))
    return out
def kas_n(run):
    return pd.Series({j["set"]: j["rust_validate"]["n"] for j in jl(B + run + "/summary.jsonl") if "set" in j})

sp = pd.DataFrame([{"set": j["set"], "UB": j["UB"], "n": j["best_n"]} for j in map(json.loads, open(B + "sparrow_ref/a120_summary.jsonl"))]).set_index("set")
kase = load("kas_h3e.csv"); UB = kase.UB_area
sp["nub"] = sp.n / sp.UB
nub = lambda n: float((n / UB.reindex(n.index)).mean())
meth = [("Xếp kệ tầm thường", load("trivial_shelf.csv"), GRAY), ("A: NFP + BLF", load("nfp_blf_c_R4_area_ls.csv"), GRAY),
        ("B: module tiling", load("module_tiling_best120.csv"), GRAY), ("C: overlap-min (tự cài)", load("overlap_min_d4_t120.csv"), GRAY)]
rows = [(n, float((d.n / d.UB_area).mean()), c) for n, d, c in meth]
rows += [("sparrow (SOTA, 120 s)", float(sp.nub.mean()), ORANGE), ("KAS-H3a (Python)", nub(load("kas_h3a_p3.csv").n), BLUE),
         ("KAS-H3e (Python)", nub(kase.n), BLUE)]
acc2 = kas_n("kas_gate2/acc2"); ns0, ns1 = kas_n("kas_m9/mini_new_s0"), kas_n("kas_m9/mini_new_s1")
bs0, bs1 = kas_n("kas_m9/mini_base_s0"), kas_n("kas_m9/mini_base_s1")
rows += [("kas Rust ACC-2 (1 lượt)", nub(acc2), GREEN), ("kas M9 (trung bình 2 lượt)", (nub(ns0) + nub(ns1)) / 2, GREEN)]
comp = {"nub": {n: round(v, 4) for n, v, _ in rows},
        "kas": {"acc2_sum": int(acc2.sum()), "m9_s0_sum": int(ns0.sum()), "m9_s1_sum": int(ns1.sum()), "base_s0_sum": int(bs0.sum()), "base_s1_sum": int(bs1.sum()),
                "m9_s0_nub": round(nub(ns0), 4), "m9_s1_nub": round(nub(ns1), 4), "base_s0_nub": round(nub(bs0), 4), "base_s1_nub": round(nub(bs1), 4),
                "m9_mean_nub": round((nub(ns0) + nub(ns1)) / 2, 4), "base_mean_nub": round((nub(bs0) + nub(bs1)) / 2, 4)}}

# ---- Fig A: method bars
fig, ax = plt.subplots(figsize=(6.6, 3.7)); y = np.arange(len(rows))
ax.barh(y, [r[1] for r in rows], color=[r[2] for r in rows], height=0.62)
ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows]); ax.invert_yaxis()
for i, r in enumerate(rows): ax.text(r[1] + 0.01, i, f"{r[1]:.3f}", va="center", fontsize=8.5, color=INK)
ax.set_xlim(0, 1); ax.set_xlabel("n/UB trung bình (30 instance)"); ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig, SRC + ""); fig.savefig(F + "figA_method_bar.png", dpi=DPI); plt.close(fig)

# ---- Fig B: dumbbell sparrow vs kas M9 (both seeds)
d = pd.DataFrame({"UB": UB, "sp": sp.n, "k0": ns0, "k1": ns1}).dropna().sort_values(["UB", "k0"])
for k in ("k0", "k1"):
    diff = d[k] - d.sp; comp[f"m9_{k}_vs_sparrow"] = {"win": int((diff > 0).sum()), "tie": int((diff == 0).sum()), "loss": int((diff < 0).sum()), "mean_gain_sets": round(float(diff.mean()), 2)}
dm = (d.k0 + d.k1) / 2 - d.sp; comp["m9_mean_vs_sparrow_gain"] = round(float(dm.mean()), 2)
fig, ax = plt.subplots(figsize=(5.6, 6.0)); yy = np.arange(len(d))
for i, (_, r) in enumerate(d.iterrows()):
    lo, hi = sorted([r.sp, (r.k0 + r.k1) / 2]); ax.plot([lo / r.UB, hi / r.UB], [i, i], color="#b9d3f2" if hi > lo else GRID, lw=2.5, zorder=1)
ax.scatter(d.k1 / d.UB, yy, s=46, facecolor="white", edgecolor=GREEN, lw=1.4, zorder=3, label="kas M9, lượt 1")
ax.scatter(d.k0 / d.UB, yy, s=22, color=GREEN, zorder=4, label="kas M9, lượt 0")
ax.scatter(d.sp / d.UB, yy, s=30, color=ORANGE, edgecolor="black", lw=0.8, zorder=5, label="sparrow (120 s)")
ax.set_yticks(yy); ax.set_yticklabels([f"{s[-3:]} (UB={u})" for s, u in zip(d.index, d.UB)], fontsize=7.5)
ax.set_xlabel("n/UB của từng instance"); ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.legend(loc="lower left", frameon=False, fontsize=8.5)
ax.set_title(f"kas M9 so với sparrow (hơn/hòa/kém): lượt 0 {comp['m9_k0_vs_sparrow']['win']}/{comp['m9_k0_vs_sparrow']['tie']}/{comp['m9_k0_vs_sparrow']['loss']}; "
             f"lượt 1 {comp['m9_k1_vs_sparrow']['win']}/{comp['m9_k1_vs_sparrow']['tie']}/{comp['m9_k1_vs_sparrow']['loss']}", fontsize=8.2, loc="left", color=INK)
fig.tight_layout(rect=(0, 0.03, 1, 1)); src(fig, "Nguồn: mini_30; sắp theo UB; chấm cam bị phủ = hòa."); fig.savefig(F + "figB_paired.png", dpi=DPI); plt.close(fig)

# ---- Fig C: gain by UB bucket (kas M9 mean of 2 passes vs sparrow)
bins = [("UB ≤ 12", 0, 12), ("13–20", 13, 20), ("21–30", 21, 30), ("> 30", 31, 999)]; bk = []
for lab, lo, hi in bins:
    m = (d.UB >= lo) & (d.UB <= hi)
    bk.append({"bucket": lab, "count": int(m.sum()), "mean_gain_sets": round(float(dm[m].mean()), 2),
               "nub_kas": round(float((((d.k0 + d.k1) / 2)[m] / d.UB[m]).mean()), 3), "nub_sp": round(float((d.sp[m] / d.UB[m]).mean()), 3)})
comp["gain_by_ub"] = bk
fig, ax = plt.subplots(figsize=(7.2, 3.6))
ax.bar(range(4), [b["mean_gain_sets"] for b in bk], color=GREEN, width=0.55)
for i, b in enumerate(bk): ax.text(i, b["mean_gain_sets"] + 0.05, f"+{b['mean_gain_sets']:.2f}", ha="center", fontsize=10, color=INK)
ax.set_xticks(range(4)); ax.set_xticklabels([f"{b['bucket']}\n({b['count']} instance)" for b in bk])
ax.set_ylabel("Số bộ tăng thêm trung bình\nso với sparrow"); ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
ax.set_xlabel("Quy mô instance (cận trên UB)"); ax.set_ylim(0, max(b["mean_gain_sets"] for b in bk) * 1.2)
fig.tight_layout(rect=(0, 0.05, 1, 1)); src(fig, SRC + " kas = trung bình 2 lượt M9."); fig.savefig(F + "figC_gain_by_ub.png", dpi=DPI); plt.close(fig)

# ---- circles
bj = {j["name"]: j for j in map(json.loads, open(B + "circles/bounds.jsonl"))}
cj = [json.loads(l) for l in open(B + "circles/m9_t100.jsonl")]
cj = sorted(cj, key=lambda j: (j["circle_share"], j["name"]))
comp["circles"] = {"n_inst": len(cj), "valid_exact": sum(1 for j in cj if j["valid"]), "valid_oracle": sum(1 for j in cj if j["oracle_valid"]),
                   "max_wall": max(j["wall"] for j in cj), "mean_nub_circle_sets": round(float(np.mean([j["n_over_ub"] for j in cj if j["circle_share"] > 0])), 3),
                   "mean_nub_ctrl": round(float(np.mean([j["n_over_ub"] for j in cj if j["circle_share"] == 0])), 3),
                   "beats_hex": sum(1 for j in cj if j["hex_n"] and j["n"] > j["hex_n"]), "n_hex": sum(1 for j in cj if j["hex_n"]),
                   "beats_shelf": sum(1 for j in cj if j["n"] > j["shelf_n"])}
from matplotlib.patches import Patch
VN = {"small": "nhỏ", "medium": "vừa", "large": "lớn", "mixed": "hỗn hợp"}
cmap = {"small": "#6aa6e8", "medium": "#2a78d6", "large": "#1b4f92", "mixed": ORANGE, None: GRAY}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 5.2), gridspec_kw={"width_ratios": [1.15, 1]})
lab = [f"{j['name'].split('_')[0][1:]}% · {VN[j['regime']]}" if j["regime"] else f"0% · đối chứng {j['name'][-1]}" for j in cj]
yy = np.arange(len(cj))
a1.barh(yy, [j["n_over_ub"] for j in cj], color=[cmap[j["regime"]] for j in cj], height=0.7)
a1.scatter([j["shelf_n"] / j["ub_area"] for j in cj], yy, marker="|", s=90, color=RED, lw=2, zorder=3)
a1.set_yticks(yy); a1.set_yticklabels(lab, fontsize=7.5); a1.invert_yaxis(); a1.set_xlim(0, 1)
a1.set_xlabel("n/UB (UB theo diện tích)", fontsize=8); a1.xaxis.grid(True, color=GRID); a1.set_axisbelow(True)
a1.set_title("(a) 20 instance: % diện tích tròn · cỡ bán kính", fontsize=8.5, loc="left")
a1.legend(handles=[Patch(color=cmap["small"], label="tròn nhỏ"), Patch(color=cmap["medium"], label="tròn vừa"), Patch(color=cmap["large"], label="tròn lớn"),
                   Patch(color=cmap["mixed"], label="hỗn hợp"), Patch(color=GRAY, label="đối chứng"), plt.Line2D([], [], marker="|", color=RED, lw=0, ms=9, mew=2, label="shelf dự phòng")],
          fontsize=7, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.1))
co = [j for j in cj if j["hex_n"]]; x = np.arange(len(co)); w = 0.27
a2.bar(x - w, [j["shelf_n"] for j in co], w, color=GRAY, label="shelf")
a2.bar(x, [j["hex_n"] for j in co], w, color="#6aa6e8", label="lục giác (hex)")
a2.bar(x + w, [j["n"] for j in co], w, color=GREEN, label="kas")
for i, j in enumerate(co): a2.text(i + w, j["n"] + 0.6, str(j["n"]), ha="center", fontsize=7.5)
a2.set_xticks(x); a2.set_xticklabels([VN[j["regime"]] + ("" if not j["name"].endswith("_b") else " b") for j in co], rotation=35, fontsize=7.5, ha="right")
a2.set_ylabel("số bộ n", fontsize=8); a2.yaxis.grid(True, color=GRID); a2.set_axisbelow(True); a2.legend(fontsize=7.5, frameon=False, loc="upper left")
a2.set_title("(b) 6 instance chỉ có hình tròn", fontsize=8.5, loc="left")
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig, "Nguồn: results/bench/circles/m9_t100.jsonl, bounds.jsonl; hex = tham chiếu cận dưới tự dựng.")
fig.savefig(F + "figG_circles.png", dpi=DPI); plt.close(fig)

# ---- q0 robustness
q = []
for j in jl(B + "kas_m9/q0_default/summary.jsonl"):
    if "set" not in j: continue
    m = re.search(r"fallback n=(\d+)/(\d+)", open(B + f"kas_m9/q0_default/{j['set']}.log").read())
    q.append((j["set"], j["rust_validate"]["n"], int(m.group(2)), int(m.group(1)), j["rust_validate"]["valid"], j["wall"]))
comp["q0"] = {"n_inst": len(q), "valid": sum(1 for t in q if t[4]), "max_wall": max(t[5] for t in q), "mean_nub": round(float(np.mean([t[1] / t[2] for t in q])), 3),
              "beats_shelf": sum(1 for t in q if t[1] > t[3])}
fig, ax = plt.subplots(figsize=(8.4, 3.4))
ax.bar(range(len(q)), [t[1] / t[2] for t in q], color=GREEN, width=0.65, label="kas")
ax.scatter(range(len(q)), [t[3] / t[2] for t in q], marker="_", s=110, color=RED, lw=2, label="shelf dự phòng", zorder=3)
ax.set_xticks(range(len(q))); ax.set_xticklabels([t[0] for t in q], rotation=70, fontsize=7.5); ax.set_ylim(0, 1); ax.set_ylabel("n/UB")
ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.legend(frameon=False, fontsize=8.5, ncol=2, loc="upper center")
fig.tight_layout(rect=(0, 0.05, 1, 1)); src(fig, "Nguồn: results/bench/kas_m9/q0_default (data/synthetic_q0, 18 instance, --time 100). Không phải điểm số đại diện."); fig.savefig(F + "figH_q0.png", dpi=DPI); plt.close(fig)

# ---- P1 periodic kill test (8 sets)
pw = []
for l in open(B + "periodic/kill8.jsonl"):
    j = json.loads(l)
    if "t60" in j: pw.append((j["set"], j["t60"]["P_over_w"], j["t60"]["n_p_dp"], j["t60"]["n_base_dp"]))
v = np.array([p[1] for p in pw])
comp["p1"] = {"n_sets": len(pw), "median_P_over_w": round(float(np.median(v)), 4), "min": round(float(v.min()), 4), "max": round(float(v.max()), 4),
              "sets_gain": [p[0] for p in pw if p[2] > p[3]]}

# ---- sparrow ceiling (Vietnamese labels; data via experiments/sparrow_s1/ceiling.py loader)
import importlib.util
spec = importlib.util.spec_from_file_location("ceiling", "experiments/sparrow_s1/ceiling.py"); ce = importlib.util.module_from_spec(spec); spec.loader.exec_module(ce)
ce.R = "/Users/mac/Documents/ITHackathon/results/bench/sparrow_s1"
data = ce.load()
fig, ax = plt.subplots(figsize=(6.0, 3.8))
for dd in data:
    r = dd["r"]; ax.plot([t for t, _ in dd["pts"]], [v for _, v in dd["pts"]], lw=1.1, label=f"{r['set'][-3:]} (UB {r['UB']})")
ax.set_xscale("log"); ax.set_xlabel("thời gian chạy sparrow (s, thang log)"); ax.set_ylabel("mật độ tốt nhất khả thi (%)")
ax.axvline(120, color="grey", ls=":", lw=1); ax.text(125, 88.6, "120 s", fontsize=7.5, color=INK2)
ax.axhline(90, color=RED, ls="--", lw=0.9); ax.text(1.2, 90.3, "mật độ 90%", fontsize=7.5, color=RED)
ax.grid(alpha=0.3); ax.legend(fontsize=6.8, ncol=2, frameon=False, loc="lower right", title="instance", title_fontsize=7)
fig.tight_layout(rect=(0, 0.04, 1, 1)); src(fig, "Nguồn: results/bench/sparrow_s1/ceil*, 6 luồng, Apple M1 Pro."); fig.savefig(F + "figE_ceiling.png", dpi=DPI); plt.close(fig)

# ---- demo-checker rejections (Vietnamese, same data as v1 figure F)
o = pd.read_csv(B + "oracle_repair_summary.csv")
order = [("nfp_blf_c_R4_area_ls", "A: NFP + BLF"), ("overlap_min_d4_t120", "C: overlap-min"), ("sparrow_ref/a120", "sparrow"), ("h3/p3", "KAS-H3a"), ("hybrid_h2_t80_bl", "H2"), ("module_tiling_best120", "B: module tiling")]
ov = []
for k_, lab_ in order:
    g = o[o.run == k_]; ov.append((lab_, int((g.oracle_before.astype(str) != "True").sum()), int((g.oracle_repair.astype(str) != "True").sum()), len(g)))
fig, ax = plt.subplots(figsize=(6.2, 3.0)); yv = np.arange(len(ov))
ax.barh(yv, [x[1] for x in ov], height=0.55, color=RED)
for i, x in enumerate(ov): ax.text(x[1] + 0.5, i, f"{x[1]}/{x[3]} bị loại → sau sửa: {x[2]}/{x[3]}", va="center", fontsize=8, color=INK)
ax.set_yticks(yv); ax.set_yticklabels([x[0] for x in ov], fontsize=8); ax.invert_yaxis(); ax.set_xlim(0, 52)
ax.set_xlabel("số nghiệm bị checker demo loại trước khi sửa (mini_30)", fontsize=8); ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
fig.tight_layout(rect=(0, 0.05, 1, 1)); src(fig, "Nguồn: results/bench/oracle_repair_summary.csv. Validator chính xác: 0 lỗi ở mọi hàng."); fig.savefig(F + "figF_validity.png", dpi=DPI); plt.close(fig)

# ---- sync computed json
json.dump(comp, open(R + "computed_v2.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(comp, ensure_ascii=False, indent=1))
