"""Step B: insert the dropped small pieces of 2 kits into the free space of a big-only k=2 block (1 mm gap).
usage: fill.py SET THR SEED [--png OUT]  -> prints json line"""
import json, math, sys, time
import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import fftconvolve
from shapely.geometry import Polygon
from shapely.strtree import STRtree
ROOT = "/Users/mac/Documents/ITHackathon"
OUT = f"{ROOT}/.claude/worktrees/v3-d2/results/bench/v3_d2"
H, GAP, NROT, K = 1500, 1.0, 24, 2

def parea(p):
    v = np.array(p["vertices"]); x, y = v[:, 0], v[:, 1]
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2

def raster(poly, shape, off=(0, 0)):
    im = Image.new("L", (shape[1], shape[0]), 0)
    pts = [(x - off[0], y - off[1]) for x, y in poly.exterior.coords]
    ImageDraw.Draw(im).polygon(pts, fill=1, outline=1)
    return np.array(im, dtype=np.float32)

def fill(s, thr, seed, key):
    inst = json.load(open(f"{ROOT}/data/official_repo/train/{s}.json"))
    ak = sum(p["quantity"] * parea(p) for p in inst["pieces"])
    small = [p for p in inst["pieces"] if parea(p) / ak < float(thr) / 100]
    off = json.load(open(f"{OUT}/blk/official/{key}.json"))["placements"]
    placed = [Polygon(p["vertices"]) for p in off]
    wblk = max(max(x for x, _ in pl.exterior.coords) for pl in placed)
    wd = int(math.floor(wblk))
    occ = np.zeros((H, wd), np.float32)
    for pl in placed:
        occ = np.maximum(occ, raster(pl.buffer(GAP + 0.02, 16), occ.shape))
    todo = []
    for p in small:
        poly = Polygon(p["vertices"]); todo += [(p["id"], poly)] * (K * p["quantity"])
    todo.sort(key=lambda t: -t[1].area)
    new, nplaced, a_pl, a_all = [], 0, 0.0, sum(t[1].area for t in todo)
    tree_geoms = list(placed)
    for pid, poly in todo:
        best = None
        for r in range(NROT):
            th = 2 * math.pi * r / NROT
            c, sn = math.cos(th), math.sin(th)
            xs = np.array(poly.exterior.coords)
            q = np.stack([c * xs[:, 0] - sn * xs[:, 1], sn * xs[:, 0] + c * xs[:, 1]], 1)
            q -= q.min(0)
            qp = Polygon(q); h, w = int(math.ceil(q[:, 1].max())) + 1, int(math.ceil(q[:, 0].max())) + 1
            if h > H or w > wd: continue
            m = raster(qp, (h, w))
            cv = fftconvolve(occ, m[::-1, ::-1], mode="valid")
            ok = np.argwhere(cv < 0.5)  # (oy, ox)
            if len(ok) == 0: continue
            # leftmost, then lowest; try a few candidates for the exact check
            order = np.lexsort((ok[:, 0], ok[:, 1]))
            for idx in order[:20]:
                oy, ox = ok[idx]
                cand = Polygon(q + np.array([ox, oy]))
                if cand.bounds[2] > wblk or cand.bounds[3] > H: continue
                if min(g.distance(cand) for g in tree_geoms) >= GAP:
                    key2 = (ox, oy)
                    if best is None or key2 < best[0]: best = (key2, cand)
                    break
        if best is None: continue
        cand = best[1]; tree_geoms.append(cand); new.append(cand)
        occ = np.maximum(occ, raster(cand.buffer(GAP + 0.02, 16), occ.shape)); nplaced += 1; a_pl += cand.area
    return dict(set=s, thr=thr, seed=seed, w_big=wblk, n_small=len(todo), n_placed=nplaced,
                area_small=a_all, area_placed=a_pl, frac_area_placed=a_pl / a_all if a_all else 1.0,
                ak=ak), placed, new

def main():
    s, thr, seed = sys.argv[1], sys.argv[2], sys.argv[3]
    key = f"{s}_t{thr}"
    import os
    for t2 in (thr, "1", "3", "8"):  # deduped instances share a file (same kept set)
        k2 = f"v3d2_{s}_t{t2}_k2_T40_s{seed}"
        if os.path.exists(f"{OUT}/blk/official/{k2}.json"): key = k2; break
    t0 = time.time(); r, placed, new = fill(s, thr, seed, key); r["sec"] = time.time() - t0
    if "--png" in sys.argv:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        for tag, polys in (("big", placed), ("fill", placed + new)):
            fig, ax = plt.subplots(figsize=(10, 10 * 1500 / max(r["w_big"], 1500) * 0.6 + 2))
            for pl in placed: ax.fill(*pl.exterior.xy, fc="#9ec5e8", ec="k", lw=.3)
            if tag == "fill":
                for pl in new: ax.fill(*pl.exterior.xy, fc="#e8553f", ec="k", lw=.3)
            ax.set_xlim(0, r["w_big"]); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.set_title(f"{s} t{thr}% seed{seed} {tag}")
            fig.savefig(f"{OUT}/{s}_t{thr}_{tag}.png", dpi=70); plt.close(fig)
    print(json.dumps(r))

if __name__ == "__main__": main()
