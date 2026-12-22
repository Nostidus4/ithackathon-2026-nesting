import sys; sys.path.insert(0,'.')
from bandlay import *
inst,d6=load_types('set_000041'); A=inst.A_set
secs,need=solve_sections(inst,d6,[4,5,7,9],26)
for s in secs[:2]:
    for bd in s['bands']:
        b=bd.b; print(bd.t,'m',b['m'],'a',b['a'],'alen',b['alen'],'rate',bd.rate,'H',bd.H,'dy',b['dy'],'E',b['E'],'nper',b['nper'], 'len', s['len'])
        L=s['len']; c=len(bd.cut(L)); print(' count',c,'expected',bd.rate*L,'npcs total',len(bd.pcs), 'max xmax', max(p['xmax'] for p in bd.pcs))
