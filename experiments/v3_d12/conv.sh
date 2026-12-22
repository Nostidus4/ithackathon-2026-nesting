#!/bin/bash
# Convergence test: blk batch, seed 0, 2 workers, one process at a time.
B=/Users/mac/Documents/ITHackathon/kas/target/release/blk
O=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d12/results/bench/v3_d12
W10=set_000583,set_000720,set_000287,set_000888,set_000549,set_000809,set_000227,set_000795,set_000621,set_000459
W6=set_000583,set_000720,set_000287,set_000888,set_000549,set_000809
W3=set_000583,set_000720,set_000888
$B batch --sets $W10 --k 1,2,3,4 --seeds 0 --t 60  --workers 2 --jobs 1 --out $O/conv_T60  > $O/conv_T60.out 2>&1
$B batch --sets $W6  --k 1,2,3,4 --seeds 0 --t 240 --workers 2 --jobs 1 --out $O/conv_T240 > $O/conv_T240.out 2>&1
$B batch --sets $W3  --k 1,2,3   --seeds 0 --t 900 --workers 2 --jobs 1 --out $O/conv_T900 > $O/conv_T900.out 2>&1
echo done > $O/conv.done
