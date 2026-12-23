#!/bin/bash
# block-level screen (blk batch, k=2, T=60, seeds 0,1), arms paired on the same sets. Run only while holding cpu.lock.
R=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d22
B=$R/kas/target/release/blk; O=$R/results/bench/v3_d22/screen
SETS=${SETS:-set_000232,set_000438,set_000422,set_000441}
export KAS_POLES=32:0,8:0.8,4:0.9
run() { arm=$1; shift; env "$@" nice -n 19 $B batch --sets $SETS --k 2 --seeds 0,1 --t 60 --workers 2 --jobs 3 --out $O/$arm ${ORI:+--orient $ORI} > /dev/null; }
ORI= run free KAS_ROTBIAS=8
ORI=1:0 run s3 KAS_ROTBIAS=8
ORI=0.7:0,0.3:free run two KAS_ROTBIAS=8
ORI=0.5:0,0.2:2,0.15:5,0.15:free run prog KAS_ROTBIAS=8
ORI=1:0 run s3_norb KAS_ROTBIAS=0
ORI=0.1:0,0.9:free:full run e1 KAS_ROTBIAS=8
ORI=0.4:0,0.3:sel2,0.3:sel2 run e4 KAS_ROTBIAS=8
