"""Portfolio of column-builder variants for one (set, N): returns best valid layout + table of all variants."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import common as C, rowbuilder as RB, run_rows as R
from shapely.geometry import Polygon
from shapely import affinity

T1 = [0, -4, 4, -8, 8]; T2 = [0, -2, 2, -4, 4, -6, 6, -8, 8]
LIFTS = [0, 15, 35, 60]

def variants(beam=1):
    if os.environ.get('D18_LIGHT'):
        return [dict(mode='upright', tilts=T2, tname='T2', roof_slack=40.0, beam=beam)] + [dict(mode='both', tilts=T2, tname='T2', roof_slack=r, beam=beam) for r in (40.0, 150.0, 300.0)]
    v = []
    for mode in ['upright', 'lying', 'both']:
        for ti, tl in (('T1', T1), ('T2', T2)):
            for rs in ([40.0, 150.0, 300.0] if mode == 'both' else [40.0]):
                v.append(dict(mode=mode, tilts=tl, tname=ti, roof_slack=rs, beam=beam))
    return v

def centred_polys(inst):
    tp = {i: Polygon(p['vertices']) for i, p in enumerate(inst['pieces'])}
    return {i: affinity.translate(tp[i], -tp[i].centroid.x, -tp[i].centroid.y) for i in tp}

def portfolio(s, N, beam=1, extra=None, vs=None):
    inst = C.load(s); tpc = centred_polys(inst)
    best = None; table = []
    for v in (vs or variants(beam)):
        t0 = time.time()
        kw = dict(extra or {})
        st, Al, types, b = R.run_col(s, N, v['mode'], v['tilts'], beam=v['beam'], lifts=LIFTS, roof_slack=v['roof_slack'], **kw)
        dt = time.time() - t0
        if st is None:
            table.append(dict(mode=v['mode'], tilts=v['tname'], roof_slack=v['roof_slack'], ok=False, time=dt)); continue
        x0 = min(p.bb[0] for p in st.placed)
        items = [[p.t, p.theta % 360, float(p.cx - x0), float(p.cy)] for p in st.placed]
        md, xl, yl, xh, yh = RB.verify(tpc, items)
        w = xh - xl
        rec = dict(mode=v['mode'], tilts=v['tname'], roof_slack=v['roof_slack'], ok=True, time=dt, width=w, dens=Al / (1500 * w),
                   min_dist=md, ymax=yh, ymin=yl)
        valid = md >= 1.0 and yl >= -1e-6 and yh <= 1500 + 1e-6
        rec['valid'] = bool(valid)
        table.append(rec)
        if valid and (best is None or w < best['width']):
            best = dict(rec, items=items, Alarge=Al)
    return best, table

if __name__ == '__main__':
    sets = sys.argv[1].split(','); Ns = [int(x) for x in sys.argv[2].split(',')]
    beam = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18/stage1')
    os.makedirs(out, exist_ok=True)
    for s in sets:
        for N in Ns:
            fn = f'{out}/{s}_N{N}_portfolio_b{beam}' + ('_panel' if C.MINLONG > 0 else '') + '.json'
            if os.path.exists(fn): continue
            best, table = portfolio(s, N, beam)
            json.dump(dict(set=s, N=N, beam=beam, best=best, table=table), open(fn, 'w'))
            print(s, N, 'best', None if best is None else (best['mode'], best['tilts'], best['roof_slack'], round(best['width']), round(best['dens'], 3)),
                  ' all:', [(t['mode'][0], t['tilts'], int(t['roof_slack']), round(t.get('width', 0))) for t in table], flush=True)
