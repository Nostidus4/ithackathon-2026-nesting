#!/usr/bin/env python
"""Benchmark runner.

  python experiments/harness/bench.py --solver baselines.trivial_shelf:solve --split mini_30 \
      --time 120 --seed 0 --workers 4 --out results/bench/name.csv [--oracle]

Each instance runs in its own subprocess, hard-killed after time+5 s (scored n=0, status=timeout).
Outputs: <out>.csv, results/bench/<name>/<set>.json (the solver's output JSON).
"""
import argparse
import csv
import hashlib
import importlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "src"), ROOT, os.path.join(ROOT, "baselines")):
    if p not in sys.path:
        sys.path.insert(0, p)

DATA = os.path.join(ROOT, "data", "official_repo", "train")
SPLIT = os.path.join(ROOT, "results", "dataset_analysis", "split.json")


def load_solver(spec):
    mod, fn = spec.split(":")
    m = importlib.import_module(mod)
    return getattr(m, fn), os.path.abspath(m.__file__)


def solver_hash(spec):
    try:
        _, f = load_solver(spec)
        return hashlib.sha1(open(f, "rb").read()).hexdigest()[:10]
    except Exception:
        return "unknown"


def resolve_sets(arg):
    sp = json.load(open(SPLIT))
    names = []
    for tok in arg.split(","):
        tok = tok.strip()
        if tok in sp and isinstance(sp[tok], list):
            names += sp[tok]
        elif tok == "all":
            names += sorted(f[:-5] for f in os.listdir(DATA) if f.endswith(".json"))
        else:
            names.append(tok if tok.startswith("set_") else "set_%06d" % int(tok))
    return names


def worker_main(a):
    """Child process: run solver, write output JSON + meta."""
    from nesting import load_instance
    fn, _ = load_solver(a.solver)
    inst = load_instance(os.path.join(DATA, a._worker_set + ".json"))
    t0 = time.time()
    sol = fn(inst, a.time, a.seed)
    rt = time.time() - t0
    sol.write_json(inst, a._worker_out)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_mb = rss / 1e6 if sys.platform == "darwin" else rss / 1e3
    json.dump({"runtime_s": rt, "peak_rss_mb": rss_mb}, open(a._worker_out + ".meta", "w"))


def run_one(a, name, outdir, shash):
    from nesting import load_instance
    from nesting.validate import validate
    inst = load_instance(os.path.join(DATA, name + ".json"))
    outp = os.path.join(outdir, name + ".json")
    for f in (outp, outp + ".meta", outp + ".err"):
        if os.path.exists(f):
            os.remove(f)
    cmd = [sys.executable, os.path.abspath(__file__), "--_worker_set", name, "--_worker_out", outp,
           "--solver", a.solver, "--time", str(a.time), "--seed", str(a.seed)]
    t0 = time.time()
    status = "ok"
    with open(outp + ".err", "w") as ef:
        pr = subprocess.Popen(cmd, stdout=ef, stderr=ef, start_new_session=True)
        try:
            pr.wait(timeout=a.time + 5)
        except subprocess.TimeoutExpired:
            os.killpg(pr.pid, signal.SIGKILL)
            pr.wait()
            status = "timeout"
    wall = time.time() - t0
    row = dict(set=name, n=0, UB_area=inst.UB_area, n_over_UB=0.0, util=0.0, valid=False, oracle_valid="",
               runtime_s=round(wall, 3), peak_rss_mb="", seed=a.seed, solver_hash=shash, status=status, first_error="")
    if status == "ok" and pr.returncode != 0:
        status = row["status"] = "crash"
        row["first_error"] = open(outp + ".err").read()[-200:].replace("\n", " | ")
    if status == "ok" and os.path.exists(outp):
        meta = json.load(open(outp + ".meta"))
        row["runtime_s"] = round(meta["runtime_s"], 3)
        row["peak_rss_mb"] = round(meta["peak_rss_mb"], 1)
        out = json.load(open(outp))
        v = validate(inst, out)
        row.update(n=v["n"], valid=v["valid"], util=round(v["util"], 5),
                   n_over_UB=round(v["n"] / inst.UB_area, 5) if inst.UB_area else 0.0)
        if not v["valid"]:
            row["status"] = "invalid"
            row["first_error"] = (v["errors"][0] if v["errors"] else "")[:200]
        if a.oracle:
            from nesting.oracle import oracle_check
            row["oracle_valid"] = oracle_check(inst, out)["valid"]
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solver")
    ap.add_argument("--split", default="mini_30", help="mini_30|dev|eval|all|comma list of names/ints")
    ap.add_argument("--time", type=float, default=120)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", help="CSV path (results/bench/<name>.csv)")
    ap.add_argument("--oracle", action="store_true", help="also run the node demo-checker oracle")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--_worker_set")
    ap.add_argument("--_worker_out")
    a = ap.parse_args()
    if a._worker_set:
        return worker_main(a)
    names = resolve_sets(a.split)
    if a.limit:
        names = names[:a.limit]
    out_csv = os.path.abspath(a.out or os.path.join(ROOT, "results", "bench", "run.csv"))
    outdir = os.path.splitext(out_csv)[0]
    os.makedirs(outdir, exist_ok=True)
    shash = solver_hash(a.solver)
    with ThreadPoolExecutor(max(1, a.workers)) as ex:
        rows = list(ex.map(lambda n: run_one(a, n, outdir, shash), names))
    cols = list(rows[0].keys())
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    k = len(rows)
    inv = sum(1 for r in rows if not r["valid"])
    print(f"solver={a.solver} hash={shash} split={a.split} instances={k} time={a.time} seed={a.seed}")
    print(f"mean n/UB   = {sum(r['n_over_UB'] for r in rows) / k:.4f}")
    print(f"mean util   = {sum(r['util'] for r in rows) / k:.4f}")
    print(f"mean n      = {sum(r['n'] for r in rows) / k:.2f}")
    print(f"#invalid    = {inv}  (timeouts {sum(r['status'] == 'timeout' for r in rows)}, crashes {sum(r['status'] == 'crash' for r in rows)})")
    print(f"mean runtime= {sum(r['runtime_s'] for r in rows) / k:.2f}s  max {max(r['runtime_s'] for r in rows):.2f}s")
    if a.oracle:
        print(f"oracle disagreements = {sum(1 for r in rows if r['oracle_valid'] != '' and r['oracle_valid'] != r['valid'])}")
    print("csv:", out_csv)


if __name__ == "__main__":
    main()
