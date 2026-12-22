"""E2 runner: for each (set, k, seed) run seeded (blk warm, lattice start) and default (blk batch) at equal T, 2 workers,
sequentially (<= 2 threads).  Order of the two arms alternates.  Resumable (skips finished jobs)."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seedlib as S, e2_build as B
ROOT = os.path.join(S.HERE, '../../results/bench/v3_d8/e2')
BLK = os.path.join(S.HERE, '../../kas/target/release/blk')
SETS = sys.argv[1].split(',')
KS = [int(x) for x in sys.argv[2].split(',')]
SEEDS = [int(x) for x in sys.argv[3].split(',')]
ARMS = sys.argv[4].split(',')   # default, pairs, patch
EF = os.environ.get('EF', '0.5')   # explore fraction of the seeded arms
TT = {2: int(os.environ.get('T2', 60)), 4: int(os.environ.get('T4', 120))}
os.makedirs(ROOT + '/starts', exist_ok=True)

def done(d, key):
    f = f'{ROOT}/{d}/results.jsonl'
    if not os.path.exists(f): return False
    return any(json.loads(l).get('key') == key for l in open(f))

n = 0
for s in SETS:
    T = S.load_types()
    for k in KS:
        for sd in SEEDS:
            t = TT[k]; key = f'{s}_k{k}_T{t}_s{sd}'
            fns = []
            for arm in ARMS:
                if arm == 'default':
                    def f(arm=arm):
                        if os.path.exists(f'{ROOT}/default/blocks/{key}.json'): return
                        r = subprocess.run([BLK, 'batch', '--sets', s, '--k', str(k), '--seeds', str(sd), '--t', str(t), '--workers', '2', '--jobs', '1',
                                            '--out', f'{ROOT}/default'], capture_output=True, text=True)
                        print(key, 'default', r.stdout[:150].replace('\n', ' '), r.stderr[-300:], flush=True)
                else:
                    def f(arm=arm):
                        st, meta = B.build(s, k, sd, T, mode=arm)
                        sf = f'{ROOT}/starts_{arm}/{key}'; os.makedirs(os.path.dirname(sf), exist_ok=True)
                        json.dump(st, open(sf + '.json', 'w')); json.dump(meta, open(sf + '.meta.json', 'w'))
                        if os.path.exists(f'{ROOT}/seeded_{arm}/blocks/{key}_lat.json'): return
                        r = subprocess.run([BLK, 'warm', '--set', s, '--k', str(k), '--start', sf + '.json', '--t', str(t), '--seed', str(sd),
                                            '--workers', '2', '--explore-frac', EF, '--out', f'{ROOT}/seeded_{arm}', '--tag', 'lat'], capture_output=True, text=True)
                        print(key, arm, r.stdout[:150].replace('\n', ' '), r.stderr[-300:], flush=True)
                fns.append(f)
            for j in range(len(fns)): fns[(j + n) % len(fns)]()
            n += 1
