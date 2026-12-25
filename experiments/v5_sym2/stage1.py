"""V5-sym2 stage 1: k=2 block width, symmetric (`blk --sym`) vs default, same seed/time.
usage: stage1.py DIR [OUT.csv]   (DIR/base/results.jsonl, DIR/sym/results.jsonl)
Writes aggregates only (set, widths, ratio, densities); no coordinates."""
import csv, json, os, statistics, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
d = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else None
ak = {r['set']: float(r['A_kit']) for r in csv.DictReader(open(os.path.join(ROOT, 'results/dataset_analysis/upper_bounds.csv')))}
def load(arm):
    m = {}
    for line in open(os.path.join(d, arm, 'results.jsonl')):
        r = json.loads(line)
        m[(r['set'], r['k'], r['T'], r['seed'])] = r
    return m
b, s = load('base'), load('sym')
rows = []
for key in sorted(b):
    if key not in s:
        continue
    st, k, T, sd = key
    wb, ws = b[key]['width'], s[key]['width']
    rows.append(dict(set=st, k=k, T=T, seed=sd, width_base=round(wb, 2), width_sym=round(ws, 2), ratio=round(ws / wb, 5),
                     dens_base=round(k * ak[st] / (wb * 1500), 4), dens_sym=round(k * ak[st] / (ws * 1500), 4),
                     evals_base=b[key]['evals'], evals_sym=s[key]['evals']))
for r in rows:
    print(r['set'], r['width_base'], r['width_sym'], r['ratio'], r['dens_base'], r['dens_sym'])
ra = [r['ratio'] for r in rows]
win = sum(x < 0.999 for x in ra); loss = sum(x > 1.001 for x in ra)
print(f"n={len(rows)} median ratio={statistics.median(ra):.5f} mean={statistics.mean(ra):.5f} min={min(ra):.5f} max={max(ra):.5f} "
      f"sym narrower(>0.1%)={win} ties={len(ra) - win - loss} sym wider(>0.1%)={loss} "
      f"evals ratio sym/base={sum(r['evals_sym'] for r in rows) / sum(r['evals_base'] for r in rows):.3f}")
if out:
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
