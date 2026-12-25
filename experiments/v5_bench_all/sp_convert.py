"""Converter between our instance/solution format and sparrow (jagua-rs 2.0) JSON.

Conventions (verified against jagua-rs 2.0.0 source + validated empirically by our validator):
  * sparrow strip: [0, width] x [0, strip_height], height fixed, width (x) minimised.
  * `min_item_separation = s` inflates every item by s/2 and deflates the container by s/2 on ALL
    sides, so item-to-edge distance is >= s as well (NOT 0).  To obtain 0 mm at our fabric edges we
    use strip_height = W + 2*s and translate all output by (-s, -s).
  * output placement: q = Rot(theta_deg) * p + t applied to the ORIGINAL input polygon (rotate, then
    translate; CCW rotation).  Our convention  Q = T + Rot(th)(P - G)  =>  T = t + Rot(th) G.
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))
from nesting.instance import Instance  # noqa: E402
from nesting.solution import Solution, materialise  # noqa: E402

SEP = 1.005  # 1.0 mm required + 0.005 margin (f32 arithmetic in sparrow)


def to_sparrow(inst: Instance, n: int, sep: float = SEP) -> dict:
    items = []
    for t in inst.pieces:
        if t.is_circle:
            raise ValueError("circles not supported in this converter")
        v = t.polygon.tolist()
        items.append({
            "id": t.index,
            "demand": int(t.quantity * n),
            "orientation": {"rotation": {"mode": "continuous"}},   # no reflection_axes => no mirroring
            "shape": {"type": "simple_polygon", "data": v},
        })
    return {"name": f"{inst.name}_n{n}", "min_item_separation": sep, "items": items,
            "strip_height": inst.W + 2.0 * sep}


def from_sparrow(inst: Instance, n: int, out: dict, sep: float = SEP):
    """sparrow output JSON -> (Solution, length_ours). Kits assigned arbitrarily per type."""
    layout = out["solution"]["layout"]["placed_items"]
    sol = Solution()
    counters = {}
    xmax = 0.0
    for pi in layout:
        ti = int(pi["item_id"])
        t = inst.pieces[ti]
        tr = pi["transformation"]
        th = math.radians(tr["rotation"])
        assert not tr.get("reflected", False)
        c, s = math.cos(th), math.sin(th)
        g = t.centroid
        # T = t + Rot(th) G, then shift into our frame
        tx = tr["translation"][0] + c * g[0] - s * g[1] - sep
        ty = tr["translation"][1] + s * g[0] + c * g[1] - sep
        k = counters.get(ti, 0)
        counters[ti] = k + 1
        sol.add(k // t.quantity, ti, th, tx, ty)
    for pl in sol.placements:
        xmax = max(xmax, float(materialise(inst, pl)[:, 0].max()))
    return sol, xmax
