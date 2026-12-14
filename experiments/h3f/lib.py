"""H3f lib: block library from all seeds, pair offsets, DP min-extent per kit count."""
import sys, os, json, math, collections, pickle
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3e")
from h3lib import *
import h3
from analyze import load, SETS, OUT as OUT_E
OUT = f"{ROOT}/results/bench/h3f"


def load_blocks(s, inst, spec):
    """spec: list of (k,T,seed) from h3e blocks, or ('p3',k). returns dict name->(Solution normalised, nk, width)"""
    lib = {}
    for sp in spec:
        if sp[0] == "p3":
            k = sp[1]
            f = f"{ROOT}/results/bench/h3/p3/{s}/blk{k}/output/final_{s}_n{k}.json"
            if not os.path.exists(f): continue
            sol, _ = from_sparrow(inst, k, json.load(open(f)))
            sol = Solution([Placement(q.set_id, q.type_index, q.theta, q.tx, q.ty + YS) for q in sol.placements])
            name = f"p3k{k}"
        else:
            k, T, sd = sp
            f = f"{OUT_E}/blocks/{s}_k{k}_T{T}_s{sd}.json"
            if not os.path.exists(f): continue
            sol = Solution([Placement(*p) for p in json.load(open(f))])
            name = f"k{k}T{T}s{sd}"
        x0, x1 = xrange_(inst, sol)
        sol = shifted(sol, -x0)
        lib[name] = (sol, k, x1 - x0)
    return lib


def offsets(inst, lib):
    names = list(lib)
    return {(a, b): h3.pair_offset(inst, lib[a][0], lib[b][0]) for a in names for b in names}


def min_extent(lib, off, Kmax):
    """DP: for each kit count K<=Kmax, min total extent of a sequence of blocks with exactly K kits. returns {K:(extent,seq)}"""
    best = {}   # (K,last)->(x_last_origin, seq)
    for a in lib:
        best[(lib[a][1], a)] = (0.0, [a])
    # process in increasing K
    for K in range(1, Kmax + 1):
        for (k, last), (x, seq) in [kv for kv in best.items() if kv[0][0] == K]:
            for b in lib:
                kk = k + lib[b][1]
                if kk > Kmax: continue
                nx = x + off[(last, b)]
                key = (kk, b)
                if key not in best or nx < best[key][0]:
                    best[key] = (nx, seq + [b])
    res = {}
    for (k, last), (x, seq) in best.items():
        e = x + lib[last][2]
        if k not in res or e < res[k][0]:
            res[k] = (e, seq)
    return res


def rot180(inst, sol):
    """rigid rotation of whole block by pi about (cx, W/2): valid (free rotation, no mirror); stays in the strip."""
    x0, x1 = xrange_(inst, sol); cx = 0.5 * (x0 + x1); cy = 0.5 * inst.W
    out = Solution([Placement(p.set_id, p.type_index, (p.theta + math.pi) % (2 * math.pi), 2 * cx - p.tx, 2 * cy - p.ty) for p in sol.placements])
    a, b = xrange_(inst, out)
    return shifted(out, -a)


def with_rot(inst, lib):
    out = dict(lib)
    for n, (sol, k, w) in lib.items():
        r = rot180(inst, sol); a, b = xrange_(inst, r)
        out[n + "R"] = (r, k, b - a)
    return out
