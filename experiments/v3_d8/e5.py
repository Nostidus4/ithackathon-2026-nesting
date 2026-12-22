"""E5: hierarchical clustering.  usage: e5.py ARM SETS KS SEEDS   ARM in e5a_s3 | e5a_s8 | e5b
Small types (area share < thr of the kit) of ONE kit are packed by the block compressor into a strip of height H in {150,250,400}
(k=1, 20 s, 2 workers), the best fill (pieces area / (width*H)) is frozen as ONE rigid meta-item (outline = closed union of the
pieces, holes filled, contains all pieces).  The block then = big types loose (E5a) or as rigid E3 pairs (E5b, share>=3%) + k cluster
items.  Expanded back and validated exactly; width paired with the default block of the same (set,k,seed) at the same T."""
import json, math, os, subprocess, sys
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import e3_pairs as EP
from shapely import STRtree
HERE = os.path.dirname(os.path.abspath(__file__))
TR = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
BLK = os.path.join(HERE, '../../kas/target_e4/release/blk')
ROOT = os.path.join(HERE, '../../results/bench/v3_d8/e5')
ARM, SETS, KS, SEEDS = sys.argv[1], sys.argv[2].split(','), [int(x) for x in sys.argv[3].split(',')], [int(x) for x in sys.argv[4].split(',')]
THR = 0.08 if ARM == 'e5a_s8' else 0.03
TT = {2: int(os.environ.get('T2', 60)), 4: int(os.environ.get('T4', 120))}
CT = int(os.environ.get('CT', 20))
os.makedirs(f'{ROOT}/clusters', exist_ok=True); os.makedirs(f'{ROOT}/{ARM}', exist_ok=True); os.makedirs(f'{ROOT}/pairs', exist_ok=True)


def rot(th, pts, g, t):
    c, s = math.cos(th), math.sin(th)
    p = np.asarray(pts) - g
    return np.c_[c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]] + t


def blk(name, k, sd, T, out):
    r = subprocess.run([BLK, 'batch', '--sets', name, '--k', str(k), '--seeds', str(sd), '--t', str(T), '--workers', '2', '--jobs', '1', '--out', out],
                       capture_output=True, text=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def outline_of(polys):
    U = unary_union([p.buffer(0.5, join_style='mitre') for p in polys])
    for g in (3.0, 6.0, 12.0):
        C = U.buffer(g, join_style='mitre').buffer(-g, join_style='mitre')
        if C.geom_type == 'Polygon':
            C = Polygon(C.exterior).simplify(0.2)
            if C.geom_type == 'Polygon' and C.is_valid and all(C.buffer(0.05).contains(p) for p in polys):
                return C
    return Polygon(U.convex_hull.exterior)


def cluster_for(s, thr):
    fn = f'{ROOT}/clusters/{s}_thr{int(thr*100)}.json'
    if os.path.exists(fn): return json.load(open(fn))
    inst = json.load(open(f'{TR}/{s}.json')); pcs = inst['pieces']
    areas = [Polygon(p['vertices']).area for p in pcs]; At = sum(a * p['quantity'] for a, p in zip(areas, pcs))
    small = [i for i, p in enumerate(pcs) if areas[i] * p['quantity'] / At < thr]
    if not small: json.dump({}, open(fn, 'w')); return {}
    Asm = sum(areas[i] * pcs[i]['quantity'] for i in small)
    best = None
    for H in (150, 250, 400):
        name = f'v3d8_c_{s}_H{H}_thr{int(thr*100)}'
        json.dump({'L': inst['L'], 'W': H, 'pieces': [{'id': pcs[i]['id'], 'quantity': pcs[i]['quantity'], 'vertices': pcs[i]['vertices']} for i in small]}, open(f'{TR}/{name}.json', 'w'))
        try:
            res = blk(name, 1, 0, CT, f'{ROOT}/clusters/run')
            rows = json.load(open(f'{ROOT}/clusters/run/blocks/{name}_k1_T{CT}_s0.json'))
        except Exception as e:   # e.g. a piece does not fit into height H
            print('cluster H', H, 'failed for', s, repr(e)[:80], flush=True); continue
        finally:
            os.remove(f'{TR}/{name}.json')
        polys, ty = [], []
        for _, ti, th, tx, ty_ in rows:
            v = np.array(pcs[small[ti]]['vertices'], float); g = np.array(Polygon(v).centroid.coords[0])
            polys.append(Polygon(rot(th, v, g, [tx, ty_]))); ty.append(small[ti])
        out = outline_of(polys)
        minx, miny, maxx, maxy = out.bounds
        fill = Asm / out.area; fill_bbox = Asm / ((maxx - minx) * H)
        cand = dict(H=H, fill_outline=fill, fill_bbox=fill_bbox, outline_area=out.area, pieces_area=Asm, width=maxx - minx, n=len(polys),
                    outline=[list(c) for c in out.exterior.coords[:-1]], pieces=[[ty[j], [list(c) for c in p.exterior.coords]] for j, p in enumerate(polys)])
        if best is None or fill_bbox > best['fill_bbox']: best = cand
        best.setdefault('all', []) if False else None
    if best is None:
        json.dump({}, open(fn, 'w')); return {}
    best['small'] = small
    json.dump(best, open(fn, 'w')); return best


def run(s, k, sd):
    T = TT[k]; key = f'{s}_k{k}_T{T}_s{sd}'
    inst = json.load(open(f'{TR}/{s}.json')); pcs = inst['pieces']
    areas = [Polygon(p['vertices']).area for p in pcs]; At = sum(a * p['quantity'] for a, p in zip(areas, pcs))
    cl = cluster_for(s, THR)
    if not cl: print(key, 'no small types'); return
    small = set(cl['small'])
    syn, mp = [], []
    for i, p in enumerate(pcs):
        if i in small: continue
        n = k * p['quantity']; share = areas[i] * p['quantity'] / At
        if ARM == 'e5b' and share >= 0.03 and n >= 2:
            fn = f'{ROOT}/pairs/{s}_t{i}.json'
            d = json.load(open(fn)) if os.path.exists(fn) else (EP.pair_design(p['vertices'], 'hull') or {})
            json.dump(d, open(fn, 'w'))
            if d:
                syn.append({'id': 'm_' + p['id'], 'quantity': n // 2, 'vertices': d['meta']}); mp.append(('meta', i, d))
                if n % 2: syn.append({'id': p['id'], 'quantity': 1, 'vertices': p['vertices']}); mp.append(('single', i, None))
                continue
        syn.append({'id': p['id'], 'quantity': n, 'vertices': p['vertices']}); mp.append(('single', i, None))
    syn.append({'id': 'cluster', 'quantity': k, 'vertices': cl['outline']}); mp.append(('cluster', -1, None))
    name = f'v3d8_m_{ARM}_{key}'
    json.dump({'L': inst['L'], 'W': inst['W'], 'pieces': syn}, open(f'{TR}/{name}.json', 'w'))
    out = f'{ROOT}/{ARM}/run'
    try:
        res = blk(name, 1, sd, T, out)
        rows = json.load(open(f'{out}/blocks/{name}_k1_T{T}_s{sd}.json'))
    finally:
        os.remove(f'{TR}/{name}.json')
    polys, ptype = [], []
    Gc = np.array(Polygon(cl['outline']).centroid.coords[0])
    for _, ti, th, tx, ty in rows:
        kind, i, d = mp[ti]
        if kind == 'single':
            v = np.array(pcs[i]['vertices'], float); g = np.array(Polygon(v).centroid.coords[0])
            polys.append(Polygon(rot(th, v, g, [tx, ty]))); ptype.append(i)
        elif kind == 'meta':
            G = np.array(Polygon(d['meta']).centroid.coords[0]); Pv = np.array(d['Pv']); dd = np.array(d['d'])
            polys.append(Polygon(rot(th, Pv, G, [tx, ty]))); ptype.append(i)
            polys.append(Polygon(rot(th, -Pv + dd, G, [tx, ty]))); ptype.append(i)
        else:
            for ti2, ring in cl['pieces']:
                polys.append(Polygon(rot(th, ring, Gc, [tx, ty]))); ptype.append(ti2)
    tree = STRtree(polys)
    near = tree.query(polys, predicate='dwithin', distance=1.0)
    viol = [(a, b) for a, b in zip(near[0], near[1]) if a < b]
    mind = min([polys[a].distance(polys[b]) for a, b in viol], default=1.0)
    bs = [p.bounds for p in polys]
    width = max(b[2] for b in bs) - min(b[0] for b in bs)
    cnt = {}
    for t_ in ptype: cnt[t_] = cnt.get(t_, 0) + 1
    r = dict(set=s, k=k, seed=sd, arm=ARM, T=T, width=width, n_viol=len(viol), min_gap=mind, ymin=min(b[1] for b in bs), ymax=max(b[3] for b in bs),
             counts_ok=all(cnt.get(i, 0) == k * p['quantity'] for i, p in enumerate(pcs)), cluster_H=cl['H'], cluster_fill_outline=cl['fill_outline'],
             cluster_fill_bbox=cl['fill_bbox'], cluster_n=cl['n'], cluster_area_share=cl['pieces_area'] / At, cluster_waste_mm2=cl['outline_area'] - cl['pieces_area'])
    with open(f'{ROOT}/{ARM}/results.jsonl', 'a') as f: f.write(json.dumps(r) + '\n')
    json.dump([[ptype[j], list(map(list, np.array(p.exterior.coords)))] for j, p in enumerate(polys)], open(f'{ROOT}/{ARM}/{key}_expanded.json', 'w'))
    print(key, ARM, round(width, 1), 'viol', len(viol), 'mingap', round(mind, 4), 'H', cl['H'], 'fill', round(cl['fill_bbox'], 3), flush=True)


fn = f'{ROOT}/{ARM}/results.jsonl'
done = {(r['set'], r['k'], r['seed']) for r in map(json.loads, open(fn))} if os.path.exists(fn) else set()
for s in SETS:
    for k in KS:
        for sd in SEEDS:
            if (s, k, sd) not in done: run(s, k, sd)
