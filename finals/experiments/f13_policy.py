"""F13 (#68): a learned controller for the escape driver of F12 (#64): which jump (move x window size x repair seconds) next.

  python experiments/f13_policy.py OUT.jsonl --mixes 228,Z80252,44720,232161 --seeds 0,1 --T0 60 --S 300 --rep 8 --attempts ATT.jsonl
  python experiments/f13_policy.py --sim            # synthetic check of the Thompson code (no engine)

Ladder per unit (mix, seed), same start layout, same core-seconds S for every arm, one engine core per call:
  B2   one long warm continuation, no jumps
  U0   uniform random action, accept only improvements (t0 = 0)
  UA   uniform random action, annealing acceptance
  FIX  the single fixed action with the best mean reward per core-second in the uniform logs of the OTHER orders
  A    linear Thompson sampling, weak prior, learns online from nothing
  B    the same model, prior = ridge fit on the logs (U0, UA, A) of the OTHER orders (leave one order out)
Phase 1 runs B2, U0, UA, A of every unit; phase 2 builds the leave-one-order-out priors and runs FIX and B. Final: LP shift (polish.slp)
on every result, then server/validate.py on every layout.
Reward of an attempt = 1000 * clip((L_cur - L_new)/L_cur, -0.003, 0.01) / core_seconds (invalid layout counts as -0.003): the relative change
after repair against the CURRENT layout, per core-second. Not only new records, because those are rare (almost all rewards would be 0)."""
import sys, json, math, os, time, random, argparse, threading
sys.path.insert(0, '.')
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import f12_escape as F
from f12_escape import engine, per_piece, norm, accept_layout, features, place_xmin, with_neighbours, block_idx, mix_for, SAFE
from server.core import Order, build_items, to_placements, rot
from server.polish import _polys, _length, _check, slp

# ---------------------------------------------------------------- actions: move x size multiplier x repair multiplier (12 in total)
ACTIONS = ([("window", 1, 1), ("window", 1, .5), ("window", 1, 2), ("window", .5, 1), ("window", 2, 1)] +
           [("blocks", .5, 1), ("blocks", 1, 1), ("blocks", 2, 1)] + [("turn", 1, 1), ("turn", 2, 1)] + [("swap", 1, 1), ("swap", 1, 2)])
NA = len(ACTIONS)
CLIP_LO, CLIP_HI, RSCALE = -.003, .01, 1000.0


def action_vec(act):
    mv, sc, rp = act; s = math.log2(sc) if mv != "swap" else 0.0; r = math.log2(rp)
    return np.array([1, mv == "swap", mv == "blocks", mv == "turn", s, s * s, r, r * r], float)


AV = np.stack([action_vec(a) for a in ACTIONS]); AD = AV.shape[1]; ZD = 8; D = ZD * AD


def xmat(z):
    """(NA, D) design rows for state z: action features x state features (state main effects cancel in the argmax, so only products)"""
    return np.stack([np.kron(z, AV[i]) for i in range(NA)])


def state_vec(st):
    """8 numbers in about [-1, 1], from the marker alone (never the order's name)"""
    g = st["gaps"][0]
    return np.array([1.0, (st["util"] - .8) * 5, (g["area_share"] - .03) * 30, g["pos"] - .5, st["big_share_by_bin"][0] - .5,
                     min(st["fails"], 4) / 2 - 1, st["time_left"] * 2 - 1, st["recent"]])


def reward_of(Lc, Ln, core_s):
    g = CLIP_LO if Ln is None else (Lc - Ln) / Lc
    return RSCALE * min(max(g, CLIP_LO), CLIP_HI) / core_s


# ---------------------------------------------------------------- policies
class Uniform:
    name = "uniform"
    def choose(self, z, avail, rnd): return rnd.choice(avail), 1.0 / len(avail)
    def update(self, z, a, r): pass


class Fixed:
    name = "fixed"
    def __init__(self, a): self.a = a
    def choose(self, z, avail, rnd): return (self.a if self.a in avail else rnd.choice(avail)), 1.0
    def update(self, z, a, r): pass


class Thompson:
    """Bayesian linear regression r = x(z,a).theta + noise(sigma); theta ~ N(mu0, Lambda0^-1 sigma^2). Choice: draw M thetas, take the
    argmax of each, pick one of the M argmaxes uniformly: probability of an action = its share of the M argmaxes, exact for that rule.
    With probability eps a uniform action is taken instead (keeps every probability above eps/n and the logs usable off-policy)."""
    name = "ts"
    def __init__(self, tau=.5, sigma=.5, mu0=None, prec0=None, M=64, eps=.1, seed=0):
        self.sigma = sigma; self.M = M; self.eps = eps; self.rng = np.random.default_rng(seed)
        self.L = np.array(prec0, float) if prec0 is not None else np.eye(D) / tau ** 2          # precision (in units of 1/sigma^2)
        m0 = np.zeros(D) if mu0 is None else np.array(mu0, float); self.b = self.L @ m0; self.n = 0
    def post(self):
        C = np.linalg.inv(self.L); C = (C + C.T) / 2; return np.linalg.solve(self.L, self.b), C
    def probs(self, z, avail):
        mu, C = self.post(); X = xmat(z)[avail]
        th = self.rng.multivariate_normal(mu, self.sigma ** 2 * C, size=self.M, method="cholesky")
        win = np.argmax(th @ X.T, axis=1); c = np.bincount(win, minlength=len(avail)) / self.M
        return c * (1 - self.eps) + self.eps / len(avail), c
    def choose(self, z, avail, rnd):
        p, _ = self.probs(z, avail); k = int(self.rng.choice(len(avail), p=p)); return avail[k], float(p[k])
    def update(self, z, a, r):
        x = np.kron(z, AV[a]); self.L = self.L + np.outer(x, x); self.b = self.b + x * r; self.n += 1


def ridge_prior(Z, A, R, tau=.5, rho=.3):
    """prior from logged attempts of other orders: posterior of the ridge fit with the data down-weighted by rho (orders differ)"""
    X = np.stack([np.kron(z, AV[a]) for z, a in zip(Z, A)]); L0 = np.eye(D) / tau ** 2
    L = L0 + rho * X.T @ X; b = rho * X.T @ np.array(R); return np.linalg.solve(L, b), L


# ---------------------------------------------------------------- moves with a size multiplier (copies of F12 moves, width scaled by sc)
def mv_window(o, pp, P, rnd, sc):
    po = _polys(pp, P); L = _length(po); W = o.W; cx = np.array([p.centroid.x for p in po]); ar = np.array([p.area for p in po])
    w = min(.5 * L, .12 * sc * L * rnd.uniform(.7, 1.3)); nb = max(2, int(L // w)); bw = L / nb; b = np.minimum((cx // bw).astype(int), nb - 1)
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
    return out, set(mv)


def mv_swap(o, pp, P, rnd, sc):
    po = _polys(pp, P); ar = np.array([p.area for p in po]); big = [int(k) for k in np.argsort(-ar)[: max(4, int(.35 * len(po)))]]
    for _ in range(50):
        a, b = rnd.sample(big, 2)
        if (pp[a].size, pp[a].piece["id"]) != (pp[b].size, pp[b].piece["id"]): break
    else: return None
    ca, cb = po[a].centroid, po[b].centroid; out = list(P)
    out[a] = (a, P[a][1], P[a][2] + cb.x - ca.x, P[a][3] + cb.y - ca.y); out[b] = (b, P[b][1], P[b][2] + ca.x - cb.x, P[b][3] + ca.y - cb.y)
    return out, with_neighbours(pp, out, [a, b], o.W)


def mv_turn(o, pp, P, rnd, sc):
    po = _polys(pp, P); L = _length(po); w = min(.6 * L, .25 * sc * L * rnd.uniform(.7, 1.3)); a0 = rnd.uniform(0, max(1.0, L - w)); mv = block_idx(po, a0, a0 + w)
    if len(mv) < 2 or any(len(pp[k].angles) < 2 for k in mv): return None
    c = a0 + w / 2; out = list(P)
    for k in mv: _, r, tx, ty = P[k]; out[k] = (k, (r + 180) % 360, 2 * c - tx, o.W - ty)
    return out, with_neighbours(pp, out, mv, o.W)


def mv_blocks(o, pp, P, rnd, sc):
    po = _polys(pp, P); L = _length(po); w1 = min(.3 * L, .12 * sc * L * rnd.uniform(.7, 1.3)); w2 = min(.3 * L, .12 * sc * L * rnd.uniform(.7, 1.3))
    a0 = rnd.uniform(0, max(1.0, L - w1 - w2)); b1 = block_idx(po, a0, a0 + w1); b2 = block_idx(po, a0 + w1, a0 + w1 + w2)
    if not b1 or not b2: return None
    out = list(P)
    for k in b1: _, r, tx, ty = P[k]; out[k] = (k, r, tx + w2, ty)
    for k in b2: _, r, tx, ty = P[k]; out[k] = (k, r, tx - w1, ty)
    return out, with_neighbours(pp, out, b1 + b2, o.W)


MV = {"window": mv_window, "swap": mv_swap, "turn": mv_turn, "blocks": mv_blocks}


# ---------------------------------------------------------------- the jump loop (same acceptance as F12; the policy picks the action)
def run_policy(o, pp, P0, L0, S, rep, seed, pol, t0=.0015, patience=4, free_mode=True, meta=None, log=None):
    rnd = random.Random(seed); cur = (L0, P0); best = (L0, P0); used = 0.0; fails = 0; it = 0; recent = []; atts = []
    avail = [i for i, a in enumerate(ACTIONS) if free_mode or a[0] != "turn"]
    while used < S - 1e-6:
        frac = used / S; t = t0 * (1 - frac); Lc, Pc = cur
        feat = features(o, pp, Pc, Lc)
        z = state_vec({**feat, "fails": fails, "time_left": 1 - frac, "recent": float(np.clip(np.mean(recent[-5:]) / 3, -1, 1)) if recent else 0.0})
        a, prob = pol.choose(z, avail, rnd); mv, sc, rp = ACTIONS[a]; r = min(rep * rp, S - used); it += 1
        res = MV[mv](o, pp, Pc, rnd, sc)
        if res is None: used += .01; continue
        Pn, free = res; pinned = [k for k in range(len(Pn)) if k not in free]; Ws = Lc * (1 + 3 * t + .0005) + .05
        out = engine(o, pp, r, seed * 1000 + it, {"strip_width": Ws, "items": [tuple(x) for x in norm(pp, Pn)]}, .3, pinned)
        used += r; v = accept_layout(o, pp, out); Ln = v[0] if v else None
        rew = reward_of(Lc, Ln, r); recent.append(rew); pol.update(z, a, rew); acc = False
        if v:
            rel = (Ln - Lc) / Lc
            if rel < -1e-9 or (t > 1e-6 and rnd.random() < math.exp(-rel / t)):
                acc = True; cur = v; fails = 0 if rel < -1e-9 else fails + 1
                if Ln < best[0] - 1e-6: best = v
            else: fails += 1
        else: fails += 1
        atts.append({**(meta or {}), "it": it, "z": [round(float(x), 4) for x in z], "a": a, "prob": prob, "reward": rew, "L_before": Lc, "L_after": Ln,
                     "accepted": acc, "core_s": r, "pieces": len(pp)})
        if fails >= patience: cur = best; fails = 0
        if log: log(f"   it{it} {mv}/{sc}/{rp} r={rew:.3f} cur {Lc:.1f} -> {Ln} best {best[0]:.1f}")
    return best, atts


# ---------------------------------------------------------------- units
def start(a, nm, k, seed, mode):
    raw = json.load(open(f"data/{nm}.json")); o = Order.parse(raw, nm); n = mix_for(o, k); items = build_items(o, dict(zip(o.sizes, n)), mode)
    r0 = engine(o, items, a.T0, 7000 + seed, None, .5)
    if not r0: return None
    pp0, P0 = per_piece(items, r0[1]); P0 = norm(pp0, P0); L0 = _length(_polys(pp0, P0))
    return {"raw": raw, "o": o, "n": n, "pp": pp0, "P0": P0, "L0": L0, "mix": nm, "k": k, "seed": seed}


def phase1(a, u, atts):
    o, pp, P0, L0, seed = u["o"], u["pp"], u["P0"], u["L0"], u["seed"]; rec = u["rec"] = {"mix": u["mix"], "k": u["k"], "n": u["n"], "seed": seed, "pieces": len(pp), "L0": L0}
    res = engine(o, pp, a.S, 8000 + seed, {"strip_width": L0 + .05, "items": [tuple(x) for x in P0]}, .4)
    v = accept_layout(o, pp, res); u["lay"] = {"B2": v[1] if v and v[0] < L0 else P0}; rec["B2"] = v[0] if v and v[0] < L0 else L0
    for arm, pol, t0 in (("U0", Uniform(), 0.0), ("UA", Uniform(), a.t0), ("A", Thompson(a.tau, a.sigma, seed=seed + 11, eps=a.eps), a.t0)):
        (Le, Pe), at = run_policy(o, pp, P0, L0, a.S, a.rep, seed + 1, pol, t0, a.patience, True, {"mix": u["mix"], "seed": seed, "arm": arm})
        rec[arm] = Le; u["lay"][arm] = Pe; atts.extend(at)
        if isinstance(pol, Thompson): rec["A_post_n"] = pol.n


def loo_stats(atts, mix):
    """leave one order out: fixed action = best mean reward per core-second in the uniform logs (U0, UA) of the other orders; ridge prior from U0, UA, A logs"""
    oth = [x for x in atts if x["mix"] != mix]
    uni = [x for x in oth if x["arm"] in ("U0", "UA")]; m = [np.mean([x["reward"] for x in uni if x["a"] == i] or [-9]) for i in range(NA)]
    mu, L = ridge_prior([x["z"] for x in oth], [x["a"] for x in oth], [x["reward"] for x in oth], rho=args_rho)
    return int(np.argmax(m)), mu, L, len(oth), m


def phase2(a, u, atts):
    o, pp, P0, L0, seed = u["o"], u["pp"], u["P0"], u["L0"], u["seed"]; rec = u["rec"]
    fa, mu, L, n_oth, m = loo_stats(atts, u["mix"]); rec["fixed_action"] = list(ACTIONS[fa]); rec["prior_n"] = n_oth
    rec["prior_top"] = [list(ACTIONS[i]) for i in np.argsort(-(xmat(np.array([1, 0, 0, 0, 0, 0, 0, 0.]))[:, :] @ mu))[:3]]
    for arm, pol in (("FIX", Fixed(fa)), ("B", Thompson(a.tau, a.sigma, mu0=mu, prec0=L, seed=seed + 13, eps=a.eps))):
        (Le, Pe), at = run_policy(o, pp, P0, L0, a.S, a.rep, seed + 1, pol, a.t0, a.patience, True, {"mix": u["mix"], "seed": seed, "arm": arm})
        rec[arm] = Le; u["lay"][arm] = Pe; atts.extend(at)
    from server.validate import validate
    for arm, P in u["lay"].items():
        P2, L2, _ = slp(pp, P, o.W, seconds=a.slp); po = _polys(pp, P2); ov, ot = _check(po, o.W); ok = ov <= SAFE and ot <= SAFE
        rec[arm + "_slp"] = _length(po) if ok else rec[arm]; Pf = P2 if ok else P
        for tag, PP in ((arm, P), (arm + "_slp", Pf)):
            r = dict(u["raw"]); r["order"] = {s: int(c) for s, c in zip(o.sizes, u["n"]) if c}
            rec[tag + "_valid"] = bool(validate(r, {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": to_placements(pp, PP, 1)}, "free", {})["ok"])


args_rho = .3


def phase3(a, u, groups):
    """GRPO-style data: from one layout, a group of 4 different jumps with the same repair seconds, in parallel (4 cores); target = reward - group mean.
    The layout moves on to the best valid result of each group. Collected for training/ranking checks only, charged outside the ladder."""
    o, pp, P0, L0, seed = u["o"], u["pp"], u["P0"], u["L0"], u["seed"]; rnd = random.Random(seed + 77); cur = (L0, P0)
    cand = [i for i, x in enumerate(ACTIONS) if x[2] == 1]
    for g in range(a.groups):
        Lc, Pc = cur; feat = features(o, pp, Pc, Lc); z = state_vec({**feat, "fails": 0, "time_left": .5, "recent": 0.0})
        acts = rnd.sample(cand, 4); jobs = []
        for a_ in acts:
            for _ in range(10):
                res = MV[ACTIONS[a_][0]](o, pp, Pc, rnd, ACTIONS[a_][1])
                if res: break
            jobs.append(res)
        def one(k):
            if jobs[k] is None: return None
            Pn, free = jobs[k]; pinned = [i for i in range(len(Pn)) if i not in free]
            out = engine(o, pp, a.rep, seed * 1000 + 500 + g * 4 + k, {"strip_width": Lc * 1.0005 + .05, "items": [tuple(x) for x in norm(pp, Pn)]}, .3, pinned)
            return accept_layout(o, pp, out)
        with ThreadPoolExecutor(4) as ex: vs = list(ex.map(one, range(4)))
        ok = [k for k in range(4) if jobs[k] is not None]
        if len(ok) < 2: continue
        rw = {k: reward_of(Lc, vs[k][0] if vs[k] else None, a.rep) for k in ok}; mean = float(np.mean(list(rw.values())))
        for k in ok: groups.append({"mix": u["mix"], "seed": seed, "group": g, "z": [round(float(x), 4) for x in z], "a": acts[k], "reward": rw[k], "rel": rw[k] - mean, "core_s": a.rep})
        good = [(vs[k][0], vs[k]) for k in ok if vs[k] and vs[k][0] < Lc - 1e-6]
        if good: cur = min(good, key=lambda t: t[0])[1]


def spearman(x, y):
    rx = np.argsort(np.argsort(x)); ry = np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1]) if np.std(rx) > 0 and np.std(ry) > 0 else float("nan")


def eval_groups(path, rho=.3):
    """leave one order out: ridge fit on the other orders' group data, with raw reward or with group-relative reward as the target; score = mean within-group
    Spearman between predicted value and the realised group-relative reward of the held-out order, and top-1 hit rate."""
    G = [json.loads(l) for l in open(path)]; mixes = sorted({g["mix"] for g in G}); out = {"raw": [], "rel": []}; top = {"raw": [], "rel": []}
    for m in mixes:
        tr = [g for g in G if g["mix"] != m]; te = [g for g in G if g["mix"] == m]
        for tgt in ("raw", "rel"):
            mu, _ = ridge_prior([g["z"] for g in tr], [g["a"] for g in tr], [g["reward" if tgt == "raw" else "rel"] for g in tr], rho=1.0)
            by = {}
            for g in te: by.setdefault((g["seed"], g["group"]), []).append(g)
            for gg in by.values():
                if len(gg) < 3: continue
                pred = [float(np.kron(g["z"], AV[g["a"]]) @ mu) for g in gg]; out[tgt].append(spearman(pred, [g["rel"] for g in gg]))
                top[tgt].append(float(np.argmax(pred) == np.argmax([g["rel"] for g in gg])))
    for t in out: print(f"target {t}: mean within-group Spearman {np.nanmean(out[t]):.3f} (n groups {len(out[t])}), top-1 hit {np.mean(top[t]):.3f} (chance about .25)")


def main():
    global args_rho
    ap = argparse.ArgumentParser(); ap.add_argument("out", nargs="?"); ap.add_argument("--mixes", default="228,Z80252,44720,232161"); ap.add_argument("--ks", default="6,8,10,12")
    ap.add_argument("--seeds", default="0,1"); ap.add_argument("--T0", type=float, default=60); ap.add_argument("--S", type=float, default=300); ap.add_argument("--rep", type=float, default=8)
    ap.add_argument("--slp", type=float, default=10); ap.add_argument("--t0", type=float, default=.0015); ap.add_argument("--patience", type=int, default=4)
    ap.add_argument("--procs", type=int, default=8); ap.add_argument("--tau", type=float, default=.5); ap.add_argument("--sigma", type=float, default=.5)
    ap.add_argument("--eps", type=float, default=.1); ap.add_argument("--rho", type=float, default=.3); ap.add_argument("--attempts", default="")
    ap.add_argument("--groups", type=int, default=0); ap.add_argument("--groups-out", default=""); ap.add_argument("--evalgroups", default="")
    ap.add_argument("--smoke", action="store_true"); ap.add_argument("--sim", action="store_true"); a = ap.parse_args(); args_rho = a.rho
    if a.sim: return sim()
    if a.evalgroups: return eval_groups(a.evalgroups)
    if a.smoke: a.T0, a.S, a.rep, a.slp = 3, 12, 2, 2
    names = a.mixes.split(","); ks = [int(x) for x in a.ks.split(",")]; seeds = [int(x) for x in a.seeds.split(",")]
    jobs = [(nm, ks[i % len(ks)], sd) for sd in seeds for i, nm in enumerate(names)]; atts = []; lock = threading.Lock(); t00 = time.time()
    def p(msg): print(f"[{time.time() - t00:6.0f}s] {msg}", flush=True)
    def go1(j):
        u = start(a, j[0], j[1], j[2], "free")
        if u is None: p(f"{j} start failed"); return None
        loc = []; phase1(a, u, loc)
        with lock: atts.extend(loc)
        p(f"phase1 {j} L0 {u['L0']:.1f} " + " ".join(f"{k} {u['rec'][k]:.1f}" for k in ("B2", "U0", "UA", "A"))); return u
    with ThreadPoolExecutor(a.procs) as ex: units = [u for u in ex.map(go1, jobs) if u]
    # phase 2 appends to atts: take a frozen copy of the phase-1 logs for the priors so that no unit sees another unit's phase-2 logs
    frozen = list(atts)
    def go2b(u):
        loc = []; phase2(a, u, frozen); p(f"phase2 {u['mix']} {u['seed']} B {u['rec']['B']:.1f} FIX {u['rec']['FIX']:.1f}")
        with lock:
            with open(a.out, "a") as fh: fh.write(json.dumps(u["rec"]) + "\n")
    with ThreadPoolExecutor(a.procs) as ex: list(ex.map(go2b, units))
    if a.groups:
        gl = []
        with ThreadPoolExecutor(max(1, a.procs // 4)) as ex: list(ex.map(lambda u: phase3(a, u, gl), units))
        with open(a.groups_out, "w") as fh:
            for x in gl: fh.write(json.dumps(x) + "\n")
        p(f"groups: {len(gl)} rows")
    if a.attempts:
        with open(a.attempts, "w") as fh:
            for x in atts: fh.write(json.dumps(x) + "\n")


# ---------------------------------------------------------------- synthetic simulator: rewards from known coefficients
def sim(n_orders=6, steps=60, runs=40, seed=0, sigma=.5):
    rng = np.random.default_rng(seed); theta0 = rng.normal(0, .4, D) * (rng.random(D) < .25)          # sparse truth shared by all orders
    def draw_z(): z = rng.uniform(-1, 1, ZD); z[0] = 1; return z
    def episode(theta, pol, sd):
        rnd = random.Random(sd); reg = 0.0; rew = 0.0; ch = []
        for _ in range(steps):
            z = draw_z(); X = xmat(z); mean = X @ theta; av = list(range(NA)); a, pr = pol.choose(z, av, rnd)
            r = mean[a] + rng.normal(0, sigma); pol.update(z, a, r); reg += mean.max() - mean[a]; rew += mean[a]; ch.append(a)
        return reg, ch
    res = {"uniform": [], "A": [], "B": []}; ok = 0
    for run in range(runs):
        th = theta0 + rng.normal(0, .08, D)                                          # this order's truth: shared part + own deviation
        logZ, logA, logR = [], [], []
        for _ in range(n_orders):                                                     # logs of other orders (uniform behaviour)
            tho = theta0 + rng.normal(0, .08, D)
            for _ in range(steps):
                z = draw_z(); a = int(rng.integers(NA)); logZ.append(z); logA.append(a); logR.append(xmat(z)[a] @ tho + rng.normal(0, sigma))
        mu, L = ridge_prior(logZ, logA, logR, rho=.3)
        res["uniform"].append(episode(th, Uniform(), run)[0]); res["A"].append(episode(th, Thompson(.5, sigma, seed=run), run)[0])
        res["B"].append(episode(th, Thompson(.5, sigma, mu0=mu, prec0=L, seed=run), run)[0])
    for k, v in res.items(): print(f"mean regret over {steps} steps, {runs} runs  {k:8s} {np.mean(v):7.2f}  (se {np.std(v) / math.sqrt(runs):.2f})")
    # learning curve of A: regret in the first and last third of an episode, and probability check at a fixed state
    th = theta0; pol = Thompson(.5, sigma, seed=3, eps=.1); first = []; last = []
    for e in range(150):
        z = draw_z(); X = xmat(z); m = X @ th; a, pr = pol.choose(z, list(range(NA)), random.Random(e)); pol.update(z, a, m[a] + rng.normal(0, sigma)); (first if e < 50 else last if e >= 100 else []).append(m.max() - m[a])
    print(f"A on one long episode: regret per step first 50 = {np.mean(first):.3f}, steps 100-150 = {np.mean(last):.3f}; best-action gap scale {np.mean([ (xmat(draw_z()) @ th).max() - (xmat(draw_z()) @ th).mean() for _ in range(200)]):.3f}")
    z = draw_z(); p, c = pol.probs(z, list(range(NA))); cnt = np.zeros(NA); pr2 = np.random.default_rng(5); N = 4000
    pol2 = Thompson(.5, sigma, seed=9, eps=.1); pol2.L, pol2.b = pol.L.copy(), pol.b.copy()
    pe = np.zeros(NA)
    for _ in range(N):                          # each draw reports its own exact mixture; the frequency must match the average of the reported ones
        p_ = pol2.probs(z, list(range(NA)))[0]; a = int(pol2.rng.choice(NA, p=p_)); cnt[a] += 1; pe += p_ / N
    print("sum of probabilities", round(float(p.sum()), 6), "| min prob", round(float(p.min()), 4), "| max |empirical freq - reported prob|", round(float(np.abs(cnt / N - pe).max()), 4), f"(binomial se about {math.sqrt(.25 / N):.3f})")
    # unbiasedness of the logged probabilities: importance-weighted mean reward at a fixed state equals the mean over actions
    X = xmat(z); mean = X @ th; est = []; pol3 = Thompson(.5, sigma, seed=21, eps=.1); pol3.L, pol3.b = pol.L.copy(), pol.b.copy()
    for _ in range(N):
        a, pr_ = pol3.choose(z, list(range(NA)), None); est.append(mean[a] / pr_ / NA)
    print(f"IPS check: mean of r/(n*prob) = {np.mean(est):.4f}  vs  true mean over actions {mean.mean():.4f}")


if __name__ == "__main__":
    main()
