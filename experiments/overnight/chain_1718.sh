#!/bin/bash
# Gated queue (night 17->18/12): waits for WP1 + go_fresh150 to finish, then runs ONE benchmark at a time:
#   1. ESICUP bench3 (trousers,shirts,swim; ours vs sparrow; gap none, native rotations; T=80, 2 workers, seeds 0-3, JOBS=3)  ~0.5 h
#   2. kas fresh150 seed 1 (frozen results/bench/compare/bin/kas, --time 100)  -> results/bench/fresh150/s1   ~4.2 h
#   3. sparrow fresh150 seed 1 (E-A protocol, -s 1; retry seed 2)             -> results/bench/compare_fresh150_s1  ~4.2 h
# Log: results/bench/chain_1718.log.  DRY=1 -> print commands only (no waiting on solvers, nothing run).  All stages resumable.
R=/Users/mac/Documents/ITHackathon; cd $R
LOG=${LOG:-results/bench/chain_1718.log}
GOLOG=${GOLOG:-results/bench/compare_fresh150/go.log}
PY=${PY:-.venv/bin/python}
DRY=${DRY:-0}
say(){ echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
run(){ if [ "$DRY" = 1 ]; then say "DRY: $*"; else say "RUN: $*"; "$@"; fi; }
busy(){ pgrep -x kas >/dev/null || pgrep -x sparrow >/dev/null || pgrep -x spp >/dev/null || pgrep -f wp1_queue.sh >/dev/null || pgrep -f go_fresh150.sh >/dev/null; }
say "chain_1718 start (pid $$), waiting for ALLDONE in $GOLOG and no solver/queue process"
if [ "$DRY" != 1 ]; then
  while true; do
    if grep -q ALLDONE "$GOLOG" 2>/dev/null && ! busy; then
      sleep 60   # confirm (gap between queued steps)
      grep -q ALLDONE "$GOLOG" 2>/dev/null && ! busy && break
    fi
    sleep 60
  done
fi
say "gate open"

# ---- 1. ESICUP ----
OUT1=results/bench/esicup/bench3_t80
say "STAGE1 esicup start"
run $PY experiments/esicup/esicup.py run --instances trousers,shirts,swim --engines ours,sparrow --gaps none --T 80 \
    --seeds 0,1,2,3 --workers 2 --jobs 3 --split native --out $OUT1
say "STAGE1 esicup end rc=$?"
say "analysis command: $PY experiments/esicup/analyze.py --a $OUT1:ours --b $OUT1:sparrow --out $OUT1/analysis.txt"
if [ "$DRY" = 1 ]; then say "DRY: analyze"; else $PY experiments/esicup/analyze.py --a $OUT1:ours --b $OUT1:sparrow --out $OUT1/analysis.txt >> "$LOG" 2>&1; say "analyze rc=$?"; fi

# ---- 2. kas fresh150 seed 1 ----
say "STAGE2 kas fresh150 s1 start"
if [ "$DRY" = 1 ]; then say "DRY: SEED=1 bash experiments/overnight/run_fresh150.sh $R/results/bench/fresh150/s1 $R/results/bench/compare/bin/kas"
else SEED=1 bash experiments/overnight/run_fresh150.sh $R/results/bench/fresh150/s1 $R/results/bench/compare/bin/kas; fi
say "STAGE2 kas fresh150 s1 end rc=$? ($(grep -c '"set"' results/bench/fresh150/s1/summary.jsonl 2>/dev/null) summary rows; ALLDONE: $(grep -c ALLDONE results/bench/fresh150/s1/summary.jsonl 2>/dev/null))"

# ---- 3. sparrow fresh150 seed 1 ----
say "STAGE3 sparrow fresh150 s1 start"
export PYTHONPATH=src COMPARE_OUT=$R/results/bench/compare_fresh150_s1 SPARROW_SEED=1 KAS_FRESH_DIR=results/bench/fresh150/s1
[ "$DRY" = 1 ] || mkdir -p $COMPARE_OUT
run $PY -u experiments/compare/runner_fresh150.py run
run $PY -u experiments/compare/runner_fresh150.py import_kas
if [ "$DRY" = 1 ]; then say "DRY: nice -n 19 postcheck"; else nice -n 19 $PY -u experiments/compare/postcheck.py; fi
[ "$DRY" = 1 ] || echo ALLDONE "$(date)" >> "$COMPARE_OUT/go.log"
say "chain_1718 ALLDONE"
