"""E2: screen all size mixes with <= K sets, LP over them, then merge pairs of active markers (warm start)."""

import sys, json, itertools, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.optimize import linprog

sys.path.insert(0, "server")
from core import *

name, K, T, TM = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
o = Order.parse(json.load(open(f"data/{name}.json")), name)
S = o.sizes
tot = sum(o.kit_area[s] * o.order[s] for s in S)
comps = [c for k in range(1, K + 1) for c in itertools.product(range(k + 1), repeat=len(S)) if sum(c) == k]
A = lambda c: sum(o.kit_area[s] * n for s, n in zip(S, c))


def run(c, T, seed=0, warm=None):
    it = build_items(o, dict(zip(S, c)), "free")
    r = MarkerRun(o, it, T, seed, 1, 0.5, warm)
    b = r.run()
    if b is None:
        print("ERR", c, r.err)
        return None
    return b


def lp(cols):
    cs = list(cols)
    r = linprog([cols[c][0] for c in cs], A_eq=np.array(cs).T, b_eq=[o.order[s] for s in S], method="highs")
    return tot / (r.fun * o.W), [(cs[i], round(x, 1)) for i, x in enumerate(r.x) if x > 1e-6], r.eqlin.marginals


t = time.time()
with ThreadPoolExecutor(8) as ex:
    cols = {c: b for c, b in zip(comps, ex.map(lambda c: run(c, T), comps)) if b}
    print(name, "screen %.0fs" % (time.time() - t))
    for k in range(1, K + 1):
        u = [A(c) / (cols[c][0] * o.W) for c in cols if sum(c) == k]
        print(
            "  k",
            k,
            "n",
            len(u),
            "util mean %.4f sd %.4f max %.4f" % (np.mean(u), np.std(u), max(u)),
            "LP<=k %.4f" % lp({c: v for c, v in cols.items() if sum(c) <= k})[0],
        )
    u, act, pi = lp(cols)
    print("LP util %.4f" % u, [(a, x, round(A(a) / (cols[a][0] * o.W), 4)) for a, x in act], flush=True)

    # merges
    def merged(a, b):
        ca = cols[a]
        cb = cols[b]
        c = tuple(x + y for x, y in zip(a, b))
        idx = lambda c: [i for i, (s, p, _, _, _) in enumerate(build_items(o, dict(zip(S, c)), "free"))]
        ic = build_items(o, dict(zip(S, c)), "free")
        key = {(s, p["id"]): i for i, (s, p, *_) in enumerate(ic)}

        def mp(cc, b, dx):
            it = build_items(o, dict(zip(S, cc)), "free")
            return [(key[(it[int(i)][0], it[int(i)][1]["id"])], r, x + dx, y) for i, r, x, y in b[1]]

        w = {"strip_width": ca[0] + cb[0] + 0.2, "items": mp(a, ca, 0) + mp(b, cb, ca[0] + 0.1)}
        return a, b, c, run(c, TM, 1, w), ca[0] + cb[0]

    ac = [a for a, _ in act]
    pairs = [(a, b) for i, a in enumerate(ac) for b in ac[i:]]
    for a, b, c, r, l0 in ex.map(lambda p: merged(*p), pairs):
        if r:
            print(
                "  merge",
                a,
                b,
                "sum %.1f -> %.1f  %.4f  util %.4f" % (l0, r[0], r[0] / l0, A(c) / (r[0] * o.W)),
                flush=True,
            )
            if c not in cols or r[0] < cols[c][0]:
                cols[c] = r
    print("LP after merge %.4f" % lp(cols)[0], lp(cols)[1], "t %.0f" % (time.time() - t))
