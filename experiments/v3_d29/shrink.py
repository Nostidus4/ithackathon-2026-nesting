"""D29 step 2: iterative sparrow-window shrink + LP.  usage: shrink.py BASE_INST LAYOUT OUT_PREFIX CENTRE WIDTH STEP SECS_PER_STEP MAXSTEPS [seamlist]
Each step: target L = extent - STEP, `kas recompress` with one window [CENTRE-W/2, CENTRE+W/2] (centre may be a comma list: the windows are
applied one after the other, cycled).  Stops when a step does not fit.  Finally `kas compact --compact-mode lp`.
Prints one JSON line per step.  1 thread, nice 19 expected from the caller."""
import json, subprocess, sys, os
R='/Users/mac/Documents/ITHackathon'; KAS=R+'/results/bench/int3_t300/bin/kas'
base, lay, pre, centres, W, step, secs, maxsteps = sys.argv[1], sys.argv[2], sys.argv[3], [float(x) for x in sys.argv[4].split(',')], float(sys.argv[5]), float(sys.argv[6]), float(sys.argv[7]), int(sys.argv[8])
env=dict(os.environ, KAS_LP_WALL='1e-4', KAS_RAW_OUT='1')
d=json.load(open(base))
def ext_of(path):
    v=json.load(open(path))['placements']; xs=[x for p in v for x,_ in p['vertices']]; return max(xs)-min(xs)
cur=lay; ext=ext_of(lay); ci=0; fails=0; log=[]
for s in range(maxsteps):
    d['L']=ext-step; ip=f'{pre}_inst.json'; json.dump(d,open(ip,'w'))
    out=f'{pre}_s{s}.json'; c=centres[ci%len(centres)]; ci+=1
    r=subprocess.run([KAS,'recompress','--instance',ip,'--layout',cur,'--out',out,'--time',str(secs),'--threads','1','--win-width',str(W),'--win-pitch','1e7','--rc-offset',str(max(0,c-W/2)),'--rc-retry'],capture_output=True,text=True,env=env)
    try: j=json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: print('ERR',r.stdout[-200:],r.stderr[-300:]); break
    ok=j.get('fits') and j.get('valid')
    print(json.dumps(dict(step=s,centre=c,target=ext-step,after=j.get('extent_after'),fits=j.get('fits'),valid=j.get('valid'),init_ok=j.get('init_ok'),secs=round(j.get('secs',0),1))),flush=True)
    if ok:
        cur=out; ext=j['extent_after']; fails=0
    else:
        fails+=1
        if fails>=len(centres): break
print('FINAL_SPARROW',cur,ext)
r=subprocess.run([KAS,'compact','--instance',ip,'--layout',cur,'--out',f'{pre}_lp.json','--compact-mode','lp','--compact-time','60','--threads','1'],capture_output=True,text=True,env=env)
j=json.loads(r.stdout.strip().splitlines()[-1]); print('LP',json.dumps(dict(before=j['extent_before'],after=j['extent_after'],valid=j['valid'],min_gap=j['min_gap'])))
