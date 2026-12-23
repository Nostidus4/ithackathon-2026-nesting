#!/bin/bash
# Resumable full-run driver (300 s, --threads 5, bundle flags). Needs the whole machine: start only after GO_FULL exists.
# Skips (arm,set) pairs that already have a .val.json. Optional first arg: PHASE (1 = main arms on weak+control sets, 2 = extras).
R=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d22; F=$R/experiments/v3_d22/full.sh
SCRIPT_BIN=${BIN:-$R/kas/target/release/kas}
WEAK="set_000232 set_000438 set_000422 set_000513 set_000441 set_000596 set_000227 set_000621"
CTRL="set_000468 set_000173 set_000101 set_000295"
PROG="0.5:0,0.2:2,0.15:5,0.15:free"; TWO="0.7:0,0.3:free"
phase=${1:-1}
if [ "$phase" = 1 ]; then
  for s in $WEAK $CTRL; do   # set-major order so every set has all arms even if stopped early
    $F bundle "" "" $s
    $F prog "KAS_ORIENT=s3 KAS_ORIENT_SCHED=$PROG" "" $s
    $F two "KAS_ORIENT=s3 KAS_ORIENT_SCHED=$TWO" "" $s
  done
else
  S4="set_000232 set_000438 set_000422 set_000441"
  # S3 without ROTBIAS (best schedule), 4 sets
  for s in $S4; do KAS_ROTBIAS=0 $F prog_norb "KAS_ORIENT=s3 KAS_ORIENT_SCHED=$PROG KAS_ROTBIAS=0" "" $s; done
  # S3 with 2 rounds (shorter per-block budget)
  for s in $WEAK; do $F prog_r2 "KAS_ORIENT=s3 KAS_ORIENT_SCHED=$PROG" "--rounds 2" $s; done
  # mixed library at equal threads: 4 jobs x 1 worker; seed-1 jobs restricted
  for s in $WEAK; do
    $F free4 "" "--jobs k2s0,k1s0,k2s1,k1s1 --workers 1" $s
    $F s3all4 "KAS_ORIENT=s3 KAS_ORIENT_SCHED=$PROG" "--jobs k2s0,k1s0,k2s1,k1s1 --workers 1" $s
    $F mixed4 "KAS_ORIENT=s3 KAS_ORIENT_SCHED=$PROG KAS_ORIENT_SEEDS=1" "--jobs k2s0,k1s0,k2s1,k1s1 --workers 1" $s
  done
fi
