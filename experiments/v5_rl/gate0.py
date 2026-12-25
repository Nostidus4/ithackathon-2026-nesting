import sys, json, time, random, numpy as np
from multiprocessing import Pool
from decoder import Inst, decode, verify
SETS="000339,000043,000890,000450,000444,000832,000547,000768,000902,000422,000290,000200,000882,000589,000874,000266".split(',')
REF='/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/results/bench/v5_p1_narrow/control/results.jsonl'
OUT='/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/results/bench/v5_rl/gate0.jsonl'
N_RAND=int(sys.argv[1]); N_BEST=int(sys.argv[2]); C=float(sys.argv[3])
def job(sid):
    t0=time.time(); inst=Inst(sid,2,C); rng=random.Random(1); res={'set':sid,'C':C}
    idx=list(range(inst.n))
    # bbox height of a type (angle 0)
    bb=lambda i: inst.types[inst.items[i]].bounds
    heur={'area':lambda i:-inst.area[i],
          'length':lambda i:-max(bb(i)[2]-bb(i)[0],bb(i)[3]-bb(i)[1]),
          'bboxh':lambda i:-(bb(i)[3]-bb(i)[1])}
    for name,f in heur.items():
        o=sorted(idx,key=f)
        w,_=decode(inst,o,{i:inst.angles[inst.items[i]] for i in idx},'best')
        res['h_'+name]=w
    ws=[]
    for _ in range(N_RAND):
        o=idx[:]; rng.shuffle(o)
        a={i:rng.choice(inst.angles[inst.items[i]]) for i in idx}
        w,_=decode(inst,o,a,'given'); ws.append(w)
    ws=[w for w in ws if w]; res['rand_best']=min(ws); res['rand_mean']=float(np.mean(ws)); res['rand_n']=len(ws)
    wb=[]
    for _ in range(N_BEST):
        o=idx[:]; rng.shuffle(o)
        w,_=decode(inst,o,{i:inst.angles[inst.items[i]] for i in idx},'best'); wb.append(w)
    res['randbest_best']=min(wb); res['randbest_mean']=float(np.mean(wb))
    res['time']=time.time()-t0
    return res
if __name__=='__main__':
    sp={}
    for l in open(REF):
        r=json.loads(l)
        if r['k']==2 and r['seed']==0: sp[r['set'][4:]]=r['sp_width']
    out=open(OUT,'a')
    with Pool(2) as p:
        for r in p.imap_unordered(job,SETS):
            r['sp']=sp[r['set']]; out.write(json.dumps(r)+'\n'); out.flush(); print(r,flush=True)
