"""Exact-spec validator operating on the OUTPUT JSON (after rounding).

Checks (any failure => valid=False, n=0 like the official scorer):
  * each placement is a rigid copy (rotation+translation, NO mirror) of its input
    polygon: best-fit rigid transform (mean of vertices + complex-number rotation),
    every submitted vertex within EPS=1e-6 of the fitted image, same vertex count
    and order.  Circles: `center` only.
  * inside [0,L]x[0,W] with tolerance EPS (touching OK)
  * min Euclidean distance between ANY two placed pieces >= 1 - 1e-6
    (intersect / touch / containment = distance 0 => violation).  Implemented as the
    official worker does: fail iff  dist + 1e-10 < a,  a = max(0, 1 - 1e-6).
  * each set_id has exactly `quantity` pieces of every type, no unknown types.

Distance engine: broad phase = STRtree on bboxes; narrow phase = GEOS distance as a
pre-screen (|d - a| > 1e-8 decides), and an exact numpy narrow phase (segment crossing +
point-in-polygon + vertex-edge distance, both directions, as in the worker) for the
borderline pairs.  method="exact" uses the numpy narrow phase for ALL candidate pairs.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from typing import List, Tuple

import numpy as np
import shapely
from shapely import STRtree

from .instance import Instance
from .solution import Placement

EPS = 1e-6          # bounds / rigid-fit tolerance
GAP = 1.0
A_THR = max(0.0, GAP - 1e-6)   # 0.999999
DIST_SLACK = 1e-10             # worker: fail iff dist + 1e-10 < a
BROAD_MARGIN = 2.0             # candidate pairs within this bbox distance are measured


# ---------------------------------------------------------------- rigid fit
def fit_rigid(P: np.ndarray, Q: np.ndarray):
    """Best rigid (rotation+translation) fit Q ~ mP + u (P - mP). Returns
    (u as complex unit, mean(P), mean(Q), max residual, scale |z|)."""
    mp, mq = P.mean(axis=0), Q.mean(axis=0)
    p = (P[:, 0] - mp[0]) + 1j * (P[:, 1] - mp[1])
    q = (Q[:, 0] - mq[0]) + 1j * (Q[:, 1] - mq[1])
    z = np.vdot(p, q)               # sum conj(p)*q
    nz = abs(z)
    if nz < 1e-300:
        return 1.0 + 0j, mp, mq, float("inf"), 0.0
    u = z / nz
    fit = u * p
    res = float(np.abs(fit - q).max())
    return u, mp, mq, res, nz / float((np.abs(p) ** 2).sum())


def recover_placements(inst: Instance, out: dict, eps: float = EPS):
    """Output JSON -> list[Placement(set_id,type_index,theta,tx,ty)] + error strings.
    A placement failing the rigid check is reported and skipped."""
    errs: List[str] = []
    pls: List[Placement] = []
    tid = inst.type_by_id()
    items = out.get("placements") if isinstance(out, dict) else None
    if not isinstance(items, list):
        return pls, ["BAD_FORMAT: missing 'placements' list"]
    for k, it in enumerate(items):
        r = _recover_one(inst, tid, it, k, eps)
        if isinstance(r, str):
            errs.append(r)
        else:
            pls.append(r)
    return pls, errs


def _recover_one(inst, tid, it, k, eps):
    try:
        sid = it["set_id"]
        pid = it["piece_id"]
    except Exception:
        return f"BAD_FORMAT: placement #{k} lacks set_id/piece_id"
    if isinstance(sid, bool) or not isinstance(sid, int):
        return f"BAD_FORMAT: placement #{k} set_id {sid!r} is not an int"
    t = tid.get(pid)
    if t is None:
        return f"UNKNOWN_PIECE: placement #{k} piece_id {pid!r}"
    if t.is_circle:
        c = it.get("center")
        try:
            c = np.asarray(c, dtype=np.float64)
            assert c.shape == (2,) and np.isfinite(c).all()
        except Exception:
            return f"BAD_FORMAT: placement #{k} (circle {pid}) needs finite 'center':[x,y]"
        return Placement(sid, t.index, 0.0, float(c[0]), float(c[1]))
    try:
        Q = np.asarray(it["vertices"], dtype=np.float64)
    except Exception:
        return f"BAD_FORMAT: placement #{k} ({pid}) has no valid 'vertices'"
    P = t.polygon
    if Q.ndim != 2 or Q.shape != P.shape:
        return f"NOT_RIGID: placement #{k} ({pid}) has {Q.shape} vertices, expected {P.shape}"
    if not np.isfinite(Q).all():
        return f"BAD_FORMAT: placement #{k} ({pid}) non-finite vertex"
    u, mp, mq, res, scale = fit_rigid(P, Q)
    if not (res <= eps):
        return f"NOT_RIGID: placement #{k} ({pid}) max deviation from rigid fit {res:.3g} > {eps}"
    theta = math.atan2(u.imag, u.real)
    T = mq - np.array([(u * complex(*(mp - t.centroid))).real, (u * complex(*(mp - t.centroid))).imag])
    return Placement(sid, t.index, theta, float(T[0]), float(T[1]))


# ---------------------------------------------------------------- exact narrow phase
def _seg_dist2_points(pts, seg):
    """squared distance matrix (m,n) from points (m,2) to segments seg (n,2,2)."""
    a = seg[:, 0, :]
    d = seg[:, 1, :] - a
    dd = (d * d).sum(1)
    w = pts[:, None, :] - a[None, :, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        t = (w * d[None]).sum(2) / dd[None]
    t = np.where(dd[None] == 0, 0.0, np.clip(t, 0.0, 1.0))
    proj = a[None] + t[..., None] * d[None]
    diff = pts[:, None, :] - proj
    return (diff * diff).sum(2)


def _edges(V):
    return np.stack([V, np.roll(V, -1, axis=0)], axis=1)


def _cross_any(EA, EB) -> bool:
    """True if any edge of A properly crosses or touches an edge of B (orientation test)."""
    a0, a1 = EA[:, None, 0, :], EA[:, None, 1, :]
    b0, b1 = EB[None, :, 0, :], EB[None, :, 1, :]

    def orient(p, q, r):
        return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])

    d1, d2 = orient(b0, b1, a0), orient(b0, b1, a1)
    d3, d4 = orient(a0, a1, b0), orient(a0, a1, b1)
    c12 = ((d1 > 0) & (d2 < 0)) | ((d1 < 0) & (d2 > 0))
    c34 = ((d3 > 0) & (d4 < 0)) | ((d3 < 0) & (d4 > 0))
    return bool((c12 & c34).any())


def _pip(pt, V) -> bool:
    x, y = pt
    x0, y0 = V[:, 0], V[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    with np.errstate(divide="ignore", invalid="ignore"):
        cond = (y0 > y) != (y1 > y)
        xi = (x1 - x0) * (y - y0) / (y1 - y0) + x0
    return bool(np.count_nonzero(cond & (x < xi)) % 2)


def exact_polygon_distance(A: np.ndarray, B: np.ndarray) -> float:
    """0 if the polygons cross/touch/contain one another, else the min vertex-edge distance."""
    EA, EB = _edges(A), _edges(B)
    if _cross_any(EA, EB) or _pip(A[0], B) or _pip(B[0], A):
        return 0.0
    d2 = min(_seg_dist2_points(A, EB).min(), _seg_dist2_points(B, EA).min())
    return math.sqrt(d2)


# ---------------------------------------------------------------- validator
def validate(inst: Instance, out, method: str = "auto", max_errors: int = 50) -> dict:
    """Validate OUTPUT JSON (dict or path). Returns
    dict(valid, n, WA, util, errors[], n_errors, error_codes, min_gap_found, n_pairs_checked)."""
    if not isinstance(out, dict):
        with open(out) as f:
            out = json.load(f)
    L, W = inst.L, inst.W
    errors: List[str] = []
    pls, errs = recover_placements(inst, out)
    errors += errs
    # re-read submitted geometry (verified rigid) - use SUBMITTED vertices for all checks
    items = out["placements"] if isinstance(out.get("placements"), list) else []
    geoms, boxes, circ = [], [], []   # geoms: submitted vertex arrays / circle centres
    meta = []                          # (item index, type)
    tid = inst.type_by_id()
    for k, it in enumerate(items):
        t = tid.get(it.get("piece_id")) if isinstance(it, dict) else None
        if t is None:
            continue
        try:
            if t.is_circle:
                c = np.asarray(it["center"], dtype=np.float64)
                if c.shape != (2,) or not np.isfinite(c).all():
                    continue
                geoms.append(c)
                boxes.append((c[0] - t.radius, c[1] - t.radius, c[0] + t.radius, c[1] + t.radius))
            else:
                Q = np.asarray(it["vertices"], dtype=np.float64)
                if Q.shape != t.polygon.shape or not np.isfinite(Q).all():
                    continue
                u, mp, mq, res, sc = fit_rigid(t.polygon, Q)
                if not (res <= EPS):
                    continue
                geoms.append(Q)
                boxes.append((Q[:, 0].min(), Q[:, 1].min(), Q[:, 0].max(), Q[:, 1].max()))
        except Exception:
            continue
        circ.append(t.is_circle)
        meta.append((k, t))
    boxes = np.asarray(boxes, dtype=np.float64).reshape(-1, 4)
    # bounds
    for j, (k, t) in enumerate(meta):
        b = boxes[j]
        if b[0] < -EPS or b[1] < -EPS or b[2] > L + EPS or b[3] > W + EPS:
            errors.append(f"OUT_OF_SHEET: placement #{k} ({t.id}, set {items[k]['set_id']}) bbox "
                          f"[{b[0]:.9f},{b[2]:.9f}]x[{b[1]:.9f},{b[3]:.9f}]")
    # pairwise gap
    min_gap = None
    npairs = 0
    N = len(meta)
    if N > 1:
        sg = []
        for g, c, (k, t) in zip(geoms, circ, meta):
            sg.append(shapely.Point(g) if c else shapely.Polygon(g))
        sg_arr = np.array(sg, dtype=object)
        bx = shapely.box(boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3])
        tree = STRtree(bx)
        q = shapely.box(boxes[:, 0] - BROAD_MARGIN, boxes[:, 1] - BROAD_MARGIN,
                        boxes[:, 2] + BROAD_MARGIN, boxes[:, 3] + BROAD_MARGIN)
        ii, jj = tree.query(q, predicate="intersects")
        m = ii < jj
        ii, jj = ii[m], jj[m]
        npairs = len(ii)
        circ_a = np.asarray(circ)
        rad = np.array([t.radius if t.is_circle else 0.0 for _, t in meta])
        gaps = np.empty(npairs)
        if npairs:
            gaps[:] = shapely.distance(sg_arr[ii], sg_arr[jj])
            # circle correction: Point-Point or Point-Polygon -> subtract radii
            gaps -= np.where(circ_a[ii], rad[ii], 0.0) + np.where(circ_a[jj], rad[jj], 0.0)
            if method == "exact":
                need = np.ones(npairs, bool) & ~(circ_a[ii] | circ_a[jj])
            else:
                need = (np.abs(gaps - A_THR) < 1e-8) & ~(circ_a[ii] | circ_a[jj])
            for p in np.nonzero(need)[0]:
                gaps[p] = exact_polygon_distance(geoms[ii[p]], geoms[jj[p]])
            min_gap = float(gaps.min())
            bad = np.nonzero(gaps + DIST_SLACK < A_THR)[0]
            for p in bad[:max_errors]:
                a, b = meta[ii[p]][0], meta[jj[p]][0]
                errors.append(f"GAP_VIOLATION: placements #{a} ({items[a]['piece_id']}, set {items[a]['set_id']}) and "
                              f"#{b} ({items[b]['piece_id']}, set {items[b]['set_id']}) gap {gaps[p]:.9f} < {A_THR}")
            if len(bad) > max_errors:
                errors.append(f"GAP_VIOLATION: ... and {len(bad) - max_errors} more")
    # kit completeness (over every parsed placement with a valid int set_id and known type)
    cnt = defaultdict(Counter)
    for it in items:
        if not isinstance(it, dict):
            continue
        sid, pid = it.get("set_id"), it.get("piece_id")
        if isinstance(sid, int) and not isinstance(sid, bool):
            cnt[sid][pid] += 1
    for sid, c in sorted(cnt.items()):
        bad = []
        for t in inst.pieces:
            if c.get(t.id, 0) != t.quantity:
                bad.append(f"{t.id}:{c.get(t.id, 0)}/{t.quantity}")
        for pid in c:
            if pid not in tid:
                bad.append(f"{pid}:{c[pid]}/0")
        if bad:
            errors.append(f"INCOMPLETE_KIT: set {sid}: " + ", ".join(bad))
    codes = Counter(e.split(":", 1)[0] for e in errors)
    valid = not errors
    n = len(cnt) if valid else 0
    LW = L * W
    return dict(valid=valid, n=n, WA=(LW - n * inst.A_set) if valid else LW,
                util=(n * inst.A_set / LW) if valid else 0.0,
                errors=errors[:max_errors], n_errors=len(errors), error_codes=dict(codes),
                min_gap_found=min_gap, n_pairs_checked=npairs, n_placements=len(items))
