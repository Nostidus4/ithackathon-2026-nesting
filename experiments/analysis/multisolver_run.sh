#!/bin/bash
# waits for the ceiling probe, then runs the job list with 2 concurrent jobs x 3 threads
R=/Users/mac/Documents/ITHackathon; O=$R/results/bench/multisolver; mkdir -p $O
until [ -f $R/results/bench/ceiling_probe/DONE ] && [ -z "$(pgrep -f ceiling_probe_run.sh)" ]; do sleep 30; done
J=$R/experiments/analysis/multisolver_job.sh
{
for s in set_000103 set_000064; do echo "S S_long $s 0 1800"; echo "P P_long $s 0 1800"; done
for s in set_000103 set_000064 set_000097; do for sd in 0 1; do echo "S S_300 $s $sd 300"; echo "P P_300 $s $sd 300"; done; done
for s in set_000103 set_000064 set_000097; do echo "P P_4ang $s 0 300 0,90,180,270"; echo "S S_0180 $s 0 300 0,180"; done
} | xargs -P 2 -L 1 bash $J
echo done > $O/DONE
