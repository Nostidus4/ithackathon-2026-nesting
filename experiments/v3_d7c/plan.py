"""Region-partition estimate: per large type, the minimal width of a [0,w]x1500 region (double lattice, best angle/offset) holding n*q pieces."""
import sys, json, time
from common import *

def best_fast(r, Lx, Ly, step=2.0):
    lat = r['lat']
    cand = set(np.round(np.deg2rad(np.arange(0,180,step)),9))
    for vv in (lat['v1'], lat['v2'], np.array(lat['v1'])-np.array(lat['v2']), np.array(lat['v1'])+np.array(lat['v2'])):
        a0 = math.atan2(vv[1], vv[0])
        for tg in (0, math.pi/2): cand.add(round((tg-a0) % math.pi, 9))
    sc = sorted(((count(r,p,Lx,Ly,m=8)[0], p) for p in cand), reverse=True)
    best = sc[0]
    for c0,p0 in sc[:3]:
        for q in np.deg2rad(np.arange(-1.0,1.01,0.25)):
            c,_ = count(r,p0+q,Lx,Ly,m=8)
            if c > best[0]: best = (c, p0+q)
    return best

def min_width(r, need, maxw=6000):
    if best_fast(r, maxw, H)[0] < need: return None
    lo, hi = 100.0, float(maxw)
    while hi - lo > 15:
        mid = (lo+hi)/2
        if best_fast(r, mid, H)[0] >= need: hi = mid
        else: lo = mid
    return hi

if __name__ == '__main__':
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    base = {x['set']: x for x in json.load(open('/Users/mac/Documents/ITHackathon/results/dataset_analysis/dev50.json'))['baseline']}
    out = {}
    for si, s in enumerate(SETS):
        if si % nsh != shard: continue
        inst = json.load(open(f'/Users/mac/Documents/ITHackathon/data/official_repo/train/{s}.json'))
        for r in load_types(0.03):
            if r['set'] != s: continue
            q = inst['pieces'][r['type']].get('quantity', 1)
            for dn in (0, 1):
                n = base[s]['n'] + dn
                t = time.time(); w = min_width(r, n*q)
                out[f"{s}_t{r['type']}_n{n}"] = dict(set=s, type=r['type'], n=n, q=q, area=r['area'], w=w)
                print(s, r['type'], 'n', n, 'q', q, 'width', w, f'{time.time()-t:.0f}s', flush=True)
        json.dump(out, open(f'../../results/bench/v3_d7c/plan_{shard}.json','w'))
