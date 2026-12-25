#!/bin/bash
# usage: run1.sh name [time]
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
N=$1; T=${2:-20}; D=results/bench/v5_p9_robust
IN=$D/inst/$N.json; OUT=$D/out/$N.json
S=$(python3 -c 'import time;print(time.time())')
KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_ORIENT=s3 KAS_ORIENT_SCHED=0.7:0,0.3:free nice -n 5 timeout 200 kas/target/release/kas --input $IN --output $OUT --time $T --seed 0 --threads 2 --final-compact --compact-slack 120 --compact-time 20 --compact-method lp --final-recompress --recompress-time 110 --recompress-slack 120 --rc-retry --rc-slp --rc-lp-first --lp-wall 1e-4 --wall-margin 5 >$D/out/$N.stdout 2>$D/out/$N.stderr
RC=$?
E=$(python3 -c "import time;print(round(time.time()-$S,1))")
KV=$(kas/target/release/kas validate --instance $IN --output $OUT --json 2>&1 | tr '\n' ' ' | cut -c1-300)
PV=$(timeout 120 /Users/mac/Documents/ITHackathon/.venv/bin/python -I experiments/v5_p9_robust/pyval.py $IN $OUT 2>&1 | tail -1 | cut -c1-300)
echo "$N | rc=$RC | wall=$E | stderr=$(head -c 150 $D/out/$N.stderr | tr '\n' ' ') | KV=$KV | PV=$PV" | tee -a $D/summary.txt
