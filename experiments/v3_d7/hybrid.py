import sys, json, time, subprocess, os
sys.path.insert(0, '.')
from bandlay import *
base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
CASES = {'set_000595': [1], 'set_000621': [0]}
T = int(sys.argv[1]) if len(sys.argv) > 1 else 60
out = ROOT + '/.claude/worktrees/v3-d7/results/bench/v3_d7/hyb'
res = {}
for s, R in CASES.items():
    n = base[s]['n']; inst, d6 = load_types(s)
    placed, polys, xe, info, need = build_band_part(inst, d6, R, n, kappa=1.0)
    rest = [t.index for t in inst.pieces if t.index not in R]
    raw = json.load(open(TRAIN + s + '.json'))
    key = f'v3d7_hyb_{s}'
    json.dump(dict(raw, pieces=[raw['pieces'][t] for t in rest]), open(TRAIN + key + '.json', 'w'))
    try:
        for name in (key, s):
            subprocess.run([BLK, 'batch', '--sets', name, '--k', '2', '--seeds', '0,1', '--t', str(T), '--workers', '2', '--jobs', '1', '--out', f'{out}/{name}'], check=True, capture_output=True)
    finally:
        os.remove(TRAIN + key + '.json')
    def widths(name):
        return [json.loads(l)['width'] for l in open(f'{out}/{name}/results.jsonl')]
    wr, wf = widths(key), widths(s)
    A_k = inst.A_set; A_rest = sum(inst.pieces[t].area * inst.pieces[t].quantity for t in rest)
    r = dict(set=s, n=n, band_types=R, x_band=xe, w2_reduced=wr, w2_full=wf, dens_full_k2=[2 * A_k / (w * H) for w in wf],
             dens_reduced_k2=[2 * A_rest / (w * H) for w in wr],
             len_full_est=[n / 2 * w for w in wf], len_hybrid_est=[xe + n / 2 * w for w in wr])
    print(json.dumps(r), flush=True); res[s] = r
json.dump(res, open('../../results/bench/v3_d7/hybrid.json', 'w'))
