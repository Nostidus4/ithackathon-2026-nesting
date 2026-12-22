"""Instance -> PackingSolver irregular JSON (open-dimension-x, strip height W, k kits)."""
import json, sys
TRAIN = "/Users/mac/Documents/ITHackathon/data/official_repo/train"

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
    s, k, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    rots = sys.argv[4] if len(sys.argv) > 4 else "free"
    convert(s, k, "free" if rots == "free" else [float(x) for x in rots.split(",")], out=out)
