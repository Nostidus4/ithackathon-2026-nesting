#!/bin/bash
# wait until no `kas` process and 1-min load < 5 (poll 60s, max 2h)
for i in $(seq 1 120); do
  if ! pgrep -x kas >/dev/null && ! pgrep -f circles/run.py >/dev/null; then
    l=$(sysctl -n vm.loadavg | awk '{print $2}')
    if awk "BEGIN{exit !($l < 5)}"; then echo "quiet load=$l"; exit 0; fi
  fi
  sleep 60
done
echo timeout; exit 1
