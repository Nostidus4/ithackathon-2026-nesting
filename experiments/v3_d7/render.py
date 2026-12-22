import sys, json
sys.path.insert(0, '.')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
from bandlay import *
base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
for s in sys.argv[1:]:
    n = base[s]['n']
    inst, sol, st, res = compose_band(s, n, T=30)
    cols = plt.cm.tab20.colors
    fig, ax = plt.subplots(figsize=(14, max(2.6, 14 * 1500 / max(st['length'], 6000))), dpi=60)
    for p in sol.placements:
        ax.add_patch(MP(materialise(inst, p), closed=True, fc=cols[p.type_index % 20], ec='k', lw=0.15))
    ax.plot([6000, 6000], [0, 1500], 'r-', lw=1)
    ax.set_xlim(0, max(st['length'], 6000) + 50); ax.set_ylim(0, 1500); ax.set_aspect('equal'); ax.axis('off')
    ax.set_title('%s n=%d (n_base): pure band layout length %.0f mm > 6000 (red line), NOT valid' % (s, n, st['length']), fontsize=9)
    fig.savefig(f'../../results/bench/v3_d7/band_{s}.png', bbox_inches='tight'); plt.close(fig)
    print(s, st['length'])
