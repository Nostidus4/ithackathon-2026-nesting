"""P18 step 3: kas recompress (sparrow separator, whole sheet) on n+1 layouts. usage: run_rc.py TAG(kas|kas_tail) [PAR] [THREADS] [TIME] [WIDEN]"""
import json, os, subprocess, sys, time, glob
from concurrent.futures import ThreadPoolExecutor
tag=sys.argv[1]; par=int(sys.argv[2]) if len(sys.argv)>2 else 3; thr=int(sys.argv[3]) if len(sys.argv)>3 else 2
T=sys.argv[4] if len(sys.argv)>4 else '100'; WID=sys.argv[5] if len(sys.argv)>5 else '300'
R='results/bench/v5_p18_insert/'; K='kas/target/release/kas'
env=dict(os.environ,KAS_ROTBIAS='8',KAS_POLES='32:0,8:0.8,4:0.9')
sets=open('experiments/v5_bench_all/sets.txt').read().strip().split(',')
def one(s):
    f=glob.glob(f'{R}in/{s}_{tag}_n*.json'); f=[x for x in f if not x.endswith('stats.json')][0]
    out=f'{R}out/{s}_{tag}.json'
    t0=time.time()
    r=subprocess.run(['nice','-n','5',K,'recompress','--instance',f'data/official_repo/train/{s}.json','--layout',f,'--out',out,'--time',T,'--threads',str(thr),'--seed','0','--attempt','8','--step0','8','--widen',WID,'--then-lp'],capture_output=True,text=True,env=env)
    try: j=json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: j=dict(raw=(r.stdout+r.stderr)[-300:])
    v=subprocess.run([K,'validate','--instance',f'data/official_repo/train/{s}.json','--output',out,'--json'],capture_output=True,text=True)
    try: vj=json.loads(v.stdout)
    except Exception: vj={}
    rec=dict(set=s,tag=tag,k=j.get('k'),init_ok=j.get('init_ok'),extent_before=j.get('extent_before'),extent_after=j.get('extent_after'),excess_after=j.get('excess_after'),fits=j.get('fits'),
             attempts=j.get('attempts'),successes=j.get('successes'),valid_rc=j.get('valid'),val_valid=vj.get('valid'),n_errors=vj.get('n_errors'),min_gap=vj.get('min_gap'),n=vj.get('n'),secs=time.time()-t0)
    print(json.dumps(rec),flush=True); return rec
with ThreadPoolExecutor(par) as ex: list(ex.map(one,sets))
