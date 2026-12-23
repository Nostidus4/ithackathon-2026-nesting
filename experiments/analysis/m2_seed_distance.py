"""Same-arm seed pairs. Contact type multiset, no coordinates exported."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median
import json
import shapely as sh
from scipy.stats import spearmanr

for study, seconds in [(17, 60), (9, 120)]:
    root = Path(f'.claude/worktrees/v3-d{study}/results/bench/v3_d{study}')
    pairs = defaultdict(list)
    for log in sorted(root.glob('*/results.jsonl')):
        rows = {(r['set'], r['seed']): r for r in map(json.loads, log.read_text().splitlines())}
        if len(rows) != (18 if study == 17 else 12):
            continue
        runs = defaultdict(list)
        for (sid, seed), r in rows.items():
            if (r['k'], r['T'], r['workers']) != (2, seconds, 2):
                continue
            path = log.parent/'official'/f'{sid}_k2_T{seconds}_s{seed}.json'
            pieces = json.loads(path.read_text())['placements']
            polys = [sh.Polygon(p['vertices']) for p in pieces]
            contacts = Counter(tuple(sorted((pieces[i]['piece_id'], pieces[j]['piece_id'])))
                               for i, j in zip(*sh.STRtree(polys).query(polys, predicate='dwithin', distance=3))
                               if i < j)
            runs[sid].append((r['width'], contacts))
        for sid, group in runs.items():
            for (a,p),(b,q) in combinations(group, 2):
                d = 1 - sum((p & q).values()) / sum((p | q).values())
                pairs[sid].append((d, 200*abs(a-b)/(a+b)))
    data = sum(pairs.values(), [])
    def show(key, rows):
        d,g = zip(*rows)
        print(key, len(rows), round(median(d),3), round(median(g),3),
              round(spearmanr(d,g).statistic,3),sum(x<=.5 for x in g))
    show(study, data)
    for sid, rows in sorted(pairs.items()):
        show(sid, rows)
    for label, sign in [('more similar',-1),('more different',1)]:
        show(label, [r for rows in pairs.values() for r in sorted(rows,key=lambda v:sign*v[0],reverse=True)[:len(rows)//2]])
