"""Offline D17. No production geometry written. Run from root with .venv/bin/python."""
import json
from pathlib import Path
from itertools import combinations
from collections import Counter, defaultdict
from statistics import mean
import shapely as sh

def features(path):
    pieces=json.loads(path.read_text())['placements']
    polys=[sh.Polygon(p['vertices']) for p in pieces]
    contacts=Counter()
    for i,j in zip(*sh.STRtree(polys).query(polys,predicate='dwithin',distance=3)):
        if i<j:
            contacts[tuple(sorted([pieces[i]['piece_id'],pieces[j]['piece_id']]))]+=1
    return contacts

root = Path('.claude/worktrees/v3-d17/results/bench/v3_d17')
groups = defaultdict(list)
for log in sorted(root.glob('*/results.jsonl')):
    rows = {(r['set'],r['seed']):r for r in map(json.loads,log.read_text().splitlines())}
    if len(rows)!=18:
        continue
    for (sid,seed),r in rows.items():
        assert (r['k'],r['T'],r['workers'])==(2,60,2)
        path=log.parent/'official'/f'{sid}_k2_T60_s{seed}.json'
        contacts=features(path)
        groups[sid,log.parent.name].append((seed,r,contacts))

def w(r,t):
    return min((x for s,x in r['trace'] if s<=t),default=float('inf'))

def score(p,elite,poor):
    def overlap(q):
        return sum((p&q).values())/sum((p|q).values())
    return mean(map(overlap,elite))-mean(map(overlap,poor))

def win(x,y):
    return 1 if x<y else .5 if x==y else 0

print('groups',len(groups))
for t in [10,20,30]:
    pairs=[]
    for runs in groups.values():
        assert len(runs)==3
        for (_,a,_),(_,b,_) in combinations(runs,2):
            if w(a,t)>w(b,t): a,b=b,a
            if w(a,t)==w(b,t):continue
            pairs.append((win(a['width'],b['width']),100*(1-2*w(a,60-t)/(w(a,60)+w(b,60)))))
    print('early',t,len(pairs),'pair accuracy, approx equal time saved %',*[round(mean(x),4) for x in zip(*pairs)])
def compare(a,b,p,q,elite,poor):
    delta=score(p,elite,poor)-score(q,elite,poor)
    gap=a['width']-b['width']
    return (win(delta*gap,0),win((sum(p.values())-sum(q.values()))*gap,0),
            100*abs(gap)/(a['width']+b['width'])*(2*win(delta*gap,0)-1))

def report(sid,acc):
    print(sid,len(acc),*[round(mean(c),4) for c in zip(*acc)])

total=[]
for sid in sorted({k[0] for k in groups}):
    blocks=[v for (s,arm),v in groups.items() if s==sid]
    acc=[]
    for runs in blocks:
        for (i,a,p),(j,b,q) in combinations(runs,2):
            # Train on third seed only, excluding the arm under evaluation
            train=sorted([(r['width'],c) for v in blocks if v is not runs for s,r,c in v if s not in (i,j)],key=lambda v:v[0])
            elite=[c for _,c in train[:3]]
            poor=[c for _,c in train[-3:]]

            acc.append(compare(a,b,p,q,elite,poor))
    report(sid,acc)
    total.extend(acc)
report('D17 similarity, count-only, predicted width saving %',total)

# Separate archive. Train on seeds 0/1, compare seeds 2 vs 3 in each test arm.
train9=defaultdict(list)
test9=defaultdict(list)
root9=Path('.claude/worktrees/v3-d9/results/bench/v3_d9')
for log in sorted(root9.glob('*/results.jsonl')):
    rows = {(r['set'],r['seed']):r for r in map(json.loads,log.read_text().splitlines())}
    for (sid,seed),r in rows.items():
        if (r['k'],r['T'],r['workers'])!=(2,120,2): continue
        path=log.parent/'official'/f'{sid}_k2_T120_s{seed}.json'
        contacts=features(path)
        if seed in (0,1):
            train9[sid].append((r['width'],contacts))
        else:
            test9[sid,log.parent.name].append((r,contacts))
total=[]
for sid in sorted(train9):
    train=sorted(train9[sid],key=lambda x:x[0])
    acc=[]
    for (s,arm),runs in test9.items():
        if s!=sid:continue
        (a,p),(b,q)=runs
        acc.append(compare(a,b,p,q,[c for _,c in train[:3]],[c for _,c in train[-3:]]))
    report(sid,acc)
    total.extend(acc)
report('D9 similarity, count-only, predicted width saving %',total)

# Low-parameter paired logistic model, fitted per held-out instance. Fixed L2.
import numpy as np

def trajectory(r,t):
    cuts=[w(r,t*f) for f in (.25,.5,.75,1)]
    return np.array([*np.log(cuts),np.log1p(sum(s<=t for s,_ in r['trace'])),
                     (t-max([s for s,_ in r['trace'] if s<=t],default=0))/t])

for t in (10,20,30):
    samples=[(sid,trajectory(a,t)-trajectory(b,t),a,b)
             for (sid,arm),runs in groups.items()
             for (_,a,_),(_,b,_) in combinations(runs,2)]
    assert all(np.isfinite(x).all() for _,x,_,_ in samples)
    results=[]
    for hold in sorted({v[0] for v in samples}):
        train=[(x,a['width']<b['width']) for s,x,a,b in samples if s!=hold]
        X,y=map(np.asarray,zip(*train))
        scale=np.maximum(np.sqrt((X**2).mean(axis=0)),1e-8)
        X=X/scale
        beta=np.zeros(X.shape[1])
        for step in range(15):
            prob=1/(1+np.exp(-X@beta))
            beta-=np.linalg.solve(X.T@((prob*(1-prob))[:,None]*X)+10*np.eye(len(beta)),X.T@(prob-y)+10*beta)
        for s,x,a,b in samples:
            if s!=hold:continue
            if (x/scale)@beta<0:a,b=b,a
            results.append((win(a['width'],b['width']),100*(1-2*w(a,60-t)/(w(a,60)+w(b,60)))))
    print('logistic',t,len(results),*[round(mean(c),4) for c in zip(*results)])
