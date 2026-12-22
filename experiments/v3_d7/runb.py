import sys, json, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d7/experiments/v3_d7')
from bandlay import *
s, n, T = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
t0 = time.time()
inst, sol, st, res = compose_band(s, n, T=T, write=f'/tmp/v3d7_{s}_{n}.json')
print(s, n, 'length %.0f ymax %.1f band %.0f strip %.0f dens %s' % (st['length'], st['ymax'], st['x_band'], st['w_strip'], st['strip_dens']), 'time', round(time.time() - t0))
for x in st['sections']: print('  ', {k: (round(v, 1) if isinstance(v, float) else v) for k, v in x.items()})
print(res)
