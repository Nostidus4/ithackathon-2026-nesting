"""Size swap (issue F40): keep the arrangement of a very good marker, exchange some of its sets for other sizes, repair, compress.

  python experiments/swap.py run OUT.jsonl MINUTES SEED [--orders A,B] [--turn 75]      # every marker of an improved plan is one line in OUT
  python experiments/refine.py merge OUT.jsonl                                          # exact cover, validation, replaces a record only if better

A size keeps the piece ids, so a piece can be replaced by the same piece of another size at the same place. The start is nearly right for the big
pieces, which is what a search from nothing finds only by luck. Column generation: the LP over all markers known so far gives a value per set of each
size; the next mixes are those whose predicted length (density of the source marker, a little worse per exchanged set) is lowest against that value.
Idea of copying piece positions from a similar marker and compacting: US patent 5703781.
"""

import argparse, glob, gzip, itertools, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import linprog
from record import OUT, efficiency, frame, load, result
from refine import EXACT, further
from server.core import MarkerRun
from server.planner import Planner
from server.polish import slp

SPREADS = (1.01, 1.04, 1.08, 1.15)  # start stretched along the length until the engine can separate it
LOSS = 0.003  # predicted loss of density per exchanged set


def _turn(d):
    return -1 if int(round(d)) % 360 == 180 else 1


def _mid(v, d, x=0.0, y=0.0):
    s = _turn(d)
    X = [s * a + x for a, _ in v]
    Y = [s * b + y for _, b in v]
    return (min(X) + max(X)) / 2, (min(Y) + max(Y)) / 2


def exchange(o, p, n, placed, m, rng):
    """Layout of the mix n -> start for the mix m (same number of sets): surplus sets give their places to the same pieces of the sizes in need,
    nearest sizes first. Which copies are exchanged is random. Centres of the bounding boxes stay, every piece stays inside the width."""
    S = list(o.sizes)
    src = p.items(n, ())
    dst = p.items(m, ())
    idx = {(it.size, it.piece["id"]): k for k, it in enumerate(dst)}
    give = [i for i, (a, b) in enumerate(zip(n, m)) for _ in range(max(0, a - b))]
    take = [i for i, (a, b) in enumerate(zip(n, m)) for _ in range(max(0, b - a))]
    P = [[S.index(src[int(i)].size), src[int(i)].piece["id"], d, x, y] for i, d, x, y in placed]
    for i, j in zip(give, take):  # both sorted: the cheapest matching on the size line
        for it in src:
            if it.size != S[i]:
                continue
            if (S[j], it.piece["id"]) not in idx:
                return None  # the sizes do not have the same pieces
            for q in rng.sample([q for q in P if q[0] == i and q[1] == it.piece["id"]], int(it.piece["quantity"])):
                a = _mid(it.piece["vertices"], *q[2:])
                b = _mid(dst[idx[S[j], q[1]]].piece["vertices"], q[2])
                q[0] = j
                q[3] = a[0] - b[0]
                q[4] = a[1] - b[1]
    out = []
    for s, i, d, x, y in P:
        e = _turn(d)
        Y = [e * b + y for _, b in dst[idx[S[s], i]].piece["vertices"]]
        out.append((idx[S[s], i], float(d), x, y + max(0, 0.01 - min(Y)) - max(0, max(Y) - o.W + 0.01)))
    if any(len(it.slots) != sum(k == t[0] for t in out) for k, it in enumerate(dst)):
        return None
    return out


def swap(o, p, n, L, placed, m, seconds, seed, threads=1):
    A = lambda q: sum(o.kit_area[s] * k for s, k in zip(o.sizes, q))
    w = exchange(o, p, n, placed, m, random.Random(seed))
    end = time.time() + seconds
    it = p.items(m, ())
    if not w:
        return None
    for k in SPREADS:
        if end - time.time() < 3:
            return None
        r = MarkerRun(
            o,
            it,
            end - time.time(),
            seed,
            threads,
            0.4,
            {"strip_width": max(L, L * A(m) / A(n)) * k + 60, "items": [(i, d, x * k + 0.5, y) for i, d, x, y in w]},
        ).run()
        if r:
            q = slp(it, r[1], o.W, 15)
            return q[1], q[0]
    return None


def duals(p, us):
    ns = list(us)
    r = linprog([us[n].L for n in ns], A_eq=np.array(ns, float).T, b_eq=p.q, method="highs")
    return r.eqlin.marginals


def targets(o, p, us, k, rng, most=3):
    """k (source, mix) pairs with the best predicted gain against the duals, one per mix, with some noise."""
    A = np.array([o.kit_area[s] for s in o.sizes])
    y = duals(p, us)
    D = sorted(((float(A @ n) / (us[n].L * o.W), n) for n in us if sum(n) > 1), reverse=True)
    best = {}
    for d, n in D[:12]:
        for m in itertools.product(*[range(max(0, a - most), a + most + 1) for a in n]):
            h = sum(abs(a - b) for a, b in zip(n, m)) // 2
            if sum(m) != sum(n) or h > most or any(v > q for v, q in zip(m, p.q)):
                continue
            L = float(A @ m) / (d * (1 - LOSS * h) * o.W)
            if m in us and us[m].L <= L * 1.0005:
                continue
            g = (float(y @ m) - L) / L + rng.gauss(0, 0.002)
            if g > best.get(m, (-9,))[0]:
                best[m] = (g, n)
    return [(n, m, g) for m, (g, n) in sorted(best.items(), key=lambda t: -t[1][0])[:k]]


def run(out, minutes, seed, names=None, turn_s=75.0):
    os.environ["KAS_SIMPL_TOL"] = EXACT
    end = time.time() + 60 * minutes
    rng = random.Random(seed)
    cores = int(os.environ.get("CORES") or os.cpu_count() or 8)
    J = []
    for g in sorted(glob.glob(os.path.join(OUT, "*.json.gz"))):
        name = os.path.basename(g)[:-8]
        raw, o = load(name)
        if (names and name not in names) or len(o.sizes) < 2:
            continue
        p = Planner(o, "free", {}, budget=60)
        for n, c in frame(o, json.loads(gzip.open(g).read())).items():
            p.accept(n, (), c["placed"])
        y = p.ilp(p.usable())
        F = sum(v * p.cols[n].L for n, v in y.items())
        J.append(dict(name=name, o=o, p=p, F0=F, F=F, tries=0, hits=0, more={}))
    k = 0
    while time.time() + 2.2 * turn_s + 60 < end:
        j = J[k % len(J)]
        k += 1
        o, p = j["o"], j["p"]
        us = p.usable()
        T = targets(o, p, us, cores, rng)
        with ThreadPoolExecutor(cores) as x:
            R = list(
                x.map(
                    lambda a: (
                        a[1][1],
                        swap(
                            o,
                            p,
                            a[1][0],
                            us[a[1][0]].L,
                            us[a[1][0]].placed,
                            a[1][1],
                            turn_s,
                            1000 * seed + 50 * k + a[0],
                        ),
                    ),
                    enumerate(T),
                )
            )
        A = lambda n: sum(o.kit_area[s] * v for s, v in zip(o.sizes, n))
        y0 = duals(p, us)
        new = []
        for m, r in R:
            j["tries"] += 1
            if r and p.accept(m, (), r[1]):
                new.append((float(y0 @ m) / r[0] - 1, m))
                j["hits"] += new[-1][0] > 0
        us = p.usable()
        y1 = duals(p, us)
        inplan = p.ilp(us)
        C = sorted(
            (
                (float(y1 @ m) / us[m].L - 1 - 0.002 * j["more"].get(m, 0), m)
                for m in us
                if m not in inplan and sum(m) > 1
            ),
            reverse=True,
        )
        for _, m in C[
            : max(1, cores // 4)
        ]:  # nearest to entering the plan, over all rounds: compress longer with several threads
            j["more"][m] = j["more"].get(m, 0) + 1
            c = p.cols[m]
            r = further(o, p, m, (), c.placed, turn_s / 2, 7 * k, 0.2)
            if r:
                p.accept(m, (), r[1])
        us = p.usable()
        y1 = duals(p, us)
        print(
            "   nearest",
            [(m, round(100 * (float(y1 @ m) / us[m].L - 1), 2), j["more"].get(m, 0)) for _, m in C[:2]],
            flush=True,
        )
        y = p.ilp(p.usable())
        F = sum(v * p.cols[n].L for n, v in y.items())
        better = F < j["F"] - 1e-3
        print(
            time.strftime("%H:%M"),
            j["name"],
            "density of new mixes",
            [round(float(100 * A(m) / (p.cols[m].L * o.W)), 2) for _, m in sorted(new, reverse=True)[:4]],
            "priced in",
            sum(g > 0 for g, _ in new),
            "of",
            len(T),
            f"| plan {100 * sum(o.kit_area[s] * o.order[s] for s in o.sizes) / (j['F0'] * o.W):.2f} -> {100 * sum(o.kit_area[s] * o.order[s] for s in o.sizes) / (min(F, j['F']) * o.W):.3f}",
            "*" if better else "",
            flush=True,
        )
        if better:
            j["F"] = F
            with open(out, "a") as f:
                for n in y:
                    f.write(
                        json.dumps(
                            dict(
                                dataset=j["name"],
                                mode="free",
                                n=n,
                                flips=(),
                                L=p.cols[n].L,
                                seed=seed,
                                turn=k,
                                placed=p.cols[n].placed,
                            )
                        )
                        + "\n"
                    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q = a.add_subparsers(dest="cmd", required=True).add_parser("run")
    q.add_argument("out")
    q.add_argument("minutes", type=float)
    q.add_argument("seed", type=int)
    q.add_argument("--orders")
    q.add_argument("--turn", type=float, default=75.0)
    a = a.parse_args()
    run(a.out, a.minutes, a.seed, a.orders and a.orders.split(","), a.turn)
