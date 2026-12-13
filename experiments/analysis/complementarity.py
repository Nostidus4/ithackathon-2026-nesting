"""Cross-run complementarity analysis (Opus, 2026-12-13).

Collects every benchmark result (bench CSVs + sparrow/h3 jsonl), then for the
instances they share reports: mean n/UB per run, per-instance winner, portfolio
oracle, pairwise "A beats B" counts, and the near-miss list.  Re-run after each
iteration:  .venv/bin/python experiments/analysis/complementarity.py [--min-sets 20]
"""
import argparse
import glob
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BENCH = os.path.join(ROOT, "results", "bench")


def load_runs():
    runs = {}
    for f in glob.glob(os.path.join(BENCH, "*.csv")):
        try:
            d = pd.read_csv(f)
        except Exception:
            continue
        if not {"set", "n", "UB_area"} <= set(d.columns):
            continue
        if "valid" in d.columns:
            d = d.assign(n=d.n.where(d.valid.astype(bool), 0))
        runs[os.path.basename(f)[:-4]] = d.set_index("set")[["n", "UB_area"]]
    for f in glob.glob(os.path.join(BENCH, "sparrow_ref", "*_summary.jsonl")):
        rows = [json.loads(l) for l in open(f) if l.strip()]
        if rows:
            d = pd.DataFrame(rows).rename(columns={"best_n": "n", "UB": "UB_area"})
            runs["sparrow_" + os.path.basename(f).split("_")[0]] = d.set_index("set")[["n", "UB_area"]]
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-sets", type=int, default=20)
    a = ap.parse_args()
    runs = {k: v for k, v in load_runs().items() if len(v) >= a.min_sets}
    ub = pd.concat([v.UB_area for v in runs.values()], axis=1).max(axis=1)
    n = pd.DataFrame({k: v.n for k, v in runs.items()})
    common = n.dropna().index
    n, ub = n.loc[common], ub.loc[common]
    print(f"{len(runs)} runs, {len(common)} common instances\n")
    score = (n.div(ub, axis=0)).mean().sort_values(ascending=False)
    print("mean n/UB on common instances:\n" + score.round(4).to_string() + "\n")
    best = n.max(axis=1)
    print(f"portfolio oracle n/UB = {(best / ub).mean():.4f}  (best single = {score.iloc[0]:.4f})\n")
    top = score.index[: min(6, len(score))]
    sole = {k: int(((n[k] == best) & (n.drop(columns=k).max(axis=1) < best)).sum()) for k in top}
    print("instances where run is the UNIQUE best:", sole, "\n")
    wins = pd.DataFrame({r: {c: int((n[r] > n[c]).sum()) for c in top} for r in top}).T
    print("row beats column on #instances:\n" + wins.to_string() + "\n")
    out = n[top].assign(UB=ub, best=best)
    out.to_csv(os.path.join(BENCH, "complementarity_table.csv"))
    print("per-instance table -> results/bench/complementarity_table.csv")


if __name__ == "__main__":
    main()
