#!/bin/bash
# window-LNS (pinned sparrow) batch, one process at a time
cd /Users/mac/Documents/ITHackathon
for s in "$@"; do LNS_WORKERS=${LNS_WORKERS:-1} .venv/bin/python experiments/lns/lns2.py $s win_pin --ta 35 --tb 300 --tw 10 > /dev/null 2>&1; done
