"""Instance loading.

An instance is a sheet [0,L]x[0,W] and a list of piece *types*; one "set" (kit)
contains `quantity` copies of every type.  Pieces are either simple polygons
(CCW vertex list) or circles (integer radius).
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np


def poly_area_centroid(v: np.ndarray):
    """Signed-area-safe (returns positive area) area and area-centroid of a polygon."""
    x, y = v[:, 0], v[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cr = x * y1 - x1 * y
    a2 = cr.sum()
    if a2 == 0:
        return 0.0, v.mean(axis=0)
    cx = ((x + x1) * cr).sum() / (3.0 * a2)
    cy = ((y + y1) * cr).sum() / (3.0 * a2)
    return abs(a2) * 0.5, np.array([cx, cy])


@dataclass
class PieceType:
    index: int
    id: str                      # input id, used as `piece_id` in the output
    quantity: int
    polygon: Optional[np.ndarray]  # (m,2) float64 as given in the input (None for circles)
    radius: Optional[float]        # circle radius (None for polygons)
    area: float
    centroid: np.ndarray           # G: area centroid (circle: (0,0), polygon in its own frame)
    # circumscribed radius around G (max |v-G|; circles: radius)
    rmax: float = 0.0
    bbox: tuple = (0.0, 0.0, 0.0, 0.0)  # in the input frame (minx,miny,maxx,maxy)

    @property
    def is_circle(self) -> bool:
        return self.radius is not None


@dataclass
class Instance:
    name: str
    L: float
    W: float
    pieces: List[PieceType]
    path: Optional[str] = None
    A_set: float = field(init=False)
    UB_area: int = field(init=False)

    def __post_init__(self):
        self.A_set = float(sum(p.quantity * p.area for p in self.pieces))
        self.UB_area = int(math.floor(self.L * self.W / self.A_set + 1e-9))

    @property
    def pieces_per_set(self) -> int:
        return sum(p.quantity for p in self.pieces)

    def type_by_id(self) -> dict:
        return {p.id: p for p in self.pieces}


def instance_from_dict(d: dict, name: str = "inst", path: Optional[str] = None) -> Instance:
    pieces = []
    for i, p in enumerate(d["pieces"]):
        q = int(p["quantity"])
        if "radius" in p:
            r = float(p["radius"])
            pieces.append(PieceType(i, str(p["id"]), q, None, r, math.pi * r * r,
                                    np.zeros(2), r, (-r, -r, r, r)))
        else:
            v = np.asarray(p["vertices"], dtype=np.float64)
            a, g = poly_area_centroid(v)
            rmax = float(np.hypot(*(v - g).T).max())
            bb = (v[:, 0].min(), v[:, 1].min(), v[:, 0].max(), v[:, 1].max())
            pieces.append(PieceType(i, str(p["id"]), q, v, None, a, g, rmax, bb))
    return Instance(name, float(d["L"]), float(d["W"]), pieces, path)


def load_instance(path: str) -> Instance:
    with open(path) as f:
        d = json.load(f)
    name = os.path.splitext(os.path.basename(path))[0]
    return instance_from_dict(d, name, os.path.abspath(path))
