"""Equal-budget A/B layout figure for the proposal (Opus, 2026-12-15).

kas vs sparrow on the same instance, same machine, 8 threads, same wall budget T
(results/bench/compare, experiment E-B). Colour = kit (set_id).
Usage: .venv/bin/python docs/proposal/make_fig_ab.py [set] [T]
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SET = sys.argv[1] if len(sys.argv) > 1 else "set_000278"
T = int(sys.argv[2]) if len(sys.argv) > 2 else 30
L, W = 6000.0, 1500.0

runs = [json.loads(l) for l in open(os.path.join(ROOT, "results/bench/compare/runs.jsonl"))]
info = {r["solver"]: r for r in runs if r["set"] == SET and r["T"] == T}

fig, axes = plt.subplots(2, 1, figsize=(12, 6.6))
for ax, solver, label in zip(axes, ["kas", "sparrow"], ["KAS (kas)", "sparrow"]):
    out = json.load(open(os.path.join(ROOT, f"results/bench/compare/out/{solver}/T{T}/{SET}.json")))
    kits = sorted({p["set_id"] for p in out["placements"]})
    cmap = plt.get_cmap("tab20")
    xmax = 0.0
    for p in out["placements"]:
        col = cmap(kits.index(p["set_id"]) % 20)
        if "center" in p:
            ax.add_patch(Circle(p["center"], p.get("radius", 1), fc=col, ec="k", lw=0.2))
        else:
            ax.add_patch(Polygon(p["vertices"], closed=True, fc=col, ec="k", lw=0.2))
            xmax = max(xmax, max(v[0] for v in p["vertices"]))
    ax.add_patch(plt.Rectangle((0, 0), L, W, fill=False, ec="k", lw=1))
    ax.axvline(xmax, color="#d62728", ls="--", lw=1)
    ax.set_xlim(-30, L + 30)
    ax.set_ylim(-30, W + 30)
    ax.set_aspect("equal")
    ax.set_yticks([0, 750, 1500])
    r = info[solver]
    ax.set_title(f"{label}: n = {r['n']} bộ / UB = {r['UB']}  ·  phần dư cuối tấm {L - xmax:.0f} mm  ·  "
                 f"{r['wall']:.1f} s", loc="left", fontsize=11)
axes[1].set_xlabel("mm (chiều dài tấm vải 6000 mm; nét đứt đỏ = mép phải của bố cục)")
fig.tight_layout()
dst = os.path.join(ROOT, f"docs/proposal/fig_v2/fig_ab_{SET}_T{T}.png")
fig.savefig(dst, dpi=200)
print(dst)
