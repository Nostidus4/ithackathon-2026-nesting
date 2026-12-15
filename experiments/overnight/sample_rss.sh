#!/bin/bash
# Passive RSS sampler (KB) for running `kas` processes, every 2 s. No extra solver runs.
OUT=/Users/mac/Documents/ITHackathon/results/bench/ram/rss_samples.tsv
while true; do
  t=$(date +%s)
  ps -Ao pid,rss,comm,args | awk -v t=$t '$3 ~ /\/kas$/ {$3=""; print t"\t"$0}' >> $OUT 2>/dev/null
  sleep 2
done
