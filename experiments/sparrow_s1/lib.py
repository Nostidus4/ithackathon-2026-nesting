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
    sol, xmax = from_sparrow(inst, n_target, out)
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
            if not o.get("valid"):
                r[f"oracle_{k}_codes"] = o.get("codes")
    return r, sol


def run_sparrow(sset, n, tag, tlim=None, expl=None, cmpr=None, binname=os.environ.get("S1_BIN", "simd"), workers=WORKERS,
                snaps=None, seed=SEED, keep_sol=True):
    inst = load_instance(inst_path(sset))
    d = f"{OUT}/{tag}/{sset}_n{n}"
    os.makedirs(d, exist_ok=True)
    inp = f"{d}/input.json"
    json.dump(to_sparrow(inst, n), open(inp, "w"))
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
