#!/usr/bin/env bash
# K0 calibration (research/22 §4): our block-compressor engine vs upstream sparrow on DEV-E, 2 workers/job, 4 seeds, gap none + 1 mm.
# NOT run yet.  Start only after the WP1 benchmark has finished (~09:30 17/12): it uses JOBS x 2 cores.
#   JOBS=3 STAGES="a b" experiments/esicup/k0.sh        # default
# Stages (each resumable: finished keys in results.jsonl are skipped; re-run the same command after an interruption):
#   a: T=80 s,  gaps none+1mm   -> 13 inst x 2 gaps x 4 seeds x 2 engines x  80 s = 16 640 s of job-time
#   b: T=300 s, gap none        -> 13 x 1 x 4 x 2 x 300 s                        = 31 200 s
#   c: T=300 s, gap 1mm         -> 13 x 1 x 4 x 2 x 300 s                        = 31 200 s (optional)
# Wall estimate = job-time / JOBS (+ ~1-3 s per run for LBF start + validation): JOBS=3 -> a 1.5 h, b 2.9 h, c 2.9 h.
# Engines are interleaved per (instance, gap, T, seed), so a pair sees the same machine load.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=${PY:-.venv/bin/python}
JOBS=${JOBS:-3}
STAGES=${STAGES:-"a b"}
OUT=${OUT:-results/bench/esicup/K0}
DEVE=trousers,shirts,swim,albano,dagli,fu,jakobs1,jakobs2,mao,marques,shapes0,shapes1,blaz1
export ESICUP_NICE=${ESICUP_NICE:-}   # e.g. ESICUP_NICE=10 to lower priority
for s in $STAGES; do
  case $s in
    a) T=80;  G=none,1mm ;;
    b) T=300; G=none ;;
    c) T=300; G=1mm ;;
    *) echo "unknown stage $s"; exit 1 ;;
  esac
  $PY experiments/esicup/esicup.py run --instances "$DEVE" --engines ours,sparrow --gaps "$G" --T "$T" \
      --seeds 0,1,2,3 --workers 2 --jobs "$JOBS" --split native --out "$OUT"
done
$PY experiments/esicup/analyze.py --a "$OUT:ours" --b "$OUT:sparrow" --out "$OUT/analysis.md"
echo "analysis: $OUT/analysis.md"
