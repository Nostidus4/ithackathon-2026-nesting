#!/bin/bash
cd /Users/mac/Documents/ITHackathon
nohup .venv/bin/python experiments/h3e/blkrun.py --workers 2 > results/bench/h3e/stream1.log 2>&1 &
while pgrep -f "chain3.sh|chain5.sh|chain6.sh|-u drive.py" > /dev/null; do sleep 30; done
for i in 2 3; do nohup .venv/bin/python experiments/h3e/blkrun.py --workers 2 > results/bench/h3e/stream$i.log 2>&1 & done
echo "expanded $(date) $(uptime)" > results/bench/h3e/expanded.txt
wait
