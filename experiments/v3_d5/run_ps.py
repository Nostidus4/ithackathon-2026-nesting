"""Run PackingSolver irregular on the block instance (k kits, open-dimension-x, h=1500) and validate.
usage: run_ps.py OUTDIR T ROTS(free|0,90,180,270|...) set1,set2,...  [K]"""
import json, subprocess, sys, time, os
sys.path.insert(0, os.path.dirname(__file__))
from ps_convert import convert
from geomcheck import load_polys_ps, check
BIN = "/Users/mac/Documents/ITHackathon/external/packingsolver/build/src/irregular/packingsolver_irregular"
out, T, rots, sets = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4].split(",")
K = int(sys.argv[5]) if len(sys.argv) > 5 else 2
SEED = int(sys.argv[6]) if len(sys.argv) > 6 else 0
tag = ("free" if rots == "free" else "r" + rots.replace(",", "_")) + (f"_s{SEED}" if SEED else "")
os.makedirs(out, exist_ok=True)
for s in sets:
    ip, cp = f"{out}/{s}_{tag}.in.json", f"{out}/{s}_{tag}.cert.json"
    convert(s, K, "free" if rots == "free" else [float(x) for x in rots.split(",")], out=ip)
    t0 = time.time()
    r = subprocess.run(["nice", BIN, "--input", ip, "--certificate", cp, "--time-limit", str(T), "--seed", str(SEED), "-v", "0",
                        "--use-tree-search", "0", "--use-tree-search-periodic-packing", "0", "--use-tree-search-maximal-spaces", "0",
                        "--use-local-search-direct-trigonometry", "1"],
                       capture_output=True, text=True)
    wall = time.time() - t0
    row = {"set": s, "k": K, "rots": tag, "T": T, "wall": wall, "rc": r.returncode}
    try:
        row.update(check(load_polys_ps(cp, s), s, K))
    except Exception as e:
        row.update(valid=False, errs=[repr(e)], stderr=r.stderr[-300:])
    print(json.dumps(row), flush=True)
    open(f"{out}/results_{tag}.jsonl", "a").write(json.dumps(row) + "\n")
