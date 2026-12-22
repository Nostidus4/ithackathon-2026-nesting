"""Step A: fit width(k)=c*k+b per set from best-of-2-seeds widths (also mean-of-seeds fit). gain_periodic = 1 - c/(w2/2)."""
import json, collections, numpy as np
R = [json.loads(l) for l in open('/Users/mac/Documents/ITHackathon/results/bench/v3_d3/stepA/results.jsonl')]
d = collections.defaultdict(lambda: collections.defaultdict(list))
for r in R: d[r['set']][r['k']].append(r['width'])
out = []
for s, v in d.items():
    row = dict(set=s)
    for tag, f in (("best", min), ("mean", np.mean)):
        ks = sorted(v); w = [f(v[k]) for k in ks]
        c, b = np.polyfit(ks, w, 1)
        row[tag] = dict(w=[round(x, 1) for x in w], c=round(c, 1), b=round(b, 1), b_over_c=round(b / c, 3), gain=round(1 - c / (w[1] / 2), 4))
    out.append(row); print(json.dumps(row))
for tag in ("best", "mean"):
    print(tag, "median b", np.median([r[tag]['b'] for r in out]), "median b/c", np.median([r[tag]['b_over_c'] for r in out]), "median gain", np.median([r[tag]['gain'] for r in out]))
json.dump(out, open('/Users/mac/Documents/ITHackathon/results/bench/v3_d3/stepA_fit.json', 'w'))
