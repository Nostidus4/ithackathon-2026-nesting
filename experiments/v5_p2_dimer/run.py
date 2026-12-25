"""P2 dimer: arms per (set, seed), k=2, T=60, 2 workers, <=2 threads at a time (sequential).
A = production default (blk batch --orient 0.7:0,0.3:free)   [gate reference]
B = dimer-seeded (blk warm, presep, explore-frac 0.5; blk warm has no orientation schedule => free rotation)
C = default free rotation (blk batch, no --orient)           [matched control of B]
Resumable. Arm order rotates per job."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seedlib as S, build as B
ROOT = os.path.join(S.HERE, '../../results/bench/v5_p2_dimer/e2'); ROOT = os.path.abspath(ROOT)
BLK = os.path.abspath(os.path.join(S.HERE, '../../kas/target/release/blk'))
SEL = json.load(open(os.path.join(ROOT, '../selected.json')))   # {set: [type,..]}
SEEDS = [0, 1]; T_ = 60
ENV = dict(os.environ, KAS_ROTBIAS='8', KAS_POLES='32:0,8:0.8,4:0.9')   # KAS_ORIENT* are kas-only; blk gets --orient
os.makedirs(ROOT + '/starts', exist_ok=True)
Tm = {}
for f in os.listdir(os.path.join(ROOT, '../types')):
    r = json.load(open(os.path.join(ROOT, '../types', f)))
    if r['type'] in SEL.get(r['set'], []): Tm[(r['set'], r['type'])] = r
def run(cmd, key, arm):
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    print(key, arm, r.stdout[:120].replace('\n', ' '), r.stderr[-200:], flush=True)
n = 0
for sd in SEEDS:
    for s in SEL:
        if not SEL[s]: continue
        key = f'{s}_k2_T{T_}_s{sd}'
        def A():
            if os.path.exists(f'{ROOT}/A/blocks/{key}.json'): return
            run([BLK, 'batch', '--sets', s, '--k', '2', '--seeds', str(sd), '--t', str(T_), '--workers', '2', '--jobs', '1', '--orient', '0.7:0,0.3:free', '--out', f'{ROOT}/A'], key, 'A')
        def C():
            if os.path.exists(f'{ROOT}/C/blocks/{key}.json'): return
            run([BLK, 'batch', '--sets', s, '--k', '2', '--seeds', str(sd), '--t', str(T_), '--workers', '2', '--jobs', '1', '--out', f'{ROOT}/C'], key, 'C')
        def Bf():
            if os.path.exists(f'{ROOT}/B/blocks/{key}_dimer.json'): return
            st, meta = B.build(s, 2, sd, Tm, mode='pairs')
            sf = f'{ROOT}/starts/{key}'
            json.dump(st, open(sf + '.json', 'w')); json.dump(meta, open(sf + '.meta.json', 'w'))
            run([BLK, 'warm', '--set', s, '--k', '2', '--start', sf + '.json', '--t', str(T_), '--seed', str(sd), '--workers', '2',
                 '--explore-frac', '0.5', '--out', f'{ROOT}/B', '--tag', 'dimer'], key, 'B')
        fns = [A, Bf, C]
        for j in range(3): fns[(j + n) % 3]()
        n += 1
