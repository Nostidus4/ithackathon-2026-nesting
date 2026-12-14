"""targeted runs. usage: trun.py [--workers 2]. jobs claimed with O_EXCL; records in results/bench/h3f/tblocks.jsonl"""
import sys, argparse; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from wrun import *
TS = ["set_000925","set_000070","set_000249","set_000693","set_000903","set_000264","set_000853","set_000824","set_000787","set_000136"]
T = json.load(open(f"{OUT}/targets.json"))
def jobs():
    J=[]
    for s in TS:  # warm compress of the best dominant block, 30 s compress only
        J.append((s,"warm",T[s]["dom_k"],30,0))
    for sd in (0,1):
        for s in TS:
            k=T[s]["dom_k"]; J.append((s,"fresh",k,80,(4 if k==1 else 2)+sd))
    return J
if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--workers",type=int,default=2); a=ap.parse_args()
    os.makedirs(f"{OUT}/claims",exist_ok=True); os.makedirs(f"{OUT}/blocks",exist_ok=True)
    for (s,kind,k,Tt,sd) in jobs():
        key=f"{s}_{kind}_k{k}_T{Tt}_s{sd}"
        try: os.close(os.open(f"{OUT}/claims/{key}",os.O_CREAT|os.O_EXCL|os.O_WRONLY))
        except FileExistsError: continue
        inst=load_instance(inst_path(s)); wd=f"{OUT}/tmp/{key}"
        up=subprocess.run(["uptime"],capture_output=True,text=True).stdout.strip()
        init=None; e=None; c=None
        if kind=="warm":
            nm=T[s]["dom"]; L=load_blocks(s,inst,[tuple(int(x) for x in (nm[1],nm[3:nm.index('s')],nm[nm.index('s')+1:]))])
            sol=list(L.values())[0][0]
            rec=[json.loads(l) for l in open(f"{OUT_E}/blocks.jsonl")]
            spw=[r['sp_width'] for r in rec if r['set']==s and r['k']==k and r['T']==80 and r['seed']==int(nm[nm.index('s')+1:])][0]
            init=(sol,spw); e=0; c=Tt
        sol,info=run_block(inst,k,Tt,sd,wd,a.workers,init=init,e=e,c=c)
        r=dict(set=s,kind=kind,k=k,T=Tt,seed=sd,workers=a.workers,uptime=up,**info)
        if sol is not None: json.dump([[p.set_id,p.type_index,p.theta,p.tx,p.ty] for p in sol.placements],open(f"{OUT}/blocks/{key}.json","w"))
        shutil.rmtree(wd,ignore_errors=True)
        open(f"{OUT}/tblocks.jsonl","a").write(json.dumps(r)+"\n"); print(json.dumps(r),flush=True)
