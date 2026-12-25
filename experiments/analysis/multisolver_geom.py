"""Exact-geometry check of a block layout (k kits in a strip of height W): returns bbox width + validity.
Layout sources: kas official output ({"placements":[{piece_id,vertices}]}) or PackingSolver certificate."""
import json, math, sys
import numpy as np
from shapely.geometry import Polygon
from shapely import STRtree
TRAIN = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
GAP = 1.0 - 1e-6

def load_polys_kas(path):
    d = json.load(open(path))
    return [(p["piece_id"], np.array(p["vertices"], float)) for p in d["placements"]]

def load_polys_ps(path, set_id):
    inst = json.load(open(f"{TRAIN}/{set_id}.json"))
    orig = []
    for p in inst["pieces"]:
        orig.append((p["id"], np.array(p["vertices"], float)))
    cert = json.load(open(path))
    out, bad = [], 0
    for b in cert["bins"]:
        for it in b["items"]:
            pid, v = orig[it["id"]]
            th = math.radians(it["angle"]); c, s = math.cos(th), math.sin(th)
            # PackingSolver rotates the CCW-normalised polygon about the origin then translates by (x,y);
            # rebuild from the certificate's own placed segments (xs,ys) to be independent of that convention.
            pts = [(seg["xs"], seg["ys"]) for sh in it["item_shapes"] for seg in sh["shape"]]
            out.append((pid, np.array(pts, float)))
    return out

def check(polys, set_id, k, W=1500.0, L=6000.0):
    inst = json.load(open(f"{TRAIN}/{set_id}.json"))
    res = {"valid": True, "errs": []}
    from collections import Counter
    cnt = Counter(pid for pid, _ in polys)
    for p in inst["pieces"]:
        if cnt.get(p["id"], 0) != p["quantity"] * k:
            res["valid"] = False; res["errs"].append(f"count {p['id']}: {cnt.get(p['id'],0)} != {p['quantity']*k}")
    area = {p["id"]: Polygon(p["vertices"]).area for p in inst["pieces"]}
    geoms = []
    for pid, v in polys:
        g = Polygon(v)
        if not g.is_valid: g = g.buffer(0)
        if abs(g.area - area[pid]) > 1e-3 * area[pid] + 1.0:
            res["valid"] = False; res["errs"].append(f"area mismatch {pid}: {g.area:.1f} vs {area[pid]:.1f}")
        geoms.append(g)
    minx = min(g.bounds[0] for g in geoms); maxx = max(g.bounds[2] for g in geoms)
    miny = min(g.bounds[1] for g in geoms); maxy = max(g.bounds[3] for g in geoms)
    if miny < -1e-6 or maxy > W + 1e-6: res["valid"] = False; res["errs"].append(f"y out of strip [{miny:.4f},{maxy:.4f}]")
    tree = STRtree(geoms); mind = 1e9; nviol = 0
    for i, g in enumerate(geoms):
        for j in tree.query(g.buffer(2.0)):
            if j <= i: continue
            d = g.distance(geoms[j]); mind = min(mind, d)
            if d < GAP: nviol += 1
    if nviol: res["valid"] = False; res["errs"].append(f"{nviol} pairs closer than 1 mm")
    res.update(width=maxx - minx, xmin=minx, xmax=maxx, min_dist=mind, n=len(geoms),
               util_block=sum(area[pid] for pid, _ in polys) / ((maxx - minx) * W))
    return res



def ccw(v):
    a = sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v)))
    return v if a > 0 else v[::-1]

def convert(set_id, k, rots, spacing=1.0, bin_len=6000, out=None):
    d = json.load(open(f"{TRAIN}/{set_id}.json"))
    items = []
    for p in d["pieces"]:
        v = ccw([list(map(float, x)) for x in p["vertices"]])
        if rots == "free": ar = [{"start": 0, "end": 360}]
        else: ar = [{"start": a, "end": a} for a in rots]
        items.append({"type": "polygon", "vertices": [{"x": x, "y": y} for x, y in v],
                      "copies": p["quantity"]*k, "allowed_rotations": ar})
    inst = {"objective": "open-dimension-x",
            "parameters": {"item_item_minimum_spacing": spacing},
            "bin_types": [{"type": "rectangle", "width": bin_len, "height": d["W"], "copies": 1}],
            "item_types": items}
    if out: json.dump(inst, open(out, "w"))
    return inst


if __name__ == "__main__":
    kind, path, set_id, k = sys.argv[1:5]
    polys = load_polys_kas(path) if kind == "kas" else load_polys_ps(path, set_id)
    print(json.dumps(check(polys, set_id, int(k))))
