"""H4 pocket matching: shared geometry. Host = large concave type; guests = small types placed in pocket of host hull."""
import json, math
import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import fftconvolve
from shapely.geometry import Polygon
from shapely.affinity import rotate, translate
from shapely import prepared
ROOT = "/Users/mac/Documents/ITHackathon"
TR = f"{ROOT}/data/official_repo/train"
GAP = 1.0
NROT = 24
PROT = 2.0   # allowed protrusion beyond convex hull (mm)

def load(s):
    x = json.load(open(f"{TR}/{s}.json"))
    ps = []
    for p in x["pieces"]:
        poly = Polygon(p["vertices"])
        if not poly.is_valid: poly = poly.buffer(0)
        ps.append(dict(id=p["id"], q=p["quantity"], poly=poly, area=poly.area, v=p["vertices"]))
    ak = sum(p["q"] * p["area"] for p in ps)
    for p in ps:
        p["share"] = p["q"] * p["area"] / ak      # kas LARGE_SHARE definition (q*area/total)
        p["copy"] = p["area"] / ak                # per-copy share of kit area
    return x, ps, ak

def raster(poly, shape, off):
    im = Image.new("L", (shape[1], shape[0]), 0)
    def ring(r): return [(x - off[0], y - off[1]) for x, y in r.coords]
    d = ImageDraw.Draw(im)
    if poly.geom_type == "MultiPolygon":
        for g in poly.geoms: d.polygon(ring(g.exterior), fill=1, outline=1)
    else:
        d.polygon(ring(poly.exterior), fill=1, outline=1)
    return np.array(im, dtype=np.float32)

def host_guests(host_poly, guests, prot=PROT, nrot=NROT, gap=GAP):
    """greedy: guests = list of (key, poly) in decreasing area. returns list of (key, placed_poly, theta)."""
    hull = host_poly.convex_hull
    allowed = hull.buffer(prot, 8) if prot > 0 else hull
    x0, y0, x1, y1 = allowed.bounds
    x0 = math.floor(x0) - 2; y0 = math.floor(y0) - 2
    W = int(math.ceil(x1 - x0)) + 3; H = int(math.ceil(y1 - y0)) + 3
    occ = raster(host_poly.buffer(gap + 0.35, 8), (H, W), (x0, y0))      # forbidden (raster margin 0.35 for 1mm grid)
    outside = 1.0 - raster(allowed, (H, W), (x0, y0))                    # outside allowed region
    forb = np.maximum(occ, outside)
    placed, placed_polys = [], []
    for key, g in guests:
        best = None
        for r in range(nrot):
            th = 360.0 * r / nrot
            q = rotate(g, th, origin=(0, 0))
            bx0, by0, bx1, by1 = q.bounds
            q = translate(q, -bx0, -by0)
            h, w = int(math.ceil(by1 - by0)) + 1, int(math.ceil(bx1 - bx0)) + 1
            if h > H or w > W: continue
            m = raster(q, (h, w), (0, 0))
            cv = fftconvolve(forb, m[::-1, ::-1], mode="valid")
            ok = np.argwhere(cv < 0.5)
            if len(ok) == 0: continue
            order = np.lexsort((ok[:, 0], ok[:, 1]))
            tried = 0
            for idx in order[::max(1, len(order) // 40)][:40]:
                oy, ox = ok[idx]
                cand = translate(q, ox + x0, oy + y0)
                if not allowed.contains(cand): continue
                if host_poly.distance(cand) < gap: continue
                if any(pp.distance(cand) < gap for pp in placed_polys): continue
                key2 = (ox, oy)
                if best is None or key2 < best[0]: best = (key2, cand, th)
                break
        if best is None: continue
        cand = best[1]
        placed.append((key, cand, best[2])); placed_polys.append(cand)
        forb = np.maximum(forb, raster(cand.buffer(gap + 0.35, 8), (H, W), (x0, y0)))
    return placed

def plan_set(ps, ak, host_mode="large"):
    """returns list of host plans: dict(host=index, guests=[(guest idx, poly, theta)], area_per_kit)."""
    rem = {i: p["q"] for i, p in enumerate(ps)}          # remaining per-kit demand
    if host_mode == "large": hosts = [i for i, p in enumerate(ps) if p["share"] >= 0.05]
    else: hosts = [i for i, p in enumerate(ps) if p["share"] >= 0.05 or p["copy"] >= 0.03]
    hosts = [i for i in hosts if ps[i]["poly"].convex_hull.area - ps[i]["area"] > 50]
    hosts.sort(key=lambda i: -(ps[i]["poly"].convex_hull.area - ps[i]["area"]) * ps[i]["q"])
    hostset = set(hosts)
    plans, pocket_tot = [], 0.0
    for hi in hosts:
        B = ps[hi]
        pocket = B["poly"].convex_hull.area - B["poly"].buffer(GAP).intersection(B["poly"].convex_hull).area
        pocket_tot += pocket * B["q"] / ak
        cands = [(j, p) for j, p in enumerate(ps) if j not in hostset and p["copy"] < 0.03 and rem[j] >= B["q"] and p["area"] < pocket]
        cands.sort(key=lambda t: -t[1]["area"])
        # per-copy hosting: each guest type j may be used n times in one host copy as long as q_B*n <= rem[j]
        guests = []
        for j, p in cands:
            guests += [(j, p["poly"])] * max(1, rem[j] // B["q"])
        guests = guests[:60]
        pl = host_guests(B["poly"], guests)
        if not pl: continue
        use = {}
        for j, _, _ in pl: use[j] = use.get(j, 0) + 1
        for j, n in use.items(): rem[j] -= n * B["q"]
        a = sum(ps[j]["area"] for j, _, _ in pl) * B["q"] / ak
        plans.append(dict(host=hi, guests=[(j, poly, th) for j, poly, th in pl], absorbed=a))
    return plans, pocket_tot
