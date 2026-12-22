"""Render best/worst single-type strips + one mixed block. usage: plot.py RUNDIR"""
import json, sys, math
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = sys.argv[1]; OUT = "results/bench/v3_d1"; TR = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
R = json.load(open(f"{OUT}/results.json"))
def centroid(v):
    v = np.array(v); x, y = v[:, 0], v[:, 1]; x1, y1 = np.roll(x, -1), np.roll(y, -1); c = x*y1-x1*y; A = c.sum()/2
    return np.array([((x+x1)*c).sum()/(6*A), ((y+y1)*c).sum()/(6*A)])
def draw(ax, name, blockfile, title, inst_name=None):
    inst = json.load(open(f"{TR}/{inst_name or name}.json")); rows = json.load(open(blockfile))
    for s, t, th, tx, ty in rows:
        v = np.array(inst["pieces"][t]["vertices"]); g = centroid(v); c, sn = math.cos(th), math.sin(th)
        q = (v-g) @ np.array([[c, sn], [-sn, c]]) + [tx, ty]
        ax.fill(q[:, 0], q[:, 1], alpha=.6, ec="k", lw=.3)
    ax.set_aspect("equal"); ax.set_title(title, fontsize=7); ax.set_ylim(0, 1500)
ts = [t for t in R["types"] if t["share"] >= .03]
ts.sort(key=lambda t: t["rho"]); pick = [ts[0], ts[len(ts)//2], ts[-1]]
fig, axs = plt.subplots(1, 4, figsize=(14, 5))
for ax, t in zip(axs, pick):
    sub = "s%d" % t["seed"]
    draw(ax, t["name"], f"{D}/{sub}/blocks/{t['name']}_k1_T20_s{t['seed']}.json", f"{t['set']} t{t['type']} share {t['share']:.2f} rho {t['rho']:.3f}")
s = max(R["sets"], key=lambda r: r["delta"])["set"]
draw(axs[3], s, f"{D}/mix/blocks/{s}_k2_T40_s0.json", f"{s} mixed k=2 rho {[r for r in R['sets'] if r['set']==s][0]['rho_mix']:.3f}")
plt.tight_layout(); plt.savefig(f"{OUT}/strips.png", dpi=70)
