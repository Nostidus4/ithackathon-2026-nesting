"""E1: build 6 single-type instances (v3d8_*) in the train dir + start files (lattice cluster of c copies)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seedlib as S
OUT = os.path.join(S.HERE, '../../results/bench/v3_d8/e1'); os.makedirs(OUT + '/starts', exist_ok=True)
plan = {p['name']: p for p in json.load(open('/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d6/experiments/v3_d6/plan.json'))}
T = S.load_types()
SEL = [('set_000595', 2), ('set_000278', 10), ('set_000408', 3), ('set_000513', 6), ('set_000041', 5), ('set_000720', 0)]
rows = []
for s, ti in SEL:
    rec = T[(s, ti)]
    c = rec['c']
    cl = S.cluster(rec, c)
    md = S.overlap_report(rec, cl['items'])
    name = f'v3d8_{s}_t{ti}'
    inst = json.load(open(f'{S.TRAIN}/{s}.json'))
    p = inst['pieces'][ti]
    json.dump({'L': inst['L'], 'W': inst['W'], 'pieces': [{'id': p['id'], 'quantity': c, 'vertices': p['vertices']}]}, open(f'{S.TRAIN}/{name}.json', 'w'))
    # the instance has one piece type: type index 0
    items = [[0] + it[1:] for it in cl['items']]
    json.dump({'width': cl['width'], 'items': items}, open(f'{OUT}/starts/{name}.json', 'w'))
    rows.append(dict(name=name, set=s, type=ti, c=c, area=rec['area'], share=rec['share'], d1_rho=rec['rho'], d1_width=rec['width'],
                     lat_inf=max(l['dens'] for l in rec['double']), lat_strip_dens=cl['dens'], lat_width=cl['width'], min_dist=md, lat=cl['lat'], t=cl['t']))
    print(rows[-1])
json.dump(rows, open(f'{OUT}/plan.json', 'w'), indent=1)
