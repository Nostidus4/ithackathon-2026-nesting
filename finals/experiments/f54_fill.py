"""F54 (#126): fill the holes of a compressed marker all at once. All small pieces out, the large ones compressed a little (to L*(1-d)), then ONE integer program
chooses non-conflicting places for the small copies (raster candidates from FFT erosion), unplaced copies go where they overlap least, the engine does the rest.
  python experiments/f54_fill.py step0 OUT.jsonl MINUTES SEED [--orders A,B] [--ds 0.5,1,2] [--per 2] [--cores 1]
  python experiments/f54_fill.py run   OUT.jsonl MINUTES SEED [--orders A,B] [--ds 1] [--secs 120] [--per 3] [--cores 4]   # paired: cont vs fill, same wall seconds, one thread
  python experiments/f54_fill.py report OUT.jsonl"""
import gzip, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np, shapely
from scipy import sparse
from scipy.ndimage import binary_erosion, label
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.signal import fftconvolve
from shapely import STRtree
from shapely.geometry import Polygon
from server.core import MarkerRun, build_items, rot
from record import frame, load
from turned import check, clamp, usual
WEAK = "9968,228,V3207-BLUE,232161,PPJ-QJM-002-100CT,44720"; SMALL = .15; R = 4.0; PER = int(os.environ.get("F54_PER", 4)); CAP = int(os.environ.get("F54_CAP", 24)); TL = float(os.environ.get("F54_TL", 10)); MOVE = int(os.environ.get("F54_MOVE", 0))
area = lambda v: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, v[1:] + v[:1]))) / 2


def poly(v, deg, tx, ty): return Polygon([(x + tx, y + ty) for x, y in rot(v, int(round(deg)) % 360)]).buffer(0)


def mask(v, deg, r=R):
    """cells (centres inside the outline + 0.25 r) of the piece with its bounding box at the origin: (mask, bx, by)"""
    w = np.array(rot(v, deg), float); bx, by = w.min(0); h, wd = int(math.ceil((w[:, 1].max() - by) / r)) or 1, int(math.ceil((w[:, 0].max() - bx) / r)) or 1
    X, Y = np.meshgrid(bx + (np.arange(wd) + .5) * r, by + (np.arange(h) + .5) * r); g = Polygon(w).buffer(0).buffer(.25 * r); shapely.prepare(g)
    return shapely.contains_xy(g, X.ravel(), Y.ravel()).reshape(h, wd).astype(float), bx, by


def blocked(polys, Nx, Ny, r=R):
    X, Y = np.meshgrid((np.arange(Nx) + .5) * r, (np.arange(Ny) + .5) * r); B = np.zeros((Ny, Nx))
    for p in polys:
        g = p.buffer(.25 * r); a, b, c, e = g.bounds; x0, x1, y0, y1 = max(0, int(a / r) - 1), min(Nx, int(c / r) + 2), max(0, int(b / r) - 1), min(Ny, int(e / r) + 2)
        if x1 <= x0 or y1 <= y0: continue
        shapely.prepare(g); B[y0:y1, x0:x1] = np.maximum(B[y0:y1, x0:x1], shapely.contains_xy(g, X[y0:y1, x0:x1].ravel(), Y[y0:y1, x0:x1].ravel()).reshape(y1 - y0, x1 - x0))
    return B


def overlap(B, M):
    if M.shape[0] > B.shape[0] or M.shape[1] > B.shape[1]: return None
    return fftconvolve(B, M[::-1, ::-1], mode="valid")


def candidates(B, kinds, rng, per=None, cap=None):
    per = per or PER; cap = cap or CAP
    """kinds: list of (type, deg, M, bx, by). Feasible places (overlap 0), diverse: some at the border of the free region, some inside, spread over the free components."""
    out = []
    for t, deg, M, bx, by in kinds:
        O = overlap(B, M)
        if O is None: continue
        F = O < .5
        if not F.any(): continue
        edge = F & ~binary_erosion(F, border_value=0); lab, k = label(F); pts = []
        for c in range(1, k + 1):
            ys, xs = np.nonzero(lab == c); e = edge[ys, xs]
            for sel, m in ((np.nonzero(e)[0], per // 2 + 1), (np.arange(len(ys)), per // 2)):
                if len(sel): pts += [(ys[j], xs[j]) for j in rng.choice(sel, min(m, len(sel)), replace=False)]
        if len(pts) > cap: pts = [pts[j] for j in rng.choice(len(pts), cap, replace=False)]
        out += [(t, deg, gy * R - by, gx * R - bx) for gy, gx in set(pts)]       # (type, deg, ty, tx) -> fixed below
    return [(t, deg, tx, ty) for t, deg, ty, tx in out]


def choose(it, cand, demand, tlim=10., thr=R * R):
    """maximum area of non-conflicting candidates, at most demand[type] of each type. Returns (chosen indices, info)."""
    P = [poly(it[t].piece["vertices"], d, x, y) for t, d, x, y in cand]; tree = STRtree(P); a, b = tree.query(P, predicate="intersects"); E = []
    m = a < b; a, b = a[m], b[m]; ar = shapely.area(shapely.intersection(np.array(P, object)[a], np.array(P, object)[b])); E = [(int(i), int(j)) for i, j, q in zip(a, b, ar) if q > thr]
    n = len(cand); w = np.array([P[i].area for i in range(n)]); rows, cols = [], []
    for k, (i, j) in enumerate(E): rows += [k, k]; cols += [i, j]
    A1 = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(E), n)); types = sorted({c[0] for c in cand}); tr = {t: k for k, t in enumerate(types)}
    A2 = sparse.csr_matrix((np.ones(n), ([tr[c[0]] for c in cand], range(n))), shape=(len(types), n))
    cons = [LinearConstraint(A2, 0, [demand[t] for t in types])] + ([LinearConstraint(A1, 0, 1)] if E else [])
    res = milp(-w, constraints=cons, integrality=np.ones(n), bounds=Bounds(0, 1), options=dict(time_limit=tlim, disp=False))
    x = res.x; sel = [] if x is None else [i for i in range(n) if x[i] > .5]
    return sel, dict(cand=n, edges=len(E), status=int(res.status), gap=getattr(res, "mip_gap", None))


def choose2(it, cand, demand, ngrp, cost, tlim=15., thr=R * R):
    """cand = (type, deg, tx, ty, group): group None = small copy, else the index of the large piece (exactly one place each, the current one is always a candidate)."""
    P = [poly(it[c[0]].piece["vertices"], c[1], c[2], c[3]) for c in cand]; n = len(cand); tree = STRtree(P); a, b = tree.query(P, predicate="intersects"); m = a < b; a, b = a[m], b[m]
    ar = shapely.area(shapely.intersection(np.array(P, object)[a], np.array(P, object)[b])); E = [(int(i), int(j)) for i, j, q in zip(a, b, ar) if q > thr and not (cand[i][4] is not None and cand[i][4] == cand[j][4])]
    w = np.array([P[i].area if cand[i][4] is None else -cost[i] for i in range(n)]); rows, cols = [], []
    for k, (i, j) in enumerate(E): rows += [k, k]; cols += [i, j]
    A1 = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(E), n)); types = sorted({c[0] for c in cand if c[4] is None}); tr = {t: k for k, t in enumerate(types)}
    si = [i for i in range(n) if cand[i][4] is None]; A2 = sparse.csr_matrix((np.ones(len(si)), ([tr[cand[i][0]] for i in si], si)), shape=(len(types), n))
    li = [i for i in range(n) if cand[i][4] is not None]; A3 = sparse.csr_matrix((np.ones(len(li)), ([cand[i][4] for i in li], li)), shape=(ngrp, n))
    cons = [LinearConstraint(A2, 0, [demand[t] for t in types]), LinearConstraint(A3, 1, 1)] + ([LinearConstraint(A1, 0, 1)] if E else [])
    res = milp(-w, constraints=cons, integrality=np.ones(n), bounds=Bounds(0, 1), options=dict(time_limit=tlim, disp=False)); x = res.x
    return ([] if x is None else [i for i in range(n) if x[i] > .5]), dict(cand=n, edges=len(E), status=int(res.status), gap=getattr(res, "mip_gap", None))


def moves(it, large_pl, Lc, W, K, thr=R * R):
    """the K large pieces with the most empty space around them and their candidate places: keep, shift x or y by 5, 10, 20 mm, turn 180"""
    LP = [poly(it[int(i)].piece["vertices"], dd, x, y) for i, dd, x, y in large_pl]; cloth = shapely.box(0, 0, Lc, W); tree = STRtree(LP); fr = []
    for j, p in enumerate(LP):
        ring = p.buffer(25).intersection(cloth).difference(p); oth = [LP[q] for q in tree.query(p.buffer(25)) if q != j]
        fr.append(ring.difference(shapely.union_all(oth)).area if oth else ring.area)
    mv = sorted(range(len(LP)), key=lambda j: -fr[j])[:K]; out = []
    for g, j in enumerate(mv):
        i, dd, x, y = large_pl[j]; i = int(i); c0 = LP[j].bounds; cx, cy = (c0[0] + c0[2]) / 2, (c0[1] + c0[3]) / 2
        V = [(dd, x, y, 0.)] + [(dd, x + a, y + b, 0.5 * (abs(a) + abs(b))) for a in (-20, -10, -5, 0, 5, 10, 20) for b in (-20, -10, -5, 0, 5, 10, 20) if (a == 0) != (b == 0)]
        if len(it[i].angles) > 1:
            d2 = 180 if int(round(dd)) % 360 == 0 else 0; w = poly(it[i].piece["vertices"], d2, 0, 0).bounds; V.append((d2, cx - (w[0] + w[2]) / 2, cy - (w[1] + w[3]) / 2, 10.))
        for d_, x_, y_, c in V:
            q = poly(it[i].piece["vertices"], d_, x_, y_); b = q.bounds
            if b[0] < 0 or b[2] > Lc or b[1] < 0 or b[3] > W: continue
            if any(LP[k].intersection(q).area > thr for k in tree.query(q) if k not in mv): continue
            out.append(((i, d_, x_, y_, g), c))
    return mv, out


def split(it):
    A = [area([list(p) for p in t.piece["vertices"]]) for t in it]; return [a < SMALL * max(A) for a in A]


def compress_large(o, it, small, L, placed, d, T, seed):
    """small pieces out, large ones to L*(1-d) (engine warm start). Returns (cloth length, placed of the large pieces in the indices of `it`) or None."""
    keep = [i for i, s in enumerate(small) if not s]; mp = {i: k for k, i in enumerate(keep)}; sub = [it[i] for i in keep]
    pl = [(mp[int(i)], dd, x, y) for i, dd, x, y in placed if int(i) in mp]; tg = L * (1 - d / 100)
    for g in (1.0, 1.02, 1.05, 1.1):
        r = MarkerRun(o, sub, T, seed, 1, .2, {"strip_width": tg * g, "items": clamp(sub, pl, o.W, sx=(1 - d / 100) * g, L=tg * g)}).run()
        if r: return r[0], [(keep[int(i)], dd, x, y) for i, dd, x, y in r[1]]
    return None


def fill_places(o, it, small, Lc, large_pl, seed, per=4, tlim=None, d=None, move=0):
    """-> (placed list for all copies, info). Chosen places for as many small copies as the program can, the rest where they overlap least."""
    rng = np.random.default_rng(seed); Nx, Ny = int(Lc // R), int(o.W // R); s_ = [i for i, s in enumerate(small) if s]
    mv, LC = moves(it, large_pl, Lc, o.W, move) if move else ([], [])
    LP = [poly(it[int(i)].piece["vertices"], dd, x, y) for j, (i, dd, x, y) in enumerate(large_pl) if j not in mv]; B = blocked(LP, Nx, Ny)
    M = {(t, deg): mask(it[t].piece["vertices"], deg) for t in s_ for deg in (0, 180)}
    kinds = [(t, deg, *M[t, deg]) for t in s_ for deg in (0, 180)]; t0 = time.time(); cand = candidates(B, kinds, rng)
    if move: cand = list(dict.fromkeys(cand + candidates(blocked([poly(it[int(i)].piece["vertices"], dd, x, y) for i, dd, x, y in large_pl], Nx, Ny), kinds, rng)))   # also the places that are free while every large piece stays
    demand = {t: len(it[t].slots) for t in s_}; tc = time.time() - t0; t0 = time.time()
    if move:
        cand2 = [(t, d_, x, y, None) for t, d_, x, y in cand] + [c for c, _ in LC]; sel, info = choose2(it, cand2, demand, len(mv), [0.] * len(cand) + [k for _, k in LC], tlim or TL); cand = cand2; info["moved"] = sum(1 for i in sel if cand2[i][4] is not None and cand2[i][1:4] != tuple(large_pl[mv[cand2[i][4]]][1:]))
        newL = [cand2[i] for i in sel if cand2[i][4] is not None]; large_pl = [lp for j, lp in enumerate(large_pl) if j not in mv] + [(c[0], c[1], c[2], c[3]) for c in newL]; sel = [i for i in sel if cand2[i][4] is None]; cand = [c[:4] for c in cand2]
        LP = LP + [poly(it[c[0]].piece["vertices"], c[1], c[2], c[3]) for c in newL]; B = blocked(LP, Nx, Ny)
    else: sel, info = choose(it, cand, demand, tlim or TL)
    info["t_milp"] = round(time.time() - t0, 1); info["t_cand"] = round(tc, 1)
    out = [cand[i] for i in sel]; cnt = {t: 0 for t in s_}
    for t, *_ in out: cnt[t] += 1
    tot = sum(demand.values()); ar = {t: area([list(p) for p in it[t].piece["vertices"]]) for t in s_}
    info.update(small=tot, placed=len(out), share=len(out) / max(1, tot), area_share=sum(ar[t] for t, *_ in out) / max(1e-9, sum(ar[t] * demand[t] for t in s_)))
    B2 = np.maximum(B, blocked([poly(it[t].piece["vertices"], d_, x, y) for t, d_, x, y in out], Nx, Ny))
    for t in sorted(s_, key=lambda t: -ar[t]):                                   # the rest: where the overlap is least
        for _ in range(demand[t] - cnt[t]):
            best = None
            for deg in (0, 180):
                O = overlap(B2, M[t, deg][0])
                if O is None: continue
                k = np.argmin(O + rng.random(O.shape) * 1e-3); gy, gx = np.unravel_index(k, O.shape)
                if best is None or O[gy, gx] < best[0]: best = (O[gy, gx], deg, gx * R - M[t, deg][1], gy * R - M[t, deg][2])
            if best is None: best = (0, 0, 0., 0.)
            out.append((t, best[1], best[2], best[3])); B2 = np.maximum(B2, blocked([poly(it[t].piece["vertices"], best[1], best[2], best[3])], Nx, Ny))
    return [(int(i), float(dd), x, y) for i, dd, x, y in large_pl] + [(t, float(dd), x, y) for t, dd, x, y in out], info


def one_step0(a):
    name, o, n, rec, ds, seed, per, pl = a; it = build_items(o, dict(zip(o.sizes, n)), "free"); small = split(it); res = []
    L = rec
    for d in ds:
        t0 = time.time(); c = compress_large(o, it, small, L, pl, d, 8, seed + 1)
        if not c: res.append(dict(d=d, ok=False)); continue
        Lt, lp = c; Lc = max(Lt, L * (1 - d / 100)); tt = time.time() - t0; _, info = fill_places(o, it, small, Lc, lp, seed + 2, per)
        res.append(dict(d=d, ok=True, L=L, large_len=Lt, reached=Lt <= L * (1 - d / 100) + 1e-6, t_large=round(tt, 1), **info))
    return dict(dataset=name, n=n, L=L, rec=rec, small_share_area=float(sum(area([list(p) for p in t.piece["vertices"]]) * len(t.slots) for t, s in zip(it, small) if s) / sum(area([list(p) for p in t.piece["vertices"]]) * len(t.slots) for t in it)), res=res)


def fill_arm(o, n, it, small, start, d, T, seed, per=4, move=0):
    t0 = time.time(); L, pl = start; c = compress_large(o, it, small, L, pl, d, 10, seed + 1)
    if not c: return None, dict(fail="large")
    Lt, lp = c; Lc = max(Lt, L * (1 - d / 100)); P, info = fill_places(o, it, small, Lc, lp, seed + 2, per, move=move); info["large_len"] = Lt; info["t_pre"] = round(time.time() - t0, 1)
    r = usual(o, n, max(5., T - (time.time() - t0)), seed + 3, (Lc, clamp(it, P, o.W, L=Lc)), .2); return r, info


def one_run(a):
    name, o, n, rec, ds, T, seed, per = a; it = build_items(o, dict(zip(o.sizes, n)), "free"); small = split(it); t0 = time.time(); s60 = usual(o, n, 60, seed); out = []
    deps = os.environ.get("F54_DEPTHS", "60,240").split(","); s240 = (usual(o, n, 180, seed + 1, s60, .2) or s60) if "240" in deps else None
    for depth, st in (("60", s60), ("240", s240)):
        if depth not in deps: continue
        arms = {}; tm = {}; info = {}
        t0 = time.time(); r = usual(o, n, T, seed + 7, st, .2) or st; tm["cont"] = time.time() - t0; arms["cont"] = r
        for d in ds:
            for mvk in ([0, MOVE] if MOVE else [0]):
                nm = f"fill{d}" + (f"mv{mvk}" if mvk else ""); t0 = time.time(); r, inf = fill_arm(o, n, it, small, st, d, T, seed + 11, per, mvk); tm[nm] = time.time() - t0; info[nm] = inf; arms[nm] = r or st
        A = {}
        for k, r in arms.items(): L, ok = check(o, n, r); A[k] = dict(L=L, ok=bool(ok))
        out.append(dict(dataset=name, n=n, depth=depth, seed=seed, T=T, record=rec, start=st[0], arms=A, info=info, secs={k: round(v, 1) for k, v in tm.items()}))
    return out


def report(f):
    Rr = [json.loads(l) for l in open(f)]; rng = np.random.default_rng(0)
    print("markers", len(Rr), "invalid", sum(not a["ok"] for r in Rr for a in r["arms"].values()))
    for depth in ("60", "240"):
        for arm in sorted({k for r in Rr for k in r["arms"] if k != "cont"}):
            D = {}
            for r in Rr:
                if r["depth"] == depth and arm in r["arms"]: D.setdefault(r["dataset"], []).append(100 * (r["arms"]["cont"]["L"] / r["arms"][arm]["L"] - 1) if r["arms"][arm]["ok"] else 0.)
            if not D: continue
            v = np.array([np.mean(x) for x in D.values()]); s = [x for q in D.values() for x in q]; q = np.percentile(rng.choice(v, (9999, len(v))).mean(1), (2.5, 97.5))
            print(f"depth {depth} {arm} against cont: density {v.mean():+.2f} % [{q[0]:+.2f}, {q[1]:+.2f}], wins {sum(x > 0 for x in s)}/{len(s)}", {k: round(float(np.mean(x)), 2) for k, x in D.items()})
    print("secs", {k: round(float(np.mean([r["secs"][k] for r in Rr])), 1) for k in Rr[0]["secs"]})


if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2]); sys.exit()
    mode, out, mins, seed = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); opt = dict(zip(sys.argv[5::2], sys.argv[6::2])); T = float(opt.get("--secs", 120)); end = time.time() + 60 * mins; J = []
    ds = [float(x) for x in opt.get("--ds", "0.5,1,2" if mode == "step0" else "1").split(",")]; per = int(opt.get("--per", 3 if mode == "run" else 2)); root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in opt.get("--orders", WEAK).split(","):
        raw, o = load(name)
        rec = os.path.join(root, "results/records", name + ".json.gz")
        fr = frame(o, json.loads(gzip.open(rec).read())); J.append([(name, o, n, c["L"], c["placed"]) for n, c in sorted(fr.items(), key=lambda t: -t[1]["L"] * t[1]["v"]) if 4 <= sum(n) <= 10][:per])
    SD = [int(x) for x in opt["--seeds"].split(",")] if "--seeds" in opt else None
    jobs = [(j[k], sd) for sd in (SD or [None]) for k in range(per) for j in J if k < len(j)]
    def work(t):
        k, ((name, o, n, L, PL), sd) = t; sd = seed if sd is None else sd
        if time.time() + ((5.1 if MOVE else 4.1) * T if mode == "run" else 120) > end: return
        try:
            if mode == "step0": r = [one_step0((name, o, n, L, ds, sd * 1000 + 10 * k, 4, PL))]
            else: r = one_run((name, o, n, L, ds, T, sd * 1000 + 10 * k, 4))
        except Exception as e:
            import traceback; traceback.print_exc(); print("error", name, n, repr(e), flush=True); return
        open(out, "a").write("".join(json.dumps(x, default=float) + "\n" for x in r)); print(name, n, [x.get("arms") and {a: round(v["L"]) for a, v in x["arms"].items()} or x["res"] for x in r], flush=True)
    with ThreadPoolExecutor(int(opt.get("--cores", 1))) as ex: list(ex.map(work, enumerate(jobs)))
