"""Planner with / without the pretrained prior, same budget, paired seeds, hold-out prior per order.
python experiments/bench_prior.py BUDGET MODE SEEDS MODELS_DIR [names]      MODELS_DIR/<order>.json = prior trained without <order> (train_prior.py fit --exclude)"""
import sys, json, glob, os
sys.path.insert(0, '.')
from server.core import *; import server.planner as pl; from server.planner import Planner, Infeasible
from server.prior import Prior; from server.validate import validate
import fcntl; _l = open('/tmp/finals_bench.lock', 'w')   # the lock is held per planner run only (<= budget), so other agents are never blocked for long
B = float(sys.argv[1]); mode = sys.argv[2]; seeds = [int(x) for x in sys.argv[3].split(',')]; MD = sys.argv[4]
names = sys.argv[5].split(',') if len(sys.argv) > 5 else sorted(os.path.basename(f)[:-5] for f in glob.glob('data/*.json') if len(json.load(open(f))['order']) == 4)
tot = {k: [0.0, 0.0] for k in ('base', 'prior')}
for nm in names:
    raw = json.load(open(f'data/{nm}.json')); o = Order.parse(raw, nm)
    for sd in seeds:
        row = []
        for kind in ('base', 'prior'):
            pl.Prior.load = staticmethod(lambda kind=kind: Prior.load(f'{MD}/{nm}.json') if kind == 'prior' else None)
            p = Planner(o, mode, {}, budget=B, seed=sd); fcntl.flock(_l, fcntl.LOCK_EX)
            try: p.run()
            except Infeasible as e: row.append(None); continue
            finally: fcntl.flock(_l, fcntl.LOCK_UN)
            us = p.usable(); y = p.ilp(us); fab = sum(us[n].L * v for n, v in y.items()); u = p.total_area / (fab * o.W)
            res = {'markers': [], 'placements': []}
            for i, (n, v) in enumerate(y.items()):
                res['markers'].append({'marker_id': i + 1, 'spreads': [min(100, v - j) for j in range(0, v, 100)]}); res['placements'] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
            ok = validate(raw, res, mode, {})['ok']; row.append((u, ok, p.jobs)); tot[kind][0] += p.total_area; tot[kind][1] += fab * o.W
        print(nm, 'seed', sd, 'base %.4f valid %s jobs %d | prior %.4f valid %s jobs %d | diff %+.4f' % (*row[0], *row[1], row[1][0] - row[0][0]), flush=True)
for k, (a, f) in tot.items(): print(k, 'TOTAL %.4f' % (a / f))
print('DIFF (prior - base) %+.4f' % (tot['prior'][0] / tot['prior'][1] - tot['base'][0] / tot['base'][1]))
