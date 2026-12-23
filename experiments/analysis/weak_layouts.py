"""Draw the bundle layout anatomy from weak_sets62.csv and actual placements."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Rectangle, Patch
import shapely as sh

D=Path('results/dataset_analysis')
R={x['id'][-3:]:x for x in csv.DictReader((D/'weak_sets62.csv').open())}
fig,axes=plt.subplots(3,1,figsize=(12,11))
fig.subplots_adjust(top=.88,bottom=.05,left=.045,right=.955,hspace=.35)
ink='#15334a'
colors=['#216576','#feb45f','#f6dce3','#dae3e9']
fig.text(.045,.958,'Cùng một tấm vải, ba kiểu sử dụng diện tích',fontsize=19,weight='bold',color=ink)
fig.legend(handles=[Patch(color=c,label=l) for c,l in zip(colors,['Mảnh vải','Vùng trống lọt đĩa Ø40 mm','Khe còn lại','Đuôi chưa dùng'])],
           loc='upper left',bbox_to_anchor=(.035,.945),frameon=False,ncol=4,fontsize=11)
for ax,(num,title) in zip(axes,[('227','Còn đuôi dài'),('596','Dùng hết chiều dài, còn nhiều lỗ bên trong'),('295','Mức util cao nhất trong 62 file')]):
    r=R[num]
    x=float(r['xmax'])
    items=json.loads(Path('results/bench/int100_t300/bundle',r['id']+'.json').read_text())['placements']
    vertices=[i['vertices'] for i in items]
    void=sh.box(0,0,x,1500).difference(sh.union_all([sh.Polygon(v) for v in vertices]))
    wide=void.buffer(-20,quad_segs=8).buffer(20,quad_segs=8).intersection(void)
    ax.set_facecolor(colors[2])
    ax.add_patch(Rectangle((x,0),6000-x,1500,facecolor=colors[3],lw=0))
    for p in sh.get_parts(wide):
        if p.geom_type=='Polygon':
            ax.fill(*p.exterior.xy,color=colors[1],lw=0)
            for ring in p.interiors:
                ax.fill(*ring.xy,color=colors[2],lw=0)
    ax.add_collection(PolyCollection(vertices,facecolors=colors[0],edgecolors='white',linewidths=.18,zorder=3))
    ax.set(xlim=(0,6000),ylim=(0,1500),aspect='equal',xticks=[],yticks=[])
    for spine in ax.spines.values():
        spine.set_color('#a7bdc8')
    ax.set_title(f"{num}   {title}",loc='left',fontsize=12,color=ink,weight='bold',pad=7)
    ax.set_title(f"{r['n']} bộ    •    {float(r['util']):.2%}    •    Đuôi {6000-x:.0f} mm",loc='right',fontsize=11,color=ink,pad=7)
fig.text(.045,.018,'V3-INT  ·  300 s  ·  Tọa độ gốc 6000 × 1500 mm. Vùng màu cam chưa chắc chứa được đúng hình mảnh cần thêm.',fontsize=10,color=ink)
fig.savefig(D/'weak_layouts.png',dpi=155)
