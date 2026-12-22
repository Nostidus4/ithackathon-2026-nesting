import sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
from common import *
for s in sys.argv[1:]:
    pl = load_layout(f'{BASE}/{s}.json')
    pcs = load_inst(s)
    ids = {pid: i for i, (pid, _, _) in enumerate(pcs)}
    cols = plt.cm.tab20.colors
    fig, ax = plt.subplots(figsize=(15, 4.2), dpi=70)
    for p in pl:
        ax.add_patch(MP(p['vertices'], closed=True, fc=cols[ids[p['piece_id']] % 20], ec='k', lw=0.2))
    ax.plot([6000, 6000], [0, 1500], 'r-', lw=1); ax.plot([0, 6000], [1500, 1500], 'r-', lw=1)
    ax.set_xlim(-20, 6020); ax.set_ylim(-20, 1520); ax.set_aspect('equal'); ax.axis('off')
    ax.set_title(f'{s} baseline layout (colour = piece type)', fontsize=9)
    fig.savefig(f'{OUT}/layout_{s}.png', bbox_inches='tight'); plt.close(fig)
