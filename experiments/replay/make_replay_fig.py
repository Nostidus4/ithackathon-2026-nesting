#!/usr/bin/env python3
"""Horizontal strip of kas --snapshots frames (fallback / early / mid / final), coloured by kit.

  make_replay_fig.py --snaps DIR --instance inst.json --out fig.png [--targets 0.01,1,5] [--label FIXTURE]
Frames = snapshots closest (in t) to each target, plus the final one; duplicates collapsed.
"""
import argparse, json, math, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle

def area(vs):
    return abs(sum(vs[i][0] * vs[(i + 1) % len(vs)][1] - vs[(i + 1) % len(vs)][0] * vs[i][1] for i in range(len(vs)))) / 2

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--snaps", required=True); ap.add_argument("--instance", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--targets", default="0.01,1,5")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    inst = json.load(open(a.instance)); L, W = inst["L"], inst["W"]
    a_set = sum(p["quantity"] * (math.pi * p["radius"] ** 2 if "radius" in p else area(p["vertices"])) for p in inst["pieces"])
    ub = math.floor(L * W / a_set + 1e-9)
    radius = {p["id"]: p["radius"] for p in inst["pieces"] if "radius" in p}
    idx = json.load(open(os.path.join(a.snaps, "index.json")))
    snaps = idx["snapshots"]
    chosen = []
    for t in [float(x) for x in a.targets.split(",")] + [float("inf")]:
        s = snaps[-1] if t == float("inf") else min(snaps, key=lambda s: abs(s["t"] - t))
        if s["seq"] not in [c["seq"] for c in chosen]: chosen.append(s)
    chosen.sort(key=lambda s: s["seq"])
    cmap = plt.get_cmap("tab20")
    fig, axs = plt.subplots(len(chosen), 1, figsize=(10, 2.35 * len(chosen) + 0.5), squeeze=False)
    for ax, s in zip(axs[:, 0], chosen):
        lay = json.load(open(os.path.join(a.snaps, s["file"])))
        for pl in lay["placements"]:
            col = cmap((pl["set_id"] - 1) % 20)
            if "vertices" in pl:
                ax.add_patch(Polygon(pl["vertices"], closed=True, fc=col, ec="k", lw=0.15))
            else:
                ax.add_patch(Circle(pl["center"], pl.get("radius", radius.get(pl["piece_id"], 0)), fc=col, ec="k", lw=0.15))
        ax.plot([0, L, L, 0, 0], [0, 0, W, W, 0], color="#c0392b", lw=1)
        ax.set_xlim(-30, L + 30); ax.set_ylim(-30, W + 30); ax.set_aspect("equal")
        ax.set_title("t = %.2f s · n = %d/%d  (%s)" % (s["t"], s["n"], ub, s.get("source", "")), fontsize=9, loc="left")
        ax.set_ylabel("mm", fontsize=7); ax.tick_params(labelsize=6)
    ttl = "Diễn tiến thật của solver trên %s: mỗi khung = một lần cập nhật layout tốt nhất (màu = bộ/kit)" % idx.get("instance", "")
    if a.label: ttl = "[%s] " % a.label + ttl
    fig.suptitle(ttl, fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(a.out, dpi=200)
    print("wrote", a.out, [(s["seq"], s["t"], s["n"]) for s in chosen], "UB", ub)

if __name__ == "__main__":
    main()
