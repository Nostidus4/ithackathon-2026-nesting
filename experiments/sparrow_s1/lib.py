"""S1: sparrow with more compute, peel-kits, phase split, ceiling runs."""
from __future__ import annotations
import glob, json, math, os, subprocess, sys, time

ROOT = "/Users/mac/Documents/ITHackathon"
sys.path.insert(0, f"{ROOT}/experiments/sparrow_ref")
sys.path.insert(0, f"{ROOT}/src")
from convert import SEP, from_sparrow, to_sparrow  # noqa: E402
from nesting.instance import load_instance  # noqa: E402
from nesting.solution import Solution, materialise  # noqa: E402
from nesting.validate import validate  # noqa: E402
from nesting.oracle import oracle_check_many  # noqa: E402
from nesting.oracle_repair import repair  # noqa: E402

EDGE = 0.002  # extra edge margin: sparrow f32 error puts items up to ~4e-4 outside the sheet otherwise


def to_sp(inst, n):
    d = to_sparrow(inst, n)
    d["strip_height"] = inst.W + 2.0 * SEP - 2.0 * EDGE
    return d


def from_sp(inst, n, out):
    return from_sparrow(inst, n, out, sep=SEP - EDGE)


BINS = {
    "old": f"{ROOT}/external/sparrow/target/release/sparrow",
    "native": f"{ROOT}/external_s1_native",  # placeholder, resolved below
}
BINS["native"] = f"{ROOT}/external/sparrow_s1/target_native/release/sparrow"
BINS["simd"] = f"{ROOT}/external/sparrow_s1/target_simd/release/sparrow"
OUT = f"{ROOT}/results/bench/sparrow_s1"
WORKERS = 6
SEED = 0


def inst_path(s):
    return f"{ROOT}/data/official_repo/train/{s}.json"


def uptime():
    return subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()


def peel(inst, sol: Solution, n_target: int):
    """Largest n' <= n_target s.t. removing (n_target-n') kits (per type the `quantity`
    right-most instances each) leaves xmax <= L. Returns (n', Solution, xmax) or (0,None,None)."""
    by_type = {}
    for pl in sol.placements:
        x = float(materialise(inst, pl)[:, 0].max())
        by_type.setdefault(pl.type_index, []).append((x, pl))
    for ti in by_type:
        by_type[ti].sort(key=lambda a: a[0])
    for k in range(n_target):
        nn = n_target - k
        xm = 0.0
        new = Solution()
        for ti, lst in by_type.items():
            q = inst.pieces[ti].quantity
            keep = lst[: nn * q]
            for j, (x, pl) in enumerate(keep):
                xm = max(xm, x)
                new.add(j // q, ti, pl.theta, pl.tx, pl.ty)
        if xm <= inst.L:
            return nn, new, xm
    return 0, None, None


def evaluate(inst, n_target, out_json_path, oracle=True):
    """Convert sparrow output -> raw (as-is) and peeled results with exact validation."""
    out = json.load(open(out_json_path))
    sol, xmax = from_sp(inst, n_target, out)
    r = dict(sp_strip_width=out["solution"]["strip_width"], sp_density=out["solution"]["density"],
             len=xmax, density_raw=n_target * inst.A_set / (xmax * inst.W), fits=xmax <= inst.L)
    v = validate(inst, sol.to_json_dict(inst))
    r["raw_valid"] = v["valid"]
    items = []
    if oracle and r["fits"]:
        items.append(("raw", sol))
    nn, ps, pxm = peel(inst, sol, n_target)
    r["peel_n"] = nn
    if ps is not None:
        pv = validate(inst, ps.to_json_dict(inst))
        r["peel_valid"] = pv["valid"]
        r["peel_len"] = pxm
        r["peel_density"] = nn * inst.A_set / (pxm * inst.W)
        r["peel_min_gap"] = pv["min_gap_found"]
        r["peel_errors"] = pv["errors"][:3]
        r["_peel_sol"] = ps
        if oracle:
            items.append(("peel", ps))
    if items:
        res = oracle_check_many([(inst, s_.to_json_dict(inst)) for _, s_ in items])
        for (k, _), o in zip(items, res):
            r[f"oracle_{k}"] = bool(o.get("valid"))
            exact_ok = r["raw_valid"] if k == "raw" else r["peel_valid"]
            if not (o.get("valid") and exact_ok):
                r[f"oracle_{k}_codes"] = o.get("codes")
                sj = dict(items)[k].to_json_dict(inst)
                fx, rep = repair(inst, sj)
                r[f"repair_{k}_ok"] = bool(rep["ok"])
                r[f"repair_{k}_disp"] = rep["max_displacement"]
                r[f"_fixed_{k}"] = fx
    return r, sol


def run_sparrow(sset, n, tag, tlim=None, expl=None, cmpr=None, binname=os.environ.get("S1_BIN", "simd"), workers=WORKERS,
                snaps=None, seed=SEED, keep_sol=True):
    inst = load_instance(inst_path(sset))
    d = f"{OUT}/{tag}/{sset}_n{n}"
    os.makedirs(d, exist_ok=True)
    inp = f"{d}/input.json"
    json.dump(to_sp(inst, n), open(inp, "w"))
    cmd = [BINS[binname], "-i", inp, "--workers", str(workers), "-s", str(seed)]
    cmd += ["-t", str(tlim)] if tlim else ["-e", str(expl), "-c", str(cmpr)]
    env = dict(os.environ)
    if snaps:
        env["SPARROW_SNAP_DIR"] = f"{d}/snaps"
        env["SPARROW_SNAP_TIMES"] = ",".join(str(s) for s in snaps)
    up0 = uptime()
    t0 = time.time()
    p = subprocess.run(cmd, cwd=d, capture_output=True, text=True, env=env)
    wall = time.time() - t0
    res = dict(set=sset, n_target=n, tag=tag, bin=binname, workers=workers, tlim=tlim, expl=expl, cmpr=cmpr,
               wall_s=round(wall, 1), uptime_start=up0, uptime_end=uptime(), rc=p.returncode, UB=inst.UB_area)
    name = f"{sset}_n{n}"
    outp = f"{d}/output/final_{name}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        res.update(status="crash", err=p.stderr[-500:])
        return res
    r, sol = evaluate(inst, n, outp)
    ps = r.pop("_peel_sol", None)
    for k in ("raw", "peel"):
        fx = r.pop(f"_fixed_{k}", None)
        if fx is not None and r.get(f"repair_{k}_ok"):
            json.dump(fx, open(f"{d}/{k}_repaired_output.json", "w"))
    res.update(r)
    res["status"] = "ok"
    res["fits"] = bool(res["fits"])
    # keep peeled solution (ours) if valid
    if ps is not None and res.get("peel_valid"):
        ps.write_json(inst, f"{d}/peeled_solution_ours.json")
    # snapshots
    if snaps:
        sn = {}
        for f in sorted(glob.glob(f"{d}/snaps/snap_*.json")):
            t = int(os.path.basename(f)[5:-5])
            try:
                rr, _ = evaluate(inst, n, f, oracle=False)
            except Exception as e:  # noqa
                continue
            rr.pop("_peel_sol", None)
            sn[t] = {k: rr.get(k) for k in ("sp_strip_width", "sp_density", "len", "fits", "peel_n", "peel_valid",
                                           "peel_len", "peel_density", "raw_valid")}
        res["snaps"] = sn
    subprocess.run(["rm", "-rf", f"{d}/output/sols_{name}"])
    return res


def log(res, tag):
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/{tag}.jsonl", "a") as f:
        f.write(json.dumps(res) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "snaps"}), flush=True)


def done_keys(tag):
    p = f"{OUT}/{tag}.jsonl"
    ks = set()
    if os.path.exists(p):
        for l in open(p):
            d = json.loads(l)
            ks.add((d["set"], d["n_target"]))
    return ks


# ---------------------------------------------------------------- b2: peel + warm-start
def peel_indices(inst, sol: Solution, n_target: int):
    """Like peel() but returns (n', kept indices into sol.placements) (largest n' with xmax<=L)."""
    by_type = {}
    for i, pl in enumerate(sol.placements):
        by_type.setdefault(pl.type_index, []).append((float(materialise(inst, pl)[:, 0].max()), i))
    for ti in by_type:
        by_type[ti].sort()
    for k in range(n_target):
        nn = n_target - k
        keep, xm = [], 0.0
        for ti, lst in by_type.items():
            q = inst.pieces[ti].quantity
            for x, i in lst[: nn * q]:
                keep.append(i)
                xm = max(xm, x)
        if xm <= inst.L:
            return nn, sorted(keep), xm
    return 0, [], None


def drop_kits_indices(inst, sol, nn):
    """Keep the nn*q left-most instances of every type (drop kits unconditionally, no length condition)."""
    by_type = {}
    for i, pl in enumerate(sol.placements):
        by_type.setdefault(pl.type_index, []).append((float(materialise(inst, pl)[:, 0].max()), i))
    keep = []
    for ti, lst in by_type.items():
        lst.sort()
        keep += [i for _, i in lst[: nn * inst.pieces[ti].quantity]]
    return sorted(keep)


def run_peel_warm(sset, n_target, tag, t1, t2, binname=os.environ.get("S1_BIN", "simd"), workers=WORKERS,
                  force_drop=False, frac_expl=None):
    """Stage 1: run n_target for t1 s. Peel to n'. Stage 2: warm start sparrow for n' from the peeled
    layout for t2 s (global -t). Total budget t1+t2."""
    inst = load_instance(inst_path(sset))
    if frac_expl is None:
        r1 = run_sparrow(sset, n_target, tag + "_s1", tlim=t1, binname=binname, workers=workers)
    else:
        e1 = int(t1 * frac_expl)
        r1 = run_sparrow(sset, n_target, tag + "_s1", expl=e1, cmpr=t1 - e1, binname=binname, workers=workers)
    res = dict(set=sset, n_target=n_target, tag=tag, t1=t1, t2=t2, UB=inst.UB_area, stage1=r1, status="ok",
               uptime_start=r1.get("uptime_start"))
    if r1.get("status") != "ok":
        res["status"] = "crash"
        return res
    if r1["fits"] and r1["raw_valid"]:
        res.update(final_n=n_target, final_len=r1["len"], final_valid=True, stage2=None, oracle=r1.get("oracle_raw"))
        res["wall_s"] = r1["wall_s"]
        return res
    d1 = f"{OUT}/{tag}_s1/{sset}_n{n_target}"
    out = json.load(open(f"{d1}/output/final_{sset}_n{n_target}.json"))
    sol, _ = from_sp(inst, n_target, out)
    nn, keep, xm = peel_indices(inst, sol, n_target)
    res["peel_n"] = nn
    if force_drop:  # drop exactly one kit and let sparrow compress the remainder
        nn = n_target - 1
        keep = drop_kits_indices(inst, sol, nn)
    if nn == 0:
        res.update(final_n=0, final_valid=False)
        return res
    warm = to_sp(inst, nn)
    layout = dict(out["solution"]["layout"])
    layout["placed_items"] = [out["solution"]["layout"]["placed_items"][i] for i in keep]
    warm["solution"] = dict(strip_width=out["solution"]["strip_width"], layout=layout,
                            density=out["solution"]["density"], run_time_sec=0)
    d2 = f"{OUT}/{tag}/{sset}_n{nn}"
    os.makedirs(d2, exist_ok=True)
    json.dump(warm, open(f"{d2}/input.json", "w"))
    up0 = uptime()
    t0 = time.time()
    tcmd = ["-t", str(t2)] if frac_expl is None else ["-e", str(int(t2 * frac_expl)), "-c", str(t2 - int(t2 * frac_expl))]
    p = subprocess.run([BINS[binname], "-i", f"{d2}/input.json"] + tcmd + ["--workers", str(workers), "-s", str(SEED)],
                       cwd=d2, capture_output=True, text=True)
    res["wall_s"] = round(r1["wall_s"] + time.time() - t0, 1)
    res["uptime2"] = up0
    outp = f"{d2}/output/final_{sset}_n{nn}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        res.update(status="crash2", err=p.stderr[-400:])
        return res
    r2, sol2 = evaluate(inst, nn, outp)
    ps = r2.pop("_peel_sol", None)
    for k in ("raw", "peel"):
        r2.pop(f"_fixed_{k}", None)
    res["stage2"] = r2
    # final n: nn if fits; else peeled n of stage 2 (nn-1..), take best valid
    if r2["fits"] and r2["raw_valid"]:
        res.update(final_n=nn, final_len=r2["len"], final_valid=True, oracle=r2.get("oracle_raw"))
    elif ps is not None and r2.get("peel_valid"):
        res.update(final_n=r2["peel_n"], final_len=r2["peel_len"], final_valid=True, oracle=r2.get("oracle_peel"))
    else:
        res.update(final_n=0, final_valid=False)
    return res


def drop_warm_from_final(sset, n_target, src_out_json, tag, t2, drop=1, binname=os.environ.get("S1_BIN", "simd"),
                         workers=WORKERS):
    """From an existing (long-run) final layout for n_target: drop `drop` kits unconditionally, warm start
    sparrow for t2 s (global -t). Evaluate the result (raw if fits else peel)."""
    inst = load_instance(inst_path(sset))
    out = json.load(open(src_out_json))
    sol, _ = from_sp(inst, n_target, out)
    nn = n_target - drop
    keep = drop_kits_indices(inst, sol, nn)
    warm = to_sp(inst, nn)
    layout = dict(out["solution"]["layout"])
    layout["placed_items"] = [out["solution"]["layout"]["placed_items"][i] for i in keep]
    warm["solution"] = dict(strip_width=out["solution"]["strip_width"], layout=layout,
                            density=out["solution"]["density"], run_time_sec=0)
    d2 = f"{OUT}/{tag}/{sset}_n{nn}"
    os.makedirs(d2, exist_ok=True)
    json.dump(warm, open(f"{d2}/input.json", "w"))
    up0 = uptime(); t0 = time.time()
    p = subprocess.run([BINS[binname], "-i", f"{d2}/input.json", "-t", str(t2), "--workers", str(workers), "-s", str(SEED)],
                       cwd=d2, capture_output=True, text=True)
    res = dict(set=sset, n_target=n_target, n_after_drop=nn, tag=tag, t2=t2, UB=inst.UB_area, uptime_start=up0,
               wall_s=round(time.time() - t0, 1))
    outp = f"{d2}/output/final_{sset}_n{nn}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        res.update(status="crash", err=p.stderr[-400:]); return res
    r2, _ = evaluate(inst, nn, outp)
    ps = r2.pop("_peel_sol", None)
    fx = {k: r2.pop(f"_fixed_{k}", None) for k in ("raw", "peel")}
    res.update(r2); res["status"] = "ok"
    if r2["fits"] and (r2["raw_valid"] and r2.get("oracle_raw") or r2.get("repair_raw_ok")):
        res.update(final_n=nn, final_len=r2["len"], final_ok=True)
    elif r2.get("peel_valid") and (r2.get("oracle_peel") or r2.get("repair_peel_ok")):
        res.update(final_n=r2["peel_n"], final_len=r2["peel_len"], final_ok=True)
    else:
        res.update(final_n=0, final_ok=False)
    return res
