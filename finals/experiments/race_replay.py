"""Replay of the racing rule on recorded runs (rows: dataset, seed, L, trace of [t, width]; the same mix repeated per dataset).
    python experiments/race_replay.py race1.jsonl
At equal core-seconds (B runs of full length) a plain sequence takes B runs; the raced sequence stops a run at 40 % when server.race says so
(a stopped run costs 0.4 and still offers its length at that time). Threshold chosen on 9 orders, scored on the 10th (leave-one-order-out)."""
import json, random, sys
import numpy as np
sys.path.insert(0, ".")
from server.race import Racer, FRAC

R = [json.loads(l) for l in open(sys.argv[1])]; R = [r for r in R if r["L"]]; T = R[0]["T"]; N = sorted({r["dataset"] for r in R})
at = lambda r, t: min([w for u, w in r["trace"] if u <= t] or [1e9])


def plain(q, B, rng): return min(r["L"] for r in rng.sample(q, B))


def raced(q, B, thr, rng, audit=.15):
    order = rng.sample(q, len(q)); rc = Racer(thr, audit); hist = []; cost = 0.0; best = 1e18; stops = elig = 0
    for r in order:
        if cost >= B - 1e-9: break
        cur = at(r, FRAC * T); subject = bool(hist) and rng.random() >= audit; stop = subject and rc.should_stop(cur, None, hist)
        if hist: elig += 1
        if stop:
            cost += FRAC; best = min(best, cur); hist.append(rc.projected(cur)); stops += 1
        else:
            cost += 1; best = min(best, r["L"]); hist.append(r["L"])
            if not subject: rc.observe(cur, r["L"])      # only runs the rule did not look at: no selection bias
    return best, stops, elig


def score(names, thr, B=8, reps=400, seed=0):
    rng = random.Random(seed); g = []; st = el = 0
    for n in names:
        q = [r for r in R if r["dataset"] == n]; a = b = 0.0
        for _ in range(reps):
            x, s, e = raced(q, B, thr, rng); a += x; b += plain(q, B, rng); st += s; el += e
        g.append(100 * (1 - a / b))
    return np.mean(g), st / max(el, 1)


if __name__ == "__main__":
    grid = [-.012, -.01, -.008, -.006, -.004, -.002, -.001, 0, .002, .004, .006, .01]
    print("all orders: thr -> gain %, stop rate"); [print(f"{t:+.3f} {score(N, t)[0]:+.3f} {score(N, t)[1]:.2f}") for t in grid]
    out = []
    for h in N:
        tr = [n for n in N if n != h]; t = max(grid, key=lambda t: score(tr, t, reps=150)[0]); g, sr = score([h], t); out.append((h, t, g, sr))
        print(f"held-out {h:20s} thr {t:+.3f} gain {g:+.3f}% stop rate {sr:.2f}")
    print(f"cross-validated mean gain {np.mean([o[2] for o in out]):+.3f}%  stop rate {np.mean([o[3] for o in out]):.2f}")
