#!/bin/bash
cd /Users/mac/Documents/ITHackathon
./experiments/race/waitquiet.sh || exit 1
uptime > results/bench/race/traj_load.txt
kas/target/release/blk batch --sets set_000096,set_000033,set_000537,set_000070,set_000853,set_000824 --k 1,2 --seeds 0,1,2,3,4,5,6,7 --t 80 --workers 2 --jobs 4 --out results/bench/race/traj > results/bench/race/traj.log 2>&1
uptime >> results/bench/race/traj_load.txt
