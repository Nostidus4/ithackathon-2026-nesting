"""F17 (#77): solve seam windows of a compressed marker exactly.

A window is a set F of free pieces that separates the marker into a frozen left part A and a frozen right part B: once F is lifted, B can move
left by `reach` mm without touching A (minimum vertex cut of the "b is blocked by a" graph). Re-placing F so that B moves left by d shortens the
marker by exactly d. f17_bb.rs maximises d by branch and bound over no-fit polygons and says when it has proved that no d >= dmin exists.

  python experiments/f17_window.py gen  OUT.jsonl --mixes 9968:4,228:4 --T 60 --seed 0
  python experiments/f17_window.py probe MARKERS.jsonl OUT.jsonl ...      windows of each marker: solved / proved / timeout
Frames: placed = [(k, deg, tx, ty)], one item per piece (see per_piece), as in core.MarkerRun with pinned pieces.
"""
import sys, os, json, math, time, random, argparse, subprocess, threading
sys.path.insert(0, '.')
import numpy as np, shapely
from shapely import affinity
from shapely.geometry import Polygon, MultiPolygon, box
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow
from server.core import Order, MarkerRun, Item, build_items, to_placements, rot
from server.polish import _polys, _check, _length, slp

SAFE = 0.004
BB = os.environ.get("F17_BB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "f17_bb"))


# ------------------------------------------------------------------ markers
def mix_for(o, k):
    S = o.sizes; tot = sum(o.order.values()); raw = [k * o.order[s] / tot for s in S]; n = [int(v) for v in raw]
    for i in sorted(range(len(S)), key=lambda i: -(raw[i] - n[i]))[:k - sum(n)]: n[i] += 1
    return dict(zip(S, n))


def per_piece(items, placed):
    cnt = {}; pp = []; P = []
    for i, deg, tx, ty in placed:
        i = int(i); j = cnt.get(i, 0); cnt[i] = j + 1; it = items[i]
        pp.append(Item(it.size, it.piece, it.angles, [it.slots[j]])); P.append((len(P), float(round(deg) % 360), tx, ty))
    return pp, P


def norm(pp, P, dx=0.0):
    x0 = min(p.bounds[0] for p in _polys(pp, P)); return [(int(k), r, tx - x0 + dx, ty) for k, r, tx, ty in P]


def engine(o, items, secs, seed, warm=None, ef=.5, pinned=()):
    r = MarkerRun(o, items, secs, seed, 1, ef, warm, pinned); t = threading.Timer(secs + 15, r.stop); t.start()
    try: return r.run()
    finally: t.cancel()


def valid(pp, P, W, tol=.006):
    ov, out = _check(_polys(pp, P), W); return ov <= tol and out <= tol


def cont(o, pp, P, secs, seed):
    """engine continuation of a per-piece layout; returns the better of input and result"""
    L = _length(_polys(pp, P)); Q = norm(pp, P, .01)
    r = engine(o, pp, secs, seed, {"strip_width": L + .05, "items": [tuple(x) for x in Q]}, .4)
    if r:
        R = norm(pp, sorted((int(k), a, x, y) for k, a, x, y in r[1]))
        if valid(pp, R, o.W) and _length(_polys(pp, R)) < L: return R
    return P


# ------------------------------------------------------------------ no-fit polygons
def convex_parts(v):
    """convex decomposition (triangulation, then merging across diagonals while convex)"""
    p = Polygon(v)
    if not p.is_valid: p = p.buffer(0)
    if p.geom_type != "Polygon": p = max(p.geoms, key=lambda g: g.area)
    T = [list(range(3)) for _ in ()]; tri = [np.asarray(shapely.get_coordinates(t))[:3] for t in shapely.constrained_delaunay_triangles(p).geoms]
    parts = [Polygon(t) for t in tri]
    changed = True
    while changed:
        changed = False
        for i in range(len(parts)):
            for j in range(i + 1, len(parts)):
                h = shapely.union(parts[i], parts[j]).convex_hull
                if h.area <= parts[i].area + parts[j].area + 1e-6: parts[i] = h; parts.pop(j); changed = True; break
            if changed: break
    return [np.asarray(q.exterior.coords)[:-1] for q in parts]


class Nfp:
    """nfp(a, ra, b, rb) = interior positions of b relative to a that overlap (a, b: piece type keys). Cached for the order."""
    def __init__(self): self.v = {}; self.parts = {}; self.c = {}; self.secs = 0.0
    def key(self, it):
        k = (it.size, it.piece["id"])
        if k not in self.v:
            self.v[k] = np.asarray(it.piece["vertices"], float); q = self.v[k]; c = (q.min(0) + q.max(0))
            self.parts[k] = convex_parts(q)
        return k
    def get(self, a, ra, b, rb):
        if ra: g = self.get(a, 0, b, 180 - rb); return affinity.scale(g, -1, -1, origin=(0, 0))
        if a > b: g = self.get(b, rb, a, 0); return affinity.scale(g, -1, -1, origin=(0, 0))     # {pb - pa} = -{pa - pb}
        k = (a, b, rb)
        if k not in self.c:
            t = time.process_time(); s = 1.0 if rb else -1.0                                      # a + (-R b)
            H = [shapely.MultiPoint((p[:, None] + s * q[None]).reshape(-1, 2)) for p in self.parts[a] for q in self.parts[b]]
            g = shapely.union_all(shapely.convex_hull(np.array(H, dtype=object))); self.c[k] = g; self.secs += time.process_time() - t
        return self.c[k]


def edges(g):
    if g.is_empty: return np.zeros((0, 4))
    out = []
    for p in shapely.get_parts(g):
        if p.geom_type != "Polygon": continue
        for r in [p.exterior, *p.interiors]: c = np.asarray(r.coords); out.append(np.hstack([c[:-1], c[1:]]))
    return np.concatenate(out) if out else np.zeros((0, 4))


# ------------------------------------------------------------------ windows
class Marker:
    def __init__(self, o, pp, P, nfp):
        self.o, self.pp, self.nfp = o, pp, nfp; self.P = norm(pp, P); self.po = _polys(pp, self.P); self.L = _length(self.po)
        self.N = len(pp); self.key = [nfp.key(i) for i in pp]; self.B = np.array([p.bounds for p in self.po]); self.A = np.array([p.area for p in self.po])
        self.void = box(0, 0, self.L, o.W).difference(shapely.union_all(self.po))

    def blocked(self, reach):
        """pairs (a, b): b hits a when moved left by something in (0, reach]"""
        out = set(); tree = shapely.STRtree(self.po)
        for s in np.linspace(reach / 3, reach, 3):
            q = [affinity.translate(p, -s) for p in self.po]; bi, ai = tree.query(q, predicate="intersects"); m = ai != bi; ai, bi = ai[m], bi[m]
            x = shapely.intersection(np.array(self.po, dtype=object)[ai], np.array(q, dtype=object)[bi]); dep = 2 * shapely.area(x) / np.maximum(shapely.length(x), 1e-9)
            out |= {(int(a), int(b)) for a, b, d in zip(ai, bi, dep) if d > .01}
        return out

    def cut(self, xc, half, reach, blk, weight):
        """minimum set of pieces between a frozen left part and a movable right part around x = xc -> (F, A, B) or None"""
        N = self.N; S, T = 2 * N, 2 * N + 1; I, J, C = [], [], []; INF = 10 ** 6; cx = (self.B[:, 0] + self.B[:, 2]) / 2
        for k in range(N): I.append(2 * k); J.append(2 * k + 1); C.append(int(weight[k]))
        for a, b in blk: I.append(2 * a + 1); J.append(2 * b); C.append(INF)
        src = set(np.where((self.B[:, 0] < reach) | (cx < xc - half))[0]); snk = set(np.where((self.B[:, 2] > self.L - reach) | (cx > xc + half))[0])
        for k in src: I.append(S); J.append(2 * int(k)); C.append(INF)
        for k in snk: I.append(2 * int(k) + 1); J.append(T); C.append(INF)
        G = csr_matrix((np.array(C, dtype=np.int32), (I, J)), shape=(2 * N + 2,) * 2); f = maximum_flow(G, S, T)
        if f.flow_value >= INF: return None
        R = (G - f.flow).tolil().rows; D = (G - f.flow).tocsr(); seen = {S}; st = [S]
        while st:
            u = st.pop()
            for v, c in zip(D.indices[D.indptr[u]:D.indptr[u + 1]], D.data[D.indptr[u]:D.indptr[u + 1]]):
                if c > 0 and v not in seen: seen.add(int(v)); st.append(int(v))
        F = [k for k in range(N) if 2 * k in seen and 2 * k + 1 not in seen]; A = [k for k in range(N) if 2 * k + 1 in seen]
        return F, A, [k for k in range(N) if k not in set(F) and k not in set(A)]

    def fill(self, F, K):
        """adds touching pieces next to the largest gaps until K pieces are free"""
        F = list(F); wide = self.void.buffer(-6).buffer(6.5)
        while len(F) < K:
            U = shapely.union_all([self.po[k] for k in F]); near = [k for k in range(self.N) if k not in F and self.po[k].distance(U) < 4]
            if not near: break
            zone = wide.intersection(U.buffer(60)); sc = [zone.intersection(self.po[k].buffer(8)).area / (self.A[k] + 2e4) for k in near]
            F.append(near[int(np.argmax(sc))])
        return F

    def solve(self, F, A, Bs, stages, r=8.0, step=.5, tl=20.0, margin=40.0):
        """runs the exact solver. -> (json result, P' or None, NFP + prep seconds)"""
        t0 = time.process_time(); W, L = self.o.W, self.L; F = sorted(F, key=lambda k: -self.A[k]); reach = max(b for _, b in stages); n = self.nfp
        x0 = max(0.0, self.B[F, 0].min() - margin); x1 = min(L, self.B[F, 2].max() + margin); inp = [r, step, tl, len(stages)] + [v for s in stages for v in s] + [len(F)]
        types = sorted({self.key[k] for k in F}); num = lambda g: inp.append(len(g)) or inp.extend(g.ravel().tolist())
        for k in F:
            sym = 180.0 in self.pp[k].angles and 0.0 in self.pp[k].angles; an = [0, 180] if sym else [int(self.pp[k].angles[0])]
            inp += [types.index(self.key[k]), float(self.A[k]), len(an)]
            for q in range(2):
                if q >= len(an): inp += [0, 0, 0, 0, 0, 0]; continue
                v = np.asarray(rot(self.pp[k].piece["vertices"], an[q])); lo, hi = v.min(0), v.max(0); inp += [x0 - lo[0], x1 - hi[0], -lo[1], W - hi[1]]
                for part, wall in ((A, None), (Bs, L - hi[0])):
                    G = [affinity.translate(n.get(self.key[a], int(self.P[a][1]), self.key[k], an[q]), self.P[a][2], self.P[a][3]) for a in part
                         if self.B[a, 2] > x0 - 1 and self.B[a, 0] < x1 + reach + 1]
                    if wall is not None and wall < x1 - hi[0] + reach + 1: G.append(box(wall, -9e3, wall + 9e3, 9e3))
                    num(edges(shapely.union_all(G)) if G else np.zeros((0, 4)))
        for i in range(len(F)):
            for j in range(i + 1, len(F)):
                for a in (0, 180):
                    for b in (0, 180): num(edges(n.get(self.key[F[i]], a, self.key[F[j]], b)))
        prep = time.process_time() - t0
        p = subprocess.run(["nice", "-n", "5", BB], input=" ".join(map(repr, map(float, inp))), capture_output=True, text=True)
        if p.returncode: raise RuntimeError(p.stderr[-400:])
        d = json.loads(p.stdout); P2 = None
        if d["sol"]:
            P2 = list(self.P); s = d["sol"]["d"]
            for b in Bs: k, a, x, y = P2[b]; P2[b] = (k, a, x - s, y)
            for k, (q, x, y) in zip(F, d["sol"]["pos"]): an = [0, 180] if len(self.pp[k].angles) > 1 else [int(self.pp[k].angles[0])]; P2[k] = (k, float(an[q]), x, y)
        return d, P2, prep


def grow(M, F, A, Bs, dmin, reach, Kmax):
    """adds blocking neighbours until every free piece, alone, fits somewhere between A and B moved by dmin (a piece that does not is a
    trivial proof that the window is shut). -> (F, A, B, number of pieces still locked)"""
    F, A, Bs = list(F), list(A), list(Bs); wide = M.void.buffer(-6).buffer(6.5)
    while True:
        s = set(F); A = [a for a in A if a not in s]; Bs = [b for b in Bs if b not in s]
        locked = [k for k in F if M.solve([k], A, Bs, [(dmin, reach)], tl=2.0)[0]["stages"][0]["d"] is None]
        if not locked or len(F) >= Kmax: return F, A, Bs, len(locked)
        near = [n for n in A + Bs if any(M.po[n].distance(M.po[k]) < 4 for k in locked)]
        if not near: return F, A, Bs, len(locked)
        zone = wide.intersection(shapely.union_all([M.po[k] for k in F]).buffer(60))
        F.append(near[int(np.argmax([(zone.intersection(M.po[n].buffer(8)).area + 1e3) / (M.A[n] + 2e4) for n in near]))])


def windows(M, reach, K, n_pos, dmin=None, Kmax=None):
    """seam windows over the marker: list of (F, A, B, info); F is the cut filled up to K pieces, then grown to unlock its pieces (dmin given)"""
    blk = M.blocked(reach); out = []; seen = set(); W = np.maximum(1, np.round(100 + 40 * M.A / M.A.max())).astype(int)
    for xc in np.linspace(0, M.L, n_pos):
        for half in (.12 * M.L, 500.0):
            c = M.cut(xc, half, reach, blk, W)
            if not c: continue
            F0, A, B = c
            if not F0 or len(F0) > K: continue
            F = M.fill(F0, K); s = set(F); A = [a for a in A if a not in s]; B = [b for b in B if b not in s]; lk = -1
            if tuple(sorted(F)) in seen: continue
            seen.add(tuple(sorted(F)))
            if dmin is not None: F, A, B, lk = grow(M, F, A, B, dmin, reach, Kmax)
            key = tuple(sorted(F))
            if key in seen and lk >= 0 and len(F) > K: continue
            seen.add(key); out.append((F, A, B, {"cut": len(F0), "locked": lk}))
    return out


# ------------------------------------------------------------------ commands
def load(rec):
    raw = json.load(open(f"data/{rec['mix']}.json")); o = Order.parse(raw, rec["mix"]); items = build_items(o, rec["n"], "free")
    pl = [tuple(x) for x in rec["placed"]]
    if rec.get("pp"): return o, [Item(items[i].size, items[i].piece, items[i].angles, [s]) for i, s in rec["pp"]], pl
    pp, P = per_piece(items, pl); return o, pp, P


def gen(a):
    """fresh run of T seconds + slp, then a continuation of T2 seconds + slp: one record per maturity"""
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()
    def one(m):
        nm, k = m.split(":"); o = Order.parse(json.load(open(f"data/{nm}.json")), nm); n = mix_for(o, int(k)); it = build_items(o, n, "free")
        pp, P = per_piece(it, engine(o, it, a.T, a.seed)[1]); ar = sum(o.kit_area[s] * n[s] for s in n); t = 0
        for T in (a.T, a.T2):
            if T <= 0: continue
            if t: P = cont(o, pp, P, T, a.seed + 50)
            t += T; Q, _, _ = slp(pp, P, o.W, 20); Q = norm(pp, Q); L = _length(_polys(pp, Q))
            rec = {"mix": nm, "k": int(k), "n": n, "seed": a.seed, "T": t, "L": L, "placed": Q, "pp": [[next(i for i, x in enumerate(it) if x.piece is p.piece), p.slots[0]] for p in pp]}
            with lock: print(nm, k, "T", t, "pieces", len(pp), "L", round(L, 1), "util", round(ar / L / o.W, 4), flush=True); open(a.out, "a").write(json.dumps(rec) + "\n")
    with ThreadPoolExecutor(a.procs) as ex: list(ex.map(one, a.mixes.split(",")))


def probe(a):
    for line in open(a.markers):
        rec = json.loads(line); o, pp, P = load(rec); P, L, _ = slp(pp, P, o.W, 15); M = Marker(o, pp, P, Nfp()); rnd = random.Random(0)
        for reach in map(float, a.reach.split(",")):
            ws = windows(M, reach, a.K, a.pos); print(rec["mix"], "L", round(M.L, 1), "reach", reach, "windows", len(ws), "cuts", [w[3]["cut"] for w in ws], flush=True)
            for F, A, B, c in ws[:a.max]:
                t = time.time(); d, P2, prep = M.solve(F, A, B, [(a.dmin, reach)], a.r, a.step, a.tl); g = None
                if P2: g = _length(_polys(pp, P2)), _check(_polys(pp, P2), o.W)
                s = d["stages"][0]; print(f"  F {len(F)} cut {c} area {M.A[F].sum() / o.W:.0f} {s['status']:8s} nodes {s['nodes']} lps {s['lps']} unk {s['unk']} t {s['t']} setup {d['setup']} prep {prep:.1f} d {s['d']} first {s['first']} -> {g}", flush=True)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="op", required=True)
    g = sp.add_parser("gen"); g.add_argument("out"); g.add_argument("--mixes"); g.add_argument("--T", type=float, default=60); g.add_argument("--T2", type=float, default=0); g.add_argument("--procs", type=int, default=1); g.add_argument("--seed", type=int, default=0)
    p = sp.add_parser("probe"); p.add_argument("markers"); p.add_argument("--reach", default="6"); p.add_argument("--K", type=int, default=6); p.add_argument("--pos", type=int, default=8)
    p.add_argument("--max", type=int, default=99); p.add_argument("--dmin", type=float, default=1.0); p.add_argument("--r", type=float, default=8); p.add_argument("--step", type=float, default=.5); p.add_argument("--tl", type=float, default=20)
    a = ap.parse_args(); {"gen": gen, "probe": probe}[a.op](a)


if __name__ == "__main__": main()
