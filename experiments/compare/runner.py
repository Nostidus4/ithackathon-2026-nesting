"""Fair comparison driver: kas vs sparrow(8 workers), same machine, same total wall budget T, one run at a time.

usage: runner.py plan            # print task count
       runner.py run [--only eb|ea] [--limit N]
Results (resumable) -> results/bench/compare/runs.jsonl, outputs -> results/bench/compare/out/<solver>/T<T>/<set>.json

Sparrow protocol under total budget T (documented in research/exp_compare_fair.md):
  up to 3 sparrow runs of s=(T-1)//3 s each (--workers 8, -s 0), n-kit instances (demand = qty*n),
  n0 = max(1,floor(0.80*UB)); next n via len-based estimate (same rule as experiments/sparrow_ref/run.py search);
  feasible = strip length <= L and exact Python validator valid; n = largest feasible n among the <=3 runs (0 if none).
"""
from __future__ import annotations
import json, os, subprocess, sys, time, shutil, math

ROOT = "/Users/mac/Documents/ITHackathon"
sys.path[:0] = [f"{ROOT}/src", f"{ROOT}/experiments/sparrow_ref"]
from convert import from_sparrow, to_sparrow  # noqa: E402
from nesting.instance import load_instance  # noqa: E402
from nesting.validate import validate  # noqa: E402

SPARROW = f"{ROOT}/external/sparrow/target/release/sparrow"
KAS = os.environ.get("KAS_BIN", f"{ROOT}/results/bench/compare/bin/kas")
OUT = os.environ.get("COMPARE_OUT", f"{ROOT}/results/bench/compare")
RUNS = f"{OUT}/runs.jsonl"
WORKERS = 8
SEED0 = int(os.environ.get("SPARROW_SEED", "0"))   # base sparrow seed; retry seed = SEED0+1 (default: 0 then 1, as before)
SPLIT = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))
MINI = SPLIT["mini_30"]
EA_SETS = list(SPLIT["dev"][:100]) + [s for s in MINI if s not in SPLIT["dev"][:100]]
TS = [10, 30, 60, 100]


def ipath(s): return f"{ROOT}/data/official_repo/train/{s}.json"


def load1():
    return round(os.getloadavg()[0], 1)


def run_kas(s, T, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    outp = f"{out_dir}/{s}.json"
    l0 = load1(); t0 = time.time()
    p = subprocess.run([KAS, "--input", ipath(s), "--output", outp, "--time", str(T), "--seed", "0"],
                       capture_output=True, text=True)
    wall = time.time() - t0
    inst = load_instance(ipath(s))
    r = dict(solver="kas", set=s, T=T, UB=inst.UB_area, wall=round(wall, 2), load_start=l0, load_end=load1(), rc=p.returncode)
    if p.returncode != 0 or not os.path.exists(outp):
        r.update(n=0, py_valid=False, status="crash", err=p.stderr[-300:]); return r
    v = validate(inst, outp)
    r.update(n=v["n"] if v["valid"] else 0, n_claimed=v["n"], py_valid=bool(v["valid"]), min_gap=v["min_gap_found"], status="ok")
    return r


def run_sparrow(s, T, out_dir, tmp_root):
    os.makedirs(out_dir, exist_ok=True)
    inst = load_instance(ipath(s))
    sl = max(1, (T - 1) // 3)
    UB, L = inst.UB_area, inst.L
    l0 = load1(); tw0 = time.time()
    best, best_sol = 0, None
    tried, runs, sp_wall = {}, [], 0.0
    n = max(1, min(UB, int(0.80 * UB)))
    seed = SEED0
    for it in range(3):
        if it == 2:   # last run takes ALL remaining budget (total sparrow wall must stay <= T-0.7 s)
            tt = int(T - 0.5 - sp_wall - 0.25)
            if tt < 2: break
        else:
            tt = sl
        if (n in tried or n <= best) and it >= 1:
            # search converged: spend the remaining budget retrying best+1 with another seed
            n = best + 1; seed = SEED0 + 1
        if n < 1 or n > UB: break
        d = f"{tmp_root}/{s}_n{n}_{it}"; os.makedirs(d, exist_ok=True)
        inp = f"{d}/input.json"
        try:
            json.dump(to_sparrow(inst, n), open(inp, "w"))
        except ValueError as e:
            return dict(solver="sparrow", set=s, T=T, UB=UB, n=0, status="unsupported", err=str(e), py_valid=False)
        t0 = time.time()
        p = subprocess.run([SPARROW, "-i", inp, "-t", str(tt), "--workers", str(WORKERS), "-s", str(seed)],
                           cwd=d, capture_output=True, text=True)
        w = time.time() - t0; sp_wall += w
        name = f"{s}_n{n}"; outp = f"{d}/output/final_{name}.json"
        rr = dict(n=n, t=tt, seed=seed, wall=round(w, 2), rc=p.returncode)
        feas, ln = False, None
        if p.returncode == 0 and os.path.exists(outp):
            o = json.load(open(outp))
            sol, xmax = from_sparrow(inst, n, o)
            ln = xmax; rr["len"] = round(xmax, 1)
            if xmax <= L:
                v = validate(inst, sol.to_json_dict(inst))
                rr["valid"] = bool(v["valid"]); feas = bool(v["valid"])
                if feas and n > best:
                    best, best_sol = n, sol
        tried.setdefault(n, ln); runs.append(rr)
        shutil.rmtree(d, ignore_errors=True)
        est = int(n * L / ln) if ln else n - 1
        if feas: n = min(UB, max(n + 1, est))
        else: n = max(best + 1, min(n - 1, est))
    total = time.time() - tw0
    r = dict(solver="sparrow", set=s, T=T, UB=UB, n=best, py_valid=best > 0, wall=round(sp_wall, 2), wall_total_incl_overhead=round(total, 2),
             load_start=l0, load_end=load1(), runs=runs, status="ok" if best > 0 else "no_feasible", workers=WORKERS)
    if best_sol is not None:
        best_sol.write_json(inst, f"{out_dir}/{s}.json")
    return r


def tasks(only=None):
    out = []
    if only in (None, "eb"):
        for T in TS:
            for s in MINI:
                out.append(("eb", T, s))
    if only in (None, "ea"):
        for s in EA_SETS:
            out.append(("ea", 100, s))
    seen, res = set(), []
    for t in out:
        k = (t[1], t[2])
        if k in seen: continue   # mini_30 @100 shared between eb and ea
        seen.add(k); res.append(t)
    return res


def done_keys():
    d = set()
    if os.path.exists(RUNS):
        for l in open(RUNS):
            r = json.loads(l); d.add((r["solver"], r["T"], r["set"]))
    return d


def main():
    mode = sys.argv[1]
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10**9
    tl = tasks(only)
    if mode == "plan":
        print(len(tl), "tasks (each 2 solvers)"); return
    dk = done_keys(); cnt = 0
    for _, T, s in tl:
        for solver in ("kas", "sparrow"):
            if (solver, T, s) in dk: continue
            if cnt >= limit: return
            od = f"{OUT}/out/{solver}/T{T}"
            if solver == "kas":
                if subprocess.run(["pgrep", "-x", "kas"], capture_output=True).returncode == 0 and False: pass
                r = run_kas(s, T, od)
            else:
                r = run_sparrow(s, T, od, f"{OUT}/tmp")
            with open(RUNS, "a") as f: f.write(json.dumps(r) + "\n")
            print(json.dumps({k: v for k, v in r.items() if k != "runs"}), flush=True); cnt += 1


if __name__ == "__main__":
    main()
