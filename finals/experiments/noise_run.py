"""Noise baseline runner (issue #49). Like bench.py but appends one JSON line per dataset run.
   python experiments/noise_run.py OUT.jsonl BUDGET MODE SEED [names|all] ['{"max_length":8000}'] [--tag kaggle]
   Run from finals/. Cores: SOLVER_PROCS (recorded)."""
import sys, json, glob, os, time
sys.path.insert(0, '.'); from server.core import *; from server.planner import *
from server import planner as PL
from server.validate import validate
out, B, mode, seed = sys.argv[1], float(sys.argv[2]), sys.argv[3], int(sys.argv[4])
a = sys.argv[5] if len(sys.argv) > 5 else 'all'
names = sorted(os.path.basename(f)[:-5] for f in glob.glob('data/*.json') if 'dev3' not in f) if a == 'all' else a.split(',')
lim = json.loads(sys.argv[6]) if len(sys.argv) > 6 and not sys.argv[6].startswith('--') else {}
tag = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else ''
for nm in names:
    raw = json.load(open(f'data/{nm}.json')); o = Order.parse(raw, nm); t0 = time.time()
    rec = dict(dataset=nm, mode=mode, limits=lim, seed=seed, budget=B, cores=PL.PROCS, machine=tag, solver_procs_env=os.environ.get('SOLVER_PROCS'), os_cpus=os.cpu_count())
    p = Planner(o, mode, lim, budget=B, seed=seed)
    try: p.run()
    except Infeasible as e:
        rec.update(valid=False, infeasible=str(e)); open(out, 'a').write(json.dumps(rec) + '\n'); print(nm, 'INFEASIBLE', e, flush=True); continue
    us = p.usable(); y = p.ilp(us); fab = sum(us[n].L * v for n, v in y.items()); cap = lim.get('max_layers') or 100
    res = {'markers': [], 'placements': []}; ms = []
    for i, (n, v) in enumerate(y.items()):
        res['markers'].append({'marker_id': i + 1, 'spreads': [min(cap, v - j) for j in range(0, v, cap)]}); res['placements'] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
        ms.append(dict(sets=[int(x) for x in n], n_sets=int(sum(n)), layers=int(v), length=float(us[n].L), eff=p.util(n, us[n].L), runs=int(us[n].runs)))
    v = validate(raw, res, mode, lim)
    rec.update(kit_area=p.total_area, fabric_area=fab * o.W, eff=p.total_area / (fab * o.W), width=o.W, valid=bool(v['ok']), max_overlap_mm=v['max_overlap_mm'], errors=v['errors'][:3] if not v['ok'] else [], n_markers=len(ms), markers=ms, wall_s=round(time.time() - t0, 1), lp=p.best_u)
    open(out, 'a').write(json.dumps(rec) + '\n')
    print(f"{nm:20s} eff {rec['eff']:.4f} valid {rec['valid']} markers {len(ms)} wall {rec['wall_s']}", flush=True)
