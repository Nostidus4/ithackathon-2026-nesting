"""Re-check existing results against the demo-checker oracle; apply preventive_jitter and repair.

usage: python experiments/oracle_repair/recheck.py [run ...]      (default: all runs below)
Writes repaired copies to results/bench/<run>_repaired/ (originals are never touched) and
appends/overwrites results/bench/oracle_repair_summary.csv.   One process, no multiprocessing.
"""
import csv
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting import load_instance                                    # noqa: E402
from nesting.oracle import oracle_check_many                         # noqa: E402
from nesting.oracle_repair import preventive_jitter, repair          # noqa: E402
from nesting.solution import format_output                           # noqa: E402
from nesting.validate import validate                                # noqa: E402

BENCH = os.path.join(ROOT, "results", "bench")
TRAIN = os.path.join(ROOT, "data", "official_repo", "train")
RUNS = ["module_tiling_best120", "nfp_blf_c_R4_area_ls", "overlap_min_d4_t120", "hybrid_h2_t80_bl",
        "sparrow_ref/a120", "h3/p3"]


def entries(run):
    """-> list of (set_name, input_path, relative output path inside the *_repaired dir)."""
    base = os.path.join(BENCH, run)
    res = []
    if run == "sparrow_ref/a120":
        for line in open(os.path.join(BENCH, "sparrow_ref", "a120_summary.jsonl")):
            r = json.loads(line)
            d = f"{r['set']}_n{r['best_n']}"
            res.append((r["set"], os.path.join(base, d, "solution_ours.json"), os.path.join(d, "solution_ours.json")))
    elif run == "h3/p3":
        for d in sorted(os.listdir(base)):
            if d.startswith("set_") and os.path.exists(os.path.join(base, d, "solution_ours.json")):
                res.append((d, os.path.join(base, d, "solution_ours.json"), os.path.join(d, "solution_ours.json")))
    else:
        for f in sorted(os.listdir(base)):
            if f.startswith("set_") and f.endswith(".json"):
                res.append((f[:-5], os.path.join(base, f), f))
    return res


def main(runs):
    rows = []
    for run in runs:
        t0 = time.time()
        ent = entries(run)
        items, names = [], []
        for s, p, rel in ent:
            try:
                out = json.load(open(p))
                assert out.get("placements")
            except Exception:
                rows.append(dict(run=run, set=s, status="unreadable"))
                continue
            items.append((load_instance(os.path.join(TRAIN, s + ".json")), out))
            names.append((s, rel))
        before = oracle_check_many(items)
        jit = [(i, preventive_jitter(i, o)) for i, o in items]
        after_j = oracle_check_many(jit)
        outdir = os.path.join(BENCH, run.replace("/", "_") + "_repaired")
        for k, ((inst, out), (s, rel)) in enumerate(zip(items, names)):
            ex0 = validate(inst, out, method="exact")
            exj = validate(inst, jit[k][1], method="exact")
            if ex0["valid"] and not before[k]["valid"]:
                fixed, rep = repair(inst, out)
            else:
                fixed, rep = out, dict(ok=ex0["valid"] and before[k]["valid"], rounds=0, n_rotated=0,
                                       max_displacement=0.0, oracle_calls=0)
            exf = validate(inst, fixed, method="exact")
            of = oracle_check_many([(inst, fixed)])[0]
            dst = os.path.join(outdir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "w") as f:
                f.write(format_output(fixed))
            rows.append(dict(run=run, set=s, status="ok", n=ex0["n"], exact_before=ex0["valid"],
                             oracle_before=before[k]["valid"], exact_jitter=exj["valid"],
                             oracle_jitter=after_j[k]["valid"], exact_repair=exf["valid"], oracle_repair=of["valid"],
                             n_rotated=rep["n_rotated"], rounds=rep["rounds"],
                             max_disp=rep["max_displacement"], min_gap_repair=exf["min_gap_found"]))
            print(run, s, {k2: rows[-1][k2] for k2 in ("exact_before", "oracle_before", "oracle_jitter", "exact_jitter", "oracle_repair", "exact_repair", "n_rotated")}, flush=True)
        print(f"== {run}: {time.time() - t0:.0f}s", flush=True)
    cols = ["run", "set", "status", "n", "exact_before", "oracle_before", "exact_jitter", "oracle_jitter",
            "exact_repair", "oracle_repair", "n_rotated", "rounds", "max_disp", "min_gap_repair"]
    path = os.path.join(BENCH, "oracle_repair_summary.csv")
    old = []
    if os.path.exists(path) and len(runs) < len(RUNS):          # partial rerun: keep rows of other runs
        old = [r for r in csv.DictReader(open(path)) if r["run"] not in runs]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(old)
        w.writerows([{c: r.get(c, "") for c in cols} for r in rows])
    print("wrote", path)


if __name__ == "__main__":
    main(sys.argv[1:] or RUNS)
