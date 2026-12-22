#!/bin/bash
# Step A: blk k=1,2,4 with compute proportional to k (T=30k), 2 workers, seeds 0,1. Sequential, 1 job.
export PATH=$HOME/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
OUT=/Users/mac/Documents/ITHackathon/results/bench/v3_d3/stepA
for s in set_000583 set_000287 set_000408 set_000021 set_000084 set_000196 set_000801 set_000295; do
  for kt in "1 30" "2 60" "4 120"; do set -- $kt
    caffeinate -i /Users/mac/Documents/ITHackathon/kas/target/release/blk batch --sets $s --k $1 --seeds 0,1 --t $2 --workers 2 --jobs 1 --out $OUT >/dev/null
  done
  echo done $s $(date)
done
echo ALLDONE
