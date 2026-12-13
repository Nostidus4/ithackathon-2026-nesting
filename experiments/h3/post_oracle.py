"""For every final layout of a tag: exact validate, demo-oracle check, repair if needed; write results/bench/h3/<tag>_oracle.jsonl"""
import sys, json, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/src')
from nesting.instance import load_instance
from nesting.validate import validate
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair
R = '/Users/mac/Documents/ITHackathon'
tag = sys.argv[1]
rows = []
for l in open(f'{R}/results/bench/h3/{tag}.jsonl'):
    d = json.loads(l); s = d['set']
    if not d['final_n']: continue
    inst = load_instance(f"{R}/data/official_repo/train/{s}.json")
    out = json.load(open(f'{R}/results/bench/h3/{tag}/{s}/solution_ours.json'))
    ex = validate(inst, out, method='exact')
    o = oracle_check_many([(inst, out)])[0]
    row = dict(set=s, n=d['final_n'], exact=ex['valid'], oracle=o['valid'], min_gap=ex['min_gap_found'])
    if not o['valid']:
        t0 = time.time()
        fx, rep = repair(inst, out)
        row['repair_s'] = round(time.time() - t0, 1)
        ex2 = validate(inst, fx, method='exact'); o2 = oracle_check_many([(inst, fx)])[0]
        row.update(rep_ok=rep['ok'], exact_after=ex2['valid'], oracle_after=o2['valid'], min_gap_after=ex2['min_gap_found'], max_disp=rep['max_displacement'])
        if ex2['valid'] and o2['valid']:
            json.dump(fx, open(f'{R}/results/bench/h3/{tag}/{s}/solution_repaired.json', 'w'))
    print(json.dumps(row), flush=True); rows.append(row)
with open(f'{R}/results/bench/h3/{tag}_oracle.jsonl', 'w') as f:
    for r in rows: f.write(json.dumps(r) + '\n')
print('exact valid', sum(r['exact'] for r in rows), 'oracle valid before', sum(r['oracle'] for r in rows), 'after repair',
      sum(r.get('oracle_after', r['oracle']) and r.get('exact_after', r['exact']) for r in rows), 'of', len(rows))
