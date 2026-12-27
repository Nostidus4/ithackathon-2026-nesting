"""Interlocking pairs of concave pieces as one engine item (issue #109). A pair is two pieces whose union has a smaller convex hull than the two hulls together
(gain > 0). The engine places the pair as one piece; open_up splits it again and the pieces are then compressed freely."""

import numpy as np, shapely
from types import SimpleNamespace as NS
from shapely.geometry import Polygon
from shapely import affinity as af


def poly(it):
    return Polygon(it.piece["vertices"]).buffer(0)


def best_pair(A, B, W, top=1):
    """B (already turned) next to A: the offset with the smallest hull of the union, no overlap."""
    a = A.buffer(0.05, join_style="mitre").simplify(1.5).exterior.coords[:-1]
    b = B.simplify(1.5).exterior.coords[:-1]
    a = np.array(shapely.segmentize(Polygon(a), 60).exterior.coords)[:-1]
    b = np.array(b)[:, :2]
    t = (a[:, None, :] - b[None, :, :]).reshape(-1, 2)
    y0 = np.minimum(A.bounds[1], B.bounds[1] + t[:, 1])
    y1 = np.maximum(A.bounds[3], B.bounds[3] + t[:, 1])
    t = t[y1 - y0 <= W - 2]
    if not len(t):
        return None
    hc = np.array(B.convex_hull.exterior.coords)[:-1]
    ha = np.array(A.convex_hull.exterior.coords)[:-1]
    pts = np.concatenate([np.repeat(ha[None], len(t), 0), hc[None] + t[:, None, :]], 1)
    h = shapely.area(
        shapely.convex_hull(shapely.multipoints(pts.reshape(-1, 2), indices=np.repeat(np.arange(len(t)), pts.shape[1])))
    )
    shapely.prepare(A)
    o = np.argsort(h)
    bc = np.array(B.exterior.coords)
    for s in range(0, min(len(o), 6000), 200):
        k = o[s : s + 200]
        q = shapely.polygons(bc[None] + t[k][:, None, :])
        ok = ~shapely.intersects(A, q)
        if ok.any():
            i = k[np.argmax(ok)]
            return float(h[i]), tuple(map(float, t[i]))
    return None


def pairs(o, items):
    big = max(poly(it).area for it in items)
    I = [i for i, it in enumerate(items) if poly(it).area > 0.25 * big]
    P = {i: poly(items[i]) for i in I}
    out = []
    J = [(i, j, r) for x, i in enumerate(I) for j in I[x:] for r in (0, 180)]

    def one(k):
        i, j, r = k
        B = af.rotate(P[j], 180, origin=(0, 0)) if r else P[j]
        z = best_pair(P[i], B, o.W)
        return z and ((P[i].convex_hull.area + P[j].convex_hull.area - z[0]) / (P[i].area + P[j].area), i, j, r, z[1])

    for z in map(one, J):
        if z:
            out.append(z)
    return sorted(out, reverse=True)


def cluster(o, items, PR, rng, share, gmin=-0.015):
    left = [len(it.slots) for it in items]
    new = []
    score = sorted(PR, key=lambda z: -(z[0] - gmin) * rng.uniform(0.6, 1.0))
    budget = share * sum(left[i] for i in {z[1] for z in PR} | {z[2] for z in PR})
    for g, i, j, r, t in score:
        if g <= gmin:
            continue
        k = left[i] // 2 if i == j else min(left[i], left[j])
        k = min(k, int(budget // 2))
        if k < 1:
            continue
        A = poly(items[i])
        B = poly(items[j])
        B = af.rotate(B, 180, origin=(0, 0)) if r else B
        B = af.translate(B, *t)
        U = shapely.union_all([A, B]).buffer(1.0, join_style="mitre").buffer(-1.0, join_style="mitre")
        if U.geom_type != "Polygon":
            U = shapely.union_all([A, B]).buffer(3.0, join_style="mitre").buffer(-3.0, join_style="mitre")
        if U.geom_type != "Polygon":
            continue
        U = shapely.union_all([U, A, B])
        if U.geom_type != "Polygon":
            continue
        new.append(
            (
                NS(
                    piece=dict(
                        vertices=[list(c) for c in Polygon(U.exterior).simplify(0.02).exterior.coords[:-1]],
                        id=f"p{i}_{j}",
                        quantity=k,
                    ),
                    slots=[0] * k,
                    angles=[0.0, 180.0],
                    size=None,
                ),
                (i, j, r, t),
            )
        )
        left[i] -= k
        left[j] -= k
        budget -= 2 * k
    its = [c for c, _ in new]
    back = [("c",) + m for _, m in new]
    for i, it in enumerate(items):
        if left[i]:
            its.append(NS(piece=it.piece, slots=it.slots[: left[i]], angles=it.angles, size=it.size))
            back.append(("s", i))
    return its, back, 2 * sum(len(c.slots) for c in its[: len(new)])


def open_up(placed, back):
    out = []
    for k, d, x, y in placed:
        m = back[int(k)]
        d = int(round(d)) % 360
        if m[0] == "s":
            out.append((m[1], float(d), x, y))
            continue
        _, i, j, r, (u, v) = m
        s = -1 if d == 180 else 1
        out += [(i, float(d), x, y), (j, float((d + r) % 360), x + s * u, y + s * v)]
    return out
