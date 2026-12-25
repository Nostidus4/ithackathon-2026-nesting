import json,statistics as st
B='/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/results/bench/'
c={}
for l in open(B+'v5_p1_narrow/control/results.jsonl'):
    r=json.loads(l)
    if r['seed']==0: c[r['set']]=r['sp_width']
rs=[]
for l in open(B+'v5_p6_bands/A_free/results.jsonl'):
    r=json.loads(l); s=r['set'].replace('v5p6_',''); R=r['sp_width']/c[s]; rs.append(R)
    print(s,round(r['sp_width'],1),round(c[s],1),round(R,4),r['n_feas'])
print('median',st.median(rs),'mean',st.mean(rs))
