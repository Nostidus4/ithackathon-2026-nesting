#!/bin/bash
# chain.sh start.json outprefix margin...   : repeated lp+slp-rot compaction passes with the given wall margins in order
cd /Users/mac/Documents/ITHackathon; O=results/bench/v3_d25; I=data/official_repo/train/set_$SET.json
cur=$1; pre=$2; shift 2; k=0
for w in "$@"; do k=$((k+1))
 KAS_RAW_OUT=1 KAS_LP_WALL=$w $O/kas_d25 compact --instance $I --layout $cur --out ${pre}_$k.json --compact-mode lp+slp-rot --compact-time 120 | python3 -c "import json,sys;j=json.loads(sys.stdin.read());print('pass $k wall $w excess',round(j['extent_after']-6000,3),'rej',j['lp']['rejected_steps'],'secs',round(j['secs'],1))"
 cur=${pre}_$k.json
done
