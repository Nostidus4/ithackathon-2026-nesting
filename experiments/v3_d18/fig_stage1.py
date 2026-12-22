import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
import common as C, stage2 as S
from portfolio import centred_polys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18')
s, N = sys.argv[1], int(sys.argv[2])
inst = C.load(s); tpc = centred_polys(inst)
d = json.load(open(f'{R}/stage1/{s}_N{N}_portfolio_b1.json'))['best']
from shapely import affinity
rows = [affinity.translate(affinity.rotate(tpc[t], th, origin=(0, 0)), cx, cy) for t, th, cx, cy in d['items']]
g = json.load(open(f'{R}/gls_large/official/d18lg_{s}_k{N}_T60_s0.json'))
gp = [np.array(p['vertices']) for p in g['placements']]
fig, axs = plt.subplots(2, 1, figsize=(16, 9))
cm = plt.cm.tab10.colors
for ax, polys, title in ((axs[0], [np.array(p.exterior.coords) for p in rows], f'rows (D18) width {d["width"]:.0f} dens {d["dens"]:.3f}'),
                         (axs[1], gp, 'GLS (blk, T=60 s, 2 workers)')):
    mx = max(p[:, 0].max() for p in polys); mn = min(p[:, 0].min() for p in polys)
    for p in polys: ax.add_patch(MP(p - [mn, 0], closed=True, fc='#8ecae6', ec='k', lw=0.4))
    ax.set_xlim(-5, max(d['width'], 1200) + 5); ax.set_ylim(-5, 1505); ax.set_aspect('equal'); ax.set_title(f'{s} N={N} large-only: {title}')
fig.savefig(f'{R}/fig_stage1_{s}_N{N}.png', dpi=60, bbox_inches='tight')
