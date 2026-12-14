"""Elasticity of n/UB to block width: offline 1-D DP on the H3e library (best-of-2-seed T80 widths of the k=1 and k=2 blocks,
results/bench/h3e/blocks.jsonl).  extent(n) = min over (m2 k2-blocks, m1 k1-blocks, 2*m2+m1=n) of m2*w2 + m1*w1 + (m-1)*g, g = -0.3 mm (measured
mean seam_net per boundary, loss_anatomy_agg.py).  Scales both widths by (1-delta) and reports sum n and mean n/UB.
Run: .venv/bin/python experiments/analysis/loss_anatomy_elasticity.py   (pure python, <1 s)"""
import json, math, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = collections.defaultdict(lambda: collections.defaultdict(list))
for l in open(os.path.join(ROOT, "results/bench/h3e/blocks.jsonl")):
    r = json.loads(l)
    if r["T"] == 80 and r["ok"] and r["seed"] in (0, 1):
        W[r["set"]][r["k"]].append(r["width"])
UB = {}
for r in map(json.loads, open(os.path.join(ROOT, "results/bench/loss_anatomy/per_set.jsonl"))):
    UB[r["set"]] = (r["UB"], r["n"])
G = -0.3
def nmax(w1, w2, L=6000.0, ub=10**9):
    best = 0
    for n in range(1, ub + 1):
        ext = min(m2 * w2 + (n - 2 * m2) * w1 + (n - m2 - 1) * G for m2 in range(0, n // 2 + 1))
        if ext <= L: best = n
        elif n > best + 3: break
    return best
rows = []
print("delta%   sum_n  mean n/UB   (baseline = DP on H3e widths; ACC-2 actual: sum 601, mean 0.8502)")
base = None
for dl in (0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0):
    s = 0; nu = []
    for st, (ub, nact) in UB.items():
        w1 = min(W[st][1]) * (1 - dl / 100); w2 = min(W[st][2]) * (1 - dl / 100)
        n = min(ub, nmax(w1, w2, ub=ub + 2)); s += n; nu.append(n / ub)
    m = sum(nu) / len(nu)
    base = base or m
    print("%5.2f  %6d  %.4f  (+%.2f pts)" % (dl, s, m, 100 * (m - base)))
