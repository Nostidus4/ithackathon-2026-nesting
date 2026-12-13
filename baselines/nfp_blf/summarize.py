"""Append one row per experiment to results/bench/nfp_blf_summary.csv from a bench csv.
usage: summarize.py <cfgname> <time_limit> [note]"""
import csv, os, sys
R = "/Users/mac/Documents/ITHackathon/results/bench"
name, T = sys.argv[1], sys.argv[2]
note = sys.argv[3] if len(sys.argv) > 3 else ""
rows = list(csv.DictReader(open(f"{R}/nfp_blf_{name}.csv")))
n = [int(r["n"]) for r in rows]
mean = lambda k: sum(float(r[k]) for r in rows) / len(rows)
inval = sum(1 for r in rows if r["status"] != "ok" or r["valid"] not in ("True", "1", "true"))
out = f"{R}/nfp_blf_summary.csv"
new = not os.path.exists(out)
with open(out, "a", newline="") as f:
    w = csv.writer(f)
    if new:
        w.writerow(["config", "split", "time_s", "workers", "mean_n_over_UB", "mean_util", "n_invalid", "mean_runtime_s", "mean_n", "per_instance_n", "note"])
    w.writerow([name, "mini_30", T, 2, "%.4f" % mean("n_over_UB"), "%.4f" % mean("util"), inval, "%.1f" % mean("runtime_s"),
                "%.2f" % (sum(n) / len(n)), " ".join(f"{r['set'][4:]}:{r['n']}" for r in rows), note])
print(name, "%.4f" % mean("n_over_UB"), "%.4f" % mean("util"), inval, "%.1f" % mean("runtime_s"))
