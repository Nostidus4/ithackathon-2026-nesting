"""Grain experiment: kas and sparrow restricted to piece angles {0,180} on mini_30, T=100 s, seed 0, one run at a time.

usage: grain_runner.py run [--T 100] [--limit N] [--sets a,b]     (resumable -> results/bench/grain/runs.jsonl)
Protocol identical to experiments/compare/runner.py (imported, only the instance writer / kas flags differ):
  kas     : results/bench/grain/bin/kas --time T --seed 0 --rotations 0,180
  sparrow : 8 workers, <=3 runs of (T-1)//3 s, n-search of compare/runner.py, items get rotation {mode: discrete, angles: [0,180]}
"""
import json, os, subprocess, sys, time
ROOT = "/Users/mac/Documents/ITHackathon"
OUT = f"{ROOT}/results/bench/grain"
os.environ.setdefault("KAS_BIN", f"{OUT}/bin/kas")
sys.path.insert(0, f"{ROOT}/experiments/compare")
import runner as R  # noqa: E402
from nesting.instance import load_instance  # noqa: E402
from nesting.validate import validate  # noqa: E402

ANGLES = [0, 180]
_orig = R.to_sparrow


def to_sparrow_r2(inst, n, *a, **k):
    d = _orig(inst, n, *a, **k)
    for it in d["items"]:
        it["orientation"] = {"rotation": {"mode": "discrete", "angles": ANGLES}}
    return d


R.to_sparrow = to_sparrow_r2
RUNS = f"{OUT}/runs.jsonl"


def run_kas_r2(s, T, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    outp = f"{out_dir}/{s}.json"
    l0 = R.load1(); t0 = time.time()
    p = subprocess.run([R.KAS, "--input", R.ipath(s), "--output", outp, "--time", str(T), "--seed", "0", "--rotations", "0,180"],
                       capture_output=True, text=True)
    wall = time.time() - t0
    inst = load_instance(R.ipath(s))
    r = dict(solver="kas_r2", set=s, T=T, UB=inst.UB_area, wall=round(wall, 2), load_start=l0, load_end=R.load1(), rc=p.returncode)
    if p.returncode != 0 or not os.path.exists(outp):
        r.update(n=0, py_valid=False, status="crash", err=p.stderr[-300:]); return r
    v = validate(inst, outp)
    r.update(n=v["n"] if v["valid"] else 0, n_claimed=v["n"], py_valid=bool(v["valid"]), min_gap=v["min_gap_found"], status="ok")
    return r


def done():
    d = set()
    if os.path.exists(RUNS):
        for l in open(RUNS):
            r = json.loads(l); d.add((r["solver"], r["T"], r["set"]))
    return d


def main():
    T = int(sys.argv[sys.argv.index("--T") + 1]) if "--T" in sys.argv else 100
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10**9
    sets = sys.argv[sys.argv.index("--sets") + 1].split(",") if "--sets" in sys.argv else R.MINI
    dk = done(); cnt = 0
    for s in sets:
        for solver in ("kas_r2", "sparrow_r2"):
            if (solver, T, s) in dk: continue
            if cnt >= limit: return
            od = f"{OUT}/out/{solver}/T{T}"
            r = run_kas_r2(s, T, od) if solver == "kas_r2" else R.run_sparrow(s, T, od, f"{OUT}/tmp")
            r["solver"] = solver
            with open(RUNS, "a") as f: f.write(json.dumps(r) + "\n")
            print(json.dumps({k: v for k, v in r.items() if k != "runs"}), flush=True); cnt += 1


if __name__ == "__main__":
    main()
