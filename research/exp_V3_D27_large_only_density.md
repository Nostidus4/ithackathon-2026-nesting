# V3-D27: large-pieces-only density probe

Status: complete for sets 596 and 227 (9 valid runs, queue `results/bench/v3_d27/main_q.sh`, outputs in `results/bench/v3_d27/run3/`, table in `results/bench/v3_d27/summary.tsv`). **Sets 295, 232 and 441 were not run** (only their instances and hull-fill references exist). Arm 1 of 596 is not in run3 (see below). No geometry in this file.

## Question
Pack only the large piece types of a kit into a strip of height 1500 mm. How dense can it get, and is the solver's large-only density (0.73-0.78 of large-piece area at short run times, H2) limited by (a) search time, (b) the narrow strip (edge effects), or (c) the shapes themselves? References: lattice of one large type 0.92 on the infinite plane (D6) but 0.48-0.61 cut into the 1500 strip (D8); single large piece 0.886 of its convex hull (R6); full blocks with small pieces about 0.83-0.85.

## Method
- Engine: `blk batch` (binary from the v3-d22 worktree, not rebuilt), env `KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9`, seed 0, `--workers 2`, one process at a time, nice 0 (queue run by the main session).
- Large-only instance = piece types with (quantity x area)/kit area >= threshold, official geometry otherwise unchanged. Temp instances live only in the gitignored `results/bench/v3_d27/inst/` (symlinked into `data/official_repo/train` during runs because blk hardcodes that path, removed afterwards).
- Thresholds (5 % kept > 90 % of kit area for most sets, so 8 % / 12 % used there):

| set | threshold | types kept | share of kit area | hull-fill of large types |
|---|---|---|---|---|
| 596 | 8 % | 3 of 10 | 0.907 | 0.850 |
| 227 | 8 % | 5 of 10 | 0.884 | 0.874 |
| 295 | 5 % | 3 of 12 | 0.851 | 0.887 |
| 232 | 8 % | 3 of 16 | 0.579 | 0.863 |
| 441 | 12 % | 3 of 9 | 0.856 | 0.864 |

  (441 at 5 % or 8 % keeps 0.954 of kit area; 12 % chosen to stay under 90 %. 596 at 8 % is 0.907, slightly above 90 %; at 5 % it would be 0.972.) Hull-fill = sum(qty x area) / sum(qty x convex-hull area) of the kept types: the reference for pieces that cannot interlock at all.
- Arms: a1 T=60 s; a2 T=300 s; a3 T=1200 s; a4 T=300 s, sheet H=3000 (the instance's `W`, which blk reads as strip height; nothing else in kas-blocks assumes 1500), k=4; a5 T=300 s full kit (all pieces). k=2 otherwise, H=1500.
- Density = total piece area in the official output of the block / (block width x H). Gap-inflated = every piece buffered by 0.5 mm. Block width is the blk `width` field. For a5 the large-only share is also reported (`large_in_full`).
- Validity: evals per run (an unstarved 60 s run at 2 workers gives roughly 85-100 M evals) and CPU share = (user+sys)/(real x 2) from `/usr/bin/time -l`; a run with share < 0.7 is flagged and repeated.
- Scripts: `results/bench/v3_d27/{mk.py,an.py,summ_all.py}`; summary table `results/bench/v3_d27/summary.tsv` (regenerate with `D27_RUN=run3 python summ_all.py`).
- Verdict rules: arm 3 beats arm 2 by > 2 % density -> time matters; arm 4 denser than arm 2 by > 3 % -> narrow strip costs density; neither and density < about 0.80 -> shapes limit it in this engine.

## Results (seed 0, one run per arm, k=2 unless stated, nice 0, 2 workers; all runs CPU share >= 0.77)
density = piece area / (width x H); gap = pieces inflated by 0.5 mm. Evals in millions.

| set | arm | T s | H | k | width mm | raw | gap | evals M | CPU share |
|---|---|---|---|---|---|---|---|---|---|
| 596 | a1 (earlier solo run, `blk` default) | 60 | 1500 | 2 | 754 | 0.7703 | 0.7782 | 98 | not recorded |
| 596 | a2 | 300 | 1500 | 2 | 733.2 | 0.7924 | 0.8006 | 618 | 0.86 |
| 596 | a3 | 1200 | 1500 | 2 | 737.5 | 0.7878 | 0.7959 | 2097 | 0.77 |
| 596 | a4 | 300 | 3000 | 4 | 730.7 | 0.7951 | 0.8033 | 548 | 0.86 |
| 596 | a5 full kit | 300 | 1500 | 2 | 781.2 | 0.8198 | 0.8300 | 532 | 0.88 |
| 227 | a1 | 60 | 1500 | 2 | 791.6 | 0.8161 | 0.8260 | 125 | 0.91 |
| 227 | a2 | 300 | 1500 | 2 | 786.3 | 0.8217 | 0.8317 | 634 | 0.91 |
| 227 | a3 | 1200 | 1500 | 2 | 781.7 | 0.8266 | 0.8366 | 2539 | 0.90 |
| 227 | a4 | 300 | 3000 | 4 | 789.8 | 0.8180 | 0.8279 | 610 | 0.92 |
| 227 | a5 full kit | 300 | 1500 | 2 | 862.9 | 0.8475 | 0.8606 | 462 | 0.90 |

Arm 3 trace (density from the sparrow strip width, corrected by the final width offset; the 1200 s run has its own explore/compress split, so its 300 s point is not the same as arm 2):

| set | 60 s | 150 s | 300 s | 600 s | 900 s | 1200 s |
|---|---|---|---|---|---|---|
| 596 | 0.7690 | 0.7806 | 0.7845 | 0.7853 | 0.7872 | 0.7878 |
| 227 | 0.8138 | 0.8154 | 0.8220 | 0.8220 | 0.8261 | 0.8266 |

Reference densities: hull-fill of the large types 0.850 (596) and 0.874 (227); the constructive double-lattice (asymptotic, many kits) from `research/exp_V3_M2_large_piece_density_proof.md`: 0.848 (596) and 0.855 (227). Large-only share of kit area kept: 0.907 and 0.884.

## Verdicts against the pre-registered rules
- **(a) Time (arm 3 vs arm 2 > 2 %)**: no on both. 596: 0.7878 vs 0.7924 = -0.6 % (4x time with 3.4x evals did not help; it is within what looks like run-to-run noise, and this run had the lowest CPU share, 0.77). 227: 0.8266 vs 0.8217 = +0.6 % (+0.5 point). Within a run the trace plateaus about 300 s on 596 (0.7845 -> 0.7878 over the last 900 s) and drifts slowly upward on 227 (0.822 -> 0.827). The first minute does matter somewhat: 227 a1 -> a2 = +0.7 %.
- **(b) Edge/narrow strip (arm 4 > 3 % denser than arm 2)**: no on both. 596: 0.7951 vs 0.7924 = +0.3 %; 227: 0.8180 vs 0.8217 = -0.5 %. Doubling the strip height with 2x kits (same pieces per area) gave no gain, so in this engine the 1500 border is not what holds large-only density down.
- **(c) Shape**: for 596 the rule's conclusion holds (neither (a) nor (b), density 0.79 < 0.80): the solver sits at 0.79-0.80 after 5x more time and 2x height. For 227 the density is 0.82-0.83 (> 0.80), so the "< 0.80" clause does not formally apply; the neutral reading is that it plateaus at about 0.82-0.83 in this engine. The shapes themselves are the more likely limit, but see the caveat: the constructive lattices show the shapes allow at least 0.848 (596) and 0.855 (227) asymptotically, so "the shapes limit the density" is only true for what this solver finds, not for what is achievable. Solver vs constructive: 596 0.792 vs 0.848 (-5.6 points), 227 0.822-0.827 vs 0.855 (-3.3 to -2.9 points). Solver vs hull-fill: 93 % (596) and 94-95 % (227), i.e. the solver does not even reach "tile the convex hulls", while the lattices reach about 100 %.

## Large-only vs full-kit blocks
Adding the small pieces (area share 9.3 % of kit on 596, 11.6 % on 227, i.e. +10.2 % / +13.1 % relative to the large area) lengthens the block by 6.5 % (733.2 -> 781.2 mm) and 9.7 % (786.3 -> 862.9 mm): 0.64 and 0.74 of what their area alone would need at the large-only density. Marginal density of the added length (area added / (length added x 1500)): 596 about 1.24, 227 about 1.11, both above 1: the small pieces occupy voids the large-only layout wastes (and the large pieces get re-arranged; their own density inside the full block is 0.744 / 0.749 versus 0.792 / 0.822 alone). So the small pieces are partly free, and a large-only layout at 0.79 / 0.82 leaves 8-10 points of void that the small pieces absorb. Full-kit densities (0.820, 0.848) match the earlier 0.83-0.85 range.

## What this does and does not show
- One seed, one run per arm, no repeat. The 596 arm-3 result being below arm 2 shows that run-to-run noise is of order 0.5 %, comparable to every difference above, so the time and edge effects are "not detected", not "proven zero".
- Evals are ample (0.6 G at 300 s, 2-2.5 G at 1200 s), CPU share >= 0.77 for all rows; the 596 a1 row is from an earlier solo run whose CPU share was not recorded (evals 98 M, plausible for 60 s).
- Hitting a plateau with this heuristic does not prove that denser large-only layouts do not exist: the constructive double-lattices of M2 already exceed it by 3-6 points, though their numbers are asymptotic (many kits per strip) and not directly comparable to a k=2 block of 733-786 mm.
- Sets 295, 232, 441 were not run; conclusions apply to 596 and 227 only.
- Method caveat: block width is the blk `width` field; density counts only complete-set pieces from the official output.
