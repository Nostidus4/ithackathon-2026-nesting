#!/bin/bash
# usage: pipe.sh INST K   (run from results/bench/v3_d29); LP, LP+SLP-rot, LP -> seam windows (+control), results in out/pipe_INST_kK.txt
I=$1; K=$2; KAS=../int3_t300/bin/kas; S=../../../experiments/v3_d29/shrink.py; export KAS_LP_WALL=1e-4 KAS_RAW_OUT=1
P=out/p${I}_$K; INS=inst/i${I}_L12000.json; LAY=lay/c_${I}_k$K.json
C=$(python3 - $LAY <<'P'
import json,sys
d=json.load(open(sys.argv[1]))['placements']; r={}
for p in d:
    xs=[v[0] for v in p['vertices']]; t=p['piece_id']; a,b=r.get(t,(1e9,-1e9)); r[t]=(min(a,min(xs)),max(b,max(xs)))
s=sorted(r.values()); c=[s[0][0]+300]
for i in range(len(s)-1): c.append(round((s[i][1]+s[i+1][0])/2))
c.append(max(b for a,b in s)-300); print(','.join(str(round(x)) for x in c))
P
)
echo "centres $C"
nice -n 19 $KAS compact --instance $INS --layout $LAY --out ${P}_lp.json --compact-mode lp --compact-time 120 --threads 1 | python3 -c "import json,sys;j=json.loads(sys.stdin.read().splitlines()[-1]);print('LP',j['extent_before'],j['extent_after'],j['valid'],j['min_gap'])"
nice -n 19 $KAS compact --instance $INS --layout $LAY --out ${P}_slp.json --compact-mode lp+slp-rot --compact-time 120 --threads 1 | python3 -c "import json,sys;j=json.loads(sys.stdin.read().splitlines()[-1]);print('LP+SLP',j['extent_after'],j['valid'],j['min_gap'])"
echo SEAM; nice -n 19 python3 $S $INS ${P}_lp.json ${P}_seam $C 800 10 40 60 | cut -c1-170 | tail -4
echo CONTROL_window_centre_body; echo
