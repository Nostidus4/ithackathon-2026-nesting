import json,csv,sys,collections
R='/Users/mac/Documents/ITHackathon'
plain={json.loads(l)['set']:json.loads(l) for l in open(f'{R}/results/bench/sparrow_ref/a120_summary.jsonl')}
B={r['set']:int(r['n']) for r in csv.DictReader(open(f'{R}/results/bench/module_tiling_best120.csv'))}
tags=sys.argv[1:]
T={t:{json.loads(l)['set']:json.loads(l) for l in open(f'{R}/results/bench/h3/{t}.jsonl')} for t in tags}
sets=[s for s in plain if all(s in T[t] for t in tags) and s in B]
print('set UB plain B',*tags,'best_of')
m=collections.defaultdict(float)
for s in sets:
    UB=plain[s]['UB']; ns=[T[t][s]['final_n'] for t in tags]
    print(s,UB,plain[s]['best_n'],B[s],*ns,max(ns))
    m['plain']+=plain[s]['best_n']/UB; m['B']+=B[s]/UB
    for t,n in zip(tags,ns): m[t]+=n/UB
    m['best_of']+=max(ns)/UB
print('N=',len(sets),{k:round(v/len(sets),4) for k,v in m.items()})
for t in tags: print(t,'max wall',round(max(T[t][s]['wall'] for s in sets),1),'wins vs plain',sum(T[t][s]['final_n']>plain[s]['best_n'] for s in sets),'ties',sum(T[t][s]['final_n']==plain[s]['best_n'] for s in sets),'losses',sum(T[t][s]['final_n']<plain[s]['best_n'] for s in sets))
