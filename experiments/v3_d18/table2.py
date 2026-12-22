import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); R = HERE + '/../../results/bench/v3_d18'
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2
def rd(arm):
    f = f'{R}/polish/{arm}/results.jsonl'; out = {}
    if os.path.exists(f):
        for l in open(f):
            d = json.loads(l); out[d['set'].replace('set_', '')] = d
    return out
D, W0, W5 = rd('default'), rd('warm0'), rd('warm5')
print('| set | kit area | Stage-2 start (width/kit) | default blk (width/kit) | warm ef=0 | warm ef=0.5 | start/default | warm0/default | warm5/default |')
print('|---|---|---|---|---|---|---|---|---|')
import statistics as st
rat = {'s': [], 'w0': [], 'w5': []}
for s in "000583 000720 000888 000287 000408 000278 000445 000101".split():
    f = f'{R}/stage2/{s}_N{N}_panel.json'
    if not os.path.exists(f) or s not in D: continue
    S2 = json.load(open(f)); sw = S2['width_compacted'] / N; dw = D[s]['width'] / N
    w0 = W0.get(s, {}).get('width', float('nan')) / N; w5 = W5.get(s, {}).get('width', float('nan')) / N
    rat['s'].append(sw / dw); rat['w0'].append(w0 / dw); rat['w5'].append(w5 / dw)
    print(f"| {s} | | {sw:.0f} | {dw:.0f} | {w0:.0f} | {w5:.0f} | {sw/dw:.3f} | {w0/dw:.3f} | {w5/dw:.3f} |")
print('mean ratios', {k: round(st.mean(v), 3) for k, v in rat.items() if v})
