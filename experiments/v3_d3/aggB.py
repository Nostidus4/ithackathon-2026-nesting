"""Aggregate step B: P/w with w = best plain width (2 seeds) at the same total compute (k1: 60 s, k2: 120 s)."""
import json, glob, numpy as np
O = "/Users/mac/Documents/ITHackathon/results/bench/v3_d3"
plain = {}
for f in glob.glob(f"{O}/stepB/plainw_*.json"):
    d = json.load(open(f)); plain[(d['set'], d['k'])] = d
rows = [json.loads(l) for l in open(f"{O}/stepB_main.jsonl")]
out = []
for r in rows:
    p = plain[(r['set'], r['k'])]; wb = min(p['plain_w'].values()); wm = np.mean(list(p['plain_w'].values()))
    r['w_plain_best'] = wb; r['P_over_wplain_best'] = r['P'] / wb; r['P_over_wplain_mean'] = r['P'] / wm
    r['valid'] = bool(r['final_fits']) and r['final_mg'] >= 1.0003; out.append(r)
    print(r['set'], r['k'], r['variant'], "w_in=%.1f P=%.1f P/w_plain=%.4f (mean-w %.4f) valid=%s acc=%d/%d" % (r['w_in'], r['P'], r['P_over_wplain_best'], r['P_over_wplain_mean'], r['valid'], r['accepted'], r['iters']))
for k in (1, 2):
    for v in ("early", "warm"):
        x = [r['P_over_wplain_best'] for r in out if r['k'] == k and r['variant'] == v]
        if x: print("k=%d %s n=%d median P/w=%.4f mean=%.4f" % (k, v, len(x), np.median(x), np.mean(x)))
for v in ("early", "warm"):
    x = [r['P_over_wplain_best'] for r in out if r['variant'] == v]
    if x: print("ALL", v, "n=%d median %.4f" % (len(x), np.median(x)))
