#!/bin/bash
# Passive RSS sampler (KB) for running kas solver processes, every 2 s. No extra solver runs.
OUT=/Users/mac/Documents/ITHackathon/results/bench/ram/rss_samples.tsv
while true; do
  t=$(date +%s)
  ps -Ao pid=,rss=,args= | awk -v t=$t '$3 ~ /\/kas$/ && $4=="--input" {print t"\t"$1"\t"$2"\t"$6}' >> $OUT 2>/dev/null
  sleep 2
done
