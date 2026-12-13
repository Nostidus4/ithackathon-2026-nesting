"""H3d: rolling-horizon interlocking block packing with pinned-obstacle sparrow (external/sparrow_lns engine).
Block 1: free sparrow (k0 kits).  Next blocks: k kits free + previous pieces in last D mm PINNED; sparrow minimises strip.
usage: h3d.py <set> <tag> [--k 2] [--D 450] [--budget 100] [--blocks 9]"""
from __future__ import annotations
import argparse, json, os, sys, time, math
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/lns")
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
import lnslib
from lnslib import *   # noqa
from h3lib import sp_run  # noqa
import h3lib

ROOT = "/Users/mac/Documents/ITHackathon"
lnslib.BIN2 = os.environ.get("H3D_BIN", f"{ROOT}/external/sparrow_lns/target/release/sparrow")
L = 6000.0


def xmax_of(inst, pls):
    return max(pl_poly(inst, p).bounds[2] for p in pls)


def kit_types(inst, k):
    out = []
    for t in inst.pieces:
        out += [t.index] * (t.quantity * k)
    return out


def assign_kits(inst, pls, kit_off):
    cnt = {}
    res = []
    for p in pls:
        c = cnt.get(p.type_index, 0); cnt[p.type_index] = c + 1
        res.append(Placement(kit_off + c // inst.pieces[p.type_index].quantity, p.type_index, p.theta, p.tx, p.ty))
    return res


def add_block(inst, cur, k, D, tb, wd, seed, tpl, delta=0.0):
    """returns (new_pls_list(Placement, with kit ids), new_xmax, info) or None"""
    xm = xmax_of(inst, cur)
    x0 = max(0.0, xm - D)
    P = [(p, pl_poly(inst, p).bounds) for p in cur]
    pinned = [p for p, b in P if b[2] > x0 - 1.01]
    # shift so window wall = 0
    sh = [Placement(p.set_id, p.type_index, p.theta, p.tx - x0, p.ty) for p in pinned]
    both, xrig = append_block(inst, cur, tpl)
    mid0 = both[len(cur):]
    xrig_inc = xrig - xm
    mid_sh = [Placement(0, p.type_index, p.theta, p.tx - x0 - delta, p.ty) for p in mid0]
    res = sub_sparrow_pin(inst, sh, mid_sh, [], tb, wd, seed=seed)
    if res[0] is None:
        return None
    new, wall, ex = res
    new = [Placement(0, p.type_index, p.theta, p.tx + x0, p.ty) for p in new]
    if len(new) != len(mid0):
        return None
    P = [pl_poly(inst, p) for p in pinned + new]
    from shapely import STRtree
    tr = STRtree(P); ii, jj = tr.query(P, predicate="dwithin", distance=1.0003)
    for u, v in zip(ii, jj):
        if u < v and (u >= len(pinned) or v >= len(pinned)) and P[u].distance(P[v]) < 1.0003:
            return None
    nb = assign_kits(inst, new, max(p.set_id for p in cur) + 1)
    return nb, xmax_of(inst, nb), dict(rigid_inc=xrig_inc, wall=wall, npin=len(pinned), width_out=ex["width_out"], width0=ex["width0"], x0=x0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("tag")
    ap.add_argument("--k", type=int, default=0)       # 0 = auto from --blocks
    ap.add_argument("--blocks", type=int, default=9)
    ap.add_argument("--D", type=float, default=450)
    ap.add_argument("--budget", type=float, default=100)
    ap.add_argument("--t0blk", type=float, default=10)
    ap.add_argument("--delta", type=float, default=0.0)
    ap.add_argument("--ovh", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    inst = load_instance(inst_path(a.set))
    wd = f"{ROOT}/results/bench/h3d_{a.tag}/{a.set}"
    os.makedirs(wd, exist_ok=True)
    T0 = time.time()
    log = dict(set=a.set, UB=inst.UB_area, tag=a.tag, args=vars(a), blocks=[])
    # block 1: probe k=2 (free sparrow, BIN h3) -> per-kit width estimate
    k0 = a.k
    if k0 == 0:
        w1 = [json.loads(l) for l in open(f"{ROOT}/results/bench/h3/p3.jsonl") if json.loads(l)["set"] == a.set][0]["stages"][0]["width"]
        k0 = max(1, round(L / w1 / a.blocks))
    r = sp_run(inst, k0, a.t0blk, f"{wd}/blk0", seed=a.seed)
    if not r["ok"]:
        log["err"] = r.get("err"); print(json.dumps(log)); return
    sol0 = r["sol"]
    cur = [Placement(p.set_id, p.type_index, p.theta, p.tx, p.ty) for p in sol0.placements]
    x0min = min(pl_poly(inst, p).bounds[0] for p in cur)
    cur = [Placement(p.set_id, p.type_index, p.theta, p.tx - x0min, p.ty) for p in cur]
    tpl = list(cur)
    wpk = xmax_of(inst, cur) / k0
    kits = k0
    log["blocks"].append(dict(k=k0, xmax=xmax_of(inst, cur), t=time.time() - T0))
    k = k0
    log["k"] = k; log["wpk"] = wpk
    tpls = {k0: tpl}
    bi = 0
    fails = 0
    while True:
        el = time.time() - T0
        xm = xmax_of(inst, cur)
        rem_blocks = max(1.0, (L - xm) / (k * wpk * 0.97))
        tb = (a.budget - el) / rem_blocks - a.ovh
        if a.budget - el < 6:
            break
        tb = max(2.0, min(14.0, tb))
        kk = k
        # last block: if remaining length is less than k kits, use fewer
        while kk > 1 and (L - xm) < kk * wpk * 0.9:
            kk -= 1
        if kk not in tpls:
            if a.budget - (time.time() - T0) < 14: break
            rr = sp_run(inst, kk, 5, f"{wd}/tpl{kk}", seed=a.seed)
            if not rr["ok"]: break
            tp = [Placement(q.set_id, q.type_index, q.theta, q.tx, q.ty) for q in rr["sol"].placements]
            mx = min(pl_poly(inst, q).bounds[0] for q in tp)
            tpls[kk] = [Placement(q.set_id, q.type_index, q.theta, q.tx - mx, q.ty) for q in tp]
        res = add_block(inst, cur, kk, a.D, tb, f"{wd}/b{bi}", a.seed + bi, tpls[kk], a.delta)
        bi += 1
        if res is None:
            fails += 1
            if fails > 2: break
            continue
        nb, nx, info = res
        info.update(k=kk, tb=tb, xmax=nx, inc=nx - xm, t=time.time() - T0, pw=xmax_of(inst, tpls[kk]))
        log["blocks"].append(info)
        if nx <= L - 0.02:
            cur = cur + nb; kits += kk
        else:
            info["rejected"] = True
            if kk > 1:
                k = kk - 1; continue
            break
        if (L - nx) < wpk * 0.8: break
    sol = Solution(cur)
    sol = fix_y(inst, sol.complete_sets(inst))
    fin = finalize(inst, sol)
    log["final"] = fin; log["final_n"] = fin["n"] if (fin["valid"] and fin["fits"]) else 0
    log["wall"] = time.time() - T0
    if log["final_n"]:
        sol.write_json(inst, f"{wd}/solution_ours.json")
    print(json.dumps(log), flush=True)
    with open(f"{ROOT}/results/bench/h3d_{a.tag}.jsonl", "a") as f:
        f.write(json.dumps(log) + "\n")


if __name__ == "__main__":
    main()
