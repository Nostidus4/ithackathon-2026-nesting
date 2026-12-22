"""two-stage: constrained (rot-map ARM) for T1 s, then free warm start (blk warm, presep) for T2 s. usage: twostage.py ARM T1 T2 seeds sets"""
import json, subprocess, sys, os, math
ROOT = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d16'
B = f'{ROOT}/kas/target/release/blk'; R = f'{ROOT}/results/bench/v3_d16'
arm, T1, T2 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
seeds = sys.argv[4].split(','); sets = sys.argv[5].split(',')
o1 = f'{R}/two/{arm}_stage1'; o2 = f'{R}/two/{arm}_stage2'
for s in sets:
    for sd in seeds:
        subprocess.run(['caffeinate', '-i', B, 'batch', '--sets', s, '--k', '2', '--seeds', sd, '--t', str(T1), '--workers', '2', '--jobs', '1', '--out', o1, '--rot-map', f'{R}/maps/{arm}.json'], check=True, stdout=subprocess.DEVNULL)
        key = f'{s}_k2_T{T1}_s{sd}'
        rows = json.load(open(f'{o1}/blocks/{key}.json'))
        w = [json.loads(l) for l in open(f'{o1}/results.jsonl')]
        w = [r for r in w if r['set'] == s and r['seed'] == int(sd)][-1]['width']
        st = {'width': w, 'items': [[r[1], math.degrees(r[2]), r[3], r[4]] for r in rows]}
        os.makedirs(f'{R}/two', exist_ok=True); sf = f'{R}/two/{arm}_{key}_start.json'
        json.dump(st, open(sf, 'w'))
        subprocess.run(['caffeinate', '-i', B, 'warm', '--set', s, '--k', '2', '--start', sf, '--t', str(T2), '--seed', sd, '--workers', '2', '--out', o2, '--tag', 'two', '--explore-frac', '0'], check=True, stdout=subprocess.DEVNULL)
