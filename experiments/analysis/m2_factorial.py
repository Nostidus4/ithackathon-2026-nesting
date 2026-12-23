"""Paired D32 policy contrasts. Input is a directory with A..E/results.jsonl."""
from pathlib import Path
from collections import defaultdict
from math import log
from statistics import mean
import json
import random
import sys

ARMS = 'ABCDE'

def contrasts(width):
    a,b,c,d,e = (100*log(width[x]) for x in ARMS)
    return dict(relax=a-b, swap3=a-c, interaction=b+c-a-d,
                combined=a-d, restart=a-e, over_restart=e-d)

def report(root):
    cells=defaultdict(dict)
    for arm in ARMS:
        for line in (root/arm/'results.jsonl').read_text().splitlines():
            r=json.loads(line)
            cell=(r['set'],r['seed'],r['k'],r['T'],r['workers'])
            if arm in cells[cell]:
                raise ValueError(f'duplicate {cell} {arm}')
            cells[cell][arm]=r['width']
    by_set=defaultdict(list)
    for key, widths in cells.items():
        if len(widths)==5:
            by_set[key[0]].append(contrasts(widths))
    n=sum(map(len,by_set.values()))
    print('complete cells',n,'of',len(cells),'sets',len(by_set))
    if not n:
        return
    rng=random.Random(0)
    for term in next(iter(by_set.values()))[0]:
        values=[mean(row[term] for row in rows) for rows in by_set.values()]
        boots=sorted(mean(rng.choices(values,k=len(values))) for _ in range(4000))
        print(f'{term:15s} {mean(values):+.4f} [{boots[100]:+.4f}, {boots[3899]:+.4f}] positive sets {sum(v>1e-10 for v in values)}')
    if n!=24 or len(by_set)!=8 or any(len(v)!=3 for v in by_set.values()):
        print('Incomplete or nonstandard design. Descriptive only.')

if __name__=='__main__':
    report(Path(sys.argv[1]))
