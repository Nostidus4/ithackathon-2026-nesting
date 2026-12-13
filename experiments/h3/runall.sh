#!/bin/bash
# usage: runall.sh tag [h3.py args...]   (sequential, one run at a time)
cd /Users/mac/Documents/ITHackathon
tag=$1; shift
for s in $(.venv/bin/python -c "
import json
for l in open('results/bench/sparrow_ref/a120_summary.jsonl'): print(json.loads(l)['set'])"); do
  grep -q "\"set\": \"$s\"" results/bench/h3/$tag.jsonl 2>/dev/null && continue
  while [ $(uptime | sed 's/.*averages: //' | cut -d. -f1) -gt 40 ]; do sleep 20; done
  .venv/bin/python experiments/h3/h3.py $s $tag "$@" > /dev/null 2>> results/bench/h3/$tag.err
done
echo done > results/bench/h3/$tag.done
