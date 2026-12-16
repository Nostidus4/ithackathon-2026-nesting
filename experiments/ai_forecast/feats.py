"""Input-only features for fabric-consumption forecasting (no solver output used)."""
import json, sys, math, numpy as np
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/src")
from nesting.instance import load_instance
from shapely.geometry import Polygon
TRAIN = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
NAMES = ["UB","Q","types","kit_frac","concav","bbox_fill","maxshare","top3share","asp_w","asp_max","maxdim_rel",
         "maxminside_rel","big_share","small_frac","vert_mean","vert_max","circle_frac","bboxA_kit_frac","qty_mean","qty_max","uneven_cv"]
def features(path):
    t = load_instance(path); A = t.A_set; S = t.L * t.W
    pcs = []
    for p in t.pieces:
        if p.is_circle:
            h = p.area; bb = (0, 0, 2*p.radius, 2*p.radius); nv = 0
        else:
            h = Polygon(p.polygon).convex_hull.area
            bb = (0, 0, p.bbox[2]-p.bbox[0], p.bbox[3]-p.bbox[1]); nv = len(p.polygon)
        w, hh = bb[2], bb[3]
        pcs.append(dict(q=p.quantity, a=p.area, h=h, w=w, hh=hh, nv=nv, circ=p.is_circle))
    q = np.array([x["q"] for x in pcs], float); a = np.array([x["a"] for x in pcs]); h = np.array([x["h"] for x in pcs])
    w = np.array([x["w"] for x in pcs]); hh = np.array([x["hh"] for x in pcs]); nv = np.array([x["nv"] for x in pcs], float)
    circ = np.array([x["circ"] for x in pcs], float)
    bbA = w * hh; dmax = np.maximum(w, hh); dmin = np.minimum(w, hh)
    asp = dmax / np.maximum(dmin, 1e-9)
    ka = q * a  # area per type in kit
    srt = np.sort(ka)[::-1]
    f = dict(UB=t.UB_area, Q=q.sum(), types=len(pcs), kit_frac=A/S, concav=A/(q*h).sum(),
             bbox_fill=A/(q*bbA).sum(), maxshare=srt[0]/A, top3share=srt[:3].sum()/A,
             asp_w=(ka*asp).sum()/A, asp_max=asp.max(), maxdim_rel=dmax.max()/t.W, maxminside_rel=dmin.max()/t.W,
             big_share=ka[dmax > 0.5*t.W].sum()/A, small_frac=q[a < 0.002*S].sum()/q.sum(),
             vert_mean=(q*nv).sum()/q.sum(), vert_max=nv.max(), circle_frac=(q*circ).sum()/q.sum(),
             bboxA_kit_frac=(q*bbA).sum()/S, qty_mean=q.mean(), qty_max=q.max(), uneven_cv=ka.std()/ka.mean())
    return [float(f[k]) for k in NAMES], (t.L, t.W)
if __name__ == "__main__":
    import glob, os
    sets = {}
    for split, d in [("dev", "dev200"), ("eval", "eval200")]:
        ids = set(); lab = {}
        for l in open(f"/Users/mac/Documents/ITHackathon/results/bench/{d}/s0/summary.jsonl"):
            l = l.strip()
            if not l.startswith("{"): continue
            r = json.loads(l)
            if r.get("cfg", "new") != "new": continue
            lab[r["set"]] = r["rust_validate"]["n"]
        sets[split] = lab
    out = {}
    for split, lab in sets.items():
        out[split] = {}
        for s, n in sorted(lab.items()):
            x, LW = features(f"{TRAIN}/{s}.json")
            out[split][s] = dict(x=x, n=n, LW=LW)
    json.dump(dict(names=NAMES, data=out), open("/Users/mac/Documents/ITHackathon/results/bench/ai_forecast/features_all.json", "w"))
    for k, v in out.items(): print(k, len(v), {tuple(d["LW"]) for d in v.values()})
