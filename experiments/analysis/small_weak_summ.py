import json,sys
C='/private/tmp/claude-501/s/844000506143/scratchpad/C'
for l in open(C+'/joint.log'):
    if l.startswith('{'):
        j=json.loads(l);print(j['set'],'k',j['k'],'width',round(j['width'],1),'sp_width',round(j['sp_width'],1),'n_sets',j['n_sets'],'t_last',round(j['t_last_improve']))
