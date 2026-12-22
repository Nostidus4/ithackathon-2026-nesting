#!/bin/bash
# Targeted fixes: (A) rotation restriction in blk (k=1,2, T=60), (B) full kas at --time 300 --threads 2 (and --time 100 --threads 2 as paired control)
R=/Users/mac/Documents/ITHackathon
B=$R/kas/target/release; O=$R/.claude/worktrees/v3-d12/results/bench/v3_d12/fix; mkdir -p $O
$B/blk batch --sets set_000583,set_000888 --k 1,2 --seeds 0 --t 60 --workers 2 --jobs 1 --rotations 0,90,180,270 --out $O/rot4_T60 > $O/rot4.out 2>&1
$B/blk batch --sets set_000583,set_000888 --k 1,2 --seeds 0 --t 60 --workers 2 --jobs 1 --rotations 0,180 --out $O/rot2_T60 > $O/rot2.out 2>&1
for T in 300 100; do for s in set_000583 set_000809 set_000888 set_000720; do
 /usr/bin/time -p $B/kas --input $R/data/official_repo/train/$s.json --output $O/${s}_T$T.json --time $T --threads 2 > $O/${s}_T$T.log 2>&1
 $B/kas validate --instance $R/data/official_repo/train/$s.json --output $O/${s}_T$T.json --json > $O/${s}_T$T.val 2>&1
done; done
echo done > $O/fix.done
