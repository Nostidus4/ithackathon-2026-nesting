import sys,statistics as st
sys.path.insert(0,'/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/experiments/v5_p12_native')
from stats import *
O='results/bench/v5_p12_native/'
D=load(O+'def/results.jsonl');N=load(O+'nat/results.jsonl')
e=[];w=[]
for k in sorted(D):
    de=D[k]['evals']/30;ne=N[k]['evals']/30;e.append(ne/de);w.append(N[k]['width']/D[k]['width'])
    print(k[0],k[3],'evals/s def %.0f nat %.0f ratio %.3f | width def %.1f nat %.1f ratio %.4f'%(de,ne,ne/de,D[k]['width'],N[k]['width'],N[k]['width']/D[k]['width']))
print('evals ratio median/CI',ci(e),'width ratio',ci(w))
