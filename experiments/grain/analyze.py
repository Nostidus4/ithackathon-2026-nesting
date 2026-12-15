"""Tables for research/exp_grain.md from results/bench/{compare,grain}.  Prints markdown."""
import json, csv, os, sys
import numpy as np
ROOT = "/Users/mac/Documents/ITHackathon"; B = f"{ROOT}/results/bench"
MINI = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))["mini_30"]
def jl(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
cmp_runs = {(r["solver"], r["T"], r["set"]): r for r in jl(f"{B}/compare/runs.jsonl")}
cmp_pc = {(r["solver"], r["T"], r["set"]): r for r in jl(f"{B}/compare/postcheck.jsonl")}
gr_runs = {(r["solver"], r["set"]): r for r in jl(f"{B}/grain/runs.jsonl")}
gr_pc = {(r["solver"], r["set"]): r for r in jl(f"{B}/grain/postcheck.jsonl")}
UB = {s: cmp_runs[("kas", 100, s)]["UB"] for s in MINI}
def csvn(p):
    return {r["set"]: r for r in csv.DictReader(open(p))} if os.path.exists(p) else {}
nfp2 = csvn(f"{B}/nfp_blf_c_R2_area.csv"); nfp4 = csvn(f"{B}/nfp_blf_c_R4_area.csv")
mt4 = csvn(f"{B}/module_tiling_dev30.csv"); mt2 = csvn(f"{B}/grain/mt_r2_30.csv")

def n_cmp(solver, s):  # compare-harness solvers: n only if exact-valid and oracle-clean after repair
    k = (solver, 100, s); r = cmp_runs[k]; n = r["n"]
    if n > 0 and k in cmp_pc and not cmp_pc[k]["oracle_valid_after"]: return 0
    return n
def n_gr(solver, s):
    r = gr_runs[(solver, s)]; n = r["n"]; k = (solver, s)
    if n > 0 and k in gr_pc and not gr_pc[k]["oracle_valid_after"]: return 0
    return n
def n_csv(tab, solver, s):
    r = tab.get(s)
    if r is None: return None
    n = int(r["n"]) if r["valid"] == "True" else 0
    k = (solver, s)
    if solver and k in gr_pc and n > 0 and not gr_pc[k]["oracle_valid_after"]: return 0
    return n
N = {
    "kas free 100s": [n_cmp("kas", s) for s in MINI],
    "sparrow free 100s": [n_cmp("sparrow", s) for s in MINI],
    "kas {0,180} 100s": [n_gr("kas_r2", s) for s in MINI],
    "sparrow {0,180} 100s": [n_gr("sparrow_r2", s) for s in MINI],
    "NFP-BLF R2 {0,180} (~5s)": [n_csv(nfp2, "nfp_r2", s) for s in MINI],
    "module tiling {0,180} 30s": [n_csv(mt2, "mt_r2", s) for s in MINI],
    "NFP-BLF R4 (0/90/180/270) ref": [n_csv(nfp4, None, s) for s in MINI],
    "module tiling R4 30s ref": [n_csv(mt4, None, s) for s in MINI],
}
ub = np.array([UB[s] for s in MINI], float)
def arr(k): return None if any(x is None for x in N[k]) else np.array(N[k], float)
print("### n per solver (mini_30, seed 0)\n")
print("| solver | sum n | mean n/UB | invalid/0 |\n|---|---|---|---|")
for k in N:
    a = arr(k)
    if a is None: print(f"| {k} | n/a | n/a | n/a |"); continue
    print(f"| {k} | {int(a.sum())} | {(a/ub).mean():.4f} | {int((a==0).sum())} |")
def paired(a, b):
    d = a - b; return int((d > 0).sum()), int((d == 0).sum()), int((d < 0).sum())
print("\n### kas {0,180} vs every solver under the same grain constraint, and vs unconstrained\n")
print("| reference | kas W/T/L | saving 1-sum(n_ref)/sum(n_kas) |\n|---|---|---|")
k0 = arr("kas {0,180} 100s")
for k in N:
    if k.startswith("kas {0,180}"): continue
    a = arr(k)
    if a is None or k0 is None: continue
    w, t, l = paired(k0, a)
    print(f"| {k} | {w}/{t}/{l} | {100*(1-a.sum()/k0.sum()):+.1f} % |")
print("\n### cost of the grain constraint (free -> {0,180})\n")
for name, fr, rs in [("kas", "kas free 100s", "kas {0,180} 100s"), ("sparrow", "sparrow free 100s", "sparrow {0,180} 100s")]:
    f, r = arr(fr), arr(rs)
    if f is None or r is None: continue
    d = r - f
    print(f"- {name}: sum n {int(f.sum())} -> {int(r.sum())} ({100*(r.sum()/f.sum()-1):+.1f} % kits, = {100*(f.sum()/r.sum()-1):+.1f} % fabric per kit); "
          f"mean n/UB {(f/ub).mean():.4f} -> {(r/ub).mean():.4f}; paired free-vs-grain W/T/L (free better/tie/worse) {int((d<0).sum())}/{int((d==0).sum())}/{int((d>0).sum())}")
print("\n### walls and validity\n")
for sv in ("kas_r2", "sparrow_r2"):
    w = [gr_runs[(sv, s)]["wall"] for s in MINI if (sv, s) in gr_runs]
    pv = sum(1 for s in MINI if (sv, s) in gr_runs and not gr_runs[(sv, s)]["py_valid"])
    pcs = [gr_pc[(sv, s)] for s in MINI if (sv, s) in gr_pc]
    orc_bad = sum(1 for p in pcs if p["exact_valid"] and not p["oracle_valid"]); rep_ok = sum(1 for p in pcs if p["repaired"])
    after_bad = sum(1 for p in pcs if not p["oracle_valid_after"])
    dev = max([p["max_angle_dev"] for p in pcs] + [p.get("max_angle_dev_after", 0) for p in pcs] + [0])
    print(f"- {sv}: runs {len(w)}, max wall {max(w) if w else float('nan'):.2f} s, py-invalid/crash {pv}, oracle-false-positive {orc_bad} (repaired {rep_ok}), still invalid after repair {after_bad}, max |angle - {{0,180}}| = {dev:.2e} rad")
for sv in ("nfp_r2", "mt_r2"):
    pcs = [gr_pc[(sv, s)] for s in MINI if (sv, s) in gr_pc]
    if pcs:
        print(f"- {sv}: checked {len(pcs)}, exact-invalid {sum(1 for p in pcs if not p['exact_valid'])}, oracle-invalid after repair {sum(1 for p in pcs if not p['oracle_valid_after'])}, max angle dev {max(p['max_angle_dev'] for p in pcs):.2e} rad")
print("\n### per set\n\n| set | UB | " + " | ".join(N) + " |\n|---|---|" + "---|" * len(N))
for i, s in enumerate(MINI):
    print(f"| {s} | {int(ub[i])} | " + " | ".join("n/a" if N[k][i] is None else str(N[k][i]) for k in N) + " |")
