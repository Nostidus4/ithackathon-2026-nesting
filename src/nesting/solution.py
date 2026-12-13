"""Algorithm-independent placement representation + official JSON I/O.

CONVENTION (important, used everywhere in this package):

    Placement(set_id, type_index, theta, tx, ty)

    Q = T + Rot(theta) . (P - G)

where P are the input vertices of the piece type, G the AREA CENTROID of the
input polygon (PieceType.centroid), Rot(theta) the CCW rotation by `theta`
radians and T = (tx, ty) is where the centroid ends up.  For circles T is the
circle centre and theta is ignored.  No mirroring.  `set_id` is any hashable
int chosen by the solver; the JSON writer renumbers sets 1..n in order of
first appearance.
"""
from __future__ import annotations

import json
import math
from collections import namedtuple
from dataclasses import dataclass, field
from typing import List

import numpy as np

from .instance import Instance

Placement = namedtuple("Placement", "set_id type_index theta tx ty")


def materialise(inst: Instance, pl: Placement) -> np.ndarray:
    """Vertices (m,2) of the placed polygon, or the centre (1,2) for a circle."""
    t = inst.pieces[pl.type_index]
    if t.is_circle:
        return np.array([[pl.tx, pl.ty]])
    c, s = math.cos(pl.theta), math.sin(pl.theta)
    d = t.polygon - t.centroid
    out = np.empty_like(d)
    out[:, 0] = c * d[:, 0] - s * d[:, 1] + pl.tx
    out[:, 1] = s * d[:, 0] + c * d[:, 1] + pl.ty
    return out


@dataclass
class Solution:
    placements: List[Placement] = field(default_factory=list)

    def add(self, set_id, type_index, theta, tx, ty):
        self.placements.append(Placement(set_id, type_index, float(theta), float(tx), float(ty)))

    @property
    def n_sets(self) -> int:
        return len({p.set_id for p in self.placements})

    def complete_sets(self, inst: Instance) -> "Solution":
        """Copy keeping only set_ids that contain exactly `quantity` of every type."""
        from collections import Counter
        cnt = {}
        for p in self.placements:
            cnt.setdefault(p.set_id, Counter())[p.type_index] += 1
        ok = {s for s, c in cnt.items()
              if all(c.get(t.index, 0) == t.quantity for t in inst.pieces) and sum(c.values()) == inst.pieces_per_set}
        return Solution([p for p in self.placements if p.set_id in ok])

    # ---------------- JSON ----------------
    def to_json_dict(self, inst: Instance, decimals: int = 10) -> dict:
        ids = {}
        out = []
        for p in self.placements:
            sid = ids.setdefault(p.set_id, len(ids) + 1)
            t = inst.pieces[p.type_index]
            if t.is_circle:
                out.append({"set_id": sid, "piece_id": t.id,
                            "center": [round(float(p.tx), decimals), round(float(p.ty), decimals)]})
            else:
                v = materialise(inst, p)
                out.append({"set_id": sid, "piece_id": t.id,
                            "vertices": [[round(float(a), decimals), round(float(b), decimals)] for a, b in v]})
        return {"placements": out}

    def write_json(self, inst: Instance, path: str, decimals: int = 10) -> None:
        d = self.to_json_dict(inst, decimals)
        with open(path, "w") as f:
            f.write(format_output(d, decimals))

    @staticmethod
    def read_json(inst: Instance, path_or_dict) -> "Solution":
        """Recover (theta,T) placements from official output JSON via rigid fit.
        Raises ValueError if some placement is not a rigid copy of its piece."""
        from .validate import recover_placements
        d = path_or_dict
        if not isinstance(d, dict):
            with open(d) as f:
                d = json.load(f)
        pls, errs = recover_placements(inst, d)
        if errs:
            raise ValueError("; ".join(errs[:5]))
        return Solution(pls)


def format_output(d: dict, decimals: int = 10) -> str:
    """JSON text with fixed `decimals` decimals (never exponent notation)."""
    f = "%." + str(decimals) + "f"
    parts = []
    for p in d["placements"]:
        if "center" in p:
            body = '"center":[%s,%s]' % (f % p["center"][0], f % p["center"][1])
        else:
            body = '"vertices":[' + ",".join("[%s,%s]" % (f % a, f % b) for a, b in p["vertices"]) + "]"
        parts.append('{"set_id":%d,"piece_id":%s,%s}' % (p["set_id"], json.dumps(p["piece_id"]), body))
    return '{"placements":[\n' + ",\n".join(parts) + "\n]}\n"
