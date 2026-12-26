"""F17 (#77): paired result table. python experiments/f17_stats.py EVAL.jsonl   (records of f17_window.py eval)"""
import sys, json
import numpy as np
R = [json.loads(l) for l in open(sys.argv[1])]; rng = np.random.default_rng(0); G = {(r["mix"], r["k"], r["T"], r["arm"]): r for r in R}
M = sorted({(r["mix"], r["k"]) for r in R}); print("records", len(R), "invalid", sum(not r["valid"] for r in R))


def ci(d):
    d = np.array(d); b = d[rng.integers(0, len(d), (20000, len(d)))].mean(1); return f"{d.mean():+.3f} [{np.quantile(b, .025):+.3f}; {np.quantile(b, .975):+.3f}] n={len(d)} better {(d > .005).sum()} worse {(d < -.005).sum()}"


for T in sorted({r["T"] for r in R}):
    ok = [m for m in M if all((*m, T, a) in G for a in "WXER")]; print(f"\nstart {T:.0f} s: gain % (length shorter than the start)")
    for m in ok: print(f"{m[0][:12]:12s} {m[1]:2d} L0 {G[(*m, T, 'E')]['L0']:7.1f} " + "  ".join(f"{a} {G[(*m, T, a)]['gain']:6.3f}" for a in "WXER"))
    for a in "WXER": print("mean", a, ci([G[(*m, T, a)]["gain"] for m in ok]))
    for a, b in ("WE", "XE", "WR", "XR"): print(f"{a}-{b}", ci([G[(*m, T, a)]["gain"] - G[(*m, T, b)]["gain"] for m in ok]))
    for a in "WX":
        q = [G[(*m, T, a)] for m in ok]; s = {k: sum(r[k] for r in q) for k in ("windows", "proved", "timeout", "exact_gain", "near", "near_gain", "plateau")}; t = [p[3] for r in q for p in r["proofs"] if p[1] == "proved" and p[4] is None]
        print(a, s, f"proved {100 * s['proved'] / max(s['windows'], 1):.1f}%", f"proof time median {np.median(t) * 1e3:.1f} ms p99 {np.quantile(t, .99) * 1e3:.0f} ms")
    print("R tries", sum(G[(*m, T, "R")]["tries"] for m in ok), "ok", sum(G[(*m, T, "R")]["ok"] for m in ok))
