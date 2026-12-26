"""Beam over arrangements for the weak orders: one marker of the plan per turn, 16 short starts of four kinds, the best of each kind goes on, the best
of all is compressed long with several threads.
    python experiments/weak.py OUT MINUTES SEED TARGET SOURCE[,SOURCE] [--look 60]     env CORES. Rows go to refine.py merge.
Kinds: fresh; grow (small pieces shrunk first, server/grow.py); swap (sizes exchanged in a neighbouring marker of the same order); borrow (borrow.py)."""
import argparse, gzip, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [F, F + "/experiments"]
import borrow, refine
from record import OUT, frame, load
from server.core import MarkerRun
from server.grow import GrowRun
from server.planner import Column, Planner
from server.polish import slp
from server.swap import _box
from swap import duals, swap
KINDS = ("fresh", "grow", "swap", "borrow")


def start(o, p, tgt, srcs, us, m, kind, T, seed):
    it = p.items(m, ()); r = random.Random(seed); near = lambda us_: sorted((sum(abs(a - b) for a, b in zip(n, m)) / 2, us_[n].L, n) for n in us_ if sum(n) == sum(m))
    if kind == "fresh": return MarkerRun(o, it, T, seed, 1, .5).run()
    if kind == "grow": return GrowRun(o, it, T, seed).run()
    if kind == "swap":
        S = [n for h, _, n in near(us) if 0 < h <= 3][:4]
        if not S: return None
        n = r.choice(S); z = swap(o, p, n, us[n].L, us[n].placed, m, T, seed); return z
    s = r.choice(srcs); pp = borrow.C[s][1]; S = [n for h, _, n in near(pp.cols) if h <= 3][:4]
    if not S: return None
    n = r.choice(S); t0 = time.time(); q = {"L": pp.cols[n].L, "placed": pp.cols[n].placed}; w = borrow.build(tgt, s, n, q, seed) if n == m else None
    if n != m:                                                    # frame of the mix n first, then sizes are exchanged
        w = borrow.build(tgt, s, n, q, seed)
        if not w: return None
        from swap import exchange
        e = exchange(o, p, n, w[0], m, r); w = e and (e, w[1] * float(p.A @ m) / float(p.A @ n), 0)
    if not w: return None
    P, L, _ = w
    for f in (1.02, 1.1, 1.25):
        left = T - (time.time() - t0)
        if left < .3 * T: return None
        x0 = min(_box(it[i].piece["vertices"], d, x * f, y)[0] for i, d, x, y in P); q = [(i, d, x * f - x0 + .01, y) for i, d, x, y in P]; wd = max(_box(it[i].piece["vertices"], d, x, y)[1] for i, d, x, y in q) + .1
        z = MarkerRun(o, it, left, seed, 1, .4, {"strip_width": max(wd, L * f), "items": q}).run()
        if z: return z


def go_on(o, p, m, z, T, seed, threads, explore):
    k = Column(m); k.L, k.flips, k.placed = z[0] + .05, (), z[1]; r = MarkerRun(o, p.items(m, ()), T, seed, threads, explore, {"strip_width": z[0] + .05, "items": p.shifted(k)}).run(); return r if r and r[0] < z[0] else z


def run(out, minutes, seed, tgt, srcs, look, cores):
    os.environ["KAS_SIMPL_TOL"] = refine.EXACT; end = time.time() + 60 * minutes; rng = random.Random(seed); G = json.loads
    for n in [tgt] + srcs:
        raw, o = load(n); p = Planner(o, "free", {}, budget=60); borrow.C[n] = (o, p)
        for m, c in frame(o, G(gzip.open(os.path.join(OUT, n + ".json.gz")).read())).items(): p.accept(m, (), c["placed"])
    o, p = borrow.C[tgt]; best = lambda: sum(v * p.cols[n].L for n, v in p.ilp(p.usable()).items()); F0 = Fb = best(); k = 0; refine.THREADS = cores
    while time.time() + 2 * look + 2 * look + 4 * look + 60 < end:
        k += 1; us = p.usable(); y = duals(p, us); plan = p.ilp(us); C = [n for n in us if sum(n) >= 4]
        m = rng.choices(C, [max(1e-9, us[n].L * plan.get(n, 0) / F0) + (.05 if float(y @ n) / us[n].L > .995 else 0) for n in C])[0]; J = [(q, 7919 * seed + 100 * k + i) for i in range(2 * cores // 4) for q in KINDS]
        with ThreadPoolExecutor(cores) as x: R = [(z[0], q, z) for (q, _), z in zip(J, x.map(lambda a: start(o, p, tgt, srcs, us, m, a[0], look, a[1]), J)) if z]
        first = {q: round(100 * (min(a for a, b, _ in R if b == q) / us[m].L - 1), 2) for q in KINDS if any(b == q for _, b, _ in R)}; R.sort(key=lambda t: t[0]); keep = []
        for t in R + R:                                           # the best of each kind, then the best of the rest
            if len(keep) < cores // 2 and t not in keep and (len(keep) >= len(first) or t[1] not in {a[1] for a in keep}): keep.append(t)
        with ThreadPoolExecutor(cores // 2) as x: K = sorted(((z[0], q, z) for (_, q, _), z in zip(keep, x.map(lambda a: go_on(o, p, m, a[2], 2 * look, seed + k, 2, .3), keep))), key=lambda t: t[0])
        second = {q: round(100 * (min(a for a, b, _ in K if b == q) / us[m].L - 1), 2) for q in {b for _, b, _ in K}}
        z = go_on(o, p, m, K[0][2], 4 * look, seed + 2 * k, cores, .25); q = slp(p.items(m, ()), z[1], o.W, 15); p.accept(m, (), q[0]); f = best(); better = f < Fb - 1e-3
        print(time.strftime("%H:%M"), tgt, m, "% above the record: look", first, "second", second, "end", K[0][1], round(100 * (q[1] / us[m].L - 1), 2), "| plan %.3f -> %.3f" % tuple(100 * sum(o.kit_area[s] * o.order[s] for s in o.sizes) / (o.W * v) for v in (F0, f)), "*" if better else "", flush=True)
        if better:
            Fb = f
            with open(out, "a") as h:
                for n in p.ilp(p.usable()): h.write(json.dumps(dict(dataset=tgt, mode="free", n=n, flips=(), L=p.cols[n].L, seed=seed, turn=k, placed=p.cols[n].placed)) + "\n")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("out"); a.add_argument("minutes", type=float); a.add_argument("seed", type=int); a.add_argument("target"); a.add_argument("source"); a.add_argument("--look", type=float, default=60.); a = a.parse_args()
    run(a.out, a.minutes, a.seed, a.target, a.source.split(","), a.look, int(os.environ.get("CORES", 8)))
