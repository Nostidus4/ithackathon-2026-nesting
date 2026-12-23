import sys, json, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/experiments/v3_d30')
from d30run import *
import chainlib
O = R + '/results/bench/v3_d30'
inst = Inst('000227', f'{O}/ctrl/c227a_5.json'); items = inst.items; X = extent_of(items)
instp = f'{R}/data/official_repo/train/set_000227.json'
mx = np.array([it['V'][:, 0].max() for it in items])
area = np.array([inst.area[it['pid']] for it in items])
right = [i for i in np.argsort(-mx)[:10]]
big = [i for i in np.argsort(-area) if mx[i] > X - 1200 and i not in right][:10]
cand = list(right) + list(big)
out = open(f'{O}/rank227.jsonl', 'a')
for i in cand:
    rest = [it for j, it in enumerate(items) if j != i]
    p = f'{O}/runs/rk_{i}.json'; write_layout(rest, p)
    t = time.time()
    ea, eb, dt = chainlib.compact(instp, p, p + '.o.json', '5e-4', ctime=60)
    rec = dict(i=int(i), pid=items[i]['pid'], cx=round(items[i]['cx']), area=float(area[i]), before=X, after=ea, gain=None if ea is None else X - ea, secs=round(dt, 1))
    out.write(json.dumps(rec) + '\n'); out.flush(); print(rec, flush=True)
