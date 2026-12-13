"""Shared geometry helpers for algorithms."""
from __future__ import annotations

import math

import numpy as np
import shapely
from shapely.geometry import Polygon

from .instance import poly_area_centroid


def rotate(poly: np.ndarray, theta: float, about=(0.0, 0.0)) -> np.ndarray:
    """Rotate polygon (m,2) CCW by theta radians about a point."""
    c, s = math.cos(theta), math.sin(theta)
    d = poly - np.asarray(about)
    return np.stack([c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]], 1) + np.asarray(about)


def bbox(poly: np.ndarray):
    return float(poly[:, 0].min()), float(poly[:, 1].min()), float(poly[:, 0].max()), float(poly[:, 1].max())


def area(poly: np.ndarray) -> float:
    return poly_area_centroid(poly)[0]


def centroid(poly: np.ndarray) -> np.ndarray:
    return poly_area_centroid(poly)[1]


def outer_offset(poly: np.ndarray, r: float = 0.5 + 1e-4, quad_segs: int = 16) -> np.ndarray:
    """Conservative OUTER offset of a simple polygon by r.

    Guarantee: result (as a polygon) CONTAINS the exact Minkowski sum  poly (+) Disk(r).
    Method: shapely buffer(r', quad_segs) with a round join.  GEOS places the arc
    vertices ON the circle of radius r' around each convex vertex, so the polygonal arc
    is INSCRIBED in that circle and its chords sag to r' * cos(pi/(4*quad_segs)).  Choosing
    r' = r / cos(pi/(4*quad_segs)) makes the chord's closest point lie at distance >= r from
    the vertex, i.e. the polygonal arc circumscribes the true radius-r arc.  Straight
    edge offsets and reflex-vertex intersections are exact (up to float rounding ~1e-12,
    absorbed by the caller's delta, e.g. r = 0.5 + 1e-4).  Over-estimation is r*(1/cos-1)
    ~ 6e-4*r for the default quad_segs=16.

    Two offset pieces separated by >= 0 (touching) are then >= 2r apart, i.e. >= 1+2*delta
    for r = 0.5+delta, which is how nesting algorithms realise the 1 mm gap constraint.
    Returns exterior ring (k,2), CCW, not closed.
    """
    # NOTE (Opus review 2026-12-13): GEOS buffer can fall short of the chord-sag bound by
    # up to ~6e-4 mm on real pieces (input simplification inside GEOS), so the bound above
    # is NOT sufficient alone.  We therefore measure the exact boundary distance (GEOS
    # segment-segment distance) and grow the radius until it is >= r.
    src = Polygon(poly)
    rb = r / math.cos(math.pi / (4 * quad_segs))
    for _ in range(8):
        g = src.buffer(rb, quad_segs=quad_segs, join_style="round")
        if g.geom_type != "Polygon":  # cannot happen for simple input; keep largest part
            g = max(g.geoms, key=lambda x: x.area)
        d = g.exterior.distance(src.exterior)
        if d >= r:
            break
        rb += (r - d) * 1.5 + 1e-7
    else:
        raise RuntimeError("outer_offset failed to reach the required clearance")
    ring = shapely.geometry.polygon.orient(g, 1.0).exterior.coords
    return np.asarray(ring)[:-1]


def simplify_outer(poly: np.ndarray, tol: float) -> np.ndarray:
    """Simplified polygon that still CONTAINS the original (outer approximation).

    Douglas-Peucker with tolerance tol gives a polygon whose Hausdorff distance to the
    original is <= tol; we then push it outward by tol (round join, circumscribed arcs)
    so that original (subset of) simplified (+) Disk(tol).  Falls back to the original if
    the containment check fails.
    """
    g = Polygon(poly)
    s = g.simplify(tol, preserve_topology=True)
    out = outer_offset(np.asarray(s.exterior.coords)[:-1], tol * 1.001 + 1e-9)
    if Polygon(out).buffer(1e-9).contains(g):
        return out
    return poly
