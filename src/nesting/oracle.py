"""Independent oracle = the ORIGINAL demo-checker worker run in node.

The worker places piece p as   F(polygon, rot_deg, x, y):  centroid image at (x+R, y+R),
R = max|v-G|, rotation CCW in degrees in [0,360).  We recover (theta, T) from the output
JSON by the same rigid fit validate.py uses, then x = Tx-R, y = Ty-R, rot = deg(theta) mod 360.
Circles: polygon is a dummy square, circleRadius=r, x,y = centre - r.
Piece ids passed to the worker are the input ids.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from typing import List

import numpy as np

from .instance import Instance
from .validate import recover_placements

_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "experiments", "harness", "node_oracle.js")


def _problem(inst: Instance) -> dict:
    ps = []
    for t in inst.pieces:
        if t.is_circle:
            r = t.radius
            ps.append({"id": t.id, "count": t.quantity, "circleRadius": r,
                       "polygon": [[0, 0], [2 * r, 0], [2 * r, 2 * r], [0, 2 * r]]})
        else:
            ps.append({"id": t.id, "count": t.quantity, "polygon": t.polygon.tolist()})
    return {"L": int(inst.L) if float(inst.L).is_integer() else inst.L,
            "W": int(inst.W) if float(inst.W).is_integer() else inst.W, "g": 1, "pieces": ps}


def to_oracle_job(inst: Instance, out: dict) -> dict:
    pls, errs = recover_placements(inst, out)
    if errs:
        return {"skip": {"valid": False, "n": 0, "codes": ["NOT_RIGID_OR_FORMAT"], "first": errs[:3]}}
    placements = []
    for p in pls:
        t = inst.pieces[p.type_index]
        if t.is_circle:
            placements.append({"piece": t.id, "kit": int(p.set_id), "rot": 0.0,
                               "x": p.tx - t.radius, "y": p.ty - t.radius})
        else:
            deg = math.degrees(p.theta) % 360.0
            if deg >= 360.0:
                deg = 0.0
            placements.append({"piece": t.id, "kit": int(p.set_id), "rot": deg,
                               "x": p.tx - t.rmax, "y": p.ty - t.rmax})
    return {"problem": _problem(inst), "placements": placements}


def oracle_check_many(items: List[tuple]) -> List[dict]:
    """items: list of (Instance, output_json_dict). One node process for all."""
    jobs, idx, res = [], [], [None] * len(items)
    for i, (inst, out) in enumerate(items):
        j = to_oracle_job(inst, out)
        if "skip" in j:
            res[i] = j["skip"]
        else:
            jobs.append(j)
            idx.append(i)
    if jobs:
        r = subprocess.run(["node", _JS], input=json.dumps({"jobs": jobs}), capture_output=True,
                           text=True, timeout=600)
        if r.returncode != 0:
            raise RuntimeError("node oracle failed: " + r.stderr[:500])
        for i, rr in zip(idx, json.loads(r.stdout)["results"]):
            res[i] = rr
    return res


def oracle_check(inst: Instance, out) -> dict:
    if not isinstance(out, dict):
        with open(out) as f:
            out = json.load(f)
    return oracle_check_many([(inst, out)])[0]
