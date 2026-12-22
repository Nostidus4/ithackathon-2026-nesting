import time
from common import *
for key in [('set_000408',3),('set_000595',2)]:
    r = {(x['set'],x['type']):x for x in load_types(0.0)}[key]; A=r['area']
    for L in (24000, 48000):
        t=time.time(); n,off = count(r,0.0,L,L,m=6); print(key,L,round(n*A/L/L,4),'inf',round(r['lat']['dens'],4),round(time.time()-t),'s',flush=True)
