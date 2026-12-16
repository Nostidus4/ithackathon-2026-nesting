"""Tables + bootstrap CI + figure from results/bench/compare/{runs,postcheck}.jsonl. Prints markdown to stdout."""
import json, os, csv, sys
import numpy as np
ROOT = "/Users/mac/Documents/ITHackathon"; OUT = f"{ROOT}/results/bench/compare"
SPLIT = json.load(open(f"{ROOT}/results/dataset_analysis/split.json")); MINI = SPLIT["mini_30"]
EA = list(SPLIT["dev"][:100]) + [s for s in MINI if s not in SPLIT["dev"][:100]]
runs = {}
for l in open(f"{OUT}/runs.jsonl"):
    r = json.loads(l); runs[(r["solver"], r["T"], r["set"])] = r
pc = {}
if os.path.exists(f"{OUT}/postcheck.jsonl"):
    for l in open(f"{OUT}/postcheck.jsonl"):
        r = json.loads(l); pc[(r["solver"], r["T"], r["set"])] = r
rng = np.random.default_rng(0)

def n_final(k, mode):
    """mode raw: python-exact-valid n; rep: n only if oracle-clean (after repair)."""
    r = runs[k]; n = r["n"]
    if mode == "rep" and n > 0 and k in pc and not pc[k]["oracle_valid_after"]: return 0
    return n

def boot(d, B=10000):
    d = np.asarray(d, float)
    if len(d) == 0: return (float("nan"),) * 3
    idx = rng.integers(0, len(d), (B, len(d)))
    m = d[idx].mean(1)
    return d.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)

def compare(sets, T, mode="raw"):
    ss = [s for s in sets if ("kas", T, s) in runs and ("sparrow", T, s) in runs]
    ub = np.array([runs[("kas", T, s)]["UB"] for s in ss], float)
    nk = np.array([n_final(("kas", T, s), mode) for s in ss], float); ns = np.array([n_final(("sparrow", T, s), mode) for s in ss], float)
    d = nk / ub - ns / ub
    m, lo, hi = boot(d)
    dn = nk - ns
    return dict(T=T, N=len(ss), kas=(nk / ub).mean() if len(ss) else float("nan"), sp=(ns / ub).mean() if len(ss) else float("nan"),
                sum_k=int(nk.sum()), sum_s=int(ns.sum()), d=m, lo=lo, hi=hi, W=int((dn > 0).sum()), Tie=int((dn == 0).sum()), L=int((dn < 0).sum()), sets=ss)

def inv(T, solver, sets):
    ks = [(solver, T, s) for s in sets if (solver, T, s) in runs]
    raw_py = sum(1 for k in ks if not runs[k]["py_valid"] and runs[k]["n"] == 0 and runs[k].get("status") not in ("no_feasible",))
    nofeas = sum(1 for k in ks if runs[k].get("status") in ("no_feasible", "unsupported", "crash"))
    orc_inv = sum(1 for k in ks if k in pc and not pc[k]["oracle_valid"] and pc[k]["exact_valid"])
    rep_ok = sum(1 for k in ks if k in pc and pc[k]["repaired"])
    still = sum(1 for k in ks if k in pc and runs[k]["n"] > 0 and not pc[k]["oracle_valid_after"])
    ex_inv = sum(1 for k in ks if k in pc and not pc[k]["exact_valid"] and runs[k]["n"] > 0)
    walls = [runs[k]["wall"] for k in ks]
    return dict(n=len(ks), nofeas=nofeas, exact_invalid=ex_inv, oracle_flag=orc_inv, repaired=rep_ok, still_invalid=still,
                wall_max=max(walls) if walls else float("nan"), wall_mean=float(np.mean(walls)) if walls else float("nan"),
                load=float(np.mean([runs[k]["load_start"] for k in ks])) if ks else float("nan"))

def baselines():
    files = {"A NFP-BLF+LS (120 s)": "nfp_blf_c_R4_area_ls", "B module tiling (120 s)": "module_tiling_best120", "C overlap-min (120 s)": "overlap_min_d4_t120",
             "H2 hybrid (80 s)": "hybrid_h2_t80_bl", "A nhanh NFP-BLF R4 area (<=11 s)": "nfp_blf_c_R4_area", "shelf": "trivial_shelf"}
    res = {}
    for name, f in files.items():
        rows = {r["set"]: r for r in csv.DictReader(open(f"{ROOT}/results/bench/{f}.csv"))}
        v = [float(rows[s]["n_over_UB"]) for s in MINI]; t = [float(rows[s]["runtime_s"]) for s in MINI]
        res[name] = (float(np.mean(v)), float(np.mean(t)), float(np.max(t)), sum(1 for s in MINI if rows[s]["valid"] != "True"))
    return res

print("## E-B (mini_30)")
print("| T (s) | N | kas n/UB | sparrow8 n/UB | diff (kas-sp) [95% CI] | W/T/L (by n) | sum n kas/sp | no-feasible sp |")
print("|---|---|---|---|---|---|---|---|")
sweep = []
for T in (10, 30, 60, 100):
    for mode in ("raw", "rep"):
        c = compare(MINI, T, mode)
        if c["N"] == 0: continue
        if mode == "rep" and all(k not in pc for k in [("kas", T, s) for s in MINI]): continue
        i = inv(T, "sparrow", MINI)
        print(f"| {T}{' (after repair)' if mode=='rep' else ''} | {c['N']} | {c['kas']:.4f} | {c['sp']:.4f} | {c['d']:+.4f} [{c['lo']:+.4f}, {c['hi']:+.4f}] | {c['W']}/{c['Tie']}/{c['L']} | {c['sum_k']}/{c['sum_s']} | {i['nofeas']} |")
        if mode == "raw": sweep.append(c)
print("\n## Validity / wall / load per (solver, T) on mini_30")
print("| solver | T | runs | exact-invalid | oracle-flagged (exact-valid) | repaired OK | still invalid after repair | no-feasible | wall mean / max (s) | mean load at start |")
print("|---|---|---|---|---|---|---|---|---|---|")
for T in (10, 30, 60, 100):
    for sv in ("kas", "sparrow"):
        i = inv(T, sv, MINI)
        if i["n"]: print(f"| {sv} | {T} | {i['n']} | {i['exact_invalid']} | {i['oracle_flag']} | {i['repaired']} | {i['still_invalid']} | {i['nofeas']} | {i['wall_mean']:.1f} / {i['wall_max']:.1f} | {i['load']:.1f} |")
print("\n## E-A (T=100, first 100 dev + mini_30 = %d sets)" % len(EA))
print("| subset | N | kas n/UB | sparrow8 n/UB | diff [95% CI] | W/T/L | sum n kas/sp |")
print("|---|---|---|---|---|---|---|")
for name, ss in (("all", EA), ("first-100 dev", SPLIT["dev"][:100]), ("mini_30", MINI)):
    for mode in ("raw", "rep"):
        c = compare(ss, 100, mode)
        if c["N"] == 0: continue
        if mode == "rep" and not any(k in pc for k in [("kas", 100, s) for s in ss]): continue
        print(f"| {name}{' (after repair)' if mode=='rep' else ''} | {c['N']} | {c['kas']:.4f} | {c['sp']:.4f} | {c['d']:+.4f} [{c['lo']:+.4f}, {c['hi']:+.4f}] | {c['W']}/{c['Tie']}/{c['L']} | {c['sum_k']}/{c['sum_s']} |")
print("\nE-A validity (all sets):")
for sv in ("kas", "sparrow"):
    print(sv, inv(100, sv, EA))
# sparrow wins by UB size
c = compare(EA, 100, "raw")
if c["N"]:
    ub = np.array([runs[("kas", 100, s)]["UB"] for s in c["sets"]]); dn = np.array([runs[("kas", 100, s)]["n"] - runs[("sparrow", 100, s)]["n"] for s in c["sets"]])
    for lo_, hi_ in ((0, 15), (15, 30), (30, 10**9)):
        m = (ub >= lo_) & (ub < hi_)
        if m.any(): print(f"UB in [{lo_},{hi_}): N={int(m.sum())} mean n diff {dn[m].mean():+.2f}  kas>sp {(dn[m]>0).sum()} tie {(dn[m]==0).sum()} kas<sp {(dn[m]<0).sum()}")
print("\n## Baselines on mini_30 (existing CSVs, mean n/UB, mean/max runtime s, invalid)")
bl = baselines()
for k, v in bl.items(): print(f"| {k} | {v[0]:.4f} | {v[1]:.1f} / {v[2]:.1f} | {v[3]} |")

# figure
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
if sweep:
    plt.rcParams.update({"font.size": 10, "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 9})
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    Ts = [c["T"] for c in sweep]
    ax.plot(Ts, [c["kas"] for c in sweep], "o-", label="kas (8 luồng)", color="#1b6ca8", lw=2)
    ax.plot(Ts, [c["sp"] for c in sweep], "s--", label="sparrow (8 luồng)", color="#d9822b", lw=2)
    for name, col in (("B module tiling (120 s)", "#6a8f3a"), ("A NFP-BLF+LS (120 s)", "#8e5ea2"), ("C overlap-min (120 s)", "#999999")):
        ax.axhline(bl[name][0], color=col, ls=":", lw=1.2); ax.text(Ts[0], bl[name][0] + 0.002, name.replace("(120 s)", "(120 s, mốc)"), fontsize=8.5, color=col)
    ax.set_xlabel("Ngân sách thời gian T (giây, tổng thời gian thực)"); ax.set_ylabel("n/UB trung bình (mini_30)")
    ax.set_xticks(Ts); ax.grid(alpha=.3); ax.legend(loc="lower right")
    fig.tight_layout(); fig.savefig(f"{OUT}/fig_time_sweep.png", dpi=150)
