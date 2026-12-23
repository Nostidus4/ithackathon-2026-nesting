# V3-D35: rank inversion between raw plans and compacted plans (offline, numbers only)

Scripts: `experiments/v3_d35/{run_portfolio,features,analyse}.py`. Outputs (gitignored): `results/bench/v3_d35/` (per-margin results `*.res.json`, compacted layouts, `plans.json`, `features.json`, `rows.json`).
Method: every distinct raw plan (dedup by sha1; 16 plans found) compacted with `kas compact --compact-mode lp+slp-rot --compact-time 120`, `KAS_RAW_OUT=1`, for each wall margin m in {5e-5,1e-4,5e-4,7e-4,1e-3}, up to 3 passes per margin (stop when a pass gains <0.05 mm), best pass kept. Residual = extent - 6000 (mm). 2 parallel single-thread jobs under nice 19 on a machine with load ~9, so seconds are inflated. No timed solver runs. All residuals <= 0 were re-validated with `kas validate` (valid, min_gap 1.0015). Sanity check: plan 227 n14 ex68.1 reproduces the live log (-1.64 at margin 7e-4, log -1.6).

## 1. Inventory and per-plan table (mm)
Only 3 (set,n) groups have >=2 plans; the other 7 plans are singletons. The 8 `v3_d21/offline` plans have no raw dump (only compaction outputs), the logged plans for 621/021/227 (66.4, 61.0, 74.6, 74.8, 90.5, 46.3, 31.6, 58.8) were not dumped.

| set n | raw ex | 5e-5 | 1e-4 | 5e-4 | 7e-4 | 1e-3 | best (margin) | range over margins | c = ex-best | c % of length | chain s max/sum (5 chains) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 021 n19 | 37.3 | -199.93 | -199.69 | -199.75 | -199.84 | -199.91 | -199.93 (5e-5) | 0.24 | 237.2 | 3.93 | 51/221 |
| 021 n20 | 106.6 | -37.72 | -37.79 | -37.53 | -41.15 | -37.09 | -41.15 (7e-4) | 4.06 | 147.8 | 2.42 | 82/372 |
| 026 n29 | 83.0 | -4.07 | 8.04 | 7.51 | 7.58 | 8.60 | -4.07 (5e-5) | 12.67 | 87.1 | 1.43 | 77/228 |
| 026 n30 | 62.9 (rc) | 18.38 | 17.72 | 19.10 | 19.81 | 17.64 | 17.64 (1e-3) | 2.17 | 45.3 | 0.75 | 24/110 |
| 026 n30 | 96.2 | 51.26 | 48.70 | 48.82 | 51.72 | 49.20 | 48.70 (1e-4) | 3.02 | 47.5 | 0.78 | 21/90 |
| 227 n13 | 67.7 | -69.83 | -70.49 | -70.93 | -70.24 | -71.04 | -71.04 (1e-3) | 1.21 | 138.7 | 2.29 | 26/129 |
| 227 n14 | 68.1 (rc) | 0.85 | 1.21 | 0.51 | -1.64 | 4.00 | -1.64 (7e-4) | 5.65 | 69.7 | 1.15 | 51/236 |
| 227 n14 | 94.4 (rc) | 33.64 | 37.43 | 45.72 | 38.85 | 35.75 | 33.64 (5e-5) | 12.07 | 60.8 | 1.00 | 40/169 |
| 227 n14 | 97.5 (rc) | 55.92 | 46.87 | 46.75 | 46.54 | 51.53 | 46.54 (7e-4) | 9.37 | 51.0 | 0.84 | 36/150 |
| 227 n14 | 110.1 | 54.13 | 53.91 | 48.69 | 47.09 | 47.69 | 47.09 (7e-4) | 7.03 | 63.0 | 1.03 | 31/136 |
| 227 n14 | 118.1 | 74.97 | 73.63 | 73.25 | 73.26 | 72.89 | 72.89 (1e-3) | 2.07 | 45.2 | 0.74 | 13/58 |
| 227 n14 | 120.0 | 60.40 | 63.89 | 55.75 | 60.25 | 60.29 | 55.75 (5e-4) | 8.13 | 64.2 | 1.05 | 39/175 |
| 596 n14 | 115.8 | -143.26 | -124.64 | -124.77 | -277.27 | -286.80 | -286.80 (1e-3) | 162.16 | 402.6 | 6.58 | 56/183 |
| 596 n15 | 17.5 | -84.82 | -84.92 | -81.53 | -84.14 | -83.88 | -84.92 (1e-4) | 3.38 | 102.4 | 1.70 | 61/297 |
| 596 n15 | 48.6 | -82.44 | -85.73 | -84.36 | -82.77 | -88.79 | -88.79 (1e-3) | 6.36 | 137.4 | 2.27 | 112/481 |
| 596 n16 | 276.5 (rc) | 223.97 | 237.85 | 228.69 | 242.52 | 238.07 | 223.97 (5e-5) | 18.55 | 52.5 | 0.84 | 23/83 |

Plans that fit (best residual <= 0, validated): 021 n19, 021 n20, 026 n29, 227 n13, 227 n14 ex68.1, 596 n14, 596 n15 (both). No timeouts in the LP.
Caveat: plans below the frontier (021 n19/n20, 227 n13, 596 n14, 026 n29) were intermediate plans of a run that ended at a higher n; they matter only as compressibility samples.

## 2. Statistics
Per (set,n) with >=2 plans:
| group | plans | R (mm) | min-excess plan = best-compacting plan? | Spearman(ex, best residual) | c range / sd (mm) |
|---|---|---|---|---|---|
| 227 n14 | 6 | 0.00 | yes (ex68.1, -1.64) | 0.94 (p=0.005) | 45.2..69.7 / 8.3 (0.14 % of length) |
| 026 n30 | 2 | 0.00 | yes (62.9, 17.64 vs 48.70) | undefined (n=2) | 45.3..47.5 / 1.1 |
| 596 n15 | 2 | 3.88 (both fit) | no (ex17.5: -84.92; ex48.6: -88.79) | undefined (n=2) | 102.4..137.4 / 17.5 |

- Best-compacting plan is not the min-excess plan in 1 of 3 groups (596 n15, where both fit; irrelevant for the kit count). In 227 n14 the order is almost monotone: only 118.1 (72.9) vs 120.0 (55.75) is inverted, 17 mm, at excess 118-120, far from fitting.
- Within 227 n14: residual ~ 1.23*ex - 82.6, scatter sd 7.2 mm. Adding 6 live-log points of the same set (see section 6) gives a combined slope 0.77 and sd 12.2 mm (12 points, Spearman 0.83).
- Spread of c = ex - residual within a group: sd 8.3 mm (227 n14), 1.1 (026 n30), 17.5 (596 n15). Across sets c ranges from 45 to 403 mm (0.7 % to 6.6 % of length), i.e. compressibility is mostly a set/plan-family property.
- Margin lottery on the same plan: range of residual over the 5 margins: mean 16.1, median 6.0, max 162.2 mm (596 n14 is bimodal: -124 at m<=5e-4 vs -277..-287 at m>=7e-4). On the frontier 227 n14 plans: 5.7, 12.1, 9.4, 7.0, 2.1, 8.1 mm. Margin choice is the larger lottery on a given plan: the margin lottery range (median ~8 mm on 227 n14) is of the same size as the within-set sd of c (8.3 mm).

## 3. Predictors (features computed before compaction; n too small)
Features: contact pairs within 1.5 / 3 mm, void share and medium/wide share (2 mm raster, disc 10/40 mm), number of seams (void-profile peaks, prominence 0.10) and summed seam void length, mean/short horizontal free run, pieces touching right border, n_pieces. rot180 flag: not recorded in dump names; only in logs (see section 6), so not usable here.
Spearman against c, pooled over 16 plans (dominated by set effects) and against c centred within (set,n) over the 10 plans in the 3 multi-plan groups:
| feature | pooled rho (n=16) | within-group rho (n=10) |
|---|---|---|
| contacts <=1.5 | -0.56 | -0.30 |
| contacts <=3 | -0.68 | -0.45 |
| void share | 0.73 | -0.01 |
| medium share | -0.60 | -0.28 |
| wide share | 0.71 | 0.18 |
| n seams | -0.25 | -0.01 |
| seam void length | 0.59 | -0.02 |
| mean free run | 0.60 | -0.10 |
| mean run <20 mm | 0.66 | -0.08 |
| touch right | 0.36 | 0.20 |
| n_pieces | -0.36 | -0.11 |
Pooled correlations only reflect set differences; the within-group rows (3 groups, 10 plans, 7 effective degrees of freedom, no multiple-testing correction) show nothing distinguishable from 0. Verdict: insufficient to say anything about predictors.

## 4. Practical consequence (replay on this data, labelled REPLAY)
- Time: per plan, the 5 chains take (on 1 thread each, loaded machine) max 13..112 s, median ~40 s (sum 58..481 s). Live logs show 18-50 s for 5 chains on 5 threads. In a 110 s final stage: about 2 plans at ~40 s, 2-5 plans using the logged 18-50 s range.
- Replay of "min excess only" vs "top-3 by excess" vs "oracle best-compacting plan" on the 3 multi-plan groups: 227 n14: min-excess already fits (-1.64), top-3 / oracle identical, +0 kits; 026 n30: no plan fits (17.6 / 48.7), +0 kits; 596 n15: both fit, +0 kits. A "predicted c" selector has no data to be evaluated on. Extra kits from more plans on the data held: 0 (n=3 groups; this is not evidence that the policy is useless elsewhere).
- Note the fitting 227 n14 plan has margin sensitivity: the other margins give 0.51, 0.85, 1.21, 4.00 (only m=7e-4 fits, by 1.6 mm).

## 5. Verdict on the hypothesis (R often large)
- Not supported on the plans we hold: R = 0, 0, 3.9 mm (the last with both plans fitting). For same-run plans of one (set,n), excess ordering is largely preserved (rho 0.94, 227 n14).
- Insufficient for the claim "excess is uninformative": only 3 groups, two of size 2.

## 6. Evidence from live logs (same plan before/after the sparrow shrink step; not independent plans)
Values from `results/bench/int3_t300/smoke/*.err`. Each pair is the same candidate, raw excess in the recompress2 log, and portfolio residual before/after the "raw sparrow" shrink:
| set | rot180 / blocks | A: ex -> residual | B: ex (after shrink) -> residual | note |
|---|---|---|---|---|
| 227 (r2) | false / 7 | 66.4 -> 11.67 | 61.0 -> 30.69 | shrinking by 5.4 mm made compaction 19 mm worse |
| 227 (set) | true / 7 | 90.5 -> 55.32 | 74.6 -> 34.27 | 21 mm better |
| 227 (v2) | true / 14 | 74.8 -> 25.56 | 74.8 -> 44.98 | same excess (no shrink success), 19.4 mm apart |
| 621 | true / 9 | 46.3 -> 12.72 | 31.6 -> 5.68 | 7 mm better |
| 021 | true / 11 | 58.8 -> -0.87 | n/a (fits) | |
These show a noise of ~+-10-20 mm between plans of nearly equal excess within the same candidate lineage, supporting a compressibility lottery for the same plan after sparrow perturbation, but they are 5 pairs. Discrepancy to flag: the 58.8 -> fits example is in the set_000021 log (n=21); the 621 log contains 46.3 and 31.6, not 58.8. Also, the in-process portfolio logs (single pass portfolio) give larger residuals than my 3-pass chain on the same excesses (e.g. 94.4: log 37.4 vs 33.6 here; 110.1: 53.9 vs 47.1; 120.0: 63.9 vs 55.8), so passes 2-3 matter by ~3-8 mm.

## 7. Additional dumps needed to settle it
Per frontier (set,n) (the n where the best plan is within about 100 mm of fitting): >=8 distinct raw plans from different seeds/rounds, at minimum for 227 n14, 621 n17, 021 n21, 596 n15/16, 026 n30, each dumped BEFORE and AFTER the sparrow shrink step (KAS_DUMP_PLAN=DIR), with rot180 and block-count in the file name, and with excess spanning 30-130 mm. With 8 plans per group, 4 groups give 32 points: enough for Spearman within group (n=8, needs rho > 0.7 for p<0.05) and for 3-4 features. Cost offline: ~5 min CPU per plan on 1 thread (5 margins x 3 passes), i.e. ~2.7 h CPU for 32 plans.
