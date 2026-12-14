#!/bin/bash
# usage: drive.sh <tag> "set:k set:k ..."   waits (<=3h total) for no kas process and 1-min load < 4 before each set
cd /Users/mac/Documents/ITHackathon
TAG=$1; shift
DEADLINE=$(( $(date +%s) + 10800 ))
for sk in $1; do
  s=${sk%%:*}; k=${sk##*:}
  while true; do
    if ! pgrep -f "kas --input" >/dev/null; then
      L=$(uptime | sed 's/.*load averages*: *//' | awk '{gsub(",","."); print $1}')
      if awk "BEGIN{exit !($L < 4)}"; then break; fi
    fi
    if [ $(date +%s) -gt $DEADLINE ]; then echo "TIMEOUT waiting for idle machine before $s"; exit 2; fi
    sleep 60
  done
  echo "=== $s k=$k start $(date) $(uptime)"
  PYTHONPATH=src .venv/bin/python experiments/periodic/run_set.py $s $k $TAG --budget 60 --tit 5 2>&1 | tail -80
done
echo ALLDONE
