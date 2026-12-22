import json, sys
sys.path.insert(0, '.')
import vr
R = '../../results/bench/v3_d16/grid'
def w(a, s, seed=1):
    for l in open(f'{R}/{a}/k2b/results.jsonl'):
        r = json.loads(l)
        if r['set'] == s and r['seed'] == seed: return r['width']
for s in ('set_000287', 'set_000583'):
    items = []
    for a in ('default', 'S3'):
        items.append((f'{R}/{a}/k2b/official/{s}_k2_T60_s1.json', s, f'{s} k=2 seed 1 T=60 {a}: width {w(a, s):.0f} mm ({w(a, s)/2:.0f} per kit)'))
    vr.render(f'../../results/bench/v3_d16/render_{s}_default_vs_S3.png', items)
