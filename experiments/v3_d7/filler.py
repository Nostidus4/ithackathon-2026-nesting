"""Raster-proposed, shapely-verified greedy hole filler (iteration 1).
Obstacles (placed polygons) are rasterised at RES mm after buffering by the gap; candidate poses of a piece are found by
cross-correlation of the occupancy with the piece mask (FFT); the chosen pose is verified exactly with shapely.distance >= GAP.
"""
import math, numpy as np, shapely
from shapely.geometry import Polygon
from shapely import affinity
from PIL import Image, ImageDraw
from scipy.signal import fftconvolve

RES = 2.0
H = 1500.0
GAP = 1.001


def raster(polys, nx, ny, buf):
    im = Image.new('L', (nx, ny), 0)
    d = ImageDraw.Draw(im)
    for p in polys:
        q = p.buffer(buf, join_style='mitre', mitre_limit=3) if buf else p
        gs = list(q.geoms) if q.geom_type == 'MultiPolygon' else [q]
        for g in gs:
            d.polygon([(x / RES, y / RES) for x, y in g.exterior.coords], fill=1, outline=1)
    return im


def piece_mask(Pv, th):
    c, s = math.cos(th), math.sin(th)
    V = Pv @ np.array([[c, s], [-s, c]])    # rows: R @ v
    mn = V.min(0); mx = V.max(0)
    w = int(math.ceil((mx[0] - mn[0]) / RES)) + 2; h = int(math.ceil((mx[1] - mn[1]) / RES)) + 2
    im = Image.new('L', (w, h), 0)
    ImageDraw.Draw(im).polygon([((x - mn[0]) / RES, (y - mn[1]) / RES) for x, y in V], fill=1, outline=1)
    return np.asarray(im, dtype=np.float32), mn, V


def fill(obst, items, xmax, angles=12, window_y=None, verbose=False, max_tries=12):
    """obst: list of shapely polys (fixed). items: list of dict(t, Pv(centered verts), area) one per piece to place (any order).
    Region: x in [0,xmax], y in [0,H]. Returns (placed list of dict(t,th,cx,cy,poly), remaining items)."""
    nx = int(math.ceil(xmax / RES)) + 1; ny = int(H / RES)
    O = np.asarray(raster(obst, nx, ny, GAP), dtype=np.float32).copy()
    tree_polys = list(obst)
    placed, rem = [], []
    exhausted = set()
    items = sorted(items, key=lambda it: -it['area'])
    ths = [2 * math.pi * k / angles for k in range(angles)]
    masks = {}
    for it in items:
        t = it['t']
        if t in exhausted:
            rem.append(it); continue
        best = None
        tr = shapely.STRtree(tree_polys)
        for th in ths:
            key = (t, th)
            if key not in masks: masks[key] = piece_mask(it['Pv'], th)
            M, mn, V = masks[key]
            if M.shape[0] > ny or M.shape[1] > nx: continue
            ov = fftconvolve(O, M[::-1, ::-1], mode='valid')
            feas = np.argwhere(ov < 0.5)
            if len(feas) == 0: continue
            # leftmost then lowest
            order = np.lexsort((feas[:, 0], feas[:, 1]))
            tried = 0
            for oi in order[:: max(1, len(order) // 400)]:   # subsample candidates, leftmost first
                i0, j0 = feas[oi]
                x0, y0 = j0 * RES, i0 * RES
                Q = Polygon(V - mn + np.array([x0, y0]))
                cx, cy = x0 - mn[0], y0 - mn[1]
                if Q.bounds[0] < 0 or Q.bounds[2] > xmax or Q.bounds[1] < 0 or Q.bounds[3] > H:
                    continue
                cand = tr.query(Q.buffer(GAP + 1))
                if len(cand) == 0 or float(shapely.distance(Q, np.array(tree_polys, dtype=object)[cand]).min()) >= GAP:
                    sc = (x0, y0)
                    if best is None or sc < best[0]:
                        best = (sc, th, cx, cy, Q, i0, j0, M)
                    break
                tried += 1
                if tried >= max_tries: break
        if best is None:
            exhausted.add(t); rem.append(it); continue
        _, th, cx, cy, Q, i0, j0, M = best
        placed.append(dict(t=t, th=th, cx=cx, cy=cy, poly=Q))
        tree_polys.append(Q)
        R2 = np.asarray(raster([Q], nx, ny, GAP), dtype=np.float32)
        O = np.maximum(O, R2)
    return placed, rem
