"""Compose with a periodic block: DP like h3.compose but off[(p,p)] = P exactly (rigid slide for every other pair)."""
from __future__ import annotations
import sys, json
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3e")
from analyze import *      # load, block, h3, SETS, h3lib stuff
from h3 import pair_offset
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair


def compose_p(inst, lib, Pp, L=6000.0):
    names = list(lib)
    off = {(a, b): pair_offset(inst, lib[a][0], lib[b][0]) for a in names for b in names}
    if "p" in lib:
        off[("p", "p")] = min(off[("p", "p")], Pp)
    allst = {(lib[a][1], a): (0.0, [a]) for a in names}
    ch = True
    while ch:
        ch = False
        for (k, last), (x, seq) in list(allst.items()):
            for b in names:
                nx = x + off[(last, b)]
                if nx + lib[b][2] > L: continue
                key = (k + lib[b][1], b)
                if key not in allst or nx < allst[key][0]:
                    allst[key] = (nx, seq + [b]); ch = True
    kmax = max(k for k, _ in allst)
    return min((v[0], v[1]) for (k, _), v in allst.items() if k == kmax)[1], kmax


def assemble_p(inst, lib, seq, Pp):
    out = Solution(); kit = 0; placed = None; prev = None; xprev = 0.0
    for name in seq:
        blk, nk, w = lib[name]
        ps = polys(inst, blk)
        if placed is None:
            dx = 0.0
        elif prev == "p" and name == "p":
            dx = xprev + Pp
        else:
            u = unary_union(placed)
            dx = slide_left(u, ps, u.bounds[2] + GAP + 0.01, floor=u.bounds[0] - w)
        out.placements += shifted(blk, dx, kit).placements
        kit += nk
        placed = (placed or []) + polys(inst, shifted(blk, dx))
        prev, xprev = name, dx
    return out


def check(inst, sol, repair_ok=True):
    sol = fix_y(inst, sol.complete_sets(inst))
    f = finalize(inst, sol)
    j = sol.to_json_dict(inst)
    o = oracle_check_many([(inst, j)])[0]
    res = dict(n=f["n"], exact=f["valid"], fits=f["fits"], min_gap=f["min_gap"], xmax=f["xmax"], oracle_raw=o["valid"])
    ok = f["valid"] and f["fits"] and o["valid"]
    if not o["valid"] and f["valid"] and f["fits"] and repair_ok:
        fx, rep = repair(inst, j)
        e2 = validate(inst, fx, method="exact"); o2 = oracle_check_many([(inst, fx)])[0]
        res.update(rep_ok=rep["ok"], exact_after=e2["valid"], oracle_after=o2["valid"])
        ok = e2["valid"] and o2["valid"]
    res["final_ok"] = bool(ok)
    return res


def compose_and_check(inst, s, Bp, Pp, wp, kp, R=None, do_check=True):
    R = R or load()
    lib = {}
    for k in (1, 2):
        blk, w = block(s, k, 80, 2, R)
        lib[f"b{k}"] = (blk, k, xrange_(inst, blk)[1])
    seq0 = h3.compose(inst, lib)
    n0 = sum(lib[b][1] for b in seq0)
    if Bp is not None:
        lib["p"] = (Bp, kp, xrange_(inst, Bp)[1])
    seq, n = compose_p(inst, lib, Pp)
    res = dict(n_base_dp=n0, n_p_dp=n, seq_p=seq, n_periodic_chain=seq.count("p"))
    if do_check:
        sol = assemble_p(inst, lib, seq, Pp)
        res.update(check(inst, sol))
    return res
