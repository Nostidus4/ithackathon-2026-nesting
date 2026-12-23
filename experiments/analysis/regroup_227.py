"""Move low-total-area types into dedicated columns, keeping all other poses fixed."""
import json
import math
from pathlib import Path
from shapely.geometry import Polygon

name = 'set_000227.json'
data = json.loads((Path('data/official_repo/train') / name).read_text())
plan = json.loads((Path('results/bench/int100_t300/bundle') / name).read_text())
pieces = data['pieces']
areas = {p['id']: Polygon(p['vertices']).area * p['quantity'] for p in pieces}
small = [p for p in pieces if areas[p['id']] < .03 * sum(areas.values())]
items = plan['placements']
def extent():
    return max(x for i in items for x, y in i['vertices'])

before = extent()
gap = 1.01
x0 = max(x for i in items if areas[i['piece_id']] >= .03 * sum(areas.values())
         for x, y in i['vertices']) + gap
for p in small:
    v = p['vertices']
    a,b,c,d = Polygon(v).bounds
    if c-a > d-b:
        v = [(-y,x) for x,y in v]
        a,b,c,d = Polygon(v).bounds
    w,h = c-a,d-b
    rows = math.floor((data['W'] - gap)/(h + gap))
    group = [i for i in items if i['piece_id'] == p['id']]
    for j,i in enumerate(group):
        col,row = divmod(j,rows)
        i['vertices'] = [[x-a+x0+col*(w+gap),y-b+gap+row*(h+gap)] for x,y in v]
    x0 += math.ceil(len(group)/rows)*(w+gap)
    print(p['id'],len(group))
print(before, extent())
assert extent() <= data['L']
Path('results/dataset_analysis/regroup_227.json').write_text(json.dumps(plan))
