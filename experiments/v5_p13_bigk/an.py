import sys,statistics as st
sys.path.insert(0,'/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/experiments/v5_p12_native')
from stats import *
O='results/bench/v5_p13_bigk/'
K2=load('results/bench/v5_p11_unbal/out/results.jsonl')
A=load(O+'k4T120/results.jsonl');B=load(O+'k4T240/results.jsonl')
ra=[];rb=[]
for s in "000043 000339 000422 000444 000768 000882".split():
    row=[]
    for sd in (0,1):
        k2=K2[(f'set_{s}',2,60,sd)]['width'];a=A[(f'set_{s}',4,120,sd)]['width'];b=B[(f'set_{s}',4,240,sd)]['width']
        ra.append((a/4)/(k2/2));rb.append((b/4)/(k2/2));row.append((round(k2),round(a),round(b),round(ra[-1],4),round(rb[-1],4)))
    print(s,row)
print('T120',ci(ra),'T240',ci(rb))
