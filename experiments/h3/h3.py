"""H3 pipeline: kit-aware sparrow.  Total wall budget 120 s per instance (all stages).

Stage A  probe blocks of k kits (k in KS) with sparrow (short runs)             [tA s each]
Stage A2 compose a sequence of blocks (DP over pairwise sliding offsets) -> n_a kits, length <= 6000   (H3a)
Stage B  warm start (H3b): n_a+1 kits = composed layout + extra 1-kit block, x-squeezed to width 6000, sparrow
         separates/explores from it for the remaining time; accept if valid & fits.
usage: h3.py <set> <tag> [--tA 12] [--ks 1,2,3] [--no-b]
"""
from __future__ import annotations
import argparse, itertools, json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from h3lib import *


def block_info(inst, sol):
    ps = polys(inst, sol)
    u = unary_union(ps)
    x0, x1 = u.bounds[0], u.bounds[2]
    return ps, u, x0, x1


def normalise(inst, sol):
    """shift so min x of block = 0"""
    x0, _ = xrange_(inst, sol)
    return shifted(sol, -x0)


def pair_offset(inst, A, B):
    """minimal dx of B's origin relative to A's origin (both normalised, x0=0)."""
    pa, ua, a0, a1 = block_info(inst, A)
    pb, ub, b0, b1 = block_info(inst, B)
    return slide_left(ua, pb, a1 + GAP + 0.01 - b0, floor=a0 - (b1 - b0))


def compose(inst, lib, L=6000.0):
    """lib: {name: (sol normalised, nk, width)}.  DP over sequences maximizing kits with total extent <= L.
    returns list of block names."""
    names = list(lib)
    off = {(a, b): pair_offset(inst, lib[a][0], lib[b][0]) for a in names for b in names}
    best = {}   # (kits, last) -> (extent_start_of_last, seq)
    # state: x position of last block origin; extent = x + width(last)
    frontier = {}
    for a in names:
        frontier[(lib[a][1], a)] = (0.0, [a])
    allst = dict(frontier)
    changed = True
    while changed:
        changed = False
        for (k, last), (x, seq) in list(allst.items()):
            for b in names:
                nx = x + off[(last, b)]
                if nx + lib[b][2] > L:
                    continue
                key = (k + lib[b][1], b)
                if key not in allst or nx < allst[key][0]:
                    allst[key] = (nx, seq + [b]); changed = True
    if not allst:
        return []
    kmax = max(k for k, _ in allst)
    cands = [(v[0], v[1]) for (k, _), v in allst.items() if k == kmax]
    return min(cands)[1]


def assemble(inst, lib, seq):
    out = Solution()
    kit = 0
    placed = None
    for name in seq:
        blk, nk, w = lib[name]
        ps = polys(inst, blk)
        if placed is None:
            dx = 0.0
            u = None
        else:
            bx0, bx1 = unary_union(placed).bounds[0], unary_union(placed).bounds[2]
            u = unary_union(placed)
            dx = slide_left(u, ps, bx1 + GAP + 0.01, floor=bx0 - w)
        out.placements += shifted(blk, dx, kit).placements
        kit += nk
        placed = (placed or []) + polys(inst, shifted(blk, dx))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("tag")
    ap.add_argument("--tA", type=float, default=11)
    ap.add_argument("--ks", default="1,2,3")
    ap.add_argument("--total", type=float, default=120)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-b", action="store_true")
    a = ap.parse_args()
    inst = load_instance(inst_path(a.set))
    wd = f"{ROOT}/results/bench/h3/{a.tag}/{a.set}"
    os.makedirs(wd, exist_ok=True)
    t0 = time.time()
    log = dict(set=a.set, UB=inst.UB_area, tag=a.tag, stages=[])
    lib = {}
    for k in map(int, a.ks.split(",")):
        r = sp_run(inst, k, a.tA, f"{wd}/blk{k}", seed=a.seed)
        if not r["ok"]:
            continue
        blk = normalise(inst, r["sol"])
        _, _, x0, x1 = block_info(inst, blk)
        lib[f"b{k}"] = (blk, k, x1)
        log["stages"].append(dict(stage="blk", k=k, width=x1, per_kit=x1 / k))
    seq = compose(inst, lib)
    sol = assemble(inst, lib, seq)
    sol = fix_y(inst, sol)
    fa = finalize(inst, sol)
    fa["seq"] = seq; fa["t"] = time.time() - t0
    log["H3a"] = fa
    best = sol if (fa["valid"] and fa["fits"]) else Solution()
    best_n = fa["n"] if (fa["valid"] and fa["fits"]) else 0
    log["best_n_a"] = best_n
    if not a.no_b and best_n > 0 and "b1" in lib:
        rem = a.total - (time.time() - t0) - 18
        if rem > 10:
            # warm start n+1: composed layout + extra single-kit block on the right, x-squeezed to the target width
            n = best_n
            lo, hi = xrange_(inst, best)
            b1 = lib["b1"][0]
            ext = shifted(b1, hi + GAP + 0.02, n)
            init = Solution(best.placements + ext.placements)
            _, xe = xrange_(inst, init)
            target = inst.L - 0.02
            f = target / xe
            init = Solution([Placement(p.set_id, p.type_index, p.theta, p.tx * f, p.ty) for p in init.placements])
            r = sp_run(inst, n + 1, rem, f"{wd}/warm", seed=a.seed, init=init, init_width=inst.L + 2 * SEP - 0.01)
            fb = dict(target_kits=n + 1, rem=rem, ok=r["ok"])
            if r["ok"]:
                fbb = finalize(inst, r["sol"])
                fb.update(fbb)
                if fbb["valid"] and fbb["fits"] and fbb["n"] > best_n:
                    best, best_n = fix_y(inst, r["sol"].complete_sets(inst)), fbb["n"]
            log["H3b"] = fb
    log["final_n"] = best_n
    log["wall"] = time.time() - t0
    if best_n:
        best.write_json(inst, f"{wd}/solution_ours.json")
        v = finalize(inst, best)
        log["final"] = v
    print(json.dumps(log), flush=True)
    with open(f"{ROOT}/results/bench/h3/{a.tag}.jsonl", "a") as f:
        f.write(json.dumps(log) + "\n")


if __name__ == "__main__":
    main()
