"""PackingSolver block run (LS-DT only, 1 set, k=2, open-dimension-x, spacing 1).
usage: multisolver_ps.py OUTDIR SET T ROTS(free|0,90,180,270) SEED -> appends results.jsonl, writes cert."""
import json, subprocess, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multisolver_geom import convert, load_polys_ps, check
BIN = "/Users/mac/Documents/ITHackathon/external/packingsolver/build/src/irregular/packingsolver_irregular"
out, s, T, rots, SEED = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5])
os.makedirs(out, exist_ok=True)
tag = f"{s}_{'free' if rots=='free' else 'r'+rots.replace(',','_')}_T{T}_s{SEED}"
ip, cp = f"{out}/{tag}.in.json", f"{out}/{tag}.cert.json"
convert(s, 2, "free" if rots == "free" else [float(x) for x in rots.split(",")], out=ip)
t0 = time.time()
r = subprocess.run([BIN, "--input", ip, "--certificate", cp, "--time-limit", str(T), "--seed", str(SEED), "-v", "0",
                    "--use-tree-search", "0", "--use-tree-search-periodic-packing", "0", "--use-tree-search-maximal-spaces", "0",
                    "--use-local-search-direct-trigonometry", "1"], capture_output=True, text=True)
row = {"solver": "PS", "set": s, "rots": rots, "T": T, "seed": SEED, "wall": time.time() - t0, "rc": r.returncode}
try:
    row.update(check(load_polys_ps(cp, s), s, 2))
except Exception as e:
    row.update(valid=False, errs=[repr(e)], stderr=r.stderr[-300:])
open(f"{out}/results.jsonl", "a").write(json.dumps(row) + "\n"); print(json.dumps(row))
