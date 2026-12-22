import sys, json, os
import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18')
s, N, arm = sys.argv[1], int(sys.argv[2]), sys.argv[3]
fn = f'{R}/polish/{arm}/official/set_{s}_k{N}_T60_s0' + ('' if arm == 'default' else f'_{arm}') + '.json'
g = json.load(open(fn)); polys = [np.array(p['vertices']) for p in g['placements']]
mn = min(p[:, 0].min() for p in polys); mx = max(p[:, 0].max() for p in polys)
fig, ax = plt.subplots(figsize=(14, 14 * 1500 / max(mx - mn, 1) + 1))
for i, p in enumerate(polys): ax.add_patch(MP(p - [mn, 0], closed=True, fc=plt.cm.tab20.colors[hash(g['placements'][i]['piece_id']) % 20], ec='k', lw=0.4))
ax.set_xlim(-5, mx - mn + 5); ax.set_ylim(-5, 1505); ax.set_aspect('equal'); ax.set_title(f'{s} N={N} {arm} width {mx-mn:.0f}')
fig.savefig(f'{R}/fig_polish_{s}_N{N}_{arm}.png', dpi=50, bbox_inches='tight')
