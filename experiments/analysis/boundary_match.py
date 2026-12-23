"""R6: how much boundary is matchable between the large piece types? (offline, aggregate output only)

Per instance (every STEP-th official train set), for the <= 3 largest piece types (area share >= 8 % of the kit):
  1. straight-edge fraction of the perimeter: share of perimeter lying on runs of consecutive edges whose
     direction changes by < 3 deg per vertex and < 8 deg in total, with run length >= 100 mm (and >= 50 mm).
  2. pair interlocking potential for every pair (A,B) of large types, incl. A with itself, over relative
     rotations of B in ANGLE_STEP deg steps and all translations (FFT correlation on a 5 mm raster):
       feasible  = B does not enter A dilated by 1 px (>= 5 mm separation, conservative vs the real 1 mm gap)
       contact   = number of B boundary pixels within 3 px (15 mm) of A, normalised by min(boundary px of A, of B)
       hull_eff  = (area A + area B) / area(convex hull of A u B) for the top-3 contact positions per angle
     Reported: best contact fraction and best hull_eff over angles/positions, plus the single-piece hull_eff.
Only aggregate statistics are printed/written (no coordinates, no renders). Single thread.

Run:  OMP_NUM_THREADS=1 .venv/bin/python experiments/analysis/boundary_match.py [--step 50] [--angle-step 6]
"""
import argparse
import glob
import json
import math
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.geometry import MultiPoint, Polygon
from shapely import affinity

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PX = 5.0  # mm per raster pixel


def straight_fraction(pts, min_len, turn_step=3.0, turn_tot=8.0):
    n = len(pts)
    ang = []
    ln = []
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        ang.append(math.degrees(math.atan2(y1 - y0, x1 - x0)))
        ln.append(math.hypot(x1 - x0, y1 - y0))

    def d(a, b):
        return (a - b + 180) % 360 - 180

    # start the circular scan at the largest turn so runs do not wrap
    turns = [abs(d(ang[i], ang[i - 1])) for i in range(n)]
    s = max(range(n), key=lambda i: turns[i])
    order = [(s + i) % n for i in range(n)]
    runs = []
    cur = [order[0]]
    for i in order[1:]:
        if abs(d(ang[i], ang[cur[-1]])) < turn_step and abs(d(ang[i], ang[cur[0]])) < turn_tot:
            cur.append(i)
        else:
            runs.append(cur)
            cur = [i]
    runs.append(cur)
    per = sum(ln)
    tot = sum(sum(ln[i] for i in r) for r in runs if sum(ln[i] for i in r) >= min_len)
    return tot / per


def raster(poly):
    minx, miny, maxx, maxy = poly.bounds
    w = int((maxx - minx) / PX) + 3
    h = int((maxy - miny) / PX) + 3
    im = Image.new("L", (w, h), 0)
    pts = [((x - minx) / PX + 1, (y - miny) / PX + 1) for x, y in poly.exterior.coords]
    ImageDraw.Draw(im).polygon(pts, fill=1, outline=1)
    return np.array(im, dtype=bool), (minx - PX, miny - PX)


def pair_stats(PA, PB, angle_step):
    A, offA = raster(PA)
    dtA = ndimage.distance_transform_edt(~A)
    A1 = dtA <= 1.0
    A3 = dtA <= 3.0
    bA = A & ~ndimage.binary_erosion(A)
    nA = int(bA.sum())
    best_c, best_h, best_both = 0.0, 0.0, 0.0
    areas = PA.area + PB.area
    for th in np.arange(0, 360, angle_step):
        Br = affinity.rotate(PB, th, origin="centroid")
        B, offB = raster(Br)
        bB = B & ~ndimage.binary_erosion(B)
        nB = int(bB.sum())
        N = (A.shape[0] + B.shape[0], A.shape[1] + B.shape[1])
        N = (int(2 ** math.ceil(math.log2(N[0]))) if N[0] > 64 else 64, int(2 ** math.ceil(math.log2(N[1]))) if N[1] > 64 else 64)
        fa1 = np.fft.rfft2(A1.astype(np.float32), N)
        fa3 = np.fft.rfft2(A3.astype(np.float32), N)
        fb = np.conj(np.fft.rfft2(B.astype(np.float32), N))
        fbb = np.conj(np.fft.rfft2(bB.astype(np.float32), N))
        ov = np.fft.irfft2(fa1 * fb, N)
        ct = np.fft.irfft2(fa3 * fbb, N)
        feas = ov < 0.5
        # t = (iy, ix) shift of B relative to A; valid range -(hB-1)..(hA-1)
        score = np.where(feas, ct, -1.0)
        flat = np.argsort(score.ravel())[-3:]
        for k in flat:
            if score.ravel()[k] <= 0:
                continue
            iy, ix = divmod(int(k), N[1])
            ty = iy - N[0] if iy > N[0] // 2 else iy
            tx = ix - N[1] if ix > N[1] // 2 else ix
            c = score.ravel()[k] / max(1, min(nA, nB))
            best_c = max(best_c, c)
            # place B polygon: B raster origin offB; shifted by (tx,ty) px relative to A raster origin
            dx = offA[0] - offB[0] + tx * PX
            dy = offA[1] - offB[1] + ty * PX
            Bp = affinity.translate(Br, dx, dy)
            hull = MultiPoint(list(PA.exterior.coords) + list(Bp.exterior.coords)).convex_hull
            h = areas / hull.area
            if h > best_h:
                best_h, best_both = h, c
    return best_c, best_h, best_both


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--step", type=int, default=50)
    ap.add_argument("--angle-step", type=float, default=6.0)
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(ROOT, "data", "official_repo", "train", "set_*.json")))[:: a.step]
    rows = []
    for f in files:
        d = json.load(open(f))
        ps = []
        for p in d["pieces"]:
            poly = Polygon(p["vertices"])
            if not poly.is_valid:
                poly = poly.buffer(0)
            ps.append((poly.area * p["quantity"], poly, p["vertices"]))
        tot = sum(x[0] for x in ps)
        ps.sort(key=lambda x: -x[0])
        large = [x for x in ps if x[0] / tot >= 0.08][:3]
        r = {"n_types": len(ps), "n_large": len(large), "large_share": sum(x[0] for x in large) / tot}
        r["straight100"] = float(np.mean([straight_fraction(x[2], 100) for x in large]))
        r["straight50"] = float(np.mean([straight_fraction(x[2], 50) for x in large]))
        r["hull_eff_single"] = float(np.mean([x[1].area / x[1].convex_hull.area for x in large]))
        pc, ph, self_ph, self_pc = [], [], [], []
        for i in range(len(large)):
            for j in range(i, len(large)):
                c, h, cb = pair_stats(large[i][1], large[j][1], a.angle_step)
                pc.append(c)
                ph.append(h)
                if i == j:
                    self_ph.append(h)
                    self_pc.append(c)
        r["pair_best_contact"] = float(np.max(pc))
        r["pair_best_hull_eff"] = float(np.max(ph))
        r["pair_mean_best_hull_eff"] = float(np.mean(ph))
        r["self_best_hull_eff"] = float(np.mean(self_ph))
        r["self_best_contact"] = float(np.mean(self_pc))
        rows.append(r)
        print(os.path.basename(f), {k: round(v, 3) for k, v in r.items()}, flush=True)
    keys = [k for k in rows[0] if k not in ("n_types", "n_large")]
    agg = {k: {"median": float(np.median([r[k] for r in rows])), "mean": float(np.mean([r[k] for r in rows])),
               "p10": float(np.percentile([r[k] for r in rows], 10)), "p90": float(np.percentile([r[k] for r in rows], 90))} for k in keys}
    agg["n_instances"] = len(rows)
    print(json.dumps(agg, indent=1))


if __name__ == "__main__":
    main()
