"""F17 (#77): soundness of the proofs. B is moved right by a known amount, so the original placement is a solution; "proved shut" would be a bug.
  python experiments/f17_sound.py MARKERS.jsonl"""
import sys; sys.path.insert(0,'.'); sys.path.insert(0,'experiments')
from f17_window import *
from collections import Counter
recs=[json.loads(l) for l in open(sys.argv[1])]; recs=[r for r in recs if r['T']==300]; T=Counter(); rnd=random.Random(11)
for r in recs:
    o,pp,P=load(r); M=Marker(o,pp,P,Nfp()); blk=M.blocked(6.0,0); C=Counter()
    for _ in range(12):
        K=rnd.choice([5,6,7,8,9]); w=random_window(M,rnd,6.0,0,K,K,blk)
        if not w: continue
        F,A,B=w; b=set(B); sh=rnd.uniform(3,9); M2=Marker(o,pp,[(k,a,x+(sh if k in b else 0),y) for k,a,x,y in M.P],M.nfp); M2.L=M.L+sh
        e,_,_=M2.solve(F,A,B,[(sh-.05,sh+4)],8.0,.2,3.0,margin=rnd.uniform(38,46)); q=e['stages'][0]; C['found' if q['d'] is not None else 'WRONG' if q['status']=='proved' else q['status']]+=1
    T+=C; print(r['mix'],r['k'],dict(C),flush=True)
print('total',dict(T))
