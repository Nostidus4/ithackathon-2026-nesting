import sys, json, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d7/experiments/v3_d7')
from composer import *
s, n = sys.argv[1], int(sys.argv[2]); T = int(sys.argv[3]) if len(sys.argv) > 3 else 20
t0 = time.time()
inst, sol, L, info, yr = compose(s, n, T=T)
print(s, n, 'length', round(L, 1), 'y', yr, 'time', round(time.time() - t0))
for i in info: print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in i.items()})
