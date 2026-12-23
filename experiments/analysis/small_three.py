"""Three archived INT layouts. Test a separate right strip with the other pieces fixed."""
import csv
import json
import statistics as st
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Patch
import shapely as sh

D = Path('results/dataset_analysis')
B = Path('results/bench/int100_t300/bundle')
R = list(csv.DictReader((D/'weak_sets62.csv').open()))
dev = [r for r in R if r['dev50']=='1']
u = [float(r['util']) for r in dev]
print('dev50 mean, population sd, min, max',st.mean(u),st.pstdev(u),min(u),max(u))
for key in ('tail','wide40','narrow40'):
    print(key, -st.covariance([float(r[key]) for r in dev],u)/st.variance(u))
fig,axes = plt.subplots(3,1,figsize=(12,11))
fig.subplots_adjust(top=.88,bottom=.05,left=.04,right=.96,hspace=.36)
colors=['#154e66','#ef812a','#e8eff2']
fig.text(.045,.958,'Mảnh nhỏ nằm ở đâu trong ba layout?',fontsize=19,weight='bold',color='#15334a')
fig.legend(handles=[Patch(color=c,label=l) for c,l in zip(colors,['Mảnh còn lại','Mỗi mảnh < 3% diện tích bộ','Khoảng trống'])],
           loc='upper left',bbox_to_anchor=(.035,.945),frameon=False,ncol=3,fontsize=11)
rows=[]
for ax,num in zip(axes,['227','596','295']):
    r=next(r for r in R if r['id'].endswith(num))
    items=json.loads((B/(r['id']+'.json')).read_text())['placements']
    p=[sh.Polygon(i['vertices']) for i in items]
    n=int(r['n'])
    A=sum(g.area for g in p)/n
    assert abs(A/9e6-float(r['unit']))<1e-8
    for mode in ['piece','type']:
        share={}
        for i,g in zip(items,p):
            key=i['piece_id']
            share[key]=share.get(key,0)+g.area/(n*A)
        mask=[(g.area/A if mode=='piece' else share[i['piece_id']])<.03 for i,g in zip(items,p)]
        small=[g for g,b in zip(p,mask) if b]
        big=[g for g,b in zip(p,mask) if not b]
        tree=sh.STRtree(big)
        near=sum(g.distance(big[tree.nearest(g)])<=3 for g in small)
        # Lower bound on width of an exclusive strip, allowing perfect fill and zero gap.
        required=sum(g.area for g in small)/1500
        available=6000-max(g.bounds[2] for g in big)
        rows.append(dict(id=num,mode=mode,n=n,small=len(small),total=len(p),share=required*1500/(n*A),
                         close_to_large=near,min_strip_mm=required,tail_after_removal_mm=available,
                         shortfall_mm=max(0,required-available)))
        print(rows[-1])
        if mode=='piece':
            ax.set_facecolor(colors[2])
            ax.add_collection(PolyCollection([i['vertices'] for i in items],facecolors=[colors[int(b)] for b in mask],edgecolors='white',linewidths=.22))
            ax.set(xlim=(0,6000),ylim=(0,1500),aspect='equal',xticks=[],yticks=[])
            ax.set_title(f"{num}    {float(r['util']):.2%}    •    {n} bộ",loc='left',fontsize=12,weight='bold',color=colors[0])
            ax.set_title(f"{len(small)}/{len(p)} mảnh nhỏ    •    {required*1500/(n*A):.1%} diện tích vật liệu",loc='right',fontsize=11,color=colors[0])
            for spine in ax.spines.values():
                spine.set_color('#a7bdc8')
fig.text(.045,.015,'V3-INT  •  Tấm 6000 × 1500 mm  •  Màu theo diện tích từng mảnh, không theo tổng của từng loại.',fontsize=10,color=colors[0])
fig.savefig(D/'small_three.png',dpi=145)
with (D/'small_three.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
