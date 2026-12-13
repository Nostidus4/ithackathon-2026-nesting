"""Gap-targeted LNS driver.  usage: lns.py <set> <tag> [--ta 35 --tb 300 --tw 6 --ti 14 --seed 0]"""
from __future__ import annotations
import argparse, json, os, random, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from lnslib import *

WIN_W = [300.0, 500.0, 800.0]


def density_map(inst, pls, cell=50.0, xmax=None):
    polys = [pl_poly(inst, p) for p in pls]
    xm = xmax or max(q.bounds[2] for q in polys)
    nc = int(math.ceil(xm / cell))
    D = np.zeros(nc)
    for q in polys:
        b = q.bounds
        for c in range(max(0, int(b[0] // cell)), min(nc, int(b[2] // cell) + 1)):
            D[c] += shapely.clip_by_rect(q, c * cell, -1, (c + 1) * cell, inst.W + 1).area
    return D / (cell * inst.W)


def cx_of(inst, pls):
    return np.array([pl_poly(inst, p).centroid.x for p in pls])


def pick_window(inst, pls, tabu, rng, cell=50.0):
    D = density_map(inst, pls, cell)
    nc = len(D)
    cands = []
    for w in WIN_W:
        k = int(w / cell)
        for s in range(0, max(1, nc - k + 1)):
            a, b = s * cell, (s + k) * cell
            if any(abs(a - ta) < cell and abs(b - tb) < cell for ta, tb in tabu):
                continue
            cands.append((D[s:s + k].mean(), a, b))
    if not cands:
        return None
    cands.sort()
    top = cands[:6]
    d, a, b = rng.choice(top)
    return a, b, d


def total_len(inst, pls):
    return max(pl_poly(inst, p).bounds[2] for p in pls)


def split(inst, pls, a, b):
    cx = cx_of(inst, pls)
    left = [p for p, c in zip(pls, cx) if c < a]
    mid = [p for p, c in zip(pls, cx) if a <= c < b]
    right = [p for p, c in zip(pls, cx) if c >= b]
    return left, mid, right


def try_window(inst, pls, a, b, tw, wd, seed, extra=(), L=None):
    left, mid, right = split(inst, pls, a, b)
    if len(mid) < 3:
        return None, dict(skip="few")
    old = total_len(inst, pls)
    orig_x1 = xb(inst, mid)[1]
    res, wall = sub_sparrow(inst, mid, list(extra), tw, wd, seed=seed)
    if res is None:
        return None, dict(skip="sparrow_fail", wall=wall)
    x0, x1 = xb(inst, res)
    res = shift(res, -x0)
    mid2, right2, xm = glue(inst, left, res, right, orig_x1)
    new = left + mid2 + right2
    # cheap validity check on changed parts
    g1 = min_gap_changed(inst, mid2, left + right2)
    g2 = min_gap_changed(inst, right2, left) if right2 and left else 1e9
    info = dict(a=a, b=b, nmid=len(mid), old=old, new=xm, wall=wall, gap=min(g1, g2))
    return (new, xm, min(g1, g2)), info


def run_phase(inst, pls, budget, st, tw, ti, rng, wd, events, t_off, L=6000.0):
    """run LNS on pls for `budget` seconds (wall); returns pls. st: dict state (tabu, counters)."""
    t0 = time.time()
    kit = []
    for t in inst.pieces:
        kit += [t.index] * t.quantity
    n_kits = len(pls) // len(kit)
    while True:
        rem = budget - (time.time() - t0)
        cur = total_len(inst, pls)
        slack = L - cur
        kl = cur / n_kits
        # insertion policy: realistic phase -> windows first, one insertion at the end; long phase -> 1 insertion per 2 windows
        if st["mode"] == "a":
            want_ins = rem < ti + 6 and st["n_ins_phase"] == 0
        else:
            want_ins = (st["n_try"] + st["n_ins"]) % 3 == 2
        if want_ins and rem >= 5:
            tt = min(ti, rem - 0.5)
            wt = rng.choice([500.0, 700.0, 900.0])
            a = max(0.0, cur - wt)
            res, info = try_window(inst, pls, a, 1e9, tt, f"{wd}/ins", rng.randrange(1000), extra=kit)
            st["n_ins"] += 1; st["n_ins_phase"] += 1
            ok = res is not None and res[1] <= L - 0.001 and res[2] >= 1.0005
            events.append(dict(t=round(time.time() - t_off, 1), kind="ins", ok=bool(ok), **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in info.items()}))
            if ok:
                pls = res[0]; n_kits += 1; st["ins_ok"] += 1; st["tabu"].clear()
            continue
        if rem < 4:
            break
        w = pick_window(inst, pls, st["tabu"], rng)
        if w is None:
            st["tabu"].clear(); continue
        a, b, d = w
        tt = min(tw, rem - 0.5)
        res, info = try_window(inst, pls, a, b, tt, f"{wd}/win", rng.randrange(1000))
        st["n_try"] += 1
        acc = res is not None and res[2] >= 1.0005 and res[1] < cur - 0.05
        events.append(dict(t=round(time.time() - t_off, 1), kind="win", ok=bool(acc), dens=round(d, 3), **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in info.items()}))
        if acc:
            st["n_acc"] += 1
            st["saved"] += cur - res[1]
            pls = res[0]; st["tabu"].clear()
        else:
            st["tabu"].append((a, b))
    return pls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("tag")
    ap.add_argument("--ta", type=float, default=35); ap.add_argument("--tb", type=float, default=300)
    ap.add_argument("--tw", type=float, default=6); ap.add_argument("--ti", type=float, default=14)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--src", default="results/bench/h3/p3")
    a = ap.parse_args()
    inst = load_instance(inst_path(a.set))
    out_dir = f"{ROOT}/results/bench/lns_{a.tag}/{a.set}"
    os.makedirs(out_dir, exist_ok=True)
    sol0 = Solution.read_json(inst, f"{ROOT}/{a.src}/{a.set}/solution_ours.json")
    pls = list(sol0.placements)
    n0 = sol0.n_sets
    rng = random.Random(a.seed)
    st = dict(tabu=[], n_try=0, n_acc=0, saved=0.0, n_ins=0, ins_ok=0, ins_fail_at=1e9 + 1e9)
    st["ins_fail_at"] = 2e9
    events = []
    L0 = total_len(inst, pls)
    T0 = time.time()
    rec = dict(set=a.set, n0=n0, UB=inst.UB_area, len0=L0)
    snaps = {}
    for name, bud in (("a", a.ta), ("b", a.tb - a.ta)):
        if bud <= 0: continue
        st["mode"] = name; st["n_ins_phase"] = 0
        pls = run_phase(inst, pls, bud, st, a.tw, a.ti, rng, out_dir, events, T0)
        n_now = len(pls) // inst.pieces_per_set
        snaps[name] = (list(pls), n_now, total_len(inst, pls), time.time() - T0)
        rec[f"{name}_n"] = n_now; rec[f"{name}_len"] = total_len(inst, pls); rec[f"{name}_t"] = round(time.time() - T0, 1)
        if name == "a":
            rec.update(a_try=st["n_try"], a_acc=st["n_acc"], a_ins=st["n_ins"], a_ins_ok=st["ins_ok"])
        # write
        s = Solution(list(pls))
        # reassign set ids per type counters
        cnt = {}; q = []
        for p in pls:
            k = cnt.get(p.type_index, 0); cnt[p.type_index] = k + 1
            q.append(Placement(k // inst.pieces[p.type_index].quantity, p.type_index, p.theta, p.tx, p.ty))
        s = fix_y(inst, Solution(q).complete_sets(inst))
        f = finalize(inst, s)
        rec[f"{name}_final"] = f
        s.write_json(inst, f"{out_dir}/solution_{name}.json")
    rec.update(n_try=st["n_try"], n_acc=st["n_acc"], n_ins=st["n_ins"], ins_ok=st["ins_ok"], saved=round(st["saved"], 2))
    rec["events"] = events
    print(json.dumps(rec), flush=True)
    with open(f"{ROOT}/results/bench/lns_{a.tag}.jsonl", "a") as fo:
        fo.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
