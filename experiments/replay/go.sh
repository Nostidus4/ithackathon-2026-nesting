#!/bin/bash
# Waits for the benchmark chain to finish, then records real kas trajectories (snapshots) and draws replay figs.
R=/Users/mac/Documents/ITHackathon
cd "$R" || exit 1
LOG=$R/results/bench/replay/go.log
mkdir -p results/bench/replay
exec >>"$LOG" 2>&1
echo "[$(date)] waiting for C2_RERUN_DONE and idle kas/sparrow"
for i in $(seq 1 600); do   # 600 x 120 s = 20 h
  if grep -q C2_RERUN_DONE results/bench/c2/go2.log 2>/dev/null && ! pgrep -x -f "kas|sparrow" >/dev/null && ! pgrep -x kas >/dev/null && ! pgrep -x sparrow >/dev/null; then
    READY=1; break
  fi
  sleep 120
done
[ "$READY" = 1 ] || { echo "[$(date)] timeout, giving up"; exit 2; }
echo "[$(date)] starting"
for s in set_000278 set_000693; do
  rm -rf results/bench/replay/${s}_snaps
  caffeinate -dims kas/target/release/kas --input data/official_repo/train/$s.json --output results/bench/replay/$s.json --time 100 --seed 0 --snapshots results/bench/replay/${s}_snaps
  kas/target/release/kas validate --instance data/official_repo/train/$s.json --output results/bench/replay/$s.json --json
done
for s in set_000278 set_000693; do
  .venv/bin/python experiments/replay/make_replay_fig.py --snaps results/bench/replay/${s}_snaps --instance data/official_repo/train/$s.json --out docs/proposal/fig_v2/fig_replay_$s.png
done
echo "[$(date)] REPLAY_DONE"
