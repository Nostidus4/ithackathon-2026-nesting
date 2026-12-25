#!/bin/bash
# Sequential arms; one arm at a time. usage: run_all.sh [arm ...]   (default: all python arms then kas)
cd "$(dirname "$0")/../.." || exit 1
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
export PYTHONPATH=src
SETS=$(cat experiments/v5_bench_all/sets.txt)
OUT=results/bench/v5_all
mkdir -p $OUT
arm() { name=$1; spec=$2
  echo "== $name start $(date +%T) $(uptime)" | tee -a $OUT/run.log
  $PY experiments/harness/bench.py --solver $spec --split $SETS --time 120 --seed 0 --workers 4 --out $OUT/$name.csv >> $OUT/$name.stdout 2>&1
  echo "== $name end   $(date +%T) $(uptime)" | tee -a $OUT/run.log
}
ARMS=${@:-"shelf nfp_blf nfp_sa tiling overlap kas"}
for a in $ARMS; do case $a in
  shelf) arm shelf baselines.trivial_shelf:solve;;
  nfp_blf) arm nfp_blf nfp_blf.solver:c_R4_area_ls;;
  nfp_sa) arm nfp_sa experiments.v5_bench_all.nfp_sa:solve;;
  tiling) arm tiling module_tiling.solver:solve;;
  overlap) arm overlap overlap_min.solver:solve_d4;;
  kas) echo "== kas start $(date +%T) $(uptime)" | tee -a $OUT/run.log; $PY experiments/v5_bench_all/run_kas.py >> $OUT/kas.stdout 2>&1; echo "== kas end $(date +%T) $(uptime)" | tee -a $OUT/run.log;;
esac; done
