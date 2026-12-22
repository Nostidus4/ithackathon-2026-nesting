"""Run default blk, and blk warm from the Stage-2 layout (2 arms), at equal T. python polish.py SETS N T [suffix]"""
import sys, os, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, '../../results/bench/v3_d18')
BLK = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d8/kas/target/release/blk'
sets = sys.argv[1].split(','); N = int(sys.argv[2]); T = int(sys.argv[3]); suf = sys.argv[4] if len(sys.argv) > 4 else '_panel'
arms = (sys.argv[5] if len(sys.argv) > 5 else 'default,warm0,warm5').split(',')
SEED = os.environ.get('SEED', '0'); PD = 'polish' + ('' if SEED == '0' else '_s' + SEED)
os.makedirs(R + f'/{PD}/starts', exist_ok=True)
for s in sets:
    for arm in arms:
        key = f'set_{s}_k{N}_T{T}_s{SEED}'
        if arm == 'default':
            if os.path.exists(f'{R}/{PD}/default/blocks/{key}.json'): continue
            r = subprocess.run(['caffeinate', '-i', BLK, 'batch', '--sets', 'set_' + s, '--k', str(N), '--seeds', SEED, '--t', str(T), '--workers', '2', '--jobs', '1', '--out', f'{R}/{PD}/default'], capture_output=True, text=True)
            print(s, 'default', r.stdout[:120].replace('\n', ' '), r.stderr[-200:], flush=True)
        else:
            ef = {'warm0': 0.0, 'warm5': 0.5}[arm]
            tag = arm
            if os.path.exists(f'{R}/{PD}/{arm}/blocks/{key}_{tag}.json'): continue
            st = json.load(open(f'{R}/stage2/{s}_N{N}{suf}.json'))
            items = st['items_compacted']
            W = st['width_compacted']
            sf = f'{R}/{PD}/starts/{s}_N{N}{suf}.json'
            json.dump(dict(width=W, items=items), open(sf, 'w'))
            r = subprocess.run(['caffeinate', '-i', BLK, 'warm', '--set', 'set_' + s, '--k', str(N), '--start', sf, '--t', str(T), '--seed', SEED, '--workers', '2', '--explore-frac', str(ef), '--out', f'{R}/{PD}/{arm}', '--tag', tag], capture_output=True, text=True)
            print(s, arm, 'start', round(W), r.stdout[:140].replace('\n', ' '), r.stderr[-200:], flush=True)
