"""F17 (#77): paired result table. python experiments/f17_stats.py EVAL.jsonl   (records of f17_window.py eval)"""
import sys, json
import numpy as np
R = [json.loads(l) for l in open(sys.argv[1])]; rng = np.random.default_rng(0); G = {(r["mix"], r["k"], r["T"], r["arm"]): r for r in R}
M = sorted({(r["mix"], r["k"]) for r in R}); print("records", len(R), "invalid", sum(not r["valid"] for r in R))


def ci(d):
    d = np.array(d); b = d[rng.integers(0, len(d), (20000, len(d)))].mean(1); return f"{d.mean():+.3f} [{np.quantile(b, .025):+.3f}; {np.quantile(b, .975):+.3f}] n={len(d)} better {(d > .005).sum()} worse {(d < -.005).sum()}"


g = lambda m, T, a: G[(*m, T, a)]["gain"]
TS = sorted({r["T"] for r in R})
for T in TS:
    print(f"\nstart {T:.0f} s: gain % (length shorter than the start); - = run failed")
    for m in M: print(f"{m[0][:12]:12s} {m[1]:2d} L0 {G[(*m, T, 'E')]['L0']:7.1f} " + "  ".join(f"{a} " + (f"{g(m, T, a):6.3f}" if (*m, T, a) in G else "     -") for a in "WXER"))
for name, S in [(f"{T:.0f} s", [T]) for T in TS] + [("both, averaged per marker", TS)]:
    print("\n" + name); ok = lambda m, arms: all((*m, T, a) in G for T in S for a in arms); av = lambda m, a: np.mean([g(m, T, a) for T in S])
    for a in "WXER": print(" mean", a, ci([av(m, a) for m in M if ok(m, a)]))
    for a, b in ("WE", "XE", "WR"): print(f" {a}-{b} ", ci([av(m, a) - av(m, b) for m in M if ok(m, a + b)]))
    for a in "WX":
        q = [G[(*m, T, a)] for m in M for T in S if (*m, T, a) in G]; s = {k: sum(r[k] for r in q) for k in ("windows", "proved", "timeout", "exact_gain", "near", "near_gain", "plateau")}
        t = [p[3] for r in q for p in r["proofs"] if p[1] == "proved" and p[4] is None]; print(" ", a, s, f"proved shut {100 * s['proved'] / s['windows']:.1f}%", f"proof time median {np.median(t) * 1e3:.1f} ms, p99 {np.quantile(t, .99) * 1e3:.0f} ms")
    q = [G[(*m, T, "R")] for m in M for T in S if (*m, T, "R") in G]; print("  R tries", sum(r["tries"] for r in q), "ok", sum(r["ok"] for r in q))
