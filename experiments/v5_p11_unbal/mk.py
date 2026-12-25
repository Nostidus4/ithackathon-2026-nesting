import json,sys
T='/Users/mac/Documents/ITHackathon/data/official_repo/train'
TMP='/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/results/bench/v5_p11_unbal/tmp'
import os
for s in "000043 000339 000422 000444 000768 000882".split():
    d=json.load(open(f'{T}/set_{s}.json'))
    # polygon area (shoelace)
    def A(v):
        return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v))))/2
    ps=d['pieces']; tot=sum(p['quantity']*A(p['vertices']) for p in ps)
    order=sorted(range(len(ps)),key=lambda i:-ps[i]['quantity']*A(ps[i]['vertices']) if False else -A(ps[i]['vertices']))
    # rule: types sorted by single-piece area desc; LARGE = prefix whose quantity*area share is in [0.60,0.75] closest to 0.675 (else closest overall)
    cum=0;pref=[]
    for n,i in enumerate(order,1):
        cum+=ps[i]['quantity']*A(ps[i]['vertices'])/tot; pref.append((n,cum))
    cand=[x for x in pref if .6<=x[1]<=.75] or pref
    n,sh=min(cand,key=lambda x:abs(x[1]-.675))
    L=set(order[:n])
    for name,extra in (('U1',L),('U2',set(range(len(ps)))-L)):
        e=json.loads(json.dumps(d))
        for i,p in enumerate(e['pieces']): p['quantity']=p['quantity']*(3 if i in extra else 2) if name=='U1' else p['quantity']*(2 if i in extra else 1)
        json.dump(e,open(f'{TMP}/v5p11{name}_set_{s}.json','w'))
        os.symlink(f'{TMP}/v5p11{name}_set_{s}.json',f'{T}/v5p11{name}_set_{s}.json') if not os.path.lexists(f'{T}/v5p11{name}_set_{s}.json') else None
    print(s,'types',len(ps),'LARGE types',n,'of',len(ps),'share %.3f'%sh)
