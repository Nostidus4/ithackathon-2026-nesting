import csv, os, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = os.path.join(ROOT, "results/bench/v5_all")
SETS = open(os.path.join(ROOT, "experiments/v5_bench_all/sets.txt")).read().strip().split(",")
REG = {x["set"]: x["regime"].split()[0] for x in csv.DictReader(open("/Users/mac/Documents/ITHackathon/results/dataset_analysis/regime_features.csv")) if x["set"] in SETS}
ARMS = [("shelf", "1 trivial_shelf"), ("nfp_blf", "2 nfp_blf c_R4_area_ls"), ("nfp_sa", "3 NFP-BLF + SA order"),
        ("tiling", "4 module_tiling"), ("overlap", "5 overlap_min d4"), ("sparrow", "6 plain sparrow whole sheet"),
        ("ps", "7 PackingSolver LS-DT whole sheet"), ("kas", "8 kas production")]
data = {}
for a, _ in ARMS:
    p = os.path.join(D, a + ".csv")
    if os.path.exists(p):
        data[a] = {r["set"]: r for r in csv.DictReader(open(p))}
def f(r, k):
    try: return float(r[k])
    except Exception: return 0.0
def valid(r): return str(r.get("valid")) == "True"
lines = ["| arm | mean util | mean n/UB | #valid | mean runtime s | R1 util | R2 util | R3 util | R4 util | kas W/T/L (n) |", "|---|---|---|---|---|---|---|---|---|---|"]
summ = [["set", "regime", "UB"] + [a for a, _ in ARMS]]
for s in SETS:
    ub = next((data[a][s]["UB_area"] for a in data if s in data[a]), "")
    summ.append([s, REG[s], ub] + [(int(float(data[a][s]["n"])) if a in data and s in data[a] and valid(data[a][s]) else 0) for a, _ in ARMS])
w = open(os.path.join(D, "summary.csv"), "w", newline=""); csv.writer(w).writerows(summ); w.close()
idx = {a: i + 3 for i, (a, _) in enumerate(ARMS)}
for a, lab in ARMS:
    if a not in data: lines.append(f"| {lab} | not run | | | | | | | | |"); continue
    rows = [data[a][s] for s in SETS if s in data[a]]
    ut = lambda r: f(r, "util") if valid(r) else 0.0
    mu = sum(ut(r) for r in rows) / len(rows)
    nub = sum((f(r, "n") / f(r, "UB_area") if valid(r) else 0) for r in rows) / len(rows)
    rt = [f(r, "runtime_s") for r in rows if r.get("runtime_s") not in ("", "None", None)]
    reg = [sum(ut(data[a][s]) for s in SETS if REG[s] == R and s in data[a]) / 4 for R in ("R1", "R2", "R3", "R4")]
    wtl = ""
    if "kas" in data and a != "kas":
        w_ = t_ = l_ = 0
        for row in summ[1:]:
            k, o = row[idx["kas"]], row[idx[a]]
            w_ += k > o; t_ += k == o; l_ += k < o
        wtl = f"{w_}/{t_}/{l_}"
    lines.append(f"| {lab} | {mu:.4f} | {nub:.4f} | {sum(valid(r) for r in rows)}/{len(rows)} | {sum(rt)/len(rt) if rt else float('nan'):.1f} | " + " | ".join(f"{x:.4f}" for x in reg) + f" | {wtl} |")
open(os.path.join(D, "table.md"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines)); print()
for r in summ: print(",".join(map(str, r)))
