"""Run sparrow on (instance, n); validate with our validator; log to JSONL.

usage:
  run.py one  <set> <n> <time_s> [tag]
  run.py search <time_s> <tag> [--start from_tag] [--sets a,b,c] [--split mini_30]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from convert import SEP, from_sparrow, to_sparrow  # noqa: E402
from nesting.instance import load_instance  # noqa: E402
from nesting.validate import validate  # noqa: E402

ROOT = "/Users/mac/Documents/ITHackathon"
BIN = f"{ROOT}/external/sparrow/target/release/sparrow"
OUT = f"{ROOT}/results/bench/sparrow_ref"
WORKERS = 2
SEED = 0


def inst_path(s):
    return f"{ROOT}/data/official_repo/train/{s}.json"


def run_one(sset: str, n: int, tlim: int, tag: str) -> dict:
    inst = load_instance(inst_path(sset))
    d = f"{OUT}/{tag}/{sset}_n{n}"
    os.makedirs(d, exist_ok=True)
    inp = f"{d}/input.json"
    with open(inp, "w") as f:
        json.dump(to_sparrow(inst, n), f)
    load0 = os.getloadavg()[0]
    t0 = time.time()
    p = subprocess.run([BIN, "-i", inp, "-t", str(tlim), "--workers", str(WORKERS), "-s", str(SEED)],
                       cwd=d, capture_output=True, text=True)
    wall = time.time() - t0
    load1 = os.getloadavg()[0]
    name = f"{sset}_n{n}"
    res = dict(set=sset, n=n, tlim=tlim, tag=tag, wall_s=round(wall, 1), threads=WORKERS,
               load_start=round(load0, 1), load_end=round(load1, 1), rc=p.returncode, UB=inst.UB_area)
    outp = f"{d}/output/final_{name}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        res.update(status="crash", err=p.stderr[-500:])
        return res
    out = json.load(open(outp))
    sol, xmax = from_sparrow(inst, n, out)
    res["sp_strip_width"] = out["solution"]["strip_width"]
    res["sp_density"] = out["solution"]["density"]
    res["len"] = xmax
    res["density"] = n * inst.A_set / (xmax * inst.W)
    res["fits"] = xmax <= inst.L
    j = sol.to_json_dict(inst)
    v = validate(inst, j)
    res["valid"] = v["valid"]
    res["min_gap"] = v["min_gap_found"]
    res["errors"] = v["errors"][:3]
    # keep our-format solution only when it fits & valid (small)
    if res["fits"] and res["valid"]:
        sol.write_json(inst, f"{d}/solution_ours.json")
    # drop bulky intermediate svgs
    subprocess.run(["rm", "-rf", f"{d}/output/sols_{name}"])
    res["status"] = "ok"
    return res


def log(res, tag):
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/{tag}.jsonl", "a") as f:
        f.write(json.dumps(res) + "\n")
    print(json.dumps(res), flush=True)


def feasible(r):
    return r.get("status") == "ok" and r["fits"] and r["valid"]


def search(sset, tlim, tag, n0, lo_known=0):
    """Largest n with a feasible (len<=L, valid) run. lo_known: n already known feasible."""
    inst = load_instance(inst_path(sset))
    best, best_res, tried = lo_known, None, {}
    n = max(1, min(n0, inst.UB_area))
    while n not in tried and 1 <= n <= inst.UB_area:
        r = run_one(sset, n, tlim, tag)
        log(r, tag)
        tried[n] = r
        est = int(n * inst.L / r["len"]) if r.get("status") == "ok" else n
        if feasible(r):
            best, best_res = max(best, n), r
            n = min(inst.UB_area, max(n + 1, est))
        else:
            n = max(best + 1, min(n - 1, est))
            if n <= best:
                break
    return best, best_res, tried


def driver(tlim, tag, sets, start):
    done = {}
    sp = f"{OUT}/{tag}_summary.jsonl"
    if os.path.exists(sp):
        for l in open(sp):
            d = json.loads(l); done[d["set"]] = d
    for s in sets:
        if s in done:
            continue
        inst = load_instance(inst_path(s))
        n0, lo = start(s, inst)
        best, br, tried = search(s, tlim, tag, n0, lo)
        summ = dict(set=s, UB=inst.UB_area, best_n=best, tag=tag, tlim=tlim,
                    best_res=br, tried=sorted(tried))
        with open(sp, "a") as f:
            f.write(json.dumps(summ) + "\n")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "one":
        r = run_one(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5] if len(sys.argv) > 5 else "test")
        print(json.dumps(r, indent=1))
    if mode == "a":
        sets = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))["mini_30"]
        driver(120, "a120", sets, lambda s, i: (int(0.88 * i.UB_area), 0))
    if mode == "b":
        sets = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))["mini_30"][::6]
        a = {}
        for l in open(f"{OUT}/a120_summary.jsonl"):
            d = json.loads(l); a[d["set"]] = d["best_n"]
        driver(600, "b600", sets, lambda s, i: (a[s] + 1, a[s]))
