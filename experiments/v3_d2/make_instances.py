"""Build big-only instances for D2. Writes data/official_repo/train/v3d2_<set>_t<thr>.json (gitignored dir)."""
import json, sys, math
ROOT = "/Users/mac/Documents/ITHackathon"
TR = f"{ROOT}/data/official_repo/train"
THR = {"1": 0.01, "3": 0.03, "8": 0.08}

def parea(p):
    if "radius" in p: return math.pi * p["radius"] ** 2
    v = p["vertices"]; s = 0
    for i in range(len(v)):
        x1, y1 = v[i]; x2, y2 = v[(i + 1) % len(v)]; s += x1 * y2 - x2 * y1
    return abs(s) / 2

def select_sets():
    d = json.load(open(f"{ROOT}/results/dataset_analysis/dev50.json"))
    b = sorted(d["baseline"], key=lambda r: r["util"])
    return [r["set"] for r in b[2::5]][:10]

def build(s):
    x = json.load(open(f"{TR}/{s}.json"))
    ak = sum(p["quantity"] * parea(p) for p in x["pieces"])
    info = {}
    for name, th in THR.items():
        keep = [p for p in x["pieces"] if parea(p) / ak >= th]
        drop = [p for p in x["pieces"] if parea(p) / ak < th]
        share = sum(p["quantity"] * parea(p) for p in drop) / ak
        info[name] = dict(n_keep=len(keep), n_drop=len(drop), share_small=share)
        if drop and keep:
            json.dump({**x, "pieces": keep}, open(f"{TR}/v3d2_{s}_t{name}.json", "w"))
            info[name]["file"] = f"v3d2_{s}_t{name}"
    return info

if __name__ == "__main__":
    out = {s: build(s) for s in select_sets()}
    json.dump(out, open(sys.argv[1], "w"), indent=1)
    for s, i in out.items(): print(s, {k: (v["n_keep"], v["n_drop"], round(v["share_small"], 3), "file" in v) for k, v in i.items()})
