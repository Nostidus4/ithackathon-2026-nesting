import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from shapely.geometry import Polygon
import common as C, rowbuilder as RB

def setup(s, N, mode, tilts, large_only=True):
    inst = C.load(s)
    lt, A = C.large_types(inst)
    types = {i: RB.TypeInfo(i, inst['pieces'][i]['vertices']) for i in lt}
    counts = {i: N * inst['pieces'][i]['quantity'] for i in lt}
    thetas = {}
    for i, ti in types.items():
        up = [(90 - ti.alpha, 'U'), (270 - ti.alpha, 'U')]; ly = [(-ti.alpha, 'L'), (180 - ti.alpha, 'L')]
        b = up + ly if mode == 'both' else (up if mode == 'upright' else ly)
        thetas[i] = [((a + t) % 360, f) for a, f in b for t in tilts]
    Alarge = sum(types[i].area * counts[i] for i in lt)
    return inst, types, counts, thetas, Alarge

def build(s, N, mode, tilts, xt, beam=1, topk=6, **kw):
    inst, types, counts, thetas, Al = setup(s, N, mode, tilts)
    b = RB.Builder(types, counts, thetas, xt, beam=beam, topk=topk, **kw)
    t0 = time.time(); st = b.run()
    return st, b, time.time() - t0, Al, types

if __name__ == '__main__':
    s, N, mode, xt = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4])
    tilts = [0, -4, 4]
    st, b, dt, Al, types = build(s, N, mode, tilts, xt)
    if st is None: print('FAIL', dt, b.evals)
    else:
        w = RB.layout_width(st); print('width', w, 'dens', Al / (1500 * w), 'time', dt, 'evals', b.evals, 'rows', st.row + 1)

def search(s, N, mode, tilts, beam=1, topk=6, verbose=False, steps=None, **kw):
    inst, types, counts, thetas, Al = setup(s, N, mode, tilts)
    lo = Al / (C.H * 0.95)
    best = None
    xt = lo
    tried = []
    while xt < lo * 1.8:
        b = RB.Builder(types, counts, thetas, xt, beam=beam, topk=topk, **kw)
        st = b.run()
        tried.append((round(xt), None if st is None else round(RB.layout_width(st))))
        if verbose: print(tried[-1], flush=True)
        if st is not None:
            w = RB.layout_width(st)
            if best is None or w < best[0]: best = (w, st, xt)
            break
        xt *= 1.03
    return best, Al, types, tried

def plot(st, types, fn, title=''):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MP
    W = max(p.bb[2] for p in st.placed)
    fig, ax = plt.subplots(figsize=(16, 16 * 1500 / max(W, 1500) * 1.0 + 1))
    cols = plt.cm.tab10.colors
    for p in st.placed:
        ax.add_patch(MP(p.pts, closed=True, fc=cols[p.t % 10], ec='k', lw=0.5, alpha=0.8))
    ax.plot([0, W, W, 0, 0], [0, 0, 1500, 1500, 0], 'r-', lw=0.8)
    ax.set_xlim(-20, W + 20); ax.set_ylim(-20, 1520); ax.set_aspect('equal'); ax.set_title(title)
    fig.savefig(fn, dpi=60, bbox_inches='tight'); plt.close(fig)

def run_col(s, N, mode, tilts, beam=1, topk=6, lifts=None, roof_slack=40.0, **kw):
    inst, types, counts, thetas, Al = setup(s, N, mode, tilts)
    b = RB.Builder(types, counts, thetas, 1e9, beam=beam, topk=topk, axis='col', **kw)
    b.roof = (mode == 'both'); b.roof_slack = roof_slack
    if lifts: b.lifts = lifts
    st = b.run()
    return st, Al, types, b
