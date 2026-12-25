"""H5 kit-spill Gate 0. usage: spill.py SET_ID...  (e.g. set_000000) -> appends json lines to results/.../spill.jsonl
Insert ONE extra kit into the free space (holes + tail) of the n-kit layout. 1 mm raster, buffer 1.02, 24 angles, exact recheck."""
import json, math, sys, time, os, subprocess
import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import fftconvolve
from shapely.geometry import Polygon
from shapely.strtree import STRtree
ROOT = "/Users/mac/Documents/ITHackathon"
WT = f"{ROOT}/.claude/worktrees/probes"
LAY = f"{ROOT}/results/bench/dev200/s0/new"
INS = f"{ROOT}/data/official_repo/train"
OUT = f"{WT}/results/bench/v5_p5_spill"
KAS = f"{WT}/kas/target/release/kas"
L, H, GAP, NROT, EXT = 6000, 1500, 1.0, 24, 600
CHK = 1.0005
W = L + EXT

def raster(poly, shape):
    im = Image.new("L", (shape[1], shape[0]), 0)
    ImageDraw.Draw(im).polygon([(x, y) for x, y in poly.exterior.coords], fill=1, outline=1)
    return np.array(im, dtype=np.float32)

def rot_mask(poly, th):
    c, s = math.cos(th), math.sin(th)
    xs = np.array(poly.exterior.coords)
    q = np.stack([c * xs[:, 0] - s * xs[:, 1], s * xs[:, 0] + c * xs[:, 1]], 1); q -= q.min(0)
    h, w = int(math.ceil(q[:, 1].max())) + 1, int(math.ceil(q[:, 0].max())) + 1
    return q, h, w, raster(Polygon(q), (h, w))

class Ctx:
    def __init__(s, placed):
        s.geoms = list(placed); s.occ = np.zeros((H, W), np.float32)
        for g in placed: s.mark(g)
    def mark(s, g):
        b = g.buffer(GAP + 0.02, 8); x0, y0, x1, y1 = b.bounds
        xa, ya = max(0, int(x0) - 1), max(0, int(y0) - 1); xb, yb = min(W, int(x1) + 2), min(H, int(y1) + 2)
        if xb <= xa or yb <= ya: return
        sub = raster(Polygon([(x - xa, y - ya) for x, y in b.exterior.coords]), (yb - ya, xb - xa))
        s.occ[ya:yb, xa:xb] = np.maximum(s.occ[ya:yb, xa:xb], sub)
    def exact_ok(s, cand, tree):
        x0, y0, x1, y1 = cand.bounds
        if x0 < 0 or y0 < 0 or y1 > H or x1 > W: return False
        for i in tree.query(cand.buffer(CHK)):
            if s.geoms[i].distance(cand) < CHK: return False
        return True

def place_group(ctx, poly, qty, mode, xmax, tree_holder):
    """place qty copies of poly. mode 'hole' (holes first) or 'tail'. returns list of placed (poly or None)"""
    ang = []
    for r in range(NROT):
        q, h, w, m = rot_mask(poly, 2 * math.pi * r / NROT)
        if h > H or w > W: continue
        F = fftconvolve(ctx.occ, m[::-1, ::-1], mode="valid") < 0.5
        ang.append([q, h, w, m, F])
    res = []
    for _ in range(qty):
        tree = tree_holder[0]; best = None
        for q, h, w, m, F in ang:
            for pref in ((0, 1) if mode == "hole" else (1, 0)):
                nh = min(max(int(xmax) - w + 1, 0), F.shape[1])        # origins with ox <= xmax-w are "hole"
                c0, c1 = (0, nh) if pref == 0 else (nh, F.shape[1])
                if c1 <= c0: continue
                cols = np.flatnonzero(F[:, c0:c1].any(axis=0))[:12]
                got = None; tried = 0
                for cc in cols:
                    ox = c0 + int(cc)
                    for oy in np.flatnonzero(F[:, ox])[:4]:
                        tried += 1
                        cand = Polygon(q + np.array([ox, int(oy)], float))
                        if ctx.exact_ok(cand, tree): got = (pref, ox if pref == 0 else ox + w, int(oy), cand); break
                    if got: break
                if got:
                    if best is None or got[:3] < best[0][:3]: best = (got, None)
                    break  # preferred class found for this angle
        if best is None: res.append(None); continue
        got = best[0]; cand = got[3]
        ctx.geoms.append(cand); ctx.mark(cand); tree_holder[0] = STRtree(ctx.geoms)
        # local update of every angle's feasibility map
        x0, y0, x1, y1 = cand.buffer(GAP + 0.1).bounds
        for q, h, w, m, F in ang:
            xa, xb = max(0, int(x0) - w), min(W - w, int(x1) + 2)  # origin range affected
            ya, yb = max(0, int(y0) - h), min(H - h, int(y1) + 2)
            if xb < xa or yb < ya: continue
            sub = ctx.occ[ya:yb + h, xa:xb + w]
            F[ya:yb + 1, xa:xb + 1] = fftconvolve(sub, m[::-1, ::-1], mode="valid") < 0.5
        res.append(cand)
    return res

def run_order(placed, kit, xmax, large_set, order):
    ctx = Ctx(placed); th = [STRtree(ctx.geoms)]
    groups = sorted(kit, key=lambda t: -t[1].area)
    if order == "B":
        groups = [g for g in groups if g[0] in large_set] + [g for g in groups if g[0] not in large_set]
    out = []
    for pid, poly, qty in groups:
        mode = "hole" if order == "A" else ("tail" if pid in large_set else "hole")
        for c in place_group(ctx, poly, qty, mode, xmax, th): out.append((pid, poly, c))
    return out

def evaluate(out, xmax, ak):
    pl = [(pid, p, c) for pid, p, c in out if c is not None]; miss = [(pid, p) for pid, p, c in out if c is None]
    hole_area = sum(c.area for _, _, c in pl if c.bounds[2] <= xmax)
    mx = max([c.bounds[2] for _, _, c in pl] + [xmax])
    return dict(n_missing=len(miss), miss_area_frac=sum(p.area for _, p in miss) / ak,
                hole_share=hole_area / ak, shortfall=(mx - L) if not miss else None, maxx=mx,
                rem_area_est_frac=(sum(p.area for _, p, c in out if c is None or c.bounds[2] > xmax)) / ak)

def main(sid):
    t0 = time.time()
    inst = json.load(open(f"{INS}/{sid}.json")); lay = json.load(open(f"{LAY}/{sid}.json"))["placements"]
    pcs = {p["id"]: Polygon(p["vertices"]) for p in inst["pieces"]}
    kit = [(p["id"], pcs[p["id"]], p["quantity"]) for p in inst["pieces"]]
    ak = sum(g.area * q for _, g, q in kit); per = sum(q for _, _, q in kit)
    placed = [Polygon(p["vertices"]) for p in lay]; n = len(lay) // per
    xmax = max(g.bounds[2] for g in placed)
    ex = None
    for line in open(f"{LAY}/{sid}.log"):
        if "phase B" in line and "excess=" in line: ex = float(line.split("excess=")[1].split()[0])
    big = {pid for pid, g, q in kit if g.area / ak >= 0.05}
    r = dict(set=sid, n=n, ak=ak, xmax=xmax, tail=L - xmax, tail_area_frac=(L - xmax) * H / ak, excess=ex, util_gain=0.0)
    best = None
    for order in ("A", "B"):
        out = run_order(placed, kit, xmax, big, order); ev = evaluate(out, xmax, ak); ev["order"] = order
        r["ev" + order] = ev
        key = (ev["n_missing"] > 0, ev["shortfall"] if ev["shortfall"] is not None else 1e9, ev["miss_area_frac"], -ev["hole_share"])
        if best is None or key < best[0]: best = (key, order, out, ev)
    _, order, out, ev = best
    r["best_order"] = order
    r["valid_plus1"] = False
    if ev["n_missing"] == 0 and ev["maxx"] <= L + 1e-9:
        sid_n = n + 1
        pl = list(lay) + [dict(set_id=sid_n, piece_id=pid, vertices=[[round(x, 10), round(y, 10)] for x, y in c.exterior.coords[:-1]]) for pid, p, c in out]
        fn = f"{OUT}/out/{sid}.json"; json.dump(dict(placements=pl), open(fn, "w"))
        v = json.loads(subprocess.run([KAS, "validate", "--instance", f"{INS}/{sid}.json", "--output", fn, "--json"], capture_output=True, text=True).stdout)
        r["validate"] = dict(n=v["n"], valid=v["valid"]); r["valid_plus1"] = bool(v["valid"] and v["n"] == n + 1)
        if r["valid_plus1"]: r["util_gain"] = ak / (L * H)
        else: os.remove(fn)
    r["sec"] = time.time() - t0
    with open(f"{OUT}/spill.jsonl", "a") as f: f.write(json.dumps(r) + "\n")
    print(sid, n, "ok" if r["valid_plus1"] else "no", "hole", round(ev["hole_share"], 3), "short", ev["shortfall"], "miss", round(ev["miss_area_frac"], 3), round(r["sec"]), "s", flush=True)

if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
