"""Side-by-side PNG: kas vs PackingSolver block layouts. usage: render.py SET KAS_JSON PS_CERT OUT.png"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
from geomcheck import load_polys_kas, load_polys_ps, check
s, kas, ps, out = sys.argv[1:5]
fig, axs = plt.subplots(1, 2, figsize=(11, 7))
cols = plt.cm.tab20.colors
for ax, name, polys in ((axs[0], "kas (sparrow fork)", load_polys_kas(kas)), (axs[1], "PackingSolver LS-DT", load_polys_ps(ps, s))):
    r = check(polys, s, 2)
    ids = sorted({p for p, _ in polys})
    for pid, v in polys:
        ax.add_patch(MP(v, closed=True, fc=cols[ids.index(pid) % 20], ec="k", lw=0.3))
    ax.plot([r["xmax"]] * 2, [0, 1500], "r--", lw=0.8)
    ax.set_xlim(0, r["width"] + 10); ax.set_ylim(0, 1500); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(f"{s}  {name}: width {r['width']:.1f} mm, block util {r['util_block']:.3f}, valid={r['valid']}", fontsize=7)
plt.tight_layout(); plt.savefig(out, dpi=70)
