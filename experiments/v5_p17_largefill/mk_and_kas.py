"""P17 step 1-2: build large-only instance, run kas. usage: mk_and_kas.py SET THREADS"""
import json, os, subprocess, sys, time
from shapely.geometry import Polygon
s=sys.argv[1]; th=sys.argv[2]
R='results/bench/v5_p17_largefill/'
d=json.load(open(f'data/official_repo/train/{s}.json'))
A=[Polygon(p['vertices']).area*p['quantity'] for p in d['pieces']]
keep=[p for p,a in zip(d['pieces'],A) if a/sum(A)>=0.05]
d2=dict(d); d2['pieces']=keep
json.dump(d2,open(f'{R}inst/{s}.json','w'))
env=dict(os.environ,KAS_ROTBIAS="8",KAS_POLES="32:0,8:0.8,4:0.9",KAS_ORIENT="s3",KAS_ORIENT_SCHED="0.7:0,0.3:free")
cmd=['nice','-n','5','kas/target/release/kas','--input',f'{R}inst/{s}.json','--output',f'{R}kas/{s}.json','--time','120','--seed','0','--threads',th,
 '--final-compact','--compact-slack','120','--compact-time','20','--compact-method','lp','--final-recompress','--recompress-slack','120','--rc-retry','--rc-slp','--rc-lp-first','--lp-wall','1e-4','--wall-margin','5']
t0=time.time(); r=subprocess.run(cmd,env=env,capture_output=True,text=True)
rt=time.time()-t0
open(f'{R}kas/{s}.log','w').write(r.stdout[-3000:]+r.stderr[-3000:])
pl=json.load(open(f'{R}kas/{s}.json'))['placements']
ns=len(set(p['set_id'] for p in pl))
print(json.dumps(dict(set=s,nlarge_types=len(keep),n_large=ns,kas_time=rt)),flush=True)
