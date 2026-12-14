"""Q0 robustness set generator (deterministic). usage: .venv/bin/python data/synthetic_q0/generate.py
Writes q0_01..q0_18 .json + validates. Source shapes: data/official_repo/train (read-only)."""
import json, math, random, os
from shapely.geometry import Polygon
from shapely import set_precision
ROOT = "/Users/mac/Documents/ITHackathon"; OUT = f"{ROOT}/data/synthetic_q0"
L, W = 6000, 1500
def train(s): return json.load(open(f"{ROOT}/data/official_repo/train/set_{s:06d}.json"))
def rnd(v): return [[round(x, 6) + 0.0, round(y, 6) + 0.0] for x, y in v]
def clean(v):
    v = rnd(v); o = []
    for p in v:
        if not o or p != o[-1]: o.append(p)
    if o[0] == o[-1]: o.pop()
    if Polygon(o).area < 0: o.reverse()
    return o
def norm(v, ox=0.0, oy=0.0):
    xs = [p[0] for p in v]; ys = [p[1] for p in v]
    return clean([[x - min(xs) + ox, y - min(ys) + oy] for x, y in v])
def scale(v, f): return [[x * f, y * f] for x, y in v]
def mirror(v): return clean([[-x, y] for x, y in v][::-1])
def chaikin(v, it):
    for _ in range(it):
        n = len(v); o = []
        for i in range(n):
            a, b = v[i], v[(i + 1) % n]
            o += [[.75 * a[0] + .25 * b[0], .75 * a[1] + .25 * b[1]], [.25 * a[0] + .75 * b[0], .25 * a[1] + .75 * b[1]]]
        v = o
    return v
def resample(v, m):
    n = len(v); seg = [math.dist(v[i], v[(i + 1) % n]) for i in range(n)]; tot = sum(seg); o = []; i = 0; acc = 0
    for j in range(m):
        t = tot * j / m
        while acc + seg[i] < t: acc += seg[i]; i += 1
        f = (t - acc) / seg[i]; a, b = v[i], v[(i + 1) % n]
        o.append([a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])])
    return o
def smooth256(v, it=4):
    return norm(resample(chaikin(v, it), 256))
def poly_ok(v):
    P = Polygon(v); return P.is_valid and P.is_simple and P.area > 0 and Polygon(v).exterior.is_ccw
def piece(i, q, v=None, r=None):
    if r is not None: return dict(id=f"c{i}", quantity=q, shape="circle", radius=r)
    return dict(id=f"piece{i}", quantity=q, vertices=v)
def dims(v): xs = [p[0] for p in v]; ys = [p[1] for p in v]; return max(xs) - min(xs), max(ys) - min(ys)
def tr_pieces(s):
    return [(p["quantity"], norm(p["vertices"])) for p in train(s)["pieces"]]
def conv(P): return [piece(i, q, v) for i, (q, v) in enumerate(P)]
R = random.Random(20261214)
SETS = {}; DESC = {}
def add(n, desc, pieces, why, extra=None):
    SETS[n] = dict(L=L, W=W, pieces=pieces); DESC[n] = (desc, why)

# ---- circles (01-04)
base = tr_pieces(96)
add("q0_01", "10% circles: 8 polygons + 1 circle r=120 (qty 2)", conv(base[:8])+[piece(8,2,r=120)], "minimum circle share; checks circle import mixed with polygons")
add("q0_02", "30% circles: 7 polygons + 4 circles r in {60,90,150,210}", conv(tr_pieces(33)[:7])+[piece(7,2,r=60),piece(8,2,r=90),piece(9,2,r=150),piece(10,1,r=210)], "circle-heavy mix, varied radius")
add("q0_03", "only circles: r=100(qty 6), r=150(qty 4), r=250(qty 2), r=40(qty 10)", [piece(0,6,r=100),piece(1,4,r=150),piece(2,2,r=250),piece(3,10,r=40)], "no polygon at all; no rotation meaning; circle packing density (~0.78 hex max)")
add("q0_04", "extreme radii: r=1 (qty 5), r=2 (qty 5), r=749 (qty 1), r=3 + 1 polygon", [piece(0,5,r=1),piece(1,5,r=2),piece(2,1,r=749),piece(3,4,r=3)]+conv(tr_pieces(48)[:2]), "tiny circles (smaller than gap-scale features) and a circle that almost spans the full 1500 width (749*2=1498)")
# ---- many types (05-08)
def many(seed, ntypes, pool, maxdim, qlist):
    r = random.Random(seed); P = []
    cand = [(q, v) for s in pool for (q, v) in tr_pieces(s)]
    r.shuffle(cand)
    for q, v in cand:
        d = max(dims(v)); f = min(1.0, maxdim / d)
        P.append((qlist[len(P) % len(qlist)], norm(scale(v, f))))
        if len(P) == ntypes: break
    return P
add("q0_05", "30 types, qty 1 each (30 pieces), mixed from sets 33,37,41", conv(many(5,30,[33,37,41,48],450,[1])), "max types (30); every type unique")
add("q0_06", "28 types, qty pattern 1/2 capped at 40 pieces", conv(many(6,28,[70,101,136,400],400,[1,2,1,1])[:28]), "28 types with some duplicates; total pieces <=40")
add("q0_07", "25 small types (<=150 mm), qty 1-2, 40 pieces", conv(many(7,25,[249,264,270,278,293],150,[2,1,1])), "many small types -> many pieces per tiny area, high UB")
mp = many(8, 10, [537,572,590], 420, [1]); pairs = []
for i, (q, v) in enumerate(mp):
    pairs += [(1, v), (1, mirror(v))]
add("q0_08", "20 types = 10 mirror pairs (A, mirror(A)), qty 1 each", conv(pairs), "mirror-pair types: never flip, but mirror twins are distinct types; rot-congruent/mirror-only pair handling (cf. checker false-positive for 180-deg duplicates)")
# ---- 256 vertices (09-12)
def v256set(seed, s, n, maxdim):
    P = []
    for q, v in tr_pieces(s)[:n]:
        d = max(dims(v)); w = smooth256(scale(v, min(1.0, maxdim / d)))
        P.append((q, w))
    return P
for (name, s, n) in (("q0_09", 41, 6), ("q0_10", 70, 8), ("q0_11", 400, 10), ("q0_12", 853, 12)):
    P = v256set(0, s, n, 480)
    add(name, f"{len(P)} types, each smoothed (Chaikin x4) and resampled to exactly 256 vertices (src set_{s:06d})", conv(P), "max vertex count; true curve content (sparrow simplify tol 0.001 must not collapse it); load/time test")
# ---- special (13-18)
b = tr_pieces(459)
add("q0_13", "set_000459 scaled x0.5 (UB ~4x larger)", conv([(q, norm(scale(v, .5))) for q, v in b]), "very small pieces, large UB (>60 kits possible); checks 40-piece kits x many repetitions and 6000-kit-count scaling")
b = tr_pieces(70)
add("q0_14", "set_000070 scaled x1.6 (UB ~16 vs 41 original)", conv([(q, norm(scale(v, 1.6))) for q, v in b]), "very large pieces, UB tiny; width limit 1500 must still fit (check max dim)")
add("q0_15", "single type, quantity 40 (set_000249 piece 0 scaled to ~180 mm)", conv([(40, norm(scale(tr_pieces(249)[0][1], 180 / max(dims(tr_pieces(249)[0][1])))))]), "one type with the max quantity; trivial kit but huge repetition")
# degenerate
def deg():
    P = []
    P.append((2, clean([[0,0],[400,0],[400.001,0.0005],[400.002,300],[0,300]])))               # tiny 0.001 edge
    P.append((1, clean([[0,0],[800,0],[800,0.5],[0,0.5]])))                                      # 0.5 mm thick sliver 800 long
    P.append((2, clean([[0,0],[100,0],[200,0],[300,0],[300,100],[300,200],[0,200],[0,100]])))     # collinear vertices
    P.append((2, clean([[0,0],[300,0],[300.0001,150],[300,300],[0,300]])))                        # nearly collinear (1e-4 mm bump)
    P.append((1, clean([[0,0],[600,0],[0,2]])))                                                  # sharp thin triangle (~0.19 deg)
    P.append((2, clean([[0,0],[200,0],[200,200],[100.0,200],[100.0,10.0],[99.0,10.0],[99.0,200],[0,200]])))  # 1 mm slit/notch (concave)
    P.append((3, clean([[0,0],[50,0],[50,50],[0,50]])))
    return P
add("q0_16", "near-degenerate: 0.001 mm edge, 0.5 mm sliver, collinear and 1e-4 nearly-collinear vertices, 0.19 deg spike, 1 mm slit", conv(deg()), "numerical robustness of import/simplify/collision/validator; checks Chaikin-free degeneracy")
add("q0_17", "tiny (5-12 mm squares/triangles, qty 8,8,4) + huge pieces (1400 mm long, 700 mm wide)", conv([(8, norm([[0,0],[5,0],[5,5],[0,5]])), (8, norm([[0,0],[12,0],[0,12]])), (4, norm([[0,0],[9,0],[9,3],[3,3],[3,9],[0,9]])), (1, norm([[0,0],[1400,0],[1400,300],[700,700],[0,700]])), (1, norm([[0,0],[1200,0],[1400,500],[600,650],[0,500]]))]), "3 orders of magnitude of size in one kit; gap 1 mm comparable to tiny pieces")
off = [[x+99990.123456, y-50000.5] for x,y in norm(tr_pieces(33)[0][1])]
P = [(q, [[x + 100000.0, y + 37000.0] for x, y in v]) for q, v in tr_pieces(33)]
add("q0_18", "set_000033 with all vertex coordinates offset by (+100000, +37000), 6 decimals; also 3 pieces rotated 90 deg", conv([(q, v if i>2 else clean([[ -y+ 137000, x+100000] for x,y in v][::1])) for i,(q,v) in enumerate(P)]), "value range far from origin (hidden tests 'differ in value range'); relative-precision / f32 loss in solver; output tolerance 1e-7")

# validate + write
rows = []
for n, d in SETS.items():
    tot = 0; ok = True; mx = 0; area = 0
    for p in d["pieces"]:
        tot += p["quantity"]
        if "radius" in p: area += p["quantity"] * math.pi * p["radius"] ** 2; continue
        v = p["vertices"]; ok &= len(v) >= 3 and poly_ok(v); mx = max(mx, len(v)); area += p["quantity"] * Polygon(v).area
    ntypes = len(d["pieces"]); ok &= ntypes <= 30 and tot <= 40 and mx <= 256
    json.dump(d, open(f"{OUT}/{n}.json", "w"))
    rows.append((n, ntypes, tot, mx, area, ok))
    print(n, ntypes, tot, mx, round(area), "UB~", round(L*W/area, 1) if area else 0, "OK" if ok else "FAIL")
json.dump({n: DESC[n] for n in DESC}, open(f"{OUT}/descriptions.json", "w"), indent=1, ensure_ascii=False)
