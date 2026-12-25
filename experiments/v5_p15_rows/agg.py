import json,math,pandas as pd,numpy as np
from shapely.geometry import Polygon
r=json.load(open('results/bench/v5_p15_rows/rows.json'))
df=pd.DataFrame([x for x in r if 'dens' in x]); print('errs',[x for x in r if 'err' in x or 'dens' not in x])
sm=pd.read_csv('results/bench/v5_all/summary.csv').set_index('set')
rows=[]
for s,g in df.groupby('set'):
    d=json.load(open('data/official_repo/train/%s.json'%s))
    A=[Polygon(p['vertices']).area*p['quantity'] for p in d['pieces']]; tot=sum(A)
    big=dict(zip(g.type,g.dens)); Lk={}
    row=dict(set=s,kas=sm.loc[s,'kas'],UB=sm.loc[s,'UB'],nlarge=len(g),largeShare=round(sum(A[i] for i in big)/tot,2),med=round(g.dens.median(),3),min=round(g.dens.min(),3),minDist=round(g.minDist.min(),3))
    for rs in (.7,.8,.9):
        L=sum(A[i]/(1500*(big[i] if i in big else rs)) for i in range(len(A)))
        row['n@%.1f'%rs]=min(int(6000//L),int(sm.loc[s,'UB']))
    rows.append(row)
t=pd.DataFrame(rows); print(t.to_string(index=False))
print(df[['set','type','share','dens','pat','r','th','p','s','minDist','inside']].round(3).to_string(index=False))
print('overall median',df.dens.median(),'min',df.dens.min(),'max',df.dens.max(),'mean time',df.time.mean(),'all inside',df.inside.all(),'minDist',df.minDist.min())
print((t['n@0.8']>t.kas).sum(),(t['n@0.8']==t.kas).sum(),(t['n@0.8']<t.kas).sum())
