"""GHFI-2: start from n+1 layout (H3a + blk1 rigid glue, xmax = 6000+e).  (1) relocate small pieces from the tail zone into
internal holes further left (hole inventory = box - union(buffered pieces)); (2) pinned-sparrow compress of the tail window
(patched sparrow, left pinned); repeat until xmax <= 6000 or out of time.
usage: ghfi2.py <set> <tag> [--ta 35 --tb 300 --tw 15]"""
from __future__ import annotations
import argparse, json, os, random, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from ghfi import *
from lnslib import sub_sparrow_pin, append_block, load_blk1, shift, TGT, STRtree
from lns import split, total_len
from lns2 import full_gap_ok, slide_right_group


def relocate_pass(inst, pls, zone, deadline, rng, max_moves=40):
    """move tail-zone pieces into holes left of the zone.  returns (new pls, n_moved, area_moved)."""
    cur = total_len(inst, pls)
    x_zone = cur - zone
    moved = 0; area = 0.0
    polys = [pl_poly(inst, p) for p in pls]
    cx = np.array([q.centroid.x for q in polys])
    idxs = [i for i in range(len(pls)) if cx[i] > x_zone]
    idxs.sort(key=lambda i: polys[i].area)
    F = build_free(inst, pls, Lx=cur + 5)
    pls = list(pls)
    for i in idxs:
        if time.time() > deadline or moved >= max_moves:
            break
        p = pls[i]
        if p is None:
            continue
        q = polys[i]
        # holes available to p: comps (without p) located left of zone
        grown = q.buffer(BUF + 0.5, quad_segs=4)
        near = [polys[j] for j in range(len(pls)) if pls[j] is not None and j != i and polys[j].distance(q) < 3 * BUF + 2]
        local = grown.difference(unary_union([o.buffer(BUF, quad_segs=4) for o in near])) if near else grown
        comps = [c for c in comps_of(F) if c.bounds[2] < x_zone + 60 and c.area >= q.area]
        if not comps:
            continue
        fl = Filler.__new__(Filler)
        fl.inst = inst; fl.angs = [2 * math.pi * k / 36 for k in range(36)]; fl.tail_step = 5.0; fl.rot_cache = {}
        fl.comps = sorted(comps, key=lambda c: c.area)
        fl.pls = []
        pl = fl.place(p.type_index, p.set_id)
        if pl is None:
            continue
        newpoly = pl_poly(inst, pl)
        # update F: add freed local area, subtract new piece
        F = F.union(local).difference(newpoly.buffer(BUF, quad_segs=4))
        pls[i] = pl; polys[i] = newpoly
        moved += 1; area += q.area
    return pls, moved, area


def tail_compress(inst, pls, wt, tw, wd, seed):
    cur = total_len(inst, pls)
    left, mid, right = split(inst, pls, max(0.0, cur - wt), 1e9)
    res = sub_sparrow_pin(inst, left, mid, [], tw, wd, seed=seed)
    if res[0] is None:
        return pls, cur
    new = left + res[0]
    xm = total_len(inst, new)
    if xm < cur - 0.01 and full_gap_ok(inst, new):
        return new, xm
    return pls, cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("tag")
    ap.add_argument("--ta", type=float, default=35); ap.add_argument("--tb", type=float, default=300)
    ap.add_argument("--tw", type=float, default=15); ap.add_argument("--zone", type=float, default=700)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    inst = load_instance(inst_path(a.set))
    out_dir = f"{ROOT}/results/bench/lns_{a.tag}/{a.set}"
    os.makedirs(out_dir, exist_ok=True)
    sol0 = Solution.read_json(inst, f"{ROOT}/results/bench/h3/p3/{a.set}/solution_ours.json")
    n0 = sol0.n_sets
    ids = {s: i for i, s in enumerate(sorted({p.set_id for p in sol0.placements}))}
    pls0 = [Placement(ids[p.set_id], p.type_index, p.theta, p.tx, p.ty) for p in sol0.placements]
    blk = [Placement(n0, p.type_index, p.theta, p.tx, p.ty) for p in load_blk1(inst, a.set)]
    pls, xm0 = append_block(inst, pls0, blk)
    rng = random.Random(a.seed)
    rec = dict(set=a.set, n0=n0, UB=inst.UB_area, excess0=xm0 - L)
    T0 = time.time(); ev = []
    cur = xm0; succ_t = None; it = 0
    while cur > L - 0.002:
        el = time.time() - T0
        budget_end = a.ta if el < a.ta else a.tb
        rem = budget_end - el
        if rem < 8:
            if el < a.ta:
                T0 -= rem + 0.01; ev.append(dict(t=round(el, 1), kind="skip_to_b")); continue
            break
        t1 = time.time()
        zone = rng.choice([a.zone, a.zone * 1.4]) if it else a.zone
        npls, moved, area = relocate_pass(inst, pls, zone, time.time() + max(3, rem * 0.4), rng)
        t_rel = time.time() - t1
        pls_try = npls
        x_after_rel = total_len(inst, pls_try)
        tw = min(a.tw, budget_end - (time.time() - T0) - 4)
        if tw < 4:
            break
        t2 = time.time()
        pls_try, xm = tail_compress(inst, pls_try, zone + 100, tw, f"{out_dir}/w", rng.randrange(1000))
        ok = xm < cur - 0.01 and full_gap_ok(inst, pls_try)
        ev.append(dict(t=round(time.time() - T0, 1), it=it, moved=moved, area_moved_kit=round(area / inst.A_set, 3),
                       t_rel=round(t_rel, 1), x_before=round(cur, 2), x_after_rel=round(x_after_rel, 2), x_after_sparrow=round(xm, 2), accepted=bool(ok)))
        if ok:
            pls, cur = pls_try, xm
        it += 1
        if cur <= L - 0.002:
            succ_t = time.time() - T0
    rec.update(final_excess=cur - L, succ_t=succ_t, elapsed=round(time.time() - T0, 1), iters=it, saved=rec["excess0"] - (cur - L))
    cnt = {}; q = []
    for p in pls:
        k = cnt.get(p.type_index, 0); cnt[p.type_index] = k + 1
        q.append(Placement(k // inst.pieces[p.type_index].quantity, p.type_index, p.theta, p.tx, p.ty))
    s = fix_y(inst, Solution(q).complete_sets(inst))
    f = finalize(inst, s)
    rec["final_check"] = f
    rec["success"] = bool(succ_t is not None and f["valid"] and f["xmax"] <= L and f["n"] == n0 + 1)
    if rec["success"]:
        s.write_json(inst, f"{out_dir}/solution_lns.json")
    rec["events"] = ev
    print(json.dumps(rec), flush=True)
    with open(f"{ROOT}/results/bench/lns_{a.tag}.jsonl", "a") as fo:
        fo.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
