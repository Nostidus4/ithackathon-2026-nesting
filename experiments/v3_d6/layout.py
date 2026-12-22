"""Materialise the finite-strip layout of a lattice from stored (phi, off) with ORIGINAL polygons."""
import math, numpy as np
from shapely.geometry import Polygon
from shapely import affinity
import shapely
H = 1500.0


def strip_layout(res, lat, Wd):
    s = lat['strip'][str(Wd)]
    phi, (al, be) = s['phi'], s['off']
    c, sn = math.cos(phi), math.sin(phi)
    Rm = np.array([[c, -sn], [sn, c]])
    Pv = np.array(res['centered_vertices'])
    v1 = Rm @ np.array(lat['v1']); v2 = Rm @ np.array(lat['v2'])
    shapes = [Pv @ Rm.T]
    if 't' in lat: shapes.append((-Pv + np.array(lat['t'])) @ Rm.T)
    M = np.array([v1, v2]).T; Mi = np.linalg.inv(M)
    ext = 4000
    corners = np.array([[-ext, -ext], [-ext, ext], [Wd + ext, -ext], [Wd + ext, ext]])
    ij = corners @ Mi.T
    # restrict index range to a modest window around the rectangle
    box = np.array([[0, 0], [0, H], [Wd, 0], [Wd, H]])
    ij = box @ Mi.T
    i0, i1 = int(np.floor(ij[:, 0].min())) - 3, int(np.ceil(ij[:, 0].max())) + 3
    j0, j1 = int(np.floor(ij[:, 1].min())) - 3, int(np.ceil(ij[:, 1].max())) + 3
    out = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            x = al * v1 + be * v2 + i * v1 + j * v2
            for sh in shapes:
                q = sh + x
                if q[:, 0].min() >= 0 and q[:, 1].min() >= 0 and q[:, 0].max() <= Wd and q[:, 1].max() <= H:
                    out.append(Polygon(q))
    return out


def check_layout(pcs, Wd):
    tree = shapely.STRtree(pcs)
    md = 1e9
    for i, g in enumerate(pcs):
        for j in tree.query(g.buffer(5)):
            if j > i: md = min(md, g.distance(pcs[j]))
    inside = all(g.bounds[0] >= 0 and g.bounds[1] >= 0 and g.bounds[2] <= Wd and g.bounds[3] <= H for g in pcs)
    return md, inside
