import sys, json; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3')
from h3lib import *
sets=[json.loads(l) for l in open(f'{ROOT}/results/bench/sparrow_ref/a120_summary.jsonl')]
for d in sets:
    s=d['set']; inst=load_instance(inst_path(s)); nb=d['best_n']
    row=[]
    for k in [1,2,3,4]:
        if k>nb: continue
        r=sp_run(inst,k,12,f'{ROOT}/results/bench/h3/survey/{s}_k{k}')
        if not r['ok']: row.append((k,None)); continue
        p,x0,x1=period(inst,r['sol'])
        row.append((k,round(p/k,1), round(6000/(p/k),2)))
    print(s,'UB',d['UB'],'plain',nb,'plain_len/kit',round(d['best_res']['len']/nb,1),'plainfit',round(6000/(d['best_res']['len']/nb),2),row,flush=True)
