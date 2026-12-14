#!/usr/bin/env python
"""Circle quality harness: runs `kas` one instance at a time on data/synthetic_circles, validates
(nesting.validate + node oracle), compares with results/bench/circles/bounds.jsonl.

  PYTHONPATH=src .venv/bin/python experiments/circles/run.py --tag t100 --time 100 [--only c10_small,c100_small] [--wait]

--wait: before EACH instance poll every 60 s (max --wait-max-min, default 120) until no `kas --input`
process (other than ours) runs and 1-min load < --max-load (default 4); abort if not reached.
Outputs: results/bench/circles/<tag>/<name>.json (+.log), <tag>.jsonl, <tag>.csv.  MEASUREMENT ONLY, not for tuning.
"""
import argparse, csv, json, os, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting.instance import load_instance
from nesting.validate import validate
from nesting.oracle import oracle_check_many

D = os.path.join(ROOT, "data", "synthetic_circles")
OUT = os.path.join(ROOT, "results", "bench", "circles")


def kas_running():
    r = subprocess.run(["pgrep", "-x", "kas"], capture_output=True, text=True)
    return [p for p in r.stdout.split() if int(p) != os.getpid()]


def wait_idle(max_load, max_min):
    for k in range(max_min + 1):
        if not kas_running() and os.getloadavg()[0] < max_load:
            return True
        if k < max_min:
            time.sleep(60)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--time", type=float, default=100)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--kas", default=os.path.join(ROOT, "kas", "target", "release", "kas"))
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--max-load", type=float, default=4.0)
    ap.add_argument("--wait-max-min", type=int, default=120)
    a = ap.parse_args()
    bounds = {}
    for l in open(os.path.join(OUT, "bounds.jsonl")):
        b = json.loads(l); bounds[b["name"]] = b
    names = [n for n in a.only.split(",") if n] or sorted(bounds)
    od = os.path.join(OUT, a.tag); os.makedirs(od, exist_ok=True)
    rows = []
    for name in names:
        if a.wait and not wait_idle(a.max_load, a.wait_max_min):
            print("ABORT: machine not idle within wait limit", flush=True); break
        inst = load_instance(os.path.join(D, name + ".json"))
        outp = os.path.join(od, name + ".json")
        if os.path.exists(outp): os.remove(outp)
        t0 = time.time()
        try:
            p = subprocess.run([a.kas, "--input", inst.path, "--output", outp, "--time", str(a.time), "--seed", str(a.seed)],
                               capture_output=True, text=True, timeout=a.time + 30)
            rc, log = p.returncode, (p.stdout + "\n" + p.stderr)
        except subprocess.TimeoutExpired as e:
            rc, log = -9, "TIMEOUT"
        wall = time.time() - t0
        open(os.path.join(od, name + ".log"), "w").write(log)
        b = bounds[name]
        row = dict(name=name, circle_share=b["circle_share"], regime=b["regime"], ub_area=b["ub_area"],
                   ub_offset_circles=b["ub_offset_circles"], hex_n=b.get("hex_n"), shelf_n=b.get("shelf_n"),
                   rc=rc, wall=round(wall, 1), valid=False, n=0, oracle_valid=None, oracle_n=None, note="")
        if os.path.exists(outp):
            out = json.load(open(outp))
            v = validate(inst, out)
            o = oracle_check_many([(inst, out)])[0]
            row.update(valid=v["valid"], n=v["n"], oracle_valid=o.get("valid"), oracle_n=o.get("n"))
            if not v["valid"]:
                row["note"] = "; ".join(v["errors"][:2])[:200]
        else:
            row["note"] = "no output file"
        row["n_over_ub"] = round(row["n"] / row["ub_area"], 4) if row["ub_area"] else None
        row["n_over_hex"] = round(row["n"] / row["hex_n"], 3) if row["hex_n"] else None
        row["n_over_shelf"] = round(row["n"] / row["shelf_n"], 3) if row["shelf_n"] else None
        row["kas_log_tail"] = log.strip().splitlines()[-1][:160] if log.strip() else ""
        rows.append(row); print(json.dumps(row), flush=True)
    with open(os.path.join(OUT, a.tag + ".jsonl"), "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    if rows:
        with open(os.path.join(OUT, a.tag + ".csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
