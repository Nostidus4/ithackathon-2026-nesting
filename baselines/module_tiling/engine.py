"""Polygon-aware placement engine (own code): Clipper-based NFP (Minkowski difference),
feasible-region = IFP rectangle minus union of NFPs, candidates = vertices of that region.

Units: integer micrometres (SC = 1000 per mm) inside Clipper; floats in mm outside.
Packing polygons are CONSERVATIVE outer approximations of (piece (+) disk(R)); two packing
polygons that do not overlap  =>  originals are >= 2*(R - rounding) > 1 mm apart.
"""
from __future__ import annotations

import math
import numpy as np
import pyclipper
from shapely.geometry import Polygon

from nesting.geometry import outer_offset

SC = 1000
R_PACK = 0.5 + 0.004      # 4 um slack per piece >> 0.7 um rounding error
QS = 2
SIMP = 0.2


def _simp_out(Q: np.ndarray, tol: float) -> np.ndarray:
    """Simplified polygon that CONTAINS Q (falls back to Q)."""
    q = Polygon(Q)
    s = q.simplify(tol, preserve_topology=True)
    g = s.buffer(tol * 1.05, join_style="mitre", mitre_limit=8)
    if g.geom_type != "Polygon" or not g.buffer(1e-6).contains(q):
        return Q
    ring = np.asarray(g.exterior.coords)[:-1]
    if Polygon(ring).exterior.is_ccw is False:
        ring = ring[::-1]
    return ring


def _rot(P, th):
    c, s = math.cos(th), math.sin(th)
    return np.stack([c * P[:, 0] - s * P[:, 1], s * P[:, 0] + c * P[:, 1]], 1)


def _toint(P):
    return np.rint(P * SC).astype(np.int64)


def convex_parts(poly_int):
    """Hertel-Mehlhorn-like convex decomposition (list of int paths)."""
    import shapely
    g = Polygon(poly_int.astype(float))
    if not g.is_valid:
        g = g.buffer(0)
    tris = [Polygon(t.exterior.coords[:-1]) for t in shapely.constrained_delaunay_triangles(g).geoms]
    parts = tris
    changed = True
    while changed:
        changed = False
        for i in range(len(parts)):
            for j in range(i + 1, len(parts)):
                if parts[i].intersection(parts[j]).length > 0:
                    u = parts[i].union(parts[j])
                    if u.geom_type == "Polygon" and u.convex_hull.area - u.area < 1e-6 * u.area + 1e-3:
                        parts[i] = u.simplify(0)
                        parts.pop(j)
                        changed = True
                        break
            if changed:
                break
    out = []
    for p in parts:
        ring = np.rint(np.asarray(p.exterior.coords)[:-1]).astype(np.int64)
        if not Polygon(ring).exterior.is_ccw:
            ring = ring[::-1]
        out.append([(int(-x), int(-y)) for x, y in ring])   # negated pattern (CCW preserved)
    return out


class Shape:
    __slots__ = ("sid", "item", "phi", "poly", "plist", "ob", "bb", "w", "_neg_parts")

    def __init__(self, sid, item, phi, poly_int, bb):
        self.sid, self.item, self.phi = sid, item, phi
        self.poly = poly_int
        self.plist = [tuple(p) for p in poly_int.tolist()]
        self.ob = (poly_int[:, 0].min(), poly_int[:, 1].min(), poly_int[:, 0].max(), poly_int[:, 1].max())
        self.bb = bb                      # bbox of ORIGINAL pieces (float, um)
        self._neg_parts = None
        self.w = self.ob[2] - self.ob[0]


class Item:
    """One placeable unit: a piece, or a cluster of pieces (comps)."""
    def __init__(self, iid, comps, area):
        self.iid = iid
        self.comps = comps               # [(type_index, ang, dx_mm, dy_mm)] G of comp rel. to item ref
        self.area = area
        self.shapes = {}                 # phi -> Shape


class Engine:
    def __init__(self, inst):
        self.inst = inst
        self.base = {}                   # type -> (P rel G, Qpack)
        for t in inst.pieces:
            if t.is_circle:
                th = np.linspace(0, 2 * math.pi, 96, endpoint=False)
                P = np.stack([t.radius * np.cos(th), t.radius * np.sin(th)], 1)
                P = P * (1 + 1e-3)   # approximates circle from outside (not used in train)
            else:
                P = t.polygon - t.centroid
            Q = _simp_out(outer_offset(P, R_PACK, QS), SIMP)
            self.base[t.index] = (P, Q)
        self._sid = 0
        self.nfp_cache = {}
        self.self_cache = {}
        self.items = {}
        self.stats = {"nfp": 0, "diff": 0}

    # ------------------------------------------------------------------ items / shapes
    def single_item(self, ti):
        key = ("s", ti)
        if key not in self.items:
            self.items[key] = Item(key, [(ti, 0.0, 0.0, 0.0)], self.inst.pieces[ti].area)
        return self.items[key]

    def cluster_item(self, comps, key):
        if key not in self.items:
            self.items[key] = Item(key, comps, sum(self.inst.pieces[c[0]].area for c in comps))
        return self.items[key]

    def shape(self, item, phi):
        phi = round(phi % (2 * math.pi), 9)
        sh = item.shapes.get(phi)
        if sh is not None:
            return sh
        if len(item.comps) == 1:
            ti = item.comps[0][0]
            P, Q = self.base[ti]
            poly = _toint(_rot(Q, phi))
            Pr = _rot(P, phi) * SC
        else:
            polys, pts = [], []
            cs, sn = math.cos(phi), math.sin(phi)
            for ti, ang, dx, dy in item.comps:
                P, Q = self.base[ti]
                ox, oy = cs * dx - sn * dy, sn * dx + cs * dy
                polys.append(Polygon(_rot(Q, ang + phi) + [ox, oy]).buffer(0.01))
                pts.append(_rot(P, ang + phi) + [ox, oy])
            from shapely.ops import unary_union
            g = unary_union(polys)
            if g.geom_type != "Polygon":
                g = g.convex_hull
            g = Polygon(g.exterior)
            ring = np.asarray(g.exterior.coords)[:-1]
            ring = _simp_out(ring, SIMP) if len(ring) > 8 else ring
            if not Polygon(ring).exterior.is_ccw:
                ring = ring[::-1]
            poly = _toint(ring)
            Pr = np.concatenate(pts) * SC
        bb = (Pr[:, 0].min(), Pr[:, 1].min(), Pr[:, 0].max(), Pr[:, 1].max())
        self._sid += 1
        sh = Shape(self._sid, item, phi, poly, bb)
        item.shapes[phi] = sh
        return sh

    # ------------------------------------------------------------------ NFP
    def nfp(self, sa, sb):
        """Positions of sb.ref (relative to sa.ref) where sb overlaps sa.  -> (paths, bbox)."""
        key = (sa.sid, sb.sid)
        r = self.nfp_cache.get(key)
        if r is not None:
            return r
        rk = self.nfp_cache.get((sb.sid, sa.sid))
        if rk is not None:
            paths = [-p for p in rk[0]]
            b = rk[1]
            r = (paths, (-b[2], -b[3], -b[0], -b[1]))
        else:
            self.stats["nfp"] += 1
            try:
                if sb._neg_parts is None:
                    sb._neg_parts = convex_parts(sb.poly)
                allq = []
                for pat in sb._neg_parts:
                    for q in pyclipper.MinkowskiSum(pat, sa.plist, True):
                        allq.append(q)
                    # Clipper sweeps only the boundary of the closed path: add A + p0 to fill interior
                    allq.append([(x + pat[0][0], y + pat[0][1]) for x, y in sa.plist])
                    # ... and the case "A strictly inside the pattern part"
                    allq.append([(x + sa.plist[0][0], y + sa.plist[0][1]) for x, y in pat])
                pc = pyclipper.Pyclipper()
                pc.AddPaths(allq, pyclipper.PT_SUBJECT, True)
                res = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
                paths = [np.asarray(p, dtype=np.int64) for p in res if len(p) >= 3]
            except Exception:
                paths = []
            if not paths:
                # fallback: bounding box rectangle (conservative)
                x0, y0 = sa.ob[0] - sb.ob[2], sa.ob[1] - sb.ob[3]
                x1, y1 = sa.ob[2] - sb.ob[0], sa.ob[3] - sb.ob[1]
                paths = [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.int64)]
            ar = [pyclipper.Area(p.tolist()) for p in paths]
            if ar[int(np.argmax(np.abs(ar)))] < 0:     # outer ring must be positive (CCW)
                paths = [p[::-1].copy() for p in paths]
            # drop tiny (rounding) holes: they are numerical slivers, not usable pockets
            paths = [p for p in paths if pyclipper.Area(p.tolist()) > 0 or abs(pyclipper.Area(p.tolist())) > 1e6]
            allp = np.concatenate(paths)
            r = (paths, (allp[:, 0].min(), allp[:, 1].min(), allp[:, 0].max(), allp[:, 1].max()))
        self.nfp_cache[key] = r
        return r

    def self_ok(self, sh, P):
        """sh and sh shifted by k*P (k>=1 while overlapping extents) do not overlap."""
        key = (sh.sid, P)
        v = self.self_cache.get(key)
        if v is not None:
            return v
        ok = True
        k = 1
        while k * P < sh.w + 2:
            pc = pyclipper.Pyclipper()
            pc.AddPath(sh.plist, pyclipper.PT_SUBJECT, True)
            pc.AddPath([(x + k * P, y) for x, y in sh.plist], pyclipper.PT_CLIP, True)
            res = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
            if res and any(abs(pyclipper.Area(p)) > 0 for p in res):
                ok = False
                break
            k += 1
        self.self_cache[key] = ok
        return ok

    # ------------------------------------------------------------------ feasible points
    def free_points(self, sh, rect, obstacles):
        """Vertices of  rect (reference-point rectangle, ints)  minus  union NFPs.
        obstacles: iterable of (shape, ax, ay)."""
        rx0, ry0, rx1, ry1 = rect
        if rx1 <= rx0 or ry1 <= ry0:
            return None
        clips = []
        for sa, ax, ay in obstacles:
            # cheap reject by packing-bbox: B ref range where overlap possible
            a = sa.ob
            if ax + a[0] - sh.ob[2] >= rx1 or ax + a[2] - sh.ob[0] <= rx0 or \
               ay + a[1] - sh.ob[3] >= ry1 or ay + a[3] - sh.ob[1] <= ry0:
                continue
            paths, b = self.nfp(sa, sh)
            if ax + b[0] >= rx1 or ax + b[2] <= rx0 or ay + b[1] >= ry1 or ay + b[3] <= ry0:
                continue
            off = np.array([ax, ay], dtype=np.int64)
            for p in paths:
                clips.append((p + off).tolist())
        pc = pyclipper.Pyclipper()
        pc.AddPath([(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)], pyclipper.PT_SUBJECT, True)
        if clips:
            pc.AddPaths(clips, pyclipper.PT_CLIP, True)
        self.stats["diff"] += 1
        res = pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        if not res:
            return None
        return np.concatenate([np.asarray(p, dtype=np.int64) for p in res])
