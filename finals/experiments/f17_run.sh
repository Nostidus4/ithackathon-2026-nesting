#!/bin/bash
# F17 (#74), whole experiment under the machine lock (waits for other benchmarks). Resumable: rerun the same command.
# bash experiments/f17_run.sh RUNDIR OUT [T=60] [SEEDS=3] [PROCS=8] [PER_ORDER=2]     from finals/, venv active, ENGINE_BIN set
set -e; cd "$(dirname "$0")/.."
if [ -z "$F17_LOCKED" ]; then echo "waiting for the machine lock"; F17_LOCKED=1 exec python experiments/with_lock.py bash experiments/f17_run.sh "$@"; fi
RUN=$1; OUT=$2; T=${3:-60}; SEEDS=${4:-3}; PROCS=${5:-8}; PER=${6:-2}; X="python experiments/f17_insert.py"
echo "start $(date '+%F %T') commit $(git rev-parse --short HEAD) engine $ENGINE_BIN"
[ -d "$OUT/markers" ] || $X --extract "$RUN" "$OUT/markers" "$PER"
[ -f "$OUT/nfp.txt" ] || { $X --nfp "$OUT/markers" "$PROCS" | tee "$OUT/nfp.tmp"; mv "$OUT/nfp.tmp" "$OUT/nfp.txt"; }
$X --probe "$OUT/markers" "$PROCS" | tee "$OUT/probe.txt"
$X --pair "$OUT/markers" "$OUT/pairs_T$T" "$T" "$SEEDS" "$PROCS"
$X --report "$OUT/pairs_T$T" | tee "$OUT/report_T$T.txt"
echo "end $(date '+%F %T')"
