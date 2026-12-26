#!/bin/bash
# endswap_ab.sh DIR "ORDERS" "SEEDS" SEARCH_S END_S : per order and seed one state (6 threads), then both arms at the same time (3 threads each, same outside load)
D=$1; mkdir -p $D; cd "$(dirname "$0")/.."
for seed in $3; do for o in $2; do
  E_PROCS=6 python experiments/endswap_ab.py state $o $seed $4 $D >> $D/states.jsonl 2>>$D/err.log
  for a in base swap; do E_PROCS=3 E_WORKERS=3 python experiments/endswap_ab.py arm $o $seed $a $5 $D $D/arms.jsonl >/dev/null 2>>$D/err.log & done; wait
done; done
