import sys, json, time, os
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/experiments/v3_d30')
from d30run import *
import chainlib
O = R + '/results/bench/v3_d30'
sid, tag, c0, mode = sys.argv[1:5]
configs = [(8, 0), (10, 0)] if len(sys.argv) <= 5 else eval(sys.argv[5])
deltas = [0.25, 5.0]
inst = f'{R}/data/official_repo/train/set_{sid}.json'
os.makedirs(f'{O}/runs', exist_ok=True)
def log(m):
    print(m, flush=True)
pre = f'{O}/runs/{tag}_{mode}'
fin, recs, X0, X1, secs = run_arm(sid, c0, mode, configs, deltas, 7, pre, log=log)
out = dict(sid=sid, tag=tag, mode=mode, start=c0, X0=X0, X_after_d30=X1, d30_secs=secs, recs=recs)
res = None
if X1 < X0 - 1e-9:
    p, e, s, tr = chainlib.chain(inst, fin, pre + '_ch', log=log)
    out['X_chain_after_d30'] = e; out['chain_secs'] = s
json.dump(out, open(pre + '.json', 'w'), default=str)
log(f'DONE {tag} {mode} X0={X0:.3f} d30={X1:.3f} chain={out.get("X_chain_after_d30")} secs={secs:.0f}')
