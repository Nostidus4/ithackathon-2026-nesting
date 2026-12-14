# Q4 - k=3/4 blocks at T=80 and hierarchical init (Track 1, 14/12)

Setup: mini_30, 1 seed (seed 0), T=80 (40 explore/40 compress), 4 concurrent sparrow procs x `--workers 2` (E1 verdict: keep 4x2). Machine **shared** (other agents building Rust): load average at job start 11-19 (mean 11-19), so widths are pessimistic vs a quiet machine and comparisons are against H3e blocks that were also measured under load 6-10. 0/90 failed runs. Code: `experiments/q4/{q4run,q4eval}.py`; raw `results/bench/q4/q4.jsonl`, blocks in `results/bench/q4/blocks/`, DP `dp.json`.
Hierarchical (Q4b): k=2 start = H3e b1 (k=1, T40, s0) + its rot180 copy placed at the pair offset, then warm compress 40 s (total 80 s of compute, equal to fresh k=2 T80).

## Q4a - width per kit (ratio to existing H3e blocks, seed 0, T80; <1 = narrower)
| block | n | vs k=1 median (#narrower) | vs k=2 median (#narrower) |
|---|---|---|---|
| fresh k=3 | 30 | 1.0003 (15/30) | 1.0068 (8/30) |
| fresh k=4 | 30 | 0.9980 (16/30) | 1.0041 (8/30) |
| hier k=2 (b1 T40 + warm 40) | 30 | 0.9885 (25/30) | 0.9964 (18/30) |
| reference: fresh k=2 | 30 | 0.9914 (19/30) | - |

Plan criterion "k=3 width/kit < k=2 by >=0.5% median": **not met** (k=3 is 0.7% *wider* than k=2, k=4 0.4% wider). Hier k=2 is 0.36% narrower than fresh k=2 median (18/30): below the 0.5% success bar, within noise.

## Q4 - DP n (offline, H3e library = k1,k2 x T80 seeds 0,1; compose DP; mean n/UB over mini_30)
| library | n/UB | sum n | vs H3e (+1/-1 sets) | vs H3f_rot (+1/-1) |
|---|---|---|---|---|
| H3e (best b1,b2, no rot) | 0.8471 | 600 | - | 0/1 |
| H3f_rot (H3e + rot180) | 0.8479 | 601 | 1/0 | - |
| + k3 | 0.8512 | 603 | 3/0 | 3/1 |
| + k3 + rot180 | 0.8520 | 604 | 4/0 | 3/0 |
| + k3,k4 | 0.8529 | 604 | 4/0 | 4/1 |
| + k3,k4 + rot180 | 0.8537 | 605 | 5/0 | 4/0 |
| + hier2 + rot180 | 0.8487 | 602 | 2/0 | 1/0 |
| + k3,k4,hier2 + rot180 | **0.8545** | 606 | 6/0 | 5/0 |

Interpretation: large blocks do **not** have lower density, but a richer set of block sizes gives finer granularity for the tail (DP picks k=3/4 blocks to fill the end), +0.004 to +0.007 n/UB (+3..+6 kits of 600) with 0 sets worse. Direction is consistent (no set loses) but the sample is small (5-6 sets change, 1 seed, +-1 kit noise), so treat as "promising, not proven" - confirm on dev-200 before adopting.
**Compute is not equal**: k=3/k=4/hier blocks are 1-3 extra T80 jobs per set on top of H3e's 4 jobs (about +25% to +75% compute). Per H3f, extra seeds alone also rescue near-miss sets (925, 693), so part of this gain may simply be "more compute at the tail"; not separated here. An equal-compute test (e.g. replace one k1 seed by k3) was not run.

## Validity of assembled layouts (final DP layouts, 30 sets each)
H3f_rot, +k3k4_rot, +all_rot: `validate(method="exact")` 30/30 valid, 0 not fitting; demo oracle raw invalid 1/30 each; after `nesting.oracle_repair.repair` 30/30 pass both exact and oracle. Layouts in `results/bench/q4/final_<variant>/`, rows in `results/bench/q4/final_<variant>.jsonl`.

## Recommendation
- Q4a gate (width) fails, DP gate (>= +2 kits) passes. Suggest adding a k=3 block (cheapest, +0.004; +rot180 +0.0049 over H3e) as an optional job in the schedule if compute allows, to be confirmed on dev-200 at equal compute.
- Hierarchical init: marginal (+1 kit with rot); not worth a dedicated stage.
