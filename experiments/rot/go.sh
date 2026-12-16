#!/bin/bash
# Rotation-set experiment (H2: richer discrete sets vs free; H1: block widths). Waits for the benchmark chain, then runs alone.
R=/Users/mac/Documents/ITHackathon
cd "$R" || exit 1
O=results/bench/rot; mkdir -p $O/out $O/bin
exec >>$O/go.log 2>&1
echo "[$(date)] waiting"
while true; do
  if grep -q C2_RERUN_DONE results/bench/c2/go2.log 2>/dev/null && grep -q REPLAY_DONE results/bench/replay/go.log 2>/dev/null \
     && ! pgrep -x kas >/dev/null && ! pgrep -x sparrow >/dev/null && ! pgrep -x replay >/dev/null; then break; fi
  sleep 60
done
echo "[$(date)] starting"
(cd kas && cargo build --release -p kas-blocks --bin blk) || echo "blk build failed"
cp kas/target/release/kas $O/bin/kas; cp kas/target/release/blk $O/bin/blk
KAS=$O/bin/kas
declare -a CFG=("free:" "r4:0,90,180,270" "r8:0,45,90,135,180,225,270,315" "r16:0,22.5,45,67.5,90,112.5,135,157.5,180,202.5,225,247.5,270,292.5,315,337.5" "r2:0,180")
for s in $(cat experiments/rot/sets.txt); do
  for c in "${CFG[@]}"; do
    name=${c%%:*}; rot=${c#*:}
    grep -q "\"set\": \"$s\", \"cfg\": \"$name\"" $O/runs.jsonl 2>/dev/null && continue
    out=$O/out/$name/$s.json; mkdir -p $O/out/$name
    args=""; [ -n "$rot" ] && args="--rotations $rot"
    t0=$(date +%s.%N)
    caffeinate -dims $KAS --input data/official_repo/train/$s.json --output $out --time 100 --seed 0 $args 2> $O/out/$name/$s.log
    wall=$(echo "$(date +%s.%N) - $t0" | bc)
    v=$($KAS validate --instance data/official_repo/train/$s.json --output $out --json 2>/dev/null | tr -d '\n')
    echo "{\"set\": \"$s\", \"cfg\": \"$name\", \"wall\": $wall, \"validate\": ${v:-null}}" >> $O/runs.jsonl
  done
done
echo "[$(date)] kas runs done"
# H1: block widths free vs {0,180}, k=1,2, 80 s, 2 workers, 6 sets (4 parallel jobs would perturb; keep jobs=1... use 2 jobs)
B6=$(head -6 experiments/rot/sets.txt | paste -sd, -)
for rot in free 0,180; do
  nm=$([ $rot = free ] && echo free || echo r2)
  caffeinate -dims $O/bin/blk batch --sets $B6 --k 1,2 --seeds 0,1 --t 80 --workers 2 --jobs 2 --rotations $rot --out $O/blk_$nm > $O/blk_$nm.log 2>&1
done
PYTHONPATH=src .venv/bin/python experiments/rot/analyze.py > $O/summary.md 2>&1
echo ROT_DONE
