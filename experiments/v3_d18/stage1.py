"""Stage 1 driver: large-only layouts for the 8 sets, N in {2,4}, several row/column models. Writes
results/bench/v3_d18/stage1/<set>_N<N>_<mode>_<axis>_b<beam>.json"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import common as C, rowbuilder as RB, run_rows as R
from shapely.geometry import Polygon
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18/stage1')
os.makedirs(OUT, exist_ok=True)
sets = sys.argv[1].split(','); Ns = [int(x) for x in sys.argv[2].split(',')]
modes = sys.argv[3].split(','); axes = sys.argv[4].split(','); beam = int(sys.argv[5])
tilts = [float(x) for x in (sys.argv[6] if len(sys.argv) > 6 else '0,-4,4,-8,8').split(',')]
tag = sys.argv[7] if len(sys.argv) > 7 else ''
extra = json.loads(sys.argv[8]) if len(sys.argv) > 8 else {}
for s in sets:
    inst = C.load(s)
    tp = {i: Polygon(p['vertices']) for i, p in enumerate(inst['pieces'])}
    cen = {i: tp[i].centroid for i in tp}
    tpc = {i: __import__('shapely').affinity.translate(tp[i], -cen[i].x, -cen[i].y) for i in tp}
    for N in Ns:
        for mode in modes:
            for axis in axes:
                fn = f'{OUT}/{s}_N{N}_{mode}_{axis}_b{beam}{tag}.json'
                if os.path.exists(fn): continue
                t0 = time.time()
                if axis == 'col':
                    st, Al, types, b = R.run_col(s, N, mode, tilts, beam=beam, **extra)
                else:
                    best, Al, types, tried = R.search(s, N, mode, tilts, beam=beam, **extra)
                    st = best[1] if best else None
                dt = time.time() - t0
                if st is None:
                    rec = dict(set=s, N=N, mode=mode, axis=axis, beam=beam, ok=False, time=dt)
                else:
                    x0 = min(p.bb[0] for p in st.placed)
                    items = [[p.t, p.theta % 360, float(p.cx - x0), float(p.cy)] for p in st.placed]
                    md, xl, yl, xh, yh = RB.verify(tpc, items)
                    w = xh - xl
                    rec = dict(set=s, N=N, mode=mode, axis=axis, beam=beam, ok=True, time=dt, width=w, dens=Al / (1500 * w), Alarge=Al,
                               min_dist=md, ymax=yh, ymin=yl, items=items)
                json.dump(rec, open(fn, 'w'))
                print(s, N, mode, axis, beam, rec.get('ok'), round(rec.get('width', 0)), round(rec.get('dens', 0), 3), 'mind', round(rec.get('min_dist', 0), 3), round(dt, 1), flush=True)
