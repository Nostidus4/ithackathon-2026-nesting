#!/usr/bin/env python3
"""V3-D32 analysis. usage: an.py [results/bench/v3_d32/main]
Per arm: median width ratio vs A over (set,seed) cells with 95% bootstrap CI (cells resampled), wins per set on seed-mean,
plus D vs B, D vs C, D vs E. Ratio < 1 = narrower than A (better). Pre-registered pass: median improvement >= 0.5 %
(ratio <= 0.995) vs A, wins on >= 6 of 8 sets, D better than B and C (compare E)."""
import json, sys, random, statistics as st
from pathlib import Path
root = Path(sys.argv[1] if len(sys.argv) > 1 else "results/bench/v3_d32/main")
W = {}  # arm -> {(set,seed): width}
for arm in "ABCDE":
    f = root / arm / "results.jsonl"
    W[arm] = {}
    if f.exists():
        for l in f.read_text().splitlines():
            r = json.loads(l); W[arm][(r["set"], r["seed"])] = r["width"]
random.seed(0)
def boot(vals, n=5000):
    if not vals: return (float("nan"),) * 2
    m = sorted(st.median(random.choices(vals, k=len(vals))) for _ in range(n))
    return m[int(.025 * n)], m[int(.975 * n)]
def cmp(x, y):
    """ratio x/y per common cell; return (n, median, lo, hi, per-set wins of x over y on seed-mean, n_sets)"""
    cells = sorted(set(W[x]) & set(W[y]))
    rat = [W[x][c] / W[y][c] for c in cells]
    sets = sorted({c[0] for c in cells}); wins = 0; ties = 0
    for s in sets:
        a = st.mean(W[x][c] for c in cells if c[0] == s); b = st.mean(W[y][c] for c in cells if c[0] == s)
        wins += a < b; ties += a == b
    lo, hi = boot(rat)
    return len(cells), (st.median(rat) if rat else float("nan")), lo, hi, wins, len(sets), ties
def line(x, y):
    n, m, lo, hi, w, ns, ti = cmp(x, y)
    return f"{x} vs {y}: cells={n:2d} median ratio={m:.4f} ({(1-m)*100:+.2f} % better) CI95 [{lo:.4f},{hi:.4f}]  set wins={w}/{ns} ties={ti}"
print("== arms vs A (ratio < 1 = narrower)")
for a in "BCDE": print(line(a, "A"))
print("== head to head")
for x, y in [("D", "B"), ("D", "C"), ("D", "E"), ("E", "A")]: print(line(x, y))
print("== per-set seed-mean width")
sets = sorted({c[0] for a in W for c in W[a]})
print("set        " + " ".join(f"{a:>9}" for a in "ABCDE"))
for s in sets:
    row = []
    for a in "ABCDE":
        v = [w for (ss, _), w in W[a].items() if ss == s]
        row.append(f"{st.mean(v):9.2f}" if v else f"{'-':>9}")
    print(f"{s} " + " ".join(row))
n, m, lo, hi, w, ns, _ = cmp("D", "A")
ok = lambda x, y: cmp(x, y)[1] < 1
print("== pre-registered criteria (D vs A): median improvement >= 0.5 %:", m <= 0.995, "| wins >= 6/8:", w >= 6,
      "| D better than B:", ok("D", "B"), "| D better than C:", ok("D", "C"), "| (E vs D):", "D better" if ok("D", "E") else "E at least as good")
print("only if all hold: check kit counts on full layouts.")
# kick log summary (per run: sum of the `summary kicks=` lines)
import re
for arm in "BCDE":
    per = []; rg = 0
    for f in sorted((root / arm).glob("*.kicklog")):
        k = r_ = 0
        for l in f.read_text().splitlines():
            m2 = re.match(r"\[KICK\] summary kicks=(\d+) regained=(\d+)", l)
            if m2: k += int(m2[1]); r_ += int(m2[2])
        per.append(k); rg += r_
    z = sum(1 for k in per if k == 0)
    print(f"arm {arm}: runs={len(per)} runs_with_0_kicks={z} kicks median={st.median(per) if per else 0} total={sum(per)} regained={rg}")
cl = root / "cpu.log"
if cl.exists():
    low = [l for l in cl.read_text().splitlines() if "LOW_CPU_SHARE" in l]
    print(f"cpu.log: {len(cl.read_text().splitlines())} runs, {len(low)} with CPU share < 0.7")
    for l in low: print("  ", l)
