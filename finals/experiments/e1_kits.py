"""E1: utilisation vs number of kits in a marker (proportional mix), free mode."""

import sys, json, glob, itertools
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "server")
from core import *

T = float(sys.argv[1])
names = sys.argv[2].split(",")
ks = [int(x) for x in sys.argv[3].split(",")]
mode = sys.argv[4]


def mix(o, k):
    tot = sum(o.order.values())
    q = {s: o.order[s] * k / tot for s in o.sizes}
    c = {s: int(q[s]) for s in q}
    for s in sorted(q, key=lambda s: c[s] - q[s])[: k - sum(c.values())]:
        c[s] += 1
    return c


def job(a):
    n, k = a
    o = Order.parse(json.load(open(f"data/{n}.json")), n)
    c = mix(o, k)
    fl = {s: v // 2 for s, v in c.items()}
    it = build_items(o, c, mode, fl)
    w, pl, d = run_engine(o, it, T, 0, 2)
    P = to_placements(it, pl)
    L = length(P)
    A = sum(o.kit_area[s] * c[s] for s in c)
    return n, k, c, L, A / (L * o.W), max_overlap(P, o.W), d["evals"]


with ThreadPoolExecutor(4) as ex:
    for r in ex.map(job, [(n, k) for n in names for k in ks]):
        print(
            r[0], "k", r[1], r[2], "L %.1f util %.4f ovl %.5f out %.5f ev %.1e" % (r[3], r[4], *r[5], r[6]), flush=True
        )
