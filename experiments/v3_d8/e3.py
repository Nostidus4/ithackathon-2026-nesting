"""E3 runner: rigid pair meta-pieces.  usage: e3.py ARM SETS KS SEEDS   (ARM = th3hull | th8hull | th3mrr)
For each (set,k,seed): synthetic instance (meta pair types for share >= th, originals otherwise; quantities for the k-kit block),
`blk batch --k 1` for T = 60 (k=2) / 120 (k=4) s with 2 workers, expand to original pieces, validate (gap >= 1.0, strip), real width."""
import json, math, os, subprocess, sys
import numpy as np
from shapely.geometry import Polygon
from shapely import affinity, STRtree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e3_pairs as EP
HERE = os.path.dirname(os.path.abspath(__file__))
TR = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
BLK = os.path.join(HERE, '../../kas/target/release/blk')
ROOT = os.path.join(HERE, '../../results/bench/v3_d8/e3')
TT = {2: int(os.environ.get("T2", 60)), 4: int(os.environ.get("T4", 120))}
ARM, SETS, KS, SEEDS = sys.argv[1], sys.argv[2].split(','), [int(x) for x in sys.argv[3].split(',')], [int(x) for x in sys.argv[4].split(',')]
TH = 0.08 if 'th8' in ARM else 0.03
SCORE = 'mrr' if 'mrr' in ARM else 'hull'
os.makedirs(f'{ROOT}/pairs', exist_ok=True); os.makedirs(f'{ROOT}/{ARM}', exist_ok=True)


def design(s, i, verts):
    fn = f'{ROOT}/pairs/{s}_t{i}_{SCORE}.json'
    if os.path.exists(fn): return json.load(open(fn))
    r = EP.pair_design(verts, SCORE) or {}
    json.dump(r, open(fn, 'w')); return r


def rot(th, pts, g, t):
    c, s = math.cos(th), math.sin(th)
    p = np.asarray(pts) - g
    return np.c_[c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]] + t


def run(s, k, sd):
    T = TT[k]; key = f'{s}_k{k}_T{T}_s{sd}'
    inst = json.load(open(f'{TR}/{s}.json')); pcs = inst['pieces']
    areas = [Polygon(p['vertices']).area for p in pcs]; At = sum(a * p['quantity'] for a, p in zip(areas, pcs))
    syn, mp = [], []   # synthetic pieces, mapping: ('meta', i, design) | ('single', i)
    for i, p in enumerate(pcs):
        n = k * p['quantity']
        share = areas[i] * p['quantity'] / At
        d = design(s, i, p['vertices']) if share >= TH else {}
        if d and n >= 2:
            syn.append({'id': f'm_{p["id"]}', 'quantity': n // 2, 'vertices': d['meta']}); mp.append(('meta', i, d))
            if n % 2: syn.append({'id': p['id'], 'quantity': 1, 'vertices': p['vertices']}); mp.append(('single', i, None))
        else:
            syn.append({'id': p['id'], 'quantity': n, 'vertices': p['vertices']}); mp.append(('single', i, None))
    name = f'v3d8_m_{ARM}_{key}'
    json.dump({'L': inst['L'], 'W': inst['W'], 'pieces': syn}, open(f'{TR}/{name}.json', 'w'))
    out = f'{ROOT}/{ARM}/run'
    r = subprocess.run([BLK, 'batch', '--sets', name, '--k', '1', '--seeds', str(sd), '--t', str(T), '--workers', '2', '--jobs', '1', '--out', out],
                       capture_output=True, text=True)
    os.remove(f'{TR}/{name}.json')
    rows = json.load(open(f'{out}/blocks/{name}_k1_T{T}_s{sd}.json'))
    # expand
    polys, ptype = [], []
    for _, ti, th, tx, ty in rows:
        kind, i, d = mp[ti]
        if kind == 'single':
            v = np.array(pcs[i]['vertices'], float); g = np.array(Polygon(v).centroid.coords[0])
            polys.append(Polygon(rot(th, v, g, [tx, ty]))); ptype.append(i)
        else:
            G = np.array(Polygon(d['meta']).centroid.coords[0]); Pv = np.array(d['Pv']); dd = np.array(d['d'])
            polys.append(Polygon(rot(th, Pv, G, [tx, ty]))); ptype.append(i)
            polys.append(Polygon(rot(th, -Pv + dd, G, [tx, ty]))); ptype.append(i)
    tree = STRtree(polys)
    near = tree.query(polys, predicate='dwithin', distance=1.0)
    viol = [(a, b) for a, b in zip(near[0], near[1]) if a < b]
    mind = min([polys[a].distance(polys[b]) for a, b in viol], default=1.0)
    xs = [p.bounds for p in polys]
    width = max(b[2] for b in xs) - min(b[0] for b in xs)
    ymin = min(b[1] for b in xs); ymax = max(b[3] for b in xs)
    cnt = {}
    for t_ in ptype: cnt[t_] = cnt.get(t_, 0) + 1
    ok_cnt = all(cnt.get(i, 0) == k * p['quantity'] for i, p in enumerate(pcs))
    res = dict(set=s, k=k, seed=sd, arm=ARM, T=T, width=width, meta_width=json.loads(r.stdout.strip().splitlines()[-1])['width'],
               n_viol=len(viol), min_gap=mind, ymin=ymin, ymax=ymax, counts_ok=ok_cnt, n_meta_types=sum(1 for m in mp if m[0] == 'meta'),
               hull=[(m[1], round(m[2]['hull_single'], 3), round(m[2]['hull_pair'], 3), round(m[2]['mrr_single'], 3), round(m[2]['mrr_pair'], 3)) for m in mp if m[0] == 'meta'])
    with open(f'{ROOT}/{ARM}/results.jsonl', 'a') as f: f.write(json.dumps(res) + '\n')
    json.dump([[ptype[j], list(map(list, np.array(p.exterior.coords)))] for j, p in enumerate(polys)], open(f'{ROOT}/{ARM}/{key}_expanded.json', 'w'))
    print(key, ARM, round(width, 1), 'viol', len(viol), 'mingap', round(mind, 4), 'y', round(ymin, 3), round(ymax, 3), flush=True)


done = set()
fn = f'{ROOT}/{ARM}/results.jsonl'
if os.path.exists(fn): done = {(r['set'], r['k'], r['seed']) for r in map(json.loads, open(fn))}
for s in SETS:
    for k in KS:
        for sd in SEEDS:
            if (s, k, sd) not in done: run(s, k, sd)
