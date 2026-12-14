# Exp S - seed racing / successive halving for blocks (2026-12-14): NEGATIVE, not built

**Question.** Does the width of a block after a short exploration (10-20 s) predict its width at 80 s well enough that "run n seeds briefly, continue the best" beats one full-length seed per k at equal slot-seconds?

**Data** (`results/bench/race/traj/results.jsonl`, `analysis_T80.txt`, `trunc_penalty.txt`; scripts `experiments/race/{traj.sh,waitquiet.sh,analyze.py,trunc.py}`). 6 mini_30 sets (096, 033, 537 small UB; 070, 853, 824 large UB) x k in {1,2} x 8 seeds, `blk batch --t 80 --workers 2 --jobs 4` (explore 40 s / compress 40 s, the production job schedule), 96 runs, trajectory = improvement trace (t, sparrow strip width) recorded by `blk` (additive change: `trace` field in `kas/crates/kas-blocks/src/bin/blk.rs`). Started at 1-min load 4.30 (after the circle benchmark finished; no `kas` process); the 4 concurrent jobs raise the load to ~9-13 during the run (end-of-run 12.9). 12 groups of 8 seeds.

**Seed spread at 80 s** (per set,k): cv 0.01-1.7 %, mean ~0.7 %, (max-min)/mean 1.2-5.3 % (set_000824 k=1 has cv 0.01 %: all seeds hit the same width).

**Spearman (width at t0 vs width at 80 s) over the 8 seeds, mean over 6 sets**

| k | t0=10 | 15 | 20 | 30 |
|---|---|---|---|---|
| 1 | 0.08 | 0.31 | 0.56 | 0.62 |
| 2 | 0.29 | 0.36 | 0.46 | 0.73 |

Per-set values range from -0.43 to +0.95; at 10-15 s the predictor is weak (explore phase lasts to 40 s), usable only from ~20-30 s.

**Simulation** (resampling n of the 8 seeds, pick argmin width at t0, take the chosen seed's own-time width at t_cont; gain = reduction of final width vs one random full-80 s seed, % of width, averaged over sets; `analyze.py`):
- "equal slot-seconds" (t_cont = 80 - (n-1)*t0, i.e. the losers' compute is paid out of the winner's time):
  k=1: n=2,t0=20: +0.20 %; n=2,t0=15: +0.17 %; n=4,t0=10: +0.06 %; every n=4 with t0>=15 and n=8: negative (-0.1 .. -0.4 %).
  k=2: n=2,t0=10: +0.09 %; n=4,t0=10: +0.11 %; n=2,t0=20: 0.00 %; n=4,t0>=15 and n=8: -0.5 .. -1.0 %.
  Truncation pessimism checked: using the 80 s-schedule width at 50/60/70 s instead of a dedicated T run costs only +0.2/0.1/0.03 % (k=1), +0.5/0.3/0.16 % (k=2), so it does not hide a >0.3 % gain.
- "free continuation" (winner gets the full 80 s, the n-1 extra short runs are *additional* compute, not paid for): n=2: +0.2-0.3 %; n=4: +0.3-0.66 %; n=8: +0.65-1.0 %. Reference, best-of-n of *full-length* seeds: n=2 +0.38/+0.54 %, n=4 +0.68/+0.94 %, n=8 +0.90/+1.25 % (k=1/k=2). Racing is ~2x more efficient per extra slot-second than extra full seeds, but needs extra slot-seconds that the 4-slot x 80 s schedule does not have: the only reallocation is to take them from k3/k4 (n=2,t0=20 on k1 and k2 frees 2 slots after 20 s, k3/k4 then run 60 s; shortening costs them ~0.3-0.5 % width and their value is already only ~+0.4 % n/UB).

**Decision (rule: stop if simulated gain < 0.3 % of width): STOP.** At equal compute the best configuration gains <= 0.2 % width (k=1) / ~0.1 % (k=2), i.e. ~0.1-0.2 n/UB points by the 1 % width ~ 1 pt elasticity, below the seed noise of a 30-set pass (3 kits, ~0.3 n/UB pts). Racing was not implemented, `--race` does not exist, no kas scheduler change, no mini_30 benchmark.

**Caveats.** 6 sets x 8 seeds, one T=80 schedule only (a dedicated T=20-30 s run has a different explore/compress split than the first 20 s of an 80 s run; not measured); the simulation resamples the same 8 seeds so gains for n=8 are noisy/biased toward the sample; sparrow strip width, not the DP-composed n; warm-start continuation of a short run was not tried (would need the explore->compress hand-over to be equivalent). k=1 final widths are noisy across load (machine load 9-13 during the run, E1-like conditions). Seed diversity is still worth ~0.4-0.5 % per doubling of seeds at full length, so the "more full seeds" lever is only limited by slots, not by selection.
