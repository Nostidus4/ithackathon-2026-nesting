"""F15 (#71) "Bay San": parallel tempering (replica exchange) on ONE garment marker, 8 cores, built on the moves of f12_escape.py (F12 be5513a).

  python experiments/f15_pack.py toy                                   # exchange logic on a rugged toy landscape (no engine)
  python experiments/f15_pack.py run OUT.jsonl --mixes 228,Z80252 --seeds 0,1 --T0 24 --S 90 --R 6 [--smoke]
  python experiments/f15_pack.py analyze OUT.jsonl [OUT2.jsonl ...]

Pack: 8 replicas (slot 0 = coldest, t = 0; slots 1..7 geometric between tmin and tmax, t = allowed relative length increase). One synchronous round
= every replica makes ONE attempt (a move + engine repair of R seconds, or plain continued compression), accepts by Metropolis at its t
(rel = (L_new-L)/L, accept if rel<0 or rand < exp(-rel/t)); then neighbouring slots (alternating pairs) swap whole layouts with probability
min(1, exp((1/t_i - 1/t_j)(E_i - E_j))), E = L/L_ref - 1. No cutting and joining. The best valid layout is always kept. Cost = wall x 8.
Arms per unit (equal wall S on 8 cores after a shared pool of 8 fresh runs of T0 s; the pool is common to all arms):
  a  8 independent continuations from the pool's best             b  8 independent perturb-and-repair runs (f12 escape, no exchange)
  c  ONE continuation with 8 engine workers (same S wall)         d1 pack from the pool's best (8 equal starts)      d2 pack from the 8 pool layouts
Each arm result gets the LP shift (server/polish.slp) and the independent validator (server/validate.py).
"""
import sys, json, math, os, time, random, argparse, threading
sys.path.insert(0, '.'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

# ------------------------------------------------------------------ pure exchange logic (no engine)
def ladder(n=8, tmin=2e-4, tmax=5e-3):
    """slot 0 is the coldest (t = 0); slots 1..n-1 geometric from tmin to tmax"""
    return [0.0] + [tmin * (tmax / tmin) ** (i / (n - 2)) for i in range(n - 1)]


def swap_prob(ti, tj, Ei, Ej):
    """i is the colder slot. Metropolis for exchanging layouts: min(1, exp((1/ti - 1/tj)(Ei - Ej))); t = 0 is treated as 1e-6"""
    bi = 1.0 / max(ti, 1e-6); bj = 1.0 / max(tj, 1e-6); a = (bi - bj) * (Ei - Ej)
    return 1.0 if a >= 0 else math.exp(a)


def adapt_ladder(ts, rates, target=.3, gain=.6):
    """move the hot slots 1..n-1 so that pair swap rates approach `target`; ends (t_1 and t_max) stay fixed. rates[i] = rate of pair (i, i+1)"""
    n = len(ts); lg = [math.log(ts[i + 1] / ts[i]) for i in range(1, n - 1)]       # log gaps between slots 1..n-1
    new = [g * math.exp(gain * (rates[i + 1] - target)) if rates[i + 1] is not None else g for i, g in enumerate(lg)]
    s = sum(lg) / sum(new); new = [g * s for g in new]
    out = [ts[0], ts[1]]
    for g in new: out.append(out[-1] * math.exp(g))
    return out


class Trips:
    """round trips: a layout token seen at the hot end and later at the cold end counts one hot->cold trip"""
    def __init__(self, n, tokens):
        self.n = n; self.last = {}; self.trips = 0
        for s, tk in enumerate(tokens): self.see(s, tk)

    def see(self, slot, tk):
        if slot == self.n - 1: self.last[tk] = "hot"
        elif slot == 0:
            if self.last.get(tk) == "hot": self.trips += 1
            self.last[tk] = "cold"


def exchange(states, ts, rnd, rnd_no, stats, trips):
    """states: list of dicts with 'L', 'tok' (+ layout payload). Swap alternating neighbour pairs. Returns {slot: partner slot}"""
    Lref = min(s["L"] for s in states); n = len(states); partner = {}
    for i in range(rnd_no % 2, n - 1, 2):
        j = i + 1; Ei = states[i]["L"] / Lref - 1; Ej = states[j]["L"] / Lref - 1; p = swap_prob(ts[i], ts[j], Ei, Ej)
        stats[i][0] += 1
        if rnd.random() < p:
            states[i], states[j] = states[j], states[i]; stats[i][1] += 1; partner[i] = j; partner[j] = i
            trips.see(i, states[i]["tok"]); trips.see(j, states[j]["tok"])
    return partner


# ------------------------------------------------------------------ toy landscape: rugged 1-D, many local minima
def toy_landscape(N, seed):
    r = np.random.RandomState(seed); x = np.arange(N) / N
    e = sum(a * np.sin(2 * np.pi * f * x + p) for a, f, p in [(1.0, 1, r.rand() * 6), (.6, 7, r.rand() * 6), (.5, 23, r.rand() * 6), (.4, 61, r.rand() * 6)])
    return e + .15 * r.randn(N)


def toy_pt(E, ts, steps, reps, seed, swap=True, step=3, every=10):
    """vectorised over `reps` independent experiments. ts: temperatures of the replicas (ascending). If swap=False they are independent chains.
    Returns (best energy per rep, final states, histogram counts per slot, swap rate per pair)."""
    r = np.random.RandomState(seed); N = len(E); n = len(ts); ts = np.array(ts, float)
    x = r.randint(N, size=(reps, n)); best = E[x].min(1); hist = np.zeros((n, N)); att = np.zeros(n - 1); acc = np.zeros(n - 1)
    for s in range(steps):
        y = (x + r.randint(-step, step + 1, size=x.shape)) % N; d = E[y] - E[x]
        ok = (d <= 0) | (r.rand(*x.shape) < np.exp(-np.maximum(d, 0) / np.maximum(ts, 1e-12)))
        x = np.where(ok, y, x); best = np.minimum(best, E[x].min(1))
        if s > steps // 5:
            for k in range(n): np.add.at(hist[k], x[:, k], 1)
        if swap and s % every == 0:
            for i in range((s // every) % 2, n - 1, 2):
                a = (1 / max(ts[i], 1e-6) - 1 / ts[i + 1]) * (E[x[:, i]] - E[x[:, i + 1]]); p = np.where(a >= 0, 1.0, np.exp(np.minimum(a, 0)))
                sw = r.rand(reps) < p; att[i] += reps; acc[i] += sw.sum()
                xi = x[:, i].copy(); x[sw, i] = x[sw, i + 1]; x[sw, i + 1] = xi[sw]
    return best, x, hist, acc / np.maximum(att, 1)


def toy_sa(E, ts_hot, steps, reps, seed, n=8, step=3):
    """n independent annealing chains, geometric cooling from ts_hot[-1] to ts_hot[0]"""
    r = np.random.RandomState(seed); N = len(E); x = r.randint(N, size=(reps, n)); best = E[x].min(1)
    for s in range(steps):
        t = ts_hot[-1] * (ts_hot[0] / ts_hot[-1]) ** (s / steps)
        y = (x + r.randint(-step, step + 1, size=x.shape)) % N; d = E[y] - E[x]
        ok = (d <= 0) | (r.rand(*x.shape) < np.exp(-np.maximum(d, 0) / t)); x = np.where(ok, y, x); best = np.minimum(best, E[x].min(1))
    return best


def spin_glass(n, deg, seed):
    r = np.random.RandomState(seed); J = np.zeros((n, n))
    for i in range(n):
        for j in r.choice(n, deg, replace=False):
            if j != i: J[i, j] = J[j, i] = r.randn()
    return J


def sg_run(J, ts, sweeps, reps, seed, mode, every=1):
    """spin glass, single-spin Metropolis sweeps. mode: 'pt' (exchange), 'noex' (same temps, independent), 'sa' (independent, cooling min(ts)..max(ts)->min).
    Returns best energy per rep and swap rates."""
    r = np.random.RandomState(seed); n = len(J); m = len(ts); s = r.choice([-1, 1], size=(reps, m, n)).astype(float)
    En = lambda s: -0.5 * np.einsum('rmi,ij,rmj->rm', s, J, s); best = En(s).min(1); T = np.array(ts, float)[None, :, None]
    E = En(s); att = np.zeros(m - 1); acc = np.zeros(m - 1)
    for sw in range(sweeps):
        if mode == 'sa': T = (max(ts) * (min(ts) / max(ts)) ** (sw / sweeps)) * np.ones((1, m, 1))
        for i in r.permutation(n):
            h = s @ J[:, i]; d = 2 * s[:, :, i] * h; ok = (d <= 0) | (r.rand(reps, m) < np.exp(-np.maximum(d, 0) / T[:, :, 0])); s[:, :, i] = np.where(ok, -s[:, :, i], s[:, :, i])
        E = En(s); best = np.minimum(best, E.min(1))
        if mode == 'pt' and sw % every == 0:
            for i in range((sw // every) % 2, m - 1, 2):
                a = (1 / ts[i] - 1 / ts[i + 1]) * (E[:, i] - E[:, i + 1]); p = np.where(a >= 0, 1.0, np.exp(np.minimum(a, 0))); w = r.rand(reps) < p
                att[i] += reps; acc[i] += w.sum(); tmp = s[w, i].copy(); s[w, i] = s[w, i + 1]; s[w, i + 1] = tmp; E[w, i], E[w, i + 1] = E[w, i + 1].copy(), E[w, i].copy()
    return best, acc / np.maximum(att, 1)


def toy():
    # 1. sampling correctness on a small ring: every slot must match its exact Boltzmann distribution
    E = toy_landscape(40, 1); ts = [.12, .2, .33, .55, .9, 1.4]; rep = 400; steps = 3000
    b, x, h, sr = toy_pt(E, ts, steps, rep, 5, True, step=2, every=5); _, _, h0, _ = toy_pt(E, ts, steps, rep, 5, False, step=2)
    print("sampling check, ring of 40 states, 400 chains, temps", ts)
    for k, t in enumerate(ts):
        pi = np.exp(-(E - E.min()) / t); pi /= pi.sum(); tv = .5 * np.abs(h[k] / h[k].sum() - pi).sum(); tv0 = .5 * np.abs(h0[k] / h0[k].sum() - pi).sum()
        print(f"  t={t:.2f}  TV(exchange) {tv:.4f}   TV(no exchange) {tv0:.4f}")
    print("  swap rates", np.round(sr, 2))
    # 2. optimisation: equal evaluations (8 replicas x steps), 200 repetitions
    N = 3000; E = toy_landscape(N, 3); g = E.min(); steps = 6000; reps = 200; ts = [.02, .06, .12, .2, .3, .45, .7, 1.0]
    rows = []
    bp, _, _, sr = toy_pt(E, ts, steps, reps, 11, True, step=4, every=10); rows.append(("parallel tempering (exchange)", bp))
    bn, _, _, _ = toy_pt(E, ts, steps, reps, 12, False, step=4); rows.append(("same 8 temperatures, no exchange", bn))
    ba = toy_sa(E, [ts[0], ts[-1]], steps, reps, 13, 8, 4); rows.append(("8 independent annealings", ba))
    bc = toy_sa(E, [.02, .02001], steps, reps, 14, 8, 4); rows.append(("8 cold chains (t=.02, like greedy)", bc))
    print(f"\nrugged landscape of {N} states, global min {g:.3f}, 8 replicas x {steps} steps each, {reps} repetitions; swap rates {np.round(sr, 2)}")
    for nm, b in rows: print(f"  {nm:38s} mean best-found gap {np.mean(b - g):.4f}   reaches global min in {np.mean(b <= g + 1e-9) * 100:.0f}% of runs")
    return rows


# ------------------------------------------------------------------ marker pack
def run_pack(fe, o, starts, S, R, seed, ts, free_mode, mode_log=None, attempt_cap=None, adapt=True, target=.3):
    """starts: list of 8 (pp, P, L). Returns dict(best=(L,P,pp), stats...). fe = the f12_escape module."""
    n = len(starts); rnd = [random.Random(seed * 100 + i) for i in range(n)]; srnd = random.Random(seed * 100 + 99)
    states = [{"pp": pp, "P": P, "L": L, "tok": k} for k, (pp, P, L) in enumerate(starts)]
    stats = [[0, 0] for _ in range(n - 1)]; trips = Trips(n, [s["tok"] for s in states]); ts = list(ts)
    best = min(((s["L"], s["P"], s["pp"]) for s in states), key=lambda z: z[0]); Lref = best[0]
    t0 = time.time(); rn = 0; lock = threading.Lock(); acc_slot = [0] * n; try_slot = [0] * n; win = [[0, 0] for _ in range(n - 1)]
    moves_avail = [m for m in fe.MOVES if free_mode or m != "turn"]

    def attempt(i, rn):
        st = states[i]; pp, Pc, Lc = st["pp"], st["P"], st["L"]; t = ts[i]; rd = rnd[i]; frac = i / (n - 1)
        p_plain = .85 * (1 - frac); moves = moves_avail if frac > .35 else [m for m in moves_avail if m in ("window", "swap")]
        move = "plain" if rd.random() < p_plain else rd.choice(moves); free = ()
        if move == "plain": Pn, pinned = Pc, []
        else:
            res = fe.mv_window(o, pp, Pc, rd) if False else (mv_window(fe, o, pp, Pc, rd, .06 + .12 * frac) if move == "window" else fe.MV[move](o, pp, Pc, rd))
            if res is None: move = "plain"; Pn, pinned = Pc, []
            else: Pn, free, _ = res; pinned = [k for k in range(len(Pn)) if k not in free]
        Ws = Lc * (1 + 3 * t + .0005) + .05; ts0 = time.time()
        out = fe.engine(o, pp, R, seed * 100000 + rn * 16 + i, {"strip_width": Ws, "items": [tuple(x) for x in fe.norm(pp, Pn)]}, .3, pinned)
        v = fe.accept_layout(o, pp, out); acc = False; Ln = v[0] if v else None
        if v:
            rel = (Ln - Lc) / Lc
            if rel < -1e-9 or (t > 1e-9 and rd.random() < math.exp(-rel / t)): acc = True
        return {"slot": i, "move": move, "free": len(free), "L_try": Ln, "acc": acc, "v": v if acc else None, "secs": time.time() - ts0}

    while time.time() - t0 + R * .9 <= S:
        rn += 1; res = [None] * n; th = []
        def w(i): res[i] = attempt(i, rn)
        for i in range(n): th.append(threading.Thread(target=w, args=(i,))); th[-1].start()
        for x in th: x.join()
        for r in res:
            i = r["slot"]; try_slot[i] += 1
            if r["acc"]:
                acc_slot[i] += 1; states[i]["L"], states[i]["P"] = r["v"]
                if r["v"][0] < best[0] - 1e-6: best = (r["v"][0], r["v"][1], states[i]["pp"])
        pre = [dict(s) for s in states]; partner = exchange(states, ts, srnd, rn, stats, trips)
        for i in range(n - 1):
            if i % 2 == rn % 2: win[i][0] += 1; win[i][1] += int(i in partner and partner[i] == i + 1)
        if mode_log:
            for r in res:
                i = r["slot"]; mode_log({"round": rn, "t_wall": round(time.time() - t0, 1), "slot": i, "temp": ts[i], "token": pre[i]["tok"], "L": pre[i]["L"], "move": r["move"],
                                          "free": r["free"], "L_try": r["L_try"], "accepted": r["acc"], "swapped_with": partner.get(i), "seconds": round(r["secs"], 2), "best": best[0]})
        if adapt and rn % 4 == 0 and rn >= 4:
            rates = [None] + [w_[1] / w_[0] if w_[0] >= 2 else None for w_ in win[1:]] + [None]
            if all(x is not None for x in rates[1:n - 1]): ts = adapt_ladder(ts, rates[:n - 1], target); win = [[0, 0] for _ in range(n - 1)]
    rates = [s[1] / max(s[0], 1) for s in stats]
    return {"best": best, "rounds": rn, "wall": time.time() - t0, "swap_rate": rates, "swap_att": [s[0] for s in stats], "trips": trips.trips, "ladder": ts,
            "acc_rate": [a / max(b, 1) for a, b in zip(acc_slot, try_slot)]}


def mv_window(fe, o, pp, P, rnd, wf):
    """f12's window ruin-and-recreate with window width fraction wf (f12 uses .12): the move strength knob"""
    from server.polish import _polys, _length
    from server.core import rot
    po = _polys(pp, P); L = _length(po); W = o.W; cx = np.array([p.centroid.x for p in po]); ar = np.array([p.area for p in po])
    w = wf * L * rnd.uniform(.7, 1.3); nb = max(2, int(L // w)); bw = L / nb; b = np.minimum((cx // bw).astype(int), nb - 1)
    fill = np.array([ar[b == j].sum() for j in range(nb)]) / (bw * W)
    j = rnd.choice(list(np.argsort(fill + np.array([rnd.random() * .02 for _ in range(nb)]))[:3])); a0, b0 = j * bw, (j + 1) * bw
    delta = .4 * (1 - fill[j]) * bw; mv = [k for k in range(len(P)) if a0 <= cx[k] < b0]; out = list(P)
    for k in range(len(P)):
        if cx[k] >= b0: _, r, tx, ty = P[k]; out[k] = (k, r, tx - delta, ty)
    for k in mv:
        it = pp[k]; deg = P[k][1]
        if len(it.angles) > 1 and rnd.random() < .5: deg = (deg + 180) % 360
        v = rot(it.piece["vertices"], int(deg)); pw = max(x for x, _ in v) - min(x for x, _ in v); ph = max(y for _, y in v) - min(y for _, y in v)
        xm = a0 + rnd.random() * max(0.0, (b0 - delta) - a0 - pw); ym = rnd.random() * max(0.0, W - ph)
        out[k] = fe.place_xmin(pp, k, deg, xm, ym)
    return out, set(mv), {"pos": (a0 + b0) / 2 / L, "width": bw / L}


# ------------------------------------------------------------------ one unit: pool + 5 arms
def par(fn, n):
    res = [None] * n; th = []
    def w(i): res[i] = fn(i)
    for i in range(n): th.append(threading.Thread(target=w, args=(i,))); th[-1].start()
    for t in th: t.join()
    return res


def unit(a, fe, nm, k, seed, raw, mode):
    from server.core import Order, build_items, to_placements
    from server.polish import _polys, _check, _length, slp
    from server.validate import validate
    SAFE = fe.SAFE; o = Order.parse(raw, nm); n = fe.mix_for(o, k); items = build_items(o, dict(zip(o.sizes, n)), mode); free = mode == "free"
    rec = {"mix": nm, "k": k, "n": n, "seed": seed, "T0": a.T0, "S": a.S, "R": a.R, "tmin": a.tmin, "tmax": a.tmax, "machine": os.uname().nodename}; CORES = a.cores
    t0 = time.time()
    def fresh(j):
        r = fe.engine(o, items, a.T0, 7000 + seed * 10 + j, None, .5)
        if not r: return None
        pp, P = fe.per_piece(items, r[1]); P = fe.norm(pp, P); return (pp, P, _length(_polys(pp, P)))
    pool = [x for x in par(fresh, CORES) if x]
    if not pool: return None
    pool.sort(key=lambda z: z[2]); pp0, P0, L0 = pool[0]; rec["pool"] = [p[2] for p in pool]; rec["L0"] = L0; rec["pool_wall"] = time.time() - t0
    W = {"strip_width": L0 + .05, "items": [tuple(x) for x in P0]}; out = {}; wall = {}
    def best_of(cands, base=(L0, P0)):
        b = base
        for v in cands:
            if v and v[0] < b[0]: b = v
        return b
    # a: independent continuations
    t = time.time(); r = par(lambda j: fe.accept_layout(o, pp0, fe.engine(o, pp0, a.S, 8000 + seed * 10 + j, W, .4)), CORES); out["a"] = (best_of(r), pp0); wall["a"] = time.time() - t
    # b: independent perturb-and-repair (f12 escape, annealing, no exchange)
    t = time.time(); r = par(lambda j: fe.escape(o, pp0, P0, L0, a.S, 10, seed * 10 + j + 1, a.t0, 4, free, None, "alns")[0], CORES); out["b"] = (best_of(r), pp0); wall["b"] = time.time() - t
    # c: one continuation with all cores as engine workers
    t = time.time(); rr = fe.engine(o, pp0, a.S, 9000 + seed, W, .4) if False else None
    from server.core import MarkerRun
    mr = MarkerRun(o, pp0, a.S, 9000 + seed, CORES, .4, W, ()); kt = threading.Timer(a.S + 15, mr.stop); kt.start()
    try: rr = mr.run()
    finally: kt.cancel()
    out["c"] = (best_of([fe.accept_layout(o, pp0, rr)]), pp0); wall["c"] = time.time() - t
    # d1 / d2: the pack
    ts = ladder(CORES, a.tmin, a.tmax); logf = a.rounds_log
    def mklog(tag):
        def f(d):
            if logf:
                with open(logf, "a") as fh: fh.write(json.dumps({"mix": nm, "seed": seed, "arm": tag, **d}) + "\n")
        return f
    for tag, starts in (("d1", [(pp0, P0, L0)] * CORES), ("d2", pool + [pool[0]] * (CORES - len(pool)))):
        t = time.time(); pk = run_pack(fe, o, [(s[0], s[1], s[2]) for s in starts], a.S, a.R, seed, ts, free, mklog(tag), adapt=not a.no_adapt)
        Lb, Pb, ppb = pk["best"]; out[tag] = ((Lb, Pb), ppb); wall[tag] = time.time() - t
        rec[tag + "_swap_rate"] = pk["swap_rate"]; rec[tag + "_swap_att"] = pk["swap_att"]; rec[tag + "_trips"] = pk["trips"]; rec[tag + "_rounds"] = pk["rounds"]
        rec[tag + "_ladder"] = pk["ladder"]; rec[tag + "_acc_rate"] = pk["acc_rate"]
    for tag, ((L, P), pp) in out.items():
        rec[tag] = L; rec[tag + "_wall"] = wall[tag]; P2, L2, _ = slp(pp, P, o.W, seconds=a.slp); po = _polys(pp, P2); ov, ot = _check(po, o.W); ok = ov <= SAFE and ot <= SAFE
        rec[tag + "_slp"] = _length(po) if ok else L; PP = P2 if ok else P
        r = dict(raw); r["order"] = {s: int(c) for s, c in zip(o.sizes, n) if c}
        rec[tag + "_valid"] = bool(validate(r, {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": to_placements(pp, PP, 1)}, mode, {})["ok"])
    rec["wall_s"] = time.time() - t0
    return rec


def run(a):
    import f12_escape as fe
    if a.smoke: a.T0, a.S, a.R, a.slp = 3, 12, 2, 2
    names = a.mixes.split(","); ks = [int(x) for x in a.ks.split(",")]; seeds = [int(x) for x in a.seeds.split(",")]; done = set()
    if os.path.exists(a.out):
        for l in open(a.out): d = json.loads(l); done.add((d["mix"], d["seed"]))
    for sd in seeds:
        for i, nm in enumerate(names):
            if (nm, sd) in done: continue
            raw = json.load(open(f"data/{nm}.json")); rec = unit(a, fe, nm, ks[i % len(ks)], sd, raw, a.mode)
            print(json.dumps({x: y for x, y in rec.items() if x in ("mix", "seed", "k", "L0", "a_slp", "b_slp", "c_slp", "d1_slp", "d2_slp", "wall_s", "d1_trips", "d2_trips")}) if rec else f"{nm} {sd} failed", flush=True)
            if rec:
                with open(a.out, "a") as fh: fh.write(json.dumps(rec) + "\n")


def analyze(files, ref=("a", "b", "c")):
    rows = [json.loads(l) for f in files for l in open(f)]
    for d in rows: d["ctrl"] = min(d[x + "_slp"] for x in ref)
    print(f"{len(rows)} units; validity: " + ", ".join(f"{x}={sum(d[x + '_valid'] for d in rows)}/{len(rows)}" for x in ("a", "b", "c", "d1", "d2")))
    print("mean length after LP shift (mm, per unit mean):", {x: round(float(np.mean([d[x + '_slp'] for d in rows])), 1) for x in ("a", "b", "c", "d1", "d2")})
    rng = np.random.RandomState(0)
    for arm in ("d1", "d2"):
        for ctrl in list(ref) + ["best"]:
            diff = {}
            for d in rows:                                         # negative = pack shorter = better; averaged over seeds within a marker
                c = d["ctrl"] if ctrl == "best" else d[ctrl + "_slp"]; diff.setdefault(d["mix"], []).append((d[arm + "_slp"] - c) / c * 100)
            m = np.array([np.mean(v) for v in diff.values()]); bs = [rng.choice(m, len(m)).mean() for _ in range(10000)]
            u = np.array([x for v in diff.values() for x in v]); bu = [rng.choice(u, len(u)).mean() for _ in range(10000)]
            print(f"{arm} vs {ctrl:4s}: markers mean {m.mean():+.3f}% CI95 [{np.percentile(bs, 2.5):+.3f}, {np.percentile(bs, 97.5):+.3f}] (n={len(m)}), "
                  f"wins {int((m < -1e-4).sum())} losses {int((m > 1e-4).sum())} | units mean {u.mean():+.3f}% CI [{np.percentile(bu, 2.5):+.3f}, {np.percentile(bu, 97.5):+.3f}] (n={len(u)})")
    best = np.array([(d["d1_slp"] - d["ctrl"]) / d["ctrl"] * 100 for d in rows]); sd = best.std(ddof=1) if len(best) > 1 else float("nan")
    print(f"smallest detectable difference (approx, 1.96*sd/sqrt(n) over units, sd={sd:.3f}): {1.96 * sd / math.sqrt(len(best)):.3f}%")
    for tag in ("d1", "d2"):
        print(tag, "swap rate per pair (mean):", np.round(np.mean([d[tag + "_swap_rate"] for d in rows], 0), 2), "trips (mean)", np.mean([d[tag + "_trips"] for d in rows]),
              "rounds", np.mean([d[tag + "_rounds"] for d in rows]))
    print("wall per arm (s, mean):", {x: round(float(np.mean([d[x + '_wall'] for d in rows])), 1) for x in ("a", "b", "c", "d1", "d2")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("out", nargs="*")
    ap.add_argument("--mixes", default="228,Z80252,44720,232161"); ap.add_argument("--ks", default="6,8,10,12"); ap.add_argument("--seeds", default="0,1")
    ap.add_argument("--T0", type=float, default=24); ap.add_argument("--S", type=float, default=90); ap.add_argument("--R", type=float, default=6); ap.add_argument("--slp", type=float, default=15)
    ap.add_argument("--tmin", type=float, default=2e-4); ap.add_argument("--tmax", type=float, default=5e-3); ap.add_argument("--t0", type=float, default=.0015)
    ap.add_argument("--cores", type=int, default=8); ap.add_argument("--mode", default="free"); ap.add_argument("--rounds-log", dest="rounds_log", default="")
    ap.add_argument("--no-adapt", action="store_true"); ap.add_argument("--smoke", action="store_true"); a = ap.parse_args()
    if a.cmd == "toy": toy()
    elif a.cmd == "run": a.out = a.out[0]; run(a)
    else: analyze(a.out)
