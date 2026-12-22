import sys, glob, json
sys.path.insert(0, 'experiments/v3_d6')
import validate
files = sorted(glob.glob('results/bench/v3_d6/types/*.json'))
a = validate.main(files, 40, seed=0)
b = validate.strip_checks(files, 12)
print('patch (>=49 cells, >=49 pieces):', len(a), 'ok', all(x['ok'] for x in a), 'min dist', min(x['min_dist'] for x in a),
      'kinds', {k: sum(1 for x in a if x['kind'] == k) for k in ('single', 'double')})
print('strip layouts:', len(b), 'ok', all(x['ok'] for x in b))
for x in b: print(x)
json.dump(dict(patch=a, strip=b), open('results/bench/v3_d6/validation.json', 'w'), indent=1)
