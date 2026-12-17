"""Sparrow on held-out fresh150 with the IDENTICAL E-A protocol (reuses runner.run_sparrow unchanged), T=100, 8 workers, seed 0.
usage: runner_fresh150.py run [--limit N] [--sets a,b,c]   (resumable)
       runner_fresh150.py import_kas   # build kas records (from results/bench/fresh150/s0/summary.jsonl, no rerun) + symlink outputs
Output dir: results/bench/compare_fresh150/{runs.jsonl,out/<solver>/T100/<set>.json}"""
import os, sys, json
ROOT = "/Users/mac/Documents/ITHackathon"
OUTD = os.environ.setdefault("COMPARE_OUT", f"{ROOT}/results/bench/compare_fresh150")
import runner as R  # noqa: E402  (reads COMPARE_OUT at import)
assert R.OUT == OUTD, (R.OUT, OUTD)
T = 100
KASDIR = os.environ.get("KAS_FRESH_DIR", "results/bench/fresh150/s0")   # where import_kas reads kas outputs (rel. to ROOT)
FRESH = json.load(open(f"{ROOT}/results/dataset_analysis/fresh150.json"))["sets"]


def R_throttled():
    import subprocess, re
    if os.environ.get("ALLOW_BATTERY") == "1": return False  # user-approved battery run; rows tagged power="battery"
    batt = "Battery Power" in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout
    lpm = re.search(r"lowpowermode\s+1", subprocess.run(["pmset", "-g"], capture_output=True, text=True).stdout)
    return batt and bool(lpm)


def main():
    mode = sys.argv[1]
    os.makedirs(R.OUT, exist_ok=True)
    if mode == "import_kas":
        done = R.done_keys(); od = f"{R.OUT}/out/kas/T{T}"; os.makedirs(od, exist_ok=True)
        S = {}
        for l in open(f"{ROOT}/{KASDIR}/summary.jsonl"):
            l = l.strip()
            if l.startswith("{"): r = json.loads(l); S[r["set"]] = r
        for s in FRESH:
            if ("kas", T, s) in done or s not in S: continue
            r = S[s]; v = r["rust_validate"]; inst = R.load_instance(R.ipath(s))
            src = f"{ROOT}/{KASDIR}/{s}.json"
            if os.path.exists(src) and not os.path.lexists(f"{od}/{s}.json"): os.symlink(src, f"{od}/{s}.json")
            rec = dict(solver="kas", set=s, T=T, UB=inst.UB_area, wall=r["wall"], load_start=None, load_end=None, rc=r["rc"],
                       n=v["n"] if v["valid"] else 0, n_claimed=v["n"], py_valid=bool(v["valid"]), min_gap=v["min_gap"],
                       status="ok" if r["rc"] == 0 else "crash", src=f"{KASDIR} (rust_validate)")
            open(R.RUNS, "a").write(json.dumps(rec) + "\n")
        print("kas records:", sum(1 for k in R.done_keys() if k[0] == "kas")); return
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10**9
    sets = sys.argv[sys.argv.index("--sets") + 1].split(",") if "--sets" in sys.argv else FRESH
    dk = R.done_keys(); cnt = 0
    for s in sets:
        if ("sparrow", T, s) in dk: continue
        if cnt >= limit: return
        while R_throttled():
            __import__("time").sleep(30)  # wait while on battery with Low Power Mode: it throttles CPU and biases results
        r = R.run_sparrow(s, T, f"{R.OUT}/out/sparrow/T{T}", f"{R.OUT}/tmp")
        with open(R.RUNS, "a") as f: f.write(json.dumps(r) + "\n")
        print(json.dumps({k: v for k, v in r.items() if k != "runs"}), flush=True); cnt += 1


if __name__ == "__main__":
    main()
