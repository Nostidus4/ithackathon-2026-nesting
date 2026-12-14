"""Per-set instance features for all train sets used in dev200 (single-thread)."""
import json, sys, math
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/dev200")
from common import *
import numpy as np
from shapely.geometry import Polygon
sys.path.insert(0, f"{ROOT}/src")
from nesting.instance import load_instance
sets = sorted({s for s, _ in load_summary()})
feat = {}
for s in sets:
    inst = load_instance(f"{TRAIN}/{s}.json")
    A = inst.A_set; Q = inst.pieces_per_set
    hullA = 0.0; maxdim = 0.0; bigshare = 0.0; maxminside = 0.0
    for p in inst.pieces:
        if p.is_circle:
            h = p.area; d = 2 * p.radius; md = d
        else:
            h = Polygon(p.polygon).convex_hull.area
            bb = p.bbox; w, hh = bb[2]-bb[0], bb[3]-bb[1]; d = max(w, hh); md = min(w, hh)
        hullA += p.quantity * h
        maxdim = max(maxdim, d); maxminside = max(maxminside, md)
        if d > 0.5 * inst.W: bigshare += p.quantity * p.area
    feat[s] = dict(UB=inst.UB_area, Q=Q, types=len(inst.pieces), kitA=A, kit_frac=A/(inst.L*inst.W),
                   maxdim_rel=maxdim/inst.W, minside_max_rel=maxminside/inst.W,
                   concav=A/hullA, big_share=bigshare/A, L=inst.L, W=inst.W,
                   maxpiece_area_share=max(p.area for p in inst.pieces)/A*1.0*1.0)
json.dump(feat, open(f"{OUT}/features.json", "w"))
print(len(feat))
