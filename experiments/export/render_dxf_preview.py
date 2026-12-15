#!/usr/bin/env python3
"""matplotlib render of a RE-PARSED DXF (uses the reader in to_dxf.py). Not a LibreOffice render."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from to_dxf import parse_dxf

def draw(ax, path, title):
    r = parse_dxf(path)
    for lay, pts, closed in r["polylines"]:
        if lay == "SHEET":
            xs = [p[0] for p in pts] + [pts[0][0]]; ys = [p[1] for p in pts] + [pts[0][1]]
            ax.plot(xs, ys, color="#c0392b", lw=1.2)
        else:
            ax.add_patch(Polygon(pts, closed=True, fill=True, fc="#dbe7f5", ec="#1f4e79", lw=0.4))
    for lay, c, rad in r["circles"]:
        ax.add_patch(Circle(c, rad, fc="#fde9c9", ec="#a35a00", lw=0.5))
    ax.set_xlim(-50, 6050); ax.set_ylim(-50, 1550); ax.set_aspect("equal"); ax.set_title(title, fontsize=8)
    ax.tick_params(labelsize=6)
    return len(r["polylines"]) - 1, len(r["circles"])

d = "results/bench/export"
fig, axs = plt.subplots(3, 1, figsize=(10, 7.6))
jobs = [("set_000278.dxf", "set_000278 (official train): %d polylines"),
        ("set_000400.dxf", "set_000400 (dev-200): %d polylines"),
        ("c10_large_circles.dxf", "c10_large (circles + polygons): %d polylines + %d CIRCLE")]
for ax, (f, t) in zip(axs, jobs):
    p = os.path.join(d, f); r = parse_dxf(p)
    np_, nc = len(r["polylines"]) - 1, len(r["circles"])
    draw(ax, p, "DXF %s - %s" % (f, (t % ((np_, nc) if "%d CIRCLE" in t else np_))))
    ax.set_ylabel("mm", fontsize=6)
fig.suptitle("Render matplotlib tu DXF da doc lai (KHONG phai LibreOffice) - toa do mm, goc duoi-trai", fontsize=9)
fig.tight_layout(rect=(0, 0, 1, 0.97))
fig.savefig("docs/proposal/fig_v2/fig_dxf_preview.png", dpi=170)
