#!/bin/bash
# wait for overnight bench + kas exit fix, build fixed kas, run E-B then E-A, post-check. Log: results/bench/compare/go.log
R=/Users/mac/Documents/ITHackathon; cd $R
export PYTHONPATH=src
mkdir -p results/bench/compare/bin
end=$(( $(date +%s) + 14*3600 ))
while true; do
  ok=1
  tail -n 3 results/bench/dev200/s0/summary.jsonl 2>/dev/null | grep -q ALLDONE || ok=0
  [ -f research/exp_kas_exit_fix.md ] || ok=0
  pgrep -x kas >/dev/null && ok=0
  [ $ok = 1 ] && break
  [ $(date +%s) -gt $end ] && { echo "TIMEOUT waiting"; exit 2; }
  sleep 120
done
echo "start $(date)"
sleep 60; pgrep -x kas >/dev/null && { echo "kas running again"; exit 3; }
export PATH=$HOME/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
(cd kas && cargo build --release --offline) || { echo BUILD_FAIL; exit 4; }
cp kas/target/release/kas results/bench/compare/bin/kas
shasum -a 256 results/bench/compare/bin/kas
echo "built $(date)"
.venv/bin/python -u experiments/compare/runner.py run --only eb
nice -n 19 .venv/bin/python -u experiments/compare/postcheck.py
echo EB_DONE $(date)
.venv/bin/python -u experiments/compare/runner.py run --only ea
nice -n 19 .venv/bin/python -u experiments/compare/postcheck.py
echo ALLDONE $(date)
