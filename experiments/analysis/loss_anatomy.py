"""Loss anatomy of composed KAS layouts (ACC-2 outputs).  Single-threaded, ~2-6 s/set.

Usage: .venv/bin/python experiments/analysis/loss_anatomy.py [--sets set_000033 ...] [--out results/bench/loss_anatomy/per_set.jsonl]

Definitions (all areas are fractions of the *used strip* S = xmax * 1500, so they add up to 1):
  P      piece area (exact, shapely)                       rho = n*A_kit/S
  clear  union(piece buffered 0.5 mm) minus pieces        (kerf: unavoidable; gap rule is >=1 mm)
  free   strip minus union(piece buffered 0.5 mm)         (what a new piece buffered 0.5 could still use)
  free is cross-classified by
    hull   : inside the convex hull (buffered 0.5) of some placed piece => "unrecovered concavity"; else "between hulls"
    size   : morphological opening of `free` by disk radius 4 mm / 10 mm => sliver (<8 mm wide), pocket8 (8-20 mm), hole20 (>=20 mm wide)
    loc    : edge_y (<30 mm from top/bottom sheet edge) > left (x<30) > seam (+-20 mm around block boundary) > interior
Raster resolution 2 mm; raster fractions are rescaled so that P+clear+free == 1 and P == exact rho.
Blocks are inferred from output order: kit has Q placements (sum of quantities); a block starts at placement i with
set_id a; if the next Q placements are all set_id a it is a k=1 block, else a k=2 block of 2Q placements.
"""
import argparse, glob, json, math, os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import shapely
from shapely.geometry import Polygon

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RES = 2.0
GAP_HALF = 0.5
EDGE_PX, SEAM_MM = 15, 20.0


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return (x * x + y * y) <= r * r


def draw(img_size, polys, fills):
    im = Image.new("I", img_size, 0)
    d = ImageDraw.Draw(im)
    for p, f in zip(polys, fills):
        xy = [((x / RES) - 0.5, (y / RES) - 0.5) for x, y in p.exterior.coords]
        d.polygon(xy, fill=int(f))
    return np.array(im).T if False else np.array(im)  # shape (Ny, Nx)


def infer_blocks(pl, Q):
    blocks, i, N = [], 0, len(pl)
    while i < N:
        a = pl[i]["set_id"]
        seg = pl[i:i + Q]
        if all(p["set_id"] == a for p in seg):
            blocks.append((i, i + Q, 1)); i += Q
        else:
            blocks.append((i, i + 2 * Q, 2)); i += 2 * Q
    assert i == N, (i, N)
    return blocks


def fit_test(free, ptype_poly, rots=24):
    """Positions where the piece (buffered 0.5) fits entirely in `free` (raster 2 mm, 15 deg steps, FFT correlation).
    Returns (#connected fit-regions over all rotations, fit-region pixel count at best rotation)."""
    from scipy.signal import fftconvolve
    bp = ptype_poly.buffer(GAP_HALF)
    c = bp.centroid
    rad = max(math.hypot(x - c.x, y - c.y) for x, y in bp.exterior.coords) / RES
    r = int(math.ceil(rad)) + 2
    nf = (~free).astype(np.float32)
    nf = np.pad(nf, ((r, r), (r, 0)), constant_values=0.0)          # outside top/bottom/left is free
    nf = np.pad(nf, ((0, 0), (0, r)), constant_values=1.0)           # beyond xmax is not usable
    hit = np.zeros(free.shape, bool)
    for k in range(rots):
        q = shapely.affinity.translate(shapely.affinity.rotate(bp, k * 360.0 / rots, origin=(c.x, c.y)), -c.x, -c.y)
        im = Image.new("L", (2 * r + 1, 2 * r + 1), 0)
        ImageDraw.Draw(im).polygon([(x / RES + r, y / RES + r) for x, y in q.exterior.coords], fill=1)
        S = np.array(im, np.float32)
        if S.sum() == 0:
            continue
        cor = fftconvolve(nf, S[::-1, ::-1], mode="valid")  # (Ny+... ) -> size (Ny, Nx) region
        hit |= cor[: free.shape[0], : free.shape[1]] < 0.5
    return int(ndi.label(hit)[1]), int(hit.sum())


def analyse(setname, accdir, indir):
    inst = json.load(open(os.path.join(indir, setname + ".json")))
    L, W = inst["L"], inst["W"]
    tarea, Q = {}, 0
    for pc in inst["pieces"]:
        tarea[pc["id"]] = Polygon(pc["vertices"]).area
        Q += pc["quantity"]
    A_kit = sum(tarea[pc["id"]] * pc["quantity"] for pc in inst["pieces"])
    UB = int(math.floor(L * W / A_kit))
    pl = json.load(open(os.path.join(accdir, setname + ".json")))["placements"]
    polys = [Polygon(p["vertices"]) for p in pl]
    n = len({p["set_id"] for p in pl})
    xmax = max(p.bounds[2] for p in polys)
    S = xmax * W
    rho = n * A_kit / S
    # blocks
    blocks = []
    for (a, b, k) in infer_blocks(pl, Q):
        bb = [polys[j].bounds for j in range(a, b)]
        mn, mx = min(x[0] for x in bb), max(x[2] for x in bb)
        parea = sum(polys[j].area for j in range(a, b))
        blocks.append(dict(k=k, minx=mn, maxx=mx, w=mx - mn, rho=parea / ((mx - mn) * W)))
    sum_w = sum(b["w"] for b in blocks)
    # rasters
    Nx, Ny = int(math.ceil(xmax / RES)), int(round(W / RES))
    buf = [p.buffer(GAP_HALF) for p in polys]
    hulls = [p.convex_hull.buffer(GAP_HALF) for p in polys]
    # PIL fills boundary pixels => raster overestimates; calibrate a uniform inward shrink so raster P == exact P
    Pm0 = draw((Nx, Ny), polys, [1] * len(polys)) > 0
    perim_px = sum(p.length for p in polys) / RES
    shrink_px = max(0.0, (Pm0.sum() - n * A_kit / (RES * RES)) / perim_px)
    sh = shrink_px * RES
    def shr(g):
        h = g.buffer(-sh)
        return h if (not h.is_empty and h.geom_type == "Polygon") else g
    lab = draw((Nx, Ny), [shr(g) for g in buf], range(1, len(buf) + 1))
    Pm = draw((Nx, Ny), [shr(g) for g in polys], [1] * len(polys)) > 0
    Hm = draw((Nx, Ny), [shr(g) for g in hulls], [1] * len(hulls)) > 0
    Bm = lab > 0
    free = ~Bm
    tot = Nx * Ny
    P_r = Pm.sum() / tot
    clear = (Bm & ~Pm)
    # size classes by opening
    o8 = ndi.binary_opening(free, structure=disk(2))
    o20 = ndi.binary_opening(free, structure=disk(5))
    size = np.where(o20, 2, np.where(o8, 1, 0))  # 0 sliver 1 pocket8 2 hole20
    # location
    loc = np.full(free.shape, 3, np.int8)  # 3 interior
    xs = (np.arange(Nx) + 0.5) * RES
    seamcol = np.zeros(Nx, bool)
    for i in range(1, len(blocks)):
        lo = min(blocks[i]["minx"], blocks[i - 1]["maxx"]) - SEAM_MM
        hi = max(blocks[i]["minx"], blocks[i - 1]["maxx"]) + SEAM_MM
        seamcol |= (xs >= lo) & (xs <= hi)
    loc[:, seamcol] = 2
    loc[:, : EDGE_PX] = 1
    loc[:EDGE_PX, :] = 0
    loc[-EDGE_PX:, :] = 0
    cross = {}
    fr = free
    for li, ln in enumerate(["edge_y", "left", "seam", "interior"]):
        for si, sn in enumerate(["sliver", "pocket8", "hole20"]):
            for hi_, hn in enumerate(["between_hulls", "in_hull"]):
                cnt = int((fr & (loc == li) & (size == si) & (Hm == bool(hi_))).sum())
                cross[f"{ln}|{sn}|{hn}"] = cnt / tot
    area_loc = {ln: float((loc == li).sum() / tot) for li, ln in enumerate(["edge_y", "left", "seam", "interior"])}
    free_loc = {ln: float((fr & (loc == li)).sum() / tot) for li, ln in enumerate(["edge_y", "left", "seam", "interior"])}
    # per-piece-type waste attribution
    notfree = Bm
    dist, idx = ndi.distance_transform_edt(~notfree, return_indices=True)
    nearest = lab[idx[0], idx[1]]  # label id of nearest buffered piece
    owner = nearest[free]
    cnts = np.bincount(owner, minlength=len(polys) + 1)
    cnts_hull = np.bincount(nearest[free & Hm], minlength=len(polys) + 1)
    per_type = {}
    for j, p in enumerate(pl):
        t = per_type.setdefault(p["piece_id"], dict(cnt=0, area=0.0, hull=0.0, attr=0.0, attr_hull=0.0))
        t["cnt"] += 1; t["area"] += polys[j].area; t["hull"] += polys[j].convex_hull.area
        t["attr"] += cnts[j + 1] / tot; t["attr_hull"] += cnts_hull[j + 1] / tot
    for k, t in per_type.items():
        t["area_frac_kit"] = tarea[k] / A_kit
    # holes
    lab20, n20 = ndi.label(o20)
    a20 = (np.bincount(lab20.ravel())[1:] * RES * RES).tolist() if n20 else []
    lab8, n8 = ndi.label(o8)
    a8 = (np.bincount(lab8.ravel())[1:] * RES * RES).tolist() if n8 else []
    # fit test for 3 smallest types (by area)
    ptypes = {pc["id"]: Polygon(pc["vertices"]) for pc in inst["pieces"]}
    smallest = sorted(ptypes, key=lambda k: tarea[k])[:2]
    fits = {}
    free_cons = ndi.binary_erosion(free, structure=disk(1), border_value=1)  # conservative: 2 mm extra clearance
    for k in smallest:
        cf, sl = fit_test(free, ptypes[k])
        cc, sc = fit_test(free_cons, ptypes[k])
        fits[k] = dict(area=tarea[k], nominal_regions=cf, nominal_px=sl, cons_regions=cc, cons_px=sc)
    sum_hull = sum(p.convex_hull.area for p in polys)
    union_hull_r = Hm.sum() / tot * S
    res = dict(set=setname, n=n, UB=UB, A_kit=A_kit, Q=Q, xmax=xmax, S=S, rho=rho, nUB=n / UB,
               P_raster=float(P_r), clear_raster=float(clear.sum() / tot), free_raster=float(free.sum() / tot),
               hull_conc_total=float((sum_hull - sum(p.area for p in polys)) / S),
               hull_overlap=float(max(0.0, sum_hull - union_hull_r) / S),
               hull_union_frac=float(Hm.sum() / tot),
               shrink_mm=sh, blocks=blocks, sum_w=sum_w, seam_net_mm=xmax - sum_w, n_blocks=len(blocks),
               cross=cross, area_loc=area_loc, free_loc=free_loc, per_type=per_type,
               holes20_areas=a20, holes8_areas=a8, fits=fits, tail=L - xmax)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", nargs="*")
    ap.add_argument("--acc", default=os.path.join(ROOT, "results/bench/kas_gate2/acc2"))
    ap.add_argument("--inputs", default=os.path.join(ROOT, "data/official_repo/train"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results/bench/loss_anatomy/per_set.jsonl"))
    a = ap.parse_args()
    sets = a.sets or sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(a.acc, "set_*.json")) if not f.endswith("summary.json"))
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(l)["set"] for l in open(a.out) if l.strip()}
    import time
    with open(a.out, "a") as f:
        for s in sets:
            if s in done:
                continue
            t = time.process_time()
            r = analyse(s, a.acc, a.inputs)
            f.write(json.dumps(r) + "\n"); f.flush()
            print(s, "n", r["n"], "rho %.4f" % r["rho"], "blocks", r["n_blocks"], "cpu %.1fs" % (time.process_time() - t), flush=True)


if __name__ == "__main__":
    main()
