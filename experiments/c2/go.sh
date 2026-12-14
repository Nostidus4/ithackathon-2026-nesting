#!/bin/bash
# wait for the fair-comparison benchmark (ALLDONE, no kas/sparrow process), freeze the binary, run C2. Log: results/bench/c2/go.log
R=/Users/mac/Documents/ITHackathon; cd $R
export PYTHONPATH=src
end=$(( $(date +%s) + 12*3600 ))
while true; do
  ok=1
  grep -q ALLDONE results/bench/compare/go.log 2>/dev/null || ok=0
  pgrep -x kas >/dev/null && ok=0
  pgrep -x sparrow >/dev/null && ok=0
  [ $ok = 1 ] && break
  [ $(date +%s) -gt $end ] && { echo TIMEOUT; exit 2; }
  sleep 120
done
echo "start $(date)"
sleep 30; pgrep -x kas >/dev/null && { echo "kas running"; exit 3; }
export PATH=$HOME/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
shasum -a 256 results/bench/c2/bin/kas
(cd kas && nice -n 5 cargo test --release --offline -p kas --test e2e c2_tail 2>&1 | tail -15) || { echo TESTFAIL; exit 4; }
echo TESTS_DONE $(date)
.venv/bin/python -u experiments/c2/runner.py run --seed 0 --groups near,control --cfgs D,C
echo C2_S0_DONE $(date)
