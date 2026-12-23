"""Integrate void by adjacent piece size along horizontal and vertical scanlines."""
import json
from pathlib import Path
from collections import Counter
import shapely as sh

def scan(polys, big, axis, step):
    x = max(p.bounds[2] for p in polys)
    w,h = (x,1500) if axis==0 else (1500,x)
    tree = sh.STRtree(polys)
    total = Counter()
    count = round(h/step)
    for i in range(count):
        t = h*(i+.5)/count
        line = sh.LineString([(0,t),(w,t)] if axis==0 else [(t,0),(t,w)])
        spans = []
        for j in tree.query(line):
            for seg in sh.get_parts(polys[j].intersection(line)):
                if seg.length:
                    spans.append((seg.bounds[axis],seg.bounds[axis+2],j))
        last,prev = 0,None
        for a,b,j in sorted(spans)+[(w,w,None)]:
            if a>last:
                key = ('edge' if prev is None or j is None else 'same' if prev==j
                       else ['SS','LS','LL'][int(big[j])+int(big[prev])])
                total[key] += (a-last)*h/count/9e4
            prev,last = j,b
    return total

if __name__=='__main__':
    for num in ('227','596','295'):
        items=json.loads(Path(f'results/bench/int100_t300/bundle/set_000{num}.json').read_text())['placements']
        polys=[sh.Polygon(p['vertices']) for p in items]
        kit=sum(p.area for p in polys)/len({i['set_id'] for i in items})
        big=[p.area>=.03*kit for p in polys]
        for step in [5,2]:
            both=Counter()
            for axis in (0,1):
                c=scan(polys,big,axis,step)
                both.update(c)
                print(num,step,axis,round(c['LL'],3))
            print({k:round(v/2,3) for k,v in both.items()},sum(both.values())/2)
