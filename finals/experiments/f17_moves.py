"""F17 (#77): what an engine improvement looks like. Compares the 60 s and 300 s layout of the same marker (records of f17_window.py gen).
Same-type pieces are matched by position (minimum total distance), so two equal pieces that swap places do not count as a change.
  python experiments/f17_moves.py MARKERS.jsonl"""
import sys, json
sys.path.insert(0, '.'); sys.path.insert(0, 'experiments')
import numpy as np, shapely
from scipy.optimize import linear_sum_assignment
from f17_window import load, _polys


def neighbours(po, gap=5.0):
    a, b = shapely.STRtree(po).query(po, predicate="dwithin", distance=gap); n = [set() for _ in po]
    for i, j in zip(a, b):
        if i != j: n[i].add(int(j))
    return n


def compare(pp, P, Q, thr=15.0):
    a, b = _polys(pp, P), _polys(pp, Q); ca, cb = (np.array([(p.centroid.x, p.centroid.y) for p in x]) for x in (a, b)); N = len(pp)
    ty = [(i.size, i.piece["id"]) for i in pp]; m = np.arange(N)
    for k in set(ty):
        I = [i for i in range(N) if ty[i] == k]; C = [[np.hypot(*(ca[i] - cb[j])) + 200 * (P[i][1] != Q[j][1]) for j in I] for i in I]
        for x, y in zip(*linear_sum_assignment(np.array(C))): m[I[x]] = I[y]
    inv = np.argsort(m); na = neighbours(a); nb = neighbours(b); lost = np.array([len(na[i] - {int(inv[j]) for j in nb[m[i]]}) / max(len(na[i]), 1) for i in range(N)])
    d = cb[m] - ca; turn = np.array([P[i][1] != Q[m[i]][1] for i in range(N)]); ar = np.array([p.area for p in a])
    rel = np.array([np.hypot(*(d[i] - np.median(d[np.argsort(np.hypot(*(ca - ca[i]).T))[:9]], 0))) for i in range(N)])
    return ar, lost, np.hypot(*d.T), rel, turn, turn | (rel > thr), ca[:, 0]


if __name__ == "__main__":
    R = {(r["mix"], r["k"], r["T"]): r for r in map(json.loads, open(sys.argv[1]))}; tot = []
    print("marker gain% pieces | changed | large/mid/small changed % | median move large/small mm | neighbours lost % large/small | turned | x-span %")
    for (nm, k, T), r in sorted(R.items()):
        if T != 60 or (nm, k, 300.0) not in R: continue
        o, pp, P = load(r); _, _, Q = load(R[(nm, k, 300.0)]); ar, lost, d, rel, turn, ch, x = compare(pp, P, Q)
        g = 100 * (1 - R[(nm, k, 300.0)]["L"] / r["L"]); q = np.argsort(np.argsort(-ar)) / len(ar); big, mid, sm = q < 1 / 3, (q >= 1 / 3) & (q < 2 / 3), q >= 2 / 3; f = lambda v, s: 100 * v[s].mean()
        row = [g, len(pp), 100 * ch.mean(), f(ch, big), f(ch, mid), f(ch, sm), np.median(rel[big]), np.median(rel[sm]), 100 * lost[big].mean(), 100 * lost[sm].mean(), 100 * turn.mean(), 100 * np.ptp(x[ch]) / r["L"] if ch.any() else 0]
        tot.append(row); print(f"{nm[:10]}:{k:<2} {g:5.2f} {len(pp):4d} | {row[2]:3.0f}% | " + " / ".join(f"{v:3.0f}" for v in row[3:6]) + f" | {row[6]:4.0f} / {row[7]:4.0f} | {row[8]:3.0f} / {row[9]:3.0f} | {row[10]:3.0f}% | {row[11]:3.0f}%")
    print("mean", " ".join(f"{v:.1f}" for v in np.mean(tot, 0)))
