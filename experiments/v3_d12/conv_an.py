import json, os, sys
from common import *
feats = {r['set']: r for r in json.load(open(OUT + '/features.json'))}
def load(T):
    d = {}
    p = f'{OUT}/conv_T{T}/results.jsonl'
    if not os.path.exists(p): return d
    for l in open(p):
        try: r = json.loads(l)
        except Exception: continue
        d[(r['set'], r['k'])] = r
    return d
def nmax(ws):  # ws: {k: width}; unbounded knapsack max kits with sum width <= L
    best = [0] * 6001
    for c in range(6001):
        best[c] = best[c - 1] if c else 0
        for k, w in ws.items():
            if w <= c: best[c] = max(best[c], best[c - int(w) - 1] + k if False else best[int(c - w)] + k)
    return best[6000]
def minlen(ws, n):  # min total width for >= n kits (DP over exact kits count, complete packing)
    INF = 1e18; f = [0.0] + [INF] * n
    for i in range(1, n + 1):
        for k, w in ws.items():
            f[i] = min(f[i], f[max(0, i - k)] + w)
    return f[n]
Ts = [60, 240, 900]
data = {T: load(T) for T in Ts}
print('width per kit (mm) of best block: set k: T60 / T240 / T900 (sp_width/k in brackets omitted)')
for s in feats and [r for r in feats]:
    if not any((s, k) in data[T] for T in Ts for k in (1, 2, 3, 4)): continue
    f = feats[s]; line = f'{s} n={f["n"]} UB={f["ub"]}  '
    for k in (1, 2, 3, 4):
        v = []
        for T in Ts:
            r = data[T].get((s, k)); v.append('%6.1f' % (r['width'] / k) if r else '   -  ')
        line += f'k{k}: ' + '/'.join(v) + '  '
    print(line)
print('\nDP (blocks best at each T; seam/tail ignored): max kits with sum widths<=6000, and min length for n and n+1')
for T in Ts:
    for s in feats:
        ws = {k: data[T][(s, k)]['width'] for k in (1, 2, 3, 4) if (s, k) in data[T]}
        if len(ws) < 3: continue
        n = feats[s]['n']
        print(f'T{T} {s} base n={n}  DP nmax={nmax(ws)}  len(n)={minlen(ws, n):.0f}  len(n+1)={minlen(ws, n + 1):.0f}  ws/k=' + ' '.join('%d:%.1f' % (k, w / k) for k, w in ws.items()))
