"""F12 (#64): escape local optima by destroying part of a compressed marker, repairing it with the engine and accepting with an
annealing-like rule, against ONE long continuation of the same layout with the same core-seconds.

  python experiments/f12_escape.py OUT.jsonl --mixes 228,Z80252 --seeds 0,1,2 --T0 60 --S 120 --rep 10 [--smoke]

Per unit (mix, seed), every engine call uses one worker (one core):
  start   : fresh run of T0 seconds on the type items, converted to one engine item per piece (so pieces can be pinned)
  B2      : one warm run of S seconds from the start layout            (control)
  ESC     : loop of moves, each repaired by a warm run of `rep` seconds with the untouched pieces pinned; total engine time S
  +slp    : the LP shift of F7 (server/polish.slp) applied to both results
Moves: window (ruin and recreate of the emptiest x-window), swap (two large pieces of different types), turn (half-turn of a block, free
mode), blocks (exchange two adjacent blocks). Move choice is adaptive (success per try). Acceptance: new <= cur, or with probability
exp(-rel/t) where t falls linearly from t0 to 0; the best layout is always kept; restart from the best after `patience` failures.
"""
import sys, json, math, os, time, random, argparse, threading
sys.path.insert(0, '.')
import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon
from concurrent.futures import ThreadPoolExecutor
from server.core import Order, MarkerRun, Item, build_items, to_placements, max_overlap, length, rot
from server.polish import _polys, _check, _length, slp

SAFE = 0.006
MOVES = ["window", "swap", "turn", "blocks"]


def mix_for(o, k):
    S = o.sizes; tot = sum(o.order[s] for s in S); raw = [k * o.order[s] / tot for s in S]
    n = [int(math.floor(v)) for v in raw]
    for i in sorted(range(len(S)), key=lambda i: -(raw[i] - n[i]))[: k - sum(n)]: n[i] += 1
    return tuple(n)


def engine(o, items, secs, seed, warm, ef, pinned=()):
    r = MarkerRun(o, items, secs, seed, 1, ef, warm, pinned)
    kill = threading.Timer(secs + 15, r.stop); kill.start()
    try: res = r.run()
    finally: kill.cancel()
    return res


def per_piece(items, placed):
    cnt = {}; pp = []; P = []
    for i, deg, tx, ty in placed:
        i = int(i); j = cnt.get(i, 0); cnt[i] = j + 1; it = items[i]
        pp.append(Item(it.size, it.piece, it.angles, [it.slots[j]])); P.append((len(P), float(round(deg) % 360), tx, ty))
    return pp, P


def norm(pp, P, dx=.01):
    x0 = min(p.bounds[0] for p in _polys(pp, P))
    return [(int(k), r, tx - x0 + dx, ty) for k, r, tx, ty in P]


def accept_layout(o, pp, res):
    """(L, P) if the engine layout is valid (f64 geometry, overlap <= SAFE, inside the cloth), else None."""
    if not res: return None
    P = norm(pp, sorted([(int(k), r, tx, ty) for k, r, tx, ty in res[1]]))
    po = _polys(pp, P); ov, out = _check(po, o.W)
    return (_length(po), P) if ov <= SAFE and out <= SAFE else None


# ------------------------------------------------------------------ moves
def place_xmin(pp, k, deg, xmin, ymin):
    v = rot(pp[k].piece["vertices"], int(deg) % 360); mx = min(x for x, _ in v); my = min(y for _, y in v)
    return (k, float(deg), xmin - mx, ymin - my)


def with_neighbours(pp, P, moved, W):
    """free set = moved pieces + pieces that intersect them"""
    po = _polys(pp, P); t = STRtree(po); free = set(moved)
    a, b = t.query([po[k] for k in moved], predicate="intersects")
    for u, v in zip(a, b):
        if po[moved[u]].intersection(po[v]).area > 1e-6: free.add(int(v))
    return free


def mv_window(o, pp, P, rnd):
    po = _polys(pp, P); L = _length(po); W = o.W; cx = np.array([p.centroid.x for p in po]); ar = np.array([p.area for p in po])
    w = .12 * L * rnd.uniform(.7, 1.3); nb = max(2, int(L // w)); bw = L / nb; b = np.minimum((cx // bw).astype(int), nb - 1)
    fill = np.array([ar[b == j].sum() for j in range(nb)]) / (bw * W)
    j = rnd.choice(list(np.argsort(fill + np.array([rnd.random() * .02 for _ in range(nb)]))[:3])); a0, b0 = j * bw, (j + 1) * bw
    delta = .4 * (1 - fill[j]) * bw; mv = [k for k in range(len(P)) if a0 <= cx[k] < b0]
    out = list(P)
    for k in range(len(P)):
        if cx[k] >= b0: _, r, tx, ty = P[k]; out[k] = (k, r, tx - delta, ty)
    for k in mv:
        it = pp[k]; deg = P[k][1]
        if len(it.angles) > 1 and rnd.random() < .5: deg = (deg + 180) % 360
        v = rot(it.piece["vertices"], int(deg)); pw = max(x for x, _ in v) - min(x for x, _ in v); ph = max(y for _, y in v) - min(y for _, y in v)
        xm = a0 + rnd.random() * max(0.0, (b0 - delta) - a0 - pw); ym = rnd.random() * max(0.0, W - ph)
        out[k] = place_xmin(pp, k, deg, xm, ym)
    return out, set(mv), {"pos": (a0 + b0) / 2 / L, "width": bw / L}


def mv_swap(o, pp, P, rnd):
    po = _polys(pp, P); ar = np.array([p.area for p in po]); big = [int(k) for k in np.argsort(-ar)[: max(4, int(.35 * len(po)))]]
    for _ in range(50):
        a, b = rnd.sample(big, 2)
        if (pp[a].size, pp[a].piece["id"]) != (pp[b].size, pp[b].piece["id"]): break
    else: return None
    ca, cb = po[a].centroid, po[b].centroid; out = list(P)
    out[a] = (a, P[a][1], P[a][2] + cb.x - ca.x, P[a][3] + cb.y - ca.y); out[b] = (b, P[b][1], P[b][2] + ca.x - cb.x, P[b][3] + ca.y - cb.y)
    return out, with_neighbours(pp, out, [a, b], o.W), {"pos": (ca.x + cb.x) / 2 / _length(po), "width": abs(ca.x - cb.x) / _length(po)}


def block_idx(po, a0, b0): return [k for k, p in enumerate(po) if a0 <= p.centroid.x < b0]


def mv_turn(o, pp, P, rnd):
    po = _polys(pp, P); L = _length(po); w = .25 * L * rnd.uniform(.7, 1.3); a0 = rnd.uniform(0, max(1.0, L - w)); mv = block_idx(po, a0, a0 + w)
    if len(mv) < 2 or any(len(pp[k].angles) < 2 for k in mv): return None
    c = a0 + w / 2; out = list(P)
    for k in mv: _, r, tx, ty = P[k]; out[k] = (k, (r + 180) % 360, 2 * c - tx, o.W - ty)
    return out, with_neighbours(pp, out, mv, o.W), {"pos": c / L, "width": w / L}


def mv_blocks(o, pp, P, rnd):
    po = _polys(pp, P); L = _length(po); w1 = .12 * L * rnd.uniform(.7, 1.3); w2 = .12 * L * rnd.uniform(.7, 1.3); a0 = rnd.uniform(0, max(1.0, L - w1 - w2))
    b1 = block_idx(po, a0, a0 + w1); b2 = block_idx(po, a0 + w1, a0 + w1 + w2)
    if not b1 or not b2: return None
    out = list(P)
    for k in b1: _, r, tx, ty = P[k]; out[k] = (k, r, tx + w2, ty)
    for k in b2: _, r, tx, ty = P[k]; out[k] = (k, r, tx - w1, ty)
    return out, with_neighbours(pp, out, b1 + b2, o.W), {"pos": (a0 + w1) / L, "width": (w1 + w2) / L}


MV = {"window": mv_window, "swap": mv_swap, "turn": mv_turn, "blocks": mv_blocks}


def features(o, pp, P, L):
    """state before an attempt: utilisation, the three largest gaps (position, area share), large piece share"""
    po = _polys(pp, P); ar = np.array([p.area for p in po]); cx = np.array([p.centroid.x for p in po]); nb = 20; bw = L / nb
    b = np.minimum((cx // bw).astype(int), nb - 1); fill = np.array([ar[b == j].sum() for j in range(nb)]) / (bw * o.W)
    gaps = sorted(range(nb), key=lambda j: fill[j])[:3]; thr = np.quantile(ar, .65); big = ar >= thr
    return {"util": float(ar.sum() / (L * o.W)), "gaps": [{"pos": (j + .5) / nb, "area_share": float((1 - fill[j]) * bw * o.W / ar.sum())} for j in gaps],
            "big_share_by_bin": [float(ar[(b == j) & big].sum() / max(ar[b == j].sum(), 1e-9)) for j in gaps]}


def choose(policy, avail, st, tot_tries, rnd, w, eps=.2):
    """returns (move, probability of that choice among avail)"""
    n = len(avail)
    if policy == "uniform": return rnd.choice(avail), 1.0 / n
    if policy.startswith("fixed:"): m = policy[6:]; return m, 1.0
    if policy == "ucb":      # on length gained per core-second; epsilon uniform keeps the probabilities known
        def score(m):
            s = st[m]
            if s["tries"] == 0: return 1e9
            return s["gain_pct"] / max(s["secs"], 1e-9) * 100 + .5 * math.sqrt(math.log(tot_tries + 2) / s["tries"])
        top = max(avail, key=score); m = rnd.choice(avail) if rnd.random() < eps else top
        return m, eps / n + (1 - eps) * (m == top)
    m = rnd.choices(avail, [w[x] + .15 for x in avail])[0]          # alns
    return m, (w[m] + .15) / sum(w[x] + .15 for x in avail)


def escape(o, pp, P0, L0, S, rep, seed, t0=.0015, patience=4, free_mode=True, log=None, policy="alns", attempt_log=None, meta=None):
    rnd = random.Random(seed); cur = (L0, P0); best = (L0, P0); used = 0.0; fails = 0; it = 0
    st = {m: {"tries": 0, "acc": 0, "best": 0, "gain_pct": 0.0, "secs": 0.0, "invalid": 0, "none": 0} for m in MOVES}
    w = {m: 1.0 for m in MOVES}; avail = [m for m in MOVES if free_mode or m != "turn"]
    while used < S - 1e-6:
        r = min(rep, S - used); frac = used / S; t = t0 * (1 - frac)
        m, prob = choose(policy, avail, st, sum(x["tries"] for x in st.values()), rnd, w)
        Lc, Pc = cur; res = MV[m](o, pp, Pc, rnd); it += 1
        if res is None: st[m]["none"] += 1; w[m] *= .9; used += .01; continue
        Pn, free, info = res; pinned = [k for k in range(len(Pn)) if k not in free]
        Ws = Lc * (1 + 3 * t + .0005) + .05; feat = features(o, pp, Pc, Lc) if attempt_log else None
        out = engine(o, pp, r, seed * 1000 + it, {"strip_width": Ws, "items": [tuple(x) for x in norm(pp, Pn)]}, .3, pinned)
        used += r; s = st[m]; s["tries"] += 1; s["secs"] += r
        v = accept_layout(o, pp, out)
        if out and not v: s["invalid"] += 1
        fb = fails; reward = 0.0; acc = False; Ln = v[0] if v else None; Lslp = None
        if v and attempt_log:                                  # outcome after the LP shift (logged only, not used by the search, 3 s cap, not counted in S)
            P2, L2, _ = slp(pp, v[1], o.W, seconds=3.0); po2 = _polys(pp, P2); ov2, ot2 = _check(po2, o.W)
            Lslp = _length(po2) if ov2 <= SAFE and ot2 <= SAFE else Ln
        if v:
            rel = (Ln - Lc) / Lc
            if rel < -1e-9 or (t > 1e-6 and rnd.random() < math.exp(-rel / t)):
                acc = True; s["acc"] += 1; cur = v; reward = .3 if rel < 0 else .05; fails = 0 if rel < -1e-9 else fails + 1
                if Ln < best[0] - 1e-6: s["best"] += 1; s["gain_pct"] += (best[0] - Ln) / L0 * 100; best = v; reward = 1.0
            else: fails += 1
        else: fails += 1
        if attempt_log:
            attempt_log({**(meta or {}), "policy": policy, "it": it, "state": {**feat, "pieces": len(pp), "fails_in_row": fb, "secs_left": S - used + r},
                         "action": {"move": m, "prob": prob, "pos": info["pos"], "width": info["width"], "repair_s": r, "accept_t": t, "free": len(free), "pinned": len(pinned)},
                         "outcome": {"L_before": Lc, "L_after": Ln, "L_after_slp": Lslp, "accepted": acc, "new_best": bool(v and acc and best[0] == Ln), "core_s": r}})
        w[m] = .75 * w[m] + .25 * reward * 3
        if fails >= patience: cur = best; fails = 0
        if log: log(f"   it{it} {m:6s} free {len(free):3d} cur {Lc:.1f} -> {Ln} best {best[0]:.1f}")
    return best, st


# ------------------------------------------------------------------ units
def unit(a, nm, k, seed, raw, mode):
    o = Order.parse(raw, nm); n = mix_for(o, k); items = build_items(o, dict(zip(o.sizes, n)), mode)
    t = time.time(); rec = {"mix": nm, "k": k, "n": n, "seed": seed, "T0": a.T0, "S": a.S, "rep": a.rep}
    r0 = engine(o, items, a.T0, 7000 + seed, None, .5)
    if not r0: return None
    pp0, P0 = per_piece(items, r0[1]); P0 = norm(pp0, P0); L0 = _length(_polys(pp0, P0)); rec["pieces"] = len(pp0); rec["L0"] = L0
    # control
    Lc = {}
    res = engine(o, pp0, a.S, 8000 + seed, {"strip_width": L0 + .05, "items": [tuple(x) for x in P0]}, .4)
    v = accept_layout(o, pp0, res); Lb, Pb = v if v and v[0] < L0 else (L0, P0); rec["B2"] = Lb
    # escape arms
    arms = {}
    for pol in a.arms.split(","):
        meta = {"mix": nm, "seed": seed, "k": k, "arm": pol}
        (Le, Pe), st = escape(o, pp0, P0, L0, a.S, a.rep, seed + 1, a.t0, a.patience, mode == "free", None, pol,
                              (lambda d: alog(d)) if bool(a.attempts) else None, meta)
        arms[pol] = Pe; tag = "ESC_" + pol.replace(":", "_"); rec[tag] = Le; rec[tag + "_moves"] = st
    # LP shift on every result (same seconds), then the independent validator
    allP = {"B2": Pb, **{"ESC_" + p.replace(":", "_"): P for p, P in arms.items()}}; out = {}
    for tag, P in allP.items():
        base = rec[tag]; P2, L2, _ = slp(pp0, P, o.W, seconds=a.slp)
        po = _polys(pp0, P2); ov, ot = _check(po, o.W); ok = ov <= SAFE and ot <= SAFE
        rec[tag + "_slp"] = _length(po) if ok else base; out[tag] = P2 if ok else P; rec[tag + "_slp_ok"] = ok
    from server.validate import validate
    for tag, P in allP.items():
        for sl, PP in ((tag, P), (tag + "_slp", out[tag])):
            r = dict(raw); r["order"] = {s: int(c) for s, c in zip(o.sizes, n) if c}
            rec[sl + "_valid"] = bool(validate(r, {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": to_placements(pp0, PP, 1)}, mode, {})["ok"])
    rec["wall_s"] = time.time() - t
    return rec


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--mixes", default="228,Z80252,44720,232161,282626,54304,9968,IN51")
    ap.add_argument("--ks", default="6,8,10,12,6,8,10,12"); ap.add_argument("--seeds", default="0,1,2"); ap.add_argument("--T0", type=float, default=60)
    ap.add_argument("--S", type=float, default=120); ap.add_argument("--rep", type=float, default=10); ap.add_argument("--slp", type=float, default=15)
    ap.add_argument("--t0", type=float, default=.0015); ap.add_argument("--patience", type=int, default=4); ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--mode", default="free"); ap.add_argument("--arms", default="alns"); ap.add_argument("--attempts", default=""); ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    if a.smoke: a.T0, a.S, a.rep, a.slp = 3, 8, 2, 3
    names = a.mixes.split(","); ks = [int(x) for x in a.ks.split(",")]; seeds = [int(x) for x in a.seeds.split(",")]
    done = set()
    if os.path.exists(a.out):
        for l in open(a.out): d = json.loads(l); done.add((d["mix"], d["seed"]))
    lock = threading.Lock()
    global alog
    def alog(d):
        if a.attempts:
            with lock, open(a.attempts, 'a') as fh: fh.write(json.dumps(d) + '\n')
    def go(job):
        nm, k, sd = job
        if (nm, sd) in done: return
        raw = json.load(open(f"data/{nm}.json")); rec = unit(a, nm, k, sd, raw, a.mode)
        with lock:
            print(json.dumps({x: y for x, y in rec.items() if not x.endswith("moves")}) if rec else f"{nm} {sd} failed", flush=True)
            if rec:
                with open(a.out, "a") as fh: fh.write(json.dumps(rec) + "\n")
    jobs = [(nm, ks[i % len(ks)], sd) for sd in seeds for i, nm in enumerate(names)]
    with ThreadPoolExecutor(a.procs) as ex: list(ex.map(go, jobs))


if __name__ == "__main__":
    main()
