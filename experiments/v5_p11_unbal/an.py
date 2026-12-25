import json,sys,random,math,statistics as st
sys.path.insert(0,'/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/experiments/v5_p12_native')
from stats import *
R=load('results/bench/v5_p11_unbal/out/results.jsonl')
rs=[]
for s in "000043 000339 000422 000444 000768 000882".split():
    row=[]
    for sd in (0,1):
        u1=R[(f'v5p11U1_set_{s}',1,60,sd)]['width'];u2=R[(f'v5p11U2_set_{s}',1,60,sd)]['width'];k2=R[(f'set_{s}',2,60,sd)]['width']
        r=(u1+u2)/(2*k2);rs.append(r);row.append((round(u1),round(u2),round(k2),round(r,4)))
    print(s,row)
print('median R',st.median(rs),'CI',ci(rs)[1:], 'n',len(rs), 'min',min(rs),'max',max(rs))
