import json,sys,matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as P
O='results/bench/v3_d10/'
for s in sys.argv[1:]:
    o=json.load(open(O+f'out/{s}_t84.json'))
    fig,ax=plt.subplots(figsize=(12,3.2),dpi=70)
    cm=plt.get_cmap('tab20'); ids={}
    for p in o['placements']:
        c=ids.setdefault(p['piece_id'],len(ids))
        ax.add_patch(P(p['vertices'],fc=cm(c%20),ec='k',lw=0.2))
    ax.set_xlim(0,6000);ax.set_ylim(0,1500);ax.set_aspect('equal');ax.axis('off')
    fig.savefig(O+f'png_{s}.png',bbox_inches='tight');plt.close(fig)
