#!/bin/zsh
# runs block_loss_decomp.py sequentially (nice 19) over the selected layouts; light CPU
cd /Users/mac/Documents/ITHackathon
B=results/bench
run(){ nice -n 19 .venv/bin/python experiments/analysis/block_loss_decomp.py $1 $2 $3; }
for s in 000295:int100_t300/bundle 000130:fresh150/s0 000988:fresh150/s0 000571:eval200/s0 000099:eval200/s0 000173:int100_t300/bundle 000849:fresh150/s0 000552:fresh150/s0 000006:eval200/s0 000064:eval200/s0 000388:eval200/s0 000186:eval200/s0 000469:eval200/s0 000777:fresh150/s0 000248:fresh150/s0; do
  run $B/${s#*:}/set_${s%%:*}.json ${s%%:*} $(echo ${s#*:} | tr '/' '_')
done
run $B/weak_arms/T150s0/set_000103_A0.json 000103 weakarm
