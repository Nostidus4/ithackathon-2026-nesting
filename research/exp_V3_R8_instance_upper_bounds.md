# V3-R8: per-instance upper bounds on n (and u), and how feasible is a mean of 0.90

Analysis only: no solver runs, one Python thread. Script `experiments/analysis/upper_bounds.py` (`.venv/bin/python`, shapely 2.2, scipy; full run 6.9 min single thread; `--stats` and `--esicup` print every number below). Table `results/dataset_analysis/upper_bounds.csv` (1000 rows, aggregates only; official data read, never copied).

All 1000 instances were computed. "Current n" exists only for 556 instances (full1000 partial run, 100 s, new config; 50 of them also at 300 s from `int100_t300/bundle/progress.tsv`, the dev-50 set). The other 444 have no n in the repo, so the "room" counts below cover 556 instances.

What is new relative to earlier work: `sets.csv` already had a gap-buffer area bound (`ub_buf`), `research/24_util90.md` the F(d) arithmetic and I/O loss anatomy, `exp_V3_D20_void_map.md` the void spectrum, `exp_V3_D4_literature_90.md` the literature table. New here: (i) the border rule derived from the validator and a corrected sheet area (the old `ub_buf` is one kit too low on 22 instances, see 1), (ii) full-1000 distributions with the integer effect, (iii) the room table per instance against our own n, (iv) a pocket (convex-deficiency) analysis, (v) hull-density requirements for 0.89/0.90 against public benchmark densities that I recomputed from the benchmark input files, (vi) a regression of achieved u on features.

## 1. Border rule and B1 (valid)

Validator (`kas/crates/kas-core/src/validate.rs`, mirrored in `src/nesting/validate.py`): the pairwise gap must be >= 1 mm (1e-6 slack, `GAP = 1.0`), and the only border condition is that each piece's bbox lies in [0,L]x[0,W] (+EPS). **There is no gap to the sheet border**; pieces may touch it.

B1 proof: if two pieces are >= 1 mm apart, the open discs of radius 0.5 around them are disjoint, so the sets P_i + B(0.5) are pairwise disjoint (I use r = 0.5 - 5e-7 to be safe at the validator slack). Every piece lies in the sheet, so P_i + B(r) lies in sheet + B(r), area LW + 2r(L+W) + pi r^2 = 9,007,500.79 mm^2 (not 9e6, and not the rounded rectangle's looser (L+1)(W+1)=9,007,501). Hence

    n <= floor( (LW + 2r(L+W) + pi r^2) / sum_i q_i area(P_i + B(r)) )

Implementation: shapely `buffer(r, quad_segs=64)` (arc inscribed error < 1e-3 mm^2 per piece, about 1e-8 relative). Using plain S=9e6 as in `sets.csv` (`ub_buf`) gives a bound that is **not valid** on 22 instances (n_B1 is one larger there: 018 068 085 143 247 268 277 347 460 516 519 564 629 676 755 775 789 824 906 956 967 973). `24_util90.md` table row "Cận diện tích có xét khe" uses that formula; the effect on its means is tiny but the instance-level claim "no room" should use the corrected value.

## 2. Distributions over 1000 instances (u = n A_kit / 9e6)

| bound | mean | min | p5 | p25 | median | p75 | p95 | max | instances with u < 0.90 / 0.89 |
|---|---|---|---|---|---|---|---|---|---|
| no gap, floor(S/A) | 0.9740 | 0.8606 | 0.9370 | 0.9644 | 0.9778 | 0.9887 | 0.9978 | 1.0000 | 5 / 2 |
| **B1 valid (tightest valid)** | **0.9589** | 0.8606 | 0.9223 | 0.9493 | 0.9621 | 0.9727 | 0.9825 | 0.9883 | **9 / 4** |
| B1 without integer floor | 0.9850 | 0.9728 | 0.9791 | 0.9829 | 0.9856 | 0.9873 | 0.9894 | 0.9906 | 0 / 0 |
| H1 (heuristic, pockets) | 0.9589 | 0.8606 | 0.9223 | 0.9491 | 0.9620 | 0.9726 | 0.9825 | 0.9883 | 9 / 4 |

B2: the 1 mm gap alone costs 1.5 points of the continuous bound (A_buf/A = 1.0161 on average), and integer rounding costs another 2.6 points (0.9850 to 0.9589). Instances with u_B1 < 0.90 (0.90 is impossible for them): 056 096 243 493 536 742 854 951 968. n_B1 ranges 6..43, mean 22.1. Mean valid bound 0.959 versus current 0.82-0.84: **the valid bounds say almost nothing about 0.90**: they leave 12-14 points of headroom.

## 3. B3 shape-aware bounds, with what I can and cannot prove

**Width / strip constraint (valid statement, non-binding).** Over all 1000 instances the largest minimum width of any piece (rotating calipers on the hull: min over directions of projected extent, so a valid lower bound on the y-extent in every rotation) is 0.166 W (249 mm). No piece comes close to W/2 (750 mm) and none exceeds W/6, so no piece forces an exclusive cross-section; the 1D cross-width knapsack bound reduces to the area bound. Dual-feasible-function "conservative scales" ([Fekete and Schepers, general framework](https://arxiv.org/pdf/cs/0402044)) are proven for orthogonal rectangles; applying them to irregular pieces needs a per-line argument (for each vertical line the chords of the pieces crossing it sum to <= W), which only gives an improvement when chords concentrate just above DFF thresholds (about W/3, W/2). Chords here are mostly 100-250 mm (below W/6), where a DFF value is <= the identity, so I did not implement it: no tightening expected, and I cannot claim a bound I did not compute.

**Convex-deficiency pockets.** The statement "no piece can enter a concavity whose mouth is smaller than every minimum width" is **not provable** as stated: a corner or tip of another piece (or a spike) can enter a mouth narrower than its own minimum width, so only a rotation-robust test over all angles and all types is a valid bound, and with tolerance needed for continuous rotation (about R*dtheta, several mm for 500 mm pieces) it excludes almost nothing. I therefore computed a **heuristic** instead (H1): for each piece, raster 1 mm, pocket = hull(P) \ P, free space = outside P + B(1); unusable pocket = pocket cells not covered by an opening of the free space with a disc of radius r. With r = half the smallest minimum width in the kit (about 6-9 mm) the unusable area is 3e-5 of the kit area on average (n changes in 2/1000 instances: 268, 973). Sensitivity, not bounds: r = 10 mm 1e-5, 20 mm 7e-5, 40 mm 1.1e-3 (max 4.3e-3). So pockets are reachable by small pieces' discs; **this bound gives nothing**. This agrees with D20 (void is slivers between contours, not whole unreachable pockets).

**Boundary layer.** I have no valid proof of an unavoidable border loss: polygon edges can lie flush with the border. Estimate only: D20 measured density 0.745 in the outer 75 mm strips versus 0.833 in the bulk, a 0.84 point loss of the sheet (1.5-2x worse for the bottom 10). Treat as about 0.5-1 point, not a bound.

**Published bounds, and why none helps here.**
- Dotted-board LP/MIP ([Toledo et al. 2013](https://econpapers.repec.org/RePEc:eee:proeco:v:145:y:2013:i:2:p:478-487)): exact only for about 16-56 pieces on fixed rotations and grids; I found no tightness numbers for its LP bound. Not applicable to 9-40 pieces with free rotation of 500 mm shapes.
- Fejes Toth / Oler type bounds ([Oler inequality overview](https://arxiv.org/pdf/1710.06886)): they bound packings of convex bodies by the minimal circumscribed hexagon. Valid only for convex pieces (only the convex types, mostly rectangles) and for congruent copies; the densest double-lattice bound (Kuperberg and Kuperberg, 1990, convex, density >= sqrt(3)/2 as a lower bound on the optimum) also applies to congruent copies only. For non-convex pieces the pair/periodic density can exceed hull density; no useful upper bound is known to me.
- Lattice/periodic packing of one shape: [Costa, Gomes, Oliveira, EJOR 2009](https://doi.org/10.1016/j.ejor.2007.09.012) is a heuristic, not a bound.
Honest conclusion: **B1 is the tightest valid bound I can justify**; every tighter number below is an estimate.

## 4. Room against what we achieve (valid B1 versus n)

Among the 556 instances with a known n (300 s where available, else 100 s): room 0: **0**; +1: **45**; +2: **161**; >=+3: **350**; none above the bound. Current mean u on those 556: 0.8226; valid mean bound on them 0.9583.
- +1: 008 033 096 150 190 197 267 294 353 362 367 476 493 536 537 542 544 548 549 561 563 583 585 598 666 669 673 697 720 742 754 791 807 816 849 854 860 864 868 901 915 936 951 968 978
- +2: 011 015 024 031 038 039 048 051 052 053 063 064 074 077 079 080 083 099 121 139 162 173 185 188 189 192 208 212 216 224 232 233 234 248 261 264 266 270 278 280 281 285 287 292 293 295 299 302 310 323 334 337 340 341 354 360 363 364 366 377 388 391 393 405 406 408 410 415 422 433 436 438 439 459 463 469 480 499 500 508 512 521 535 546 550 553 557 560 565 571 577 590 595 599 611 612 631 637 642 648 650 651 653 654 656 657 659 691 695 698 706 715 723 731 739 741 744 751 758 777 784 785 788 794 795 802 806 809 814 818 822 825 830 842 859 863 873 876 882 883 888 893 898 899 903 907 925 928 929 946 947 952 954 960 972 974 975 987 988 994 997
- >=+3: the remaining 350 of the 556, i.e. every known instance not in the two lists above (full list: `upper_bounds.csv`, column `n_best_known` versus `n_B1`).
(499 is +2 on the 100 s `new` config but +1 against the best run over all configs; list uses the ref n.)

Dev-50 (300 s, n known for all): room +1: 190 549 583 598 720 (5); +2: 173 232 261 278 287 295 408 422 438 459 565 595 648 795 809 863 883 888 (18); >=+3: 021 026 041 084 101 106 110 128 159 196 227 260 268 400 425 441 445 468 513 596 602 621 681 705 801 847 892 (27; distribution 3:14, 4:9, 5:3, 6:1). Mean u 0.8385, mean valid bound 0.9611.

**+1 kit wherever B1 allows:** 0.8743 on the 556 (from 0.8226, i.e. +5.2 points). Every instance reaching n_B1 would give 0.9583. Since no instance has "no room", the valid bound never certifies a kit as impossible for this dataset.

## 5. Kits needed for 0.89 / 0.90 on dev-50 (300 s, current mean 0.838522)

Sum of a_i dn_i needed (a = A/S): 2.574 for 0.89 and 3.074 for 0.90.
- Uniform: **+1.03 kits per file for 0.89, +1.23 for 0.90** (continuous; a file with n=20 grows 5-6%).
- Minimum total number of added kits (add to the largest kits first, capped at B1; a lower bound on the count): **41 for 0.89, 51 for 0.90**, versus 947 kits now (+4.3% / +5.4%). The 300 s gain over the 100 s run was +0.018 (about 15 kits total), i.e. you need about 3x that.
- File-by-file (every file >= 0.90, no compensation): 90 kits total, 49/50 files short.
- The valid bound would allow it: 0 of 50 dev files have u_B1 < 0.89 or < 0.90.

## 6. B4 heuristic achievability (estimates, not bounds)

Required density (all 1000 instances; hull = convex hull of each piece, Hsum per kit):

| target u | buffered-piece density over sheet (mean, p5-p95) | zero-gap hull density u*Hsum/A (mean) | share of instances needing hull density > 1 (with gap, 0.5 mm hull buffer) |
|---|---|---|---|
| 0.84 | 0.8528 (0.849-0.858) | 0.951 | 10.7% |
| 0.89 | 0.9036 (0.8995-0.9090) | 1.0073 | 74.7% |
| 0.90 | 0.9137 (0.9097-0.9192) | 1.0186 | 91.2% |

"Hull density" = total piece-hull area over sheet. >1 means pieces interlock into each other's hulls, as for strongly non-convex pieces. Our dev-50 at 300 s: buffered-piece density 0.8514, hull density (with gap) 0.9635, zero-gap hull density 0.9508. The 0.90 target needs 1.0186 zero-gap on average (the density counted over the full 6000 mm, so a tail of unused length makes it worse; current tails cost about 0.1-0.4 point per D20).

Public benchmark calibration, recomputed from `external/sparrow/data/input/*.json` (items with demand, zero gap, mostly 0/180 rotation, 20 min, E(rho) from the sparrow paper, as quoted in `exp_V3_D4`; I did not re-verify the paper's values here):

| instance | piece/hull | E(rho) | hull density | best-ever hull density |
|---|---|---|---|---|
| trousers | 0.943 | 91.73 | 0.973 | 0.982 |
| shirts | 0.929 | 89.66 | 0.965 | 0.979 |
| marques | 0.938 | 90.93 | 0.970 | n/a |
| albano | 0.950 | 89.47 | 0.942 | n/a |
| mao | 0.909 | 86.14 | 0.947 | n/a |
| dagli | 0.980 | 89.26 | 0.911 | n/a |
| swim | 0.755 | 78.26 | 1.037 | 1.058 |

Our kits have mean piece/hull 0.884 (median 0.889). A crude linear fit through the 7 points (E = 0.346 + 0.583 piece/hull, only a trend) gives 0.861 at 0.884. Our dev-50 buffered-piece density is 0.851, i.e. about 1 point below that trend with a 1 mm gap and free rotation, so the current solver is roughly at the literature trend for this concavity level. Residuals of the 7 points about the trend are -2.4..+2.2 points (best positive: trousers). Reaching 0.89 needs about +4.2 points above the trend, 0.90 about +5.3, more than twice the best residual on any of the 7. Only swim (piece/hull 0.755) has hull density above 1; our pieces are far less concave. The one vendor claim of 89-93% for trousers ([iFactory, per D4](research/exp_V3_D4_literature_90.md)) is unverified.

Regression of achieved u (N=556, 100 s, new config; standardized OLS; LOO R^2 in brackets): piece/hull, kit area fraction a, frac(S/A_buf) alone give R^2 0.456 [0.447]; adding mean convexity, max piece size/W, n_pieces, dead_r20/A gives 0.587 [0.574]; all 12 features 0.599 [0.579]. Strongest univariate Spearman: a = A/S -0.52, mean_nverts -0.52, mean convexity +0.51, piece/hull +0.44, A_buf/A +0.43 (the last is mostly "big perimeter per area", not a cause). Features that do **not** matter: the integer slack frac(S/A_buf) (r = 0.00), minimum piece width (-0.05), n_types (-0.08), pocket dead area (+0.04). Target "buffered-piece density" gives the same picture (R^2 0.475 / 0.613 / 0.631). Higher a (large kit, few kits per sheet) gives lower u; higher piece/hull and higher mean convexity give higher u; more vertices per piece gives lower u. On dev-50 alone (N=50, 300 s) nothing is predictable out of sample (LOO R^2 -0.11 to 0.03), only mean_nverts (-0.44) is notable. The a-dependence is partly quantization (a/2 expected loss per instance) and partly that big pieces per kit waste border area; I cannot separate them.

## 7. Verdict

- Valid upper bounds (mean 0.959; 9 instances below 0.90) cannot rule 0.90 in or out. They leave 12-14 points and "room >= +2 kits" on 511 of 556 known instances, so "no room" is not a reason to stop.
- Honest feasibility from the heuristic evidence: **0.90 is not supported**. It needs mean zero-gap hull density 1.019 (above every non-swim benchmark by 4-11 points) and about +5 points of buffered density over the literature trend; **0.89 needs 1.007 and +4 points**, also well outside the benchmarks. A realistic ceiling on this evidence is about 0.86-0.87 (trend 0.861, plus +1-2 points of the best residual), consistent with +1 kit on most instances (0.874 if +1 kit were found on every instance with room, which is already optimistic). Our current 0.8385 sits at trend.
- Caveat in the other direction: the literature points are 7 instances at fixed rotations, repeated copies (quantity 2-4 of every piece) can allow periodic structure the single-copy benchmarks lack, and the instances' piece/hull is a rough proxy for interlocking capability. Treat 0.89 as "possible only through a qualitative algorithm change", not as excluded.

## 8. Method validity and what could not be computed

- B1 is a proven bound. B3 pocket (H1), hull-density, trend, regression are estimates; the regression is correlational and uses the 100 s config.
- Pocket analysis: 1 mm raster, F uses a 1 mm threshold on cell-centre distances (about +-0.5 mm), disc opening only; no rotation-robust tip test; no valid pocket bound.
- Not done: DFF-on-chords bound (judged non-binding, not computed), dotted-board LP (needs discretization infeasible at free rotation), per-instance densest pair/periodic density (needs a lattice solver; would be the strongest next step but no valid *upper* bound exists in the literature I found), valid border-layer bound.
- Current n known for 556/1000 instances only; the "room" statistics use 300 s results for dev-50 and 100 s for the rest (so room is overstated relative to a 300 s result by about 0.018 mean u).
- Literature numbers E(rho) were taken from `exp_V3_D4` (verified there against the paper's tables, not by me); hull ratios I computed from the benchmark input files. The DFF, dotted-board and Oler links come from search results, only titles/abstract-level content checked, tightness claims not read from the full papers.
