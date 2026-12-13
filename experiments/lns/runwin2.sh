#!/bin/bash
cd /Users/mac/Documents/ITHackathon
for s in set_000412 set_000590 set_000824 set_000041 set_000278; do LNS_WORKERS=2 .venv/bin/python experiments/lns/lns2.py $s win_pin2 --ta 35 --tb 300 --tw 10 --seed 1 > /dev/null 2>&1; done
