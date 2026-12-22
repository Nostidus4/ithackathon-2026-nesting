"""PNG before/after: big-only block (blue) vs A layout with inserted small pieces (red). usage: render.py SET SEED"""
import json, sys, os
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/lns"); sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/v3_d2b")
from lnslib import load_instance, inst_path, Placement, pl_poly
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = "/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/results/bench/v3_d2b"
s, sd = sys.argv[1], int(sys.argv[2]); mode = sys.argv[3] if len(sys.argv) > 3 else "A"
inst = load_instance(inst_path(s))
lay = [Placement(*r) for r in json.load(open(f"{R}/lay/{s}_{mode}_s{sd}_t3.json"))]
import d2b
big, small, kept, _ = d2b.load_big(inst, s, sd, 3)
bigset = {(p.type_index) for p in big}
wb = max(pl_poly(inst, p).bounds[2] for p in big); wa = max(pl_poly(inst, p).bounds[2] for p in lay)
for tag, pls in (("before", big), ("after", lay)):
    fig, ax = plt.subplots(figsize=(12, 12 * 1500 / max(wa, 1) * 0.9 + 1.2))
    for p in pls:
        q = pl_poly(inst, p); ax.fill(*q.exterior.xy, fc="#e8553f" if p.type_index in small else "#9ec5e8", ec="k", lw=.3)
    ax.axvline(wb, c="g", lw=1, ls="--"); ax.axvline(wa, c="r", lw=1, ls=":")
    ax.set_xlim(0, wa * 1.02); ax.set_ylim(0, 1500); ax.set_aspect("equal")
    ax.set_title(f"{s} seed{sd} {mode} {tag}: w_big={wb:.0f} w_after={wa:.0f} ({wa/wb-1:+.1%})")
    fig.savefig(f"{R}/{s}_{mode}_s{sd}_{tag}.png", dpi=70, bbox_inches="tight"); plt.close(fig)
