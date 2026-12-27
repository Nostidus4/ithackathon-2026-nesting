"""Where is the waste of each marker of a finished plan (issue #94)?
    python experiments/gap_map.py RESULT.json INPUT.json OUTDIR [RES=2] [WIDE=20]
RESULT.json: exam output (markers, placements with marker_id and vertices); INPUT.json: the order (W). Run from finals/.
Prints one line per marker and its largest holes; with matplotlib installed (not a project requirement) it also writes
OUTDIR/marker_<id>.png: pieces in grey, clearance of the free space in colour, wide holes outlined and numbered."""

import json, os, sys

sys.path.insert(0, ".")
from server.raster import gap_stats

res_f, inp, outdir = sys.argv[1:4]
res = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
wide = float(sys.argv[5]) if len(sys.argv) > 5 else 20.0
R = json.load(open(res_f))
W = float(json.load(open(inp))["W"])
os.makedirs(outdir, exist_ok=True)
try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
except ImportError:
    plt = None
    print("matplotlib not installed: text only")
layers = {m["marker_id"]: sum(m.get("spreads", [1])) for m in R["markers"]}
print(f"res {res:g} mm, wide = a disc of {wide:g} mm fits; areas in m2")
print(
    f"{'marker':>6} {'layers':>6} {'pieces':>6} {'L mm':>8} {'util %':>7} {'free':>7} {'wide':>7} {'wide/free %':>11} {'wide/fabric %':>13} {'holes':>5}"
)
tot = [0.0, 0.0, 0.0]
for mid in sorted(layers):
    P = [q["vertices"] for q in R["placements"] if q["marker_id"] == mid]
    s = gap_stats(P, W, res=res, wide=wide, top=8, full=True)
    k = layers[mid]
    tot[0] += k * s["free_area"]
    tot[1] += k * s["wide_area"]
    tot[2] += k * s["L"] * W
    print(
        f"{mid:>6} {k:>6} {len(P):>6} {s['L']:>8.1f} {100 * s['occupied_area'] / (s['L'] * W):>7.2f} {s['free_area'] / 1e6:>7.3f} {s['wide_area'] / 1e6:>7.3f} {100 * s['wide_share']:>11.1f} {100 * s['wide_fabric']:>13.2f} {s['n_holes']:>5}"
    )
    for i, h in enumerate(s["holes"], 1):
        print(
            f"       hole {i}: {h['area'] / 100:7.0f} cm2 at x {h['centroid'][0]:6.0f} y {h['centroid'][1]:5.0f}, box {h['bbox'][2] - h['bbox'][0]:4.0f} x {h['bbox'][3] - h['bbox'][1]:4.0f} mm, largest disc {2 * h['radius']:4.0f} mm"
        )
    if plt:
        import numpy as np

        L = s["L"]
        fig, ax = plt.subplots(figsize=(max(8, L / 220), W / 220 + 0.8), dpi=110)
        ax.add_collection(PolyCollection(P, facecolors="#e4e4e4", edgecolors="#555555", linewidths=0.5))
        d = np.ma.masked_where(s["occ"], s["dist"])
        im = ax.imshow(
            d,
            origin="lower",
            extent=(0, L, 0, W),
            cmap="YlOrRd",
            vmin=0,
            vmax=max(wide, float(s["dist"].max())),
            interpolation="nearest",
        )
        top = np.where(s["labels"] <= len(s["holes"]), s["labels"], 0)
        if top.any():
            ax.contour(
                np.linspace(0, L, top.shape[1], endpoint=False) + s["cell"][0] / 2,
                np.linspace(0, W, top.shape[0], endpoint=False) + s["cell"][1] / 2,
                top > 0,
                levels=[0.5],
                colors="#1f4fd8",
                linewidths=1.2,
            )
        for i, h in enumerate(s["holes"], 1):
            ax.text(
                *h["centroid"],
                str(i),
                color="#1f4fd8",
                fontsize=11,
                fontweight="bold",
                ha="center",
                va="center",
                bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none", alpha=0.8),
            )
        ax.set_xlim(0, L)
        ax.set_ylim(0, W)
        ax.set_aspect("equal")
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
        ax.set_title(
            f"marker {mid}: {L:.0f} mm, free {s['free_area'] / 1e6:.3f} m2, of which {100 * s['wide_share']:.0f} % in gaps where a {wide:g} mm disc fits; blue = the {len(s['holes'])} largest holes",
            fontsize=10,
        )
        fig.colorbar(im, ax=ax, fraction=0.012, pad=0.01, label="clearance (mm)")
        fig.tight_layout()
        fig.savefig(os.path.join(outdir, f"marker_{mid}.png"))
        plt.close(fig)
print(
    f"whole plan (weighted by layers): free {tot[0] / 1e6:.2f} m2 = {100 * tot[0] / tot[2]:.2f} % of the fabric, wide gaps {100 * tot[1] / max(tot[0], 1e-9):.1f} % of the free area"
)
