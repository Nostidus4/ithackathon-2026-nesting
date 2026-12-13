"""Gap-targeted LNS v2 (fixed-obstacle engine = patched sparrow with pinned items).
Start: H3a layout (n kits) + 1 extra kit (blk1 block, rigid glue) -> n+1 kits with xmax = 6000 + excess.
Loop: lowest-density window -> ruin (window pieces movable, rest pinned) -> sparrow recreate/compress (right group shifts
left) -> extra rigid left-slide of right group -> accept if xmax decreases.  Success when xmax <= 6000.
usage: lns2.py <set> <tag> [--ta 35 --tb 300 --tw 10 --seed 0]"""
from __future__ import annotations
import argparse, json, os, random, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from lnslib import *
from lns import density_map, cx_of, split, total_len

L = 6000.0


def slide_right_group(inst, fixed_pls, right, filt=400.0):
    """slide right group left (rigid, from its current position) until contact with fixed (pushing right first if needed)."""
    if not right:
        return right
    fp = [pl_poly(inst, p) for p in fixed_pls]
    rp = [pl_poly(inst, p) for p in right]
    rx0 = min(q.bounds[0] for q in rp)
    near = unary_union([q for q in fp if q.bounds[2] > rx0 - filt])
    ru = unary_union(rp)
    start = 0.0
    while near.distance(ru) < TGT and start < 500:
        start += 0.5
        ru = affinity.translate(unary_union(rp), start, 0)
    d = slide_left(near, rp, start, step=2.0, target=TGT, floor=start - 60.0)
    return shift(right, d)


def full_gap_ok(inst, pls, tol=1.0003):
    P = [pl_poly(inst, p) for p in pls]
    tree = STRtree(P)
    i, j = tree.query(P, predicate="dwithin", distance=tol)
    for a, b in zip(i, j):
        if a < b and P[a].distance(P[b]) < tol:
            return False
    return True


def win_attempt(inst, pls, a, b, tw, wd, seed):
    left, mid, right = split(inst, pls, a, b)
    if len(mid) < 3:
        return None, dict(skip="few")
    old = total_len(inst, pls)
    res = sub_sparrow_pin(inst, left, mid, right, tw, wd, seed=seed)
    if res[0] is None:
        return None, dict(skip="fail", wall=res[1])
    new_mid, wall, ex = res
    r2 = shift(right, ex["dr"])
    r3 = slide_right_group(inst, left + new_mid, r2)
    new = left + new_mid + r3
    xm = total_len(inst, new)
    dens_after = float(sum(pl_poly(inst, p).area for p in new_mid)) / ((max(pl_poly(inst, p).bounds[2] for p in new_mid) - min(pl_poly(inst, p).bounds[0] for p in new_mid)) * inst.W)
    dens_before = float(sum(pl_poly(inst, p).area for p in mid)) / ((max(pl_poly(inst, p).bounds[2] for p in mid) - min(pl_poly(inst, p).bounds[0] for p in mid)) * inst.W)
    return (new, xm), dict(win_saved=ex["width0"] - ex["width_out"], dens_bef=dens_before, dens_aft=dens_after, a=a, b=b, nmid=len(mid), nright=len(right), old=old, new=xm, wall=wall, dr=ex["dr"],
                           extra_slide=(sum(p.tx for p in r3) - sum(p.tx for p in r2)) / max(1, len(r3)))


def pick(inst, pls, tabu, rng, cur, cell=50.0):
    D = density_map(inst, pls, cell)
    nc = len(D)
    cands = []
    for w in (300.0, 500.0, 800.0):
        k = int(w / cell)
        for s in range(0, max(1, nc - k)):
            a, b = s * cell, (s + k) * cell
            if any(abs(a - ta) < cell and abs(b - tb) < cell for ta, tb in tabu):
                continue
            cands.append((float(D[s:s + k].mean()), a, b))
    cands.sort()
    if rng.random() < 0.3 or not cands:   # tail window
        wt = rng.choice([500.0, 800.0])
        return max(0.0, cur - wt), 1e9, 0.0
    c = rng.choice(cands[:6])
    return c[1], c[2], c[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("tag")
    ap.add_argument("--ta", type=float, default=35); ap.add_argument("--tb", type=float, default=300)
    ap.add_argument("--tw", type=float, default=10); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    inst = load_instance(inst_path(a.set))
    out_dir = f"{ROOT}/results/bench/lns_{a.tag}/{a.set}"
    os.makedirs(out_dir, exist_ok=True)
    sol0 = Solution.read_json(inst, f"{ROOT}/results/bench/h3/p3/{a.set}/solution_ours.json")
    pls0 = list(sol0.placements); n0 = sol0.n_sets
    blk = load_blk1(inst, a.set)
    pls, xm0 = append_block(inst, pls0, blk)
    rng = random.Random(a.seed)
    rec = dict(set=a.set, n0=n0, UB=inst.UB_area, len0=total_len(inst, pls0), excess0=xm0 - L, tw=a.tw)
    events = []
    tabu = []
    T0 = time.time()
    cur = total_len(inst, pls)
    succ_t = None
    n_try = n_acc = 0
    while time.time() - T0 < a.tb - 5 and cur > L - 0.002:
        el = time.time() - T0
        tw = a.tw
        if el < a.ta:
            rem = a.ta - el
            if rem < 7:           # not enough time to run a window within the realistic budget: idle-skip to phase b
                events.append(dict(t=round(el, 1), kind="skip_to_b")); T0 -= rem + 0.01; continue
            tw = min(tw, rem - 4)
        else:
            tw = min(tw, a.tb - el - 4)
            if tw < 4: break
        aa, bb, d = pick(inst, pls, tabu, rng, cur)
        res, info = win_attempt(inst, pls, aa, bb, tw, f"{out_dir}/win", rng.randrange(1000))
        n_try += 1
        acc = False; reason = info.get("skip", "")
        if res is not None:
            if res[1] >= cur - 0.05: reason = "no_saving"
            elif not full_gap_ok(inst, res[0]): reason = "gap_violation"
            else: acc = True; reason = "accepted"
        events.append(dict(t=round(time.time() - T0, 1), ok=acc, reason=reason, dens=round(d, 3),
                           **{k: (round(float(v), 2) if isinstance(v, (float, np.floating)) else v) for k, v in info.items()}))
        if acc:
            n_acc += 1; pls = res[0]; cur = res[1]; tabu.clear()
        else:
            tabu.append((aa, bb))
        if cur <= L - 0.002:
            succ_t = time.time() - T0
    rec.update(n_try=n_try, n_acc=n_acc, final_excess=cur - L, succ_t=succ_t, elapsed=round(time.time() - T0, 1),
               saved=rec["excess0"] - (cur - L))
    # finalize: if success -> n0+1 kits solution, validate; else report n0
    cnt = {}; q = []
    for p in pls:
        k = cnt.get(p.type_index, 0); cnt[p.type_index] = k + 1
        q.append(Placement(k // inst.pieces[p.type_index].quantity, p.type_index, p.theta, p.tx, p.ty))
    s = fix_y(inst, Solution(q).complete_sets(inst))
    f = finalize(inst, s)
    rec["final_check"] = f
    if succ_t is not None and f["valid"] and f["xmax"] <= L and f["n"] == n0 + 1:
        s.write_json(inst, f"{out_dir}/solution_lns.json")
        rec["success"] = True
    else:
        rec["success"] = False
    rec["events"] = events
    print(json.dumps(rec), flush=True)
    with open(f"{ROOT}/results/bench/lns_{a.tag}.jsonl", "a") as fo:
        fo.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
