"""E4: rigid full-height column meta-items (D10 wall-fitted column patterns).  usage: e4.py SET:K,SET:K,... SEEDS [arm]
For every type with D10 column density >= 0.88 (kind 'same'): one meta item = a whole column of m copies (orientation fixed {0});
the block (k kits, k*q copies) gets floor(k*q/m) columns, the remainder stays loose.  Everything else loose, free rotation.
`blk batch --k 1 --fixed-prefix col_`.  Expanded and validated exactly.  Default arm = blk batch on the original instance."""
import json, math, os, subprocess, sys
import numpy as np
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d10/experiments/v3_d10')
import pat
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import STRtree
HERE = os.path.dirname(os.path.abspath(__file__))
TR = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
BLK = os.path.join(HERE, '../../kas/target_e4/release/blk')
ROOT = os.path.join(HERE, '../../results/bench/v3_d8/e4'); os.makedirs(ROOT, exist_ok=True)
P1 = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d10/results/bench/v3_d10/phase1_1500.jsonl'
JOBS = [(a.split(':')[0], int(a.split(':')[1])) for a in sys.argv[1].split(',')]
SEEDS = [int(x) for x in sys.argv[2].split(',')]
TT = int(os.environ.get('T4', 120))
RHO = float(os.environ.get('RHO', 0.88))


def run_blk(name, sd, T, out, extra=()):
    r = subprocess.run([BLK, 'batch', '--sets', name, '--k', '1', '--seeds', str(sd), '--t', str(T), '--workers', '2', '--jobs', '1', '--out', out, *extra],
                       capture_output=True, text=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def rot(th, pts, g, t):
    c, s = math.cos(th), math.sin(th)
    p = np.asarray(pts) - g
    return np.c_[c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]] + t


def column_of(poly, info):
    th, phi = info['th'], info['phi']
    motif = [pat.rot_norm(poly, th)] if phi is None else pat.motif_pair(poly, th, phi)
    pcs, _ = pat.stack_column(motif, 1500.0)
    U = unary_union([p.buffer(0.6, join_style='mitre') for p in pcs])
    out = Polygon(U.exterior).simplify(0.2) if U.geom_type == 'Polygon' else Polygon(U.convex_hull.exterior)
    assert out.geom_type == 'Polygon' and out.is_valid and all(out.buffer(0.05).contains(p) for p in pcs)
    return pcs, out


def validate(polys, pcs_expected):
    tree = STRtree(polys)
    near = tree.query(polys, predicate='dwithin', distance=1.0)
    viol = [(a, b) for a, b in zip(near[0], near[1]) if a < b]
    mind = min([polys[a].distance(polys[b]) for a, b in viol], default=1.0)
    bs = [p.bounds for p in polys]
    return dict(width=max(b[2] for b in bs) - min(b[0] for b in bs), n_viol=len(viol), min_gap=mind, ymin=min(b[1] for b in bs), ymax=max(b[3] for b in bs))


rows = [json.loads(l) for l in open(P1)]
for s, k in JOBS:
    inst = json.load(open(f'{TR}/{s}.json')); pcs = inst['pieces']
    cols = {r['idx']: r for r in rows if r['set'] == s and r['rho'] >= RHO and r['info'] and r['info']['kind'] == 'same' and r['verified']}
    for sd in SEEDS:
        key = f'{s}_k{k}_T{TT}_s{sd}'
        # default arm
        fd = f'{ROOT}/default/results.jsonl'
        if not os.path.exists(f'{ROOT}/default/blocks/{key}.json'):
            subprocess.run([os.path.join(HERE, '../../kas/target_e4/release/blk'), 'batch', '--sets', s, '--k', str(k), '--seeds', str(sd), '--t', str(TT), '--workers', '2', '--jobs', '1', '--out', f'{ROOT}/default'], capture_output=True)
        syn, mp, info_cols = [], [], {}
        for i, p in enumerate(pcs):
            n = k * p['quantity']
            if i in cols and n >= cols[i]['info']['m']:
                poly = Polygon(p['vertices']); cp, out = column_of(poly, cols[i]['info'])
                m = len(cp); ncol = n // m
                syn.append({'id': f'col_{p["id"]}', 'quantity': ncol, 'vertices': [list(c) for c in out.exterior.coords[:-1]]}); mp.append(('col', i, (cp, out)))
                info_cols[i] = dict(m=m, ncol=ncol, rho_d10=cols[i]['rho'], col_fill=m * poly.area / out.area, outline_waste=out.area - m * poly.area, height=out.bounds[3] - out.bounds[1])
                if n % m: syn.append({'id': p['id'], 'quantity': n % m, 'vertices': p['vertices']}); mp.append(('single', i, None))
            else:
                syn.append({'id': p['id'], 'quantity': n, 'vertices': p['vertices']}); mp.append(('single', i, None))
        if not info_cols: print(key, 'no column types'); continue
        name = f'v3d8_m_e4_{key}'
        json.dump({'L': inst['L'], 'W': inst['W'], 'pieces': syn}, open(f'{TR}/{name}.json', 'w'))
        try:
            run_blk(name, sd, TT, f'{ROOT}/col', ['--fixed-prefix', 'col_'])
            blocks = json.load(open(f'{ROOT}/col/blocks/{name}_k1_T{TT}_s{sd}.json'))
        finally:
            os.remove(f'{TR}/{name}.json')
        polys, ptype = [], []
        for _, ti, th, tx, ty in blocks:
            kind, i, d = mp[ti]
            if kind == 'single':
                v = np.array(pcs[i]['vertices'], float); g = np.array(Polygon(v).centroid.coords[0])
                polys.append(Polygon(rot(th, v, g, [tx, ty]))); ptype.append(i)
            else:
                cp, out = d; Gm = np.array(out.centroid.coords[0])
                for q in cp:
                    polys.append(Polygon(rot(th, np.array(q.exterior.coords), Gm, [tx, ty]))); ptype.append(i)
        v = validate(polys, None)
        cnt = {}
        for t_ in ptype: cnt[t_] = cnt.get(t_, 0) + 1
        v.update(set=s, k=k, seed=sd, T=TT, arm='col', counts_ok=all(cnt.get(i, 0) == k * p['quantity'] for i, p in enumerate(pcs)), cols=info_cols)
        with open(f'{ROOT}/col_results.jsonl', 'a') as f: f.write(json.dumps(v) + '\n')
        print(key, round(v['width'], 1), 'viol', v['n_viol'], 'gap', round(v['min_gap'], 3), 'y', round(v['ymin'], 3), round(v['ymax'], 3), v['counts_ok'], info_cols, flush=True)
