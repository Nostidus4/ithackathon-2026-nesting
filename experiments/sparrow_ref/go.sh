#!/bin/bash
cd /Users/mac/Documents/ITHackathon
source .venv/bin/activate
export PYTHONPATH=src
python -u experiments/sparrow_ref/run.py a >> results/bench/sparrow_ref/driver_a.log 2>&1
python -u experiments/sparrow_ref/run.py b >> results/bench/sparrow_ref/driver_b.log 2>&1
