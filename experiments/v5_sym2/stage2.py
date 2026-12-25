"""V5-sym2 stage 2: paired n, default vs KAS_SYM=1.  usage: stage2.py DIR [OUT.csv]  (DIR/results.jsonl from stage2.sh)
Aggregates only (set, n, validity, wall time, whether the symmetric block is in the final plan log)."""
import csv, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
d = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else None
ub = {}
for r in csv.DictReader(open(os.path.join(ROOT, 'results/dataset_analysis/upper_bounds.csv'))):
    ub[r['set']] = int(9e6 // float(r['A_kit']))
res = {}
for line in open(os.path.join(d, 'results.jsonl')):
    r = json.loads(line)
    res[(r['set'], r['arm'])] = r
rows = []
for s in sorted({k[0] for k in res}):
    if (s, 'base') not in res or (s, 'sym') not in res:
        continue
    b, y = res[(s, 'base')], res[(s, 'sym')]
    log = open(os.path.join(d, f'{s}_sym.log'), errors='replace').read()
    rows.append(dict(set=s, ub=ub[s], n_base=b['validate']['n'], n_sym=y['validate']['n'], valid_base=b['validate']['valid'],
                     valid_sym=y['validate']['valid'], min_gap_sym=round(y['validate']['min_gap'] or 0, 5),
                     wall_base=round(b['wall'], 1), wall_sym=round(y['wall'], 1), sym_block_dominant=('dominant Some((2, 500))' in log)))
for r in rows:
    print(*r.values())
n = len(rows)
w = sum(r['n_sym'] > r['n_base'] for r in rows); l = sum(r['n_sym'] < r['n_base'] for r in rows)
print(f"sets={n} sym wins={w} ties={n - w - l} losses={l} mean n/UB base={sum(r['n_base'] / r['ub'] for r in rows) / n:.4f} "
      f"sym={sum(r['n_sym'] / r['ub'] for r in rows) / n:.4f} all sym valid={all(r['valid_sym'] for r in rows)} "
      f"max wall base={max(r['wall_base'] for r in rows)} sym={max(r['wall_sym'] for r in rows)}")
if out:
    with open(out, 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
