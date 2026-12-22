import sys; sys.path.insert(0,'.')
from bandlay import *
for s,lt in (('set_000041',[4,5,7,9]),('set_000159',[1,2,4,6,7,10,11])):
    inst,d6=load_types(s)
    secs,need=solve_sections(inst,d6,lt,{'set_000041':27,'set_000159':29}[s])
    for sc in secs:
        for bd in sc['bands']:
            L=sc['len']; c=len(bd.cut(L)); b=bd.b
            print(s,'t',bd.t,'m',b['m'],b['a'],'|a|=%.0f'%b['alen'],'H %.0f'%bd.H,'L %.0f'%L,'count',c,'ideal %.1f'%(b['rate']*L),'loss_mm %.0f'%((b['rate']*L-c)/b['rate']), 'dens %.3f'%(c*d6[bd.t]['area']/(L*bd.H)))
