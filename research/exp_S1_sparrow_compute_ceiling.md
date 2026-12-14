# Experiment S1: sparrow compute and quality ceiling

Date: 2026-12-13/14. Author: Algorithm Engineer (S1). Code: `experiments/sparrow_s1/` (`lib.py`, `drive.py`, `aggregate.py`, `ceiling.py`).
Raw data: `results/bench/sparrow_s1/*.jsonl` (one row per run, with `uptime_start/end`). Plot: `results/bench/sparrow_s1/ceiling_density_vs_time.png`.
Solver: sparrow 0.3.0 (MIT), copy in `external/sparrow_s1/` (the original `external/sparrow` was not touched).

## 0. Summary

* A native build with the nightly + SIMD feature gives about +35% evals/s at the same worker count. `target-cpu=native` alone gives nothing. 6 workers give about 1.9x evals/s versus the old 2-worker build.
* Compute (S1) lifts mean n/UB on 16 mini_30 sets from 0.821 (old a120) to 0.830 (a: separate n and n+1 runs, 2x120 s) and 0.828 (b3: one run, drop 1 kit, warm start). That is +4 sets with n+1, 0 sets worse.
* Peeling (S3) as specified collapses. Naive peeling gives mean n/UB of 0.61 (b) and 0.63 (c). The working variant is "drop exactly 1 kit, then warm start" (b3, c3).
* S4: 50/50 explore/compress gives +0.4 to +0.6 pt density versus 80/20 at 120 s on 5/5 sets. It does not show up as a clean n gain (c3 0.822 vs b3 0.828, noise).
* CEILING (1200 s, 6 workers): sparrow density goes from 81.3% (120 s) to 84.8% (1200 s), +3.5 pt for 10x time. Best validated n/UB on the 8 ceiling sets is 0.842, implied (unvalidated) 0.849. **0.90 is not reachable with this solver, even with 10x compute.**

## 1. S1 build and speed

Builds (all `--release`, `lto=fat`, `codegen-units=1` from Cargo.toml):

| name | toolchain | flags | binary |
|---|---|---|---|
| old | stable | none | `external/sparrow/target/release/sparrow` (other agent's build) |
| native | stable | `RUSTFLAGS='-C target-cpu=native'` | `external/sparrow_s1/target_native/release/sparrow` |
| simd | nightly 1.102 | `RUSTFLAGS='-C target-cpu=native'` + `--features=simd,only_final_svg` | `external/sparrow_s1/target_simd/release/sparrow` |

Patch in my copy only (`src/util/svg_exporter.rs`): env `SPARROW_SNAP_DIR` + `SPARROW_SNAP_TIMES` write the best feasible layout JSON at chosen times (sparrow itself exports intermediate layouts only as SVG).

Speed test: set_000278, n=19, 60 s, seed 0, same machine state (load average about 8, other agents running; so absolute numbers are depressed and noisy). evals/s is time-weighted over all separator calls from `log.txt`:

| build | workers | evals/s | moves/s | final sp density | rel. evals/s |
|---|---|---|---|---|---|
| old | 2 | 556 K | 2064 | 82.79% | 1.00 |
| native | 2 | 551 K | 2046 | 82.66% | 0.99 |
| simd | 2 | 750 K | 2789 | 82.70% | 1.35 |
| simd | 6 | 1074 K | 4006 | 83.26% | 1.93 |

6 workers scale only 1.43x versus 2 workers because the machine was never clean (see caveats). Single-run density differences of +-0.2 pt are noise. All later runs use the simd build, `--workers 6`, seed 0.

## 2. S4 explore/compress split (naive n+1 target, 120 s, 5 sets)

The CLI has `-e/--exploration` and `-c/--compression` (seconds), mutually exclusive with `-t` (default 80/20, `consts.rs`). Sparrow density at the end of the run (same n per set, so it is paired):

| set | 96/24 (default) | 60/60 | 36/84 |
|---|---|---|---|
| 000033 | 83.81 | 84.29 | 84.40 |
| 000278 | 83.79 | 84.38 | 84.20 |
| 000459 | 81.09 | 81.74 | 81.64 |
| 000264 | 81.75 | 81.93 | 81.96 |
| 000412 | 82.39 | 82.83 | 83.24 |
| mean | 82.57 | 83.03 | 83.09 |

Decision: 60/60 (50/50). 36/84 is not distinguishable from it, so I took the less extreme setting. The automatic picker (`pick_split.py`) that scored by n/UB after naive peeling was ignored because peel collapse dominated it; the density criterion was used instead (decision recorded in `best_split.json`).

## 3. S3 peel kits

Naive peel (as specified): remove, per type, the `quantity` instances with the largest x_max, repeat until x_max <= 6000. Result: **fails**. Reason: when the strip is only 1 to 5% too long, many instances of the same type (small pieces especially) straddle x=6000, so the loop removes 3 to 10 kits to clear the frontier. Example: set_000278, n=19, length 6250 -> peel n=6 to 12. Every peeled layout is exact-valid, but n is far too low.

Variants tried:

* b2: run n+1 for 60 s, naive peel, warm start (60 s) for the peeled n. Mean 0.56 (15 sets, stopped at 15/16). Fails for the same reason (the peeled n is already too low).
* b3 (works): run n+1 for 60 s. If it fits, keep it. Else drop exactly one kit (the `quantity` right-most instances per type; the remainder is still overlap-free), warm start sparrow for n kits for 60 s (`-i` accepts an output JSON with a solution). Then evaluate (raw if fits, else naive peel).
* c3 = b3 with 50/50 split inside both stages.

Sparrow exposes only the final solution as JSON (intermediate ones only as SVG); I patched snapshots for the ceiling runs only.

## 4. Paired comparison at 120 s total (16 mini_30 sets that have old a120 results)

Legend: old = previous a120 (2 workers, load 20 to 190, separate runs); a = S1 only (simd, 6 workers, 120 s each for n and n+1, so 240 s of wall time per set, best feasible); b = S1 + naive peel (one run n+1, 120 s); c = b + 50/50 split; b3 = S1 + drop-1 + warm (60+60 s); c3 = b3 + 50/50. n/UB with the density of the layout that gives n (n*A/(len*1500)). All numbers come from layouts validated by `nesting.validate` (exact) and `nesting.oracle` (original demo checker in node), see section 6.

| set | UB | old n (n/UB, dens) | a n (n/UB, dens) | b n (n/UB, dens) | c n (n/UB, dens) | b3 n (n/UB, dens) | c3 n (n/UB, dens) |
|---|---|---|---|---|---|---|---|
| set_000033 | 9 | 7 (0.778, 81.8%) | 7 (0.778, 84.0%) | 8 (0.889, 84.0%) | 8 (0.889, 83.3%) | 7 (0.778, 83.1%) | 8 (0.889, 83.7%) |
| set_000041 | 32 | 25 (0.781, 79.4%) | 26 (0.812, 81.5%) | 26 (0.812, 81.6%) | 26 (0.812, 81.5%) | 25 (0.781, 81.0%) | 26 (0.812, 81.3%) |
| set_000048 | 10 | 8 (0.800, 81.0%) | 8 (0.800, 82.0%) | 5 (0.500, 49.2%) | 7 (0.700, 68.6%) | 8 (0.800, 82.8%) | 8 (0.800, 82.3%) |
| set_000070 | 41 | 33 (0.805, 81.5%) | 34 (0.829, 82.9%) | 34 (0.829, 83.3%) | 34 (0.829, 83.4%) | 34 (0.829, 82.1%) | 34 (0.829, 82.2%) |
| set_000096 | 7 | 6 (0.857, 79.6%) | 6 (0.857, 81.9%) | 3 (0.429, 44.6%) | 2 (0.286, 27.3%) | 6 (0.857, 82.0%) | 6 (0.857, 81.7%) |
| set_000249 | 17 | 14 (0.824, 82.0%) | 14 (0.824, 82.8%) | 12 (0.706, 70.2%) | 12 (0.706, 69.5%) | 14 (0.824, 84.4%) | 14 (0.824, 83.8%) |
| set_000264 | 11 | 9 (0.818, 81.9%) | 9 (0.818, 81.9%) | 3 (0.273, 28.2%) | 4 (0.364, 34.4%) | 9 (0.818, 82.2%) | 9 (0.818, 82.4%) |
| set_000270 | 13 | 11 (0.846, 81.0%) | 11 (0.846, 82.7%) | 5 (0.385, 37.2%) | 5 (0.385, 37.1%) | 11 (0.846, 82.7%) | 11 (0.846, 82.8%) |
| set_000278 | 21 | 18 (0.857, 82.4%) | 18 (0.857, 84.6%) | 12 (0.571, 54.7%) | 9 (0.429, 41.2%) | 18 (0.857, 82.8%) | 13 (0.619, 59.2%) |
| set_000400 | 36 | 29 (0.806, 83.5%) | 30 (0.833, 85.1%) | 30 (0.833, 85.1%) | 30 (0.833, 85.0%) | 30 (0.833, 84.2%) | 30 (0.833, 84.6%) |
| set_000412 | 25 | 20 (0.800, 81.3%) | 20 (0.800, 82.1%) | 19 (0.760, 75.4%) | 21 (0.840, 83.3%) | 20 (0.800, 82.7%) | 20 (0.800, 81.9%) |
| set_000459 | 16 | 12 (0.750, 80.4%) | 13 (0.812, 81.5%) | 13 (0.812, 81.3%) | 13 (0.812, 81.9%) | 13 (0.812, 81.3%) | 13 (0.812, 81.4%) |
| set_000537 | 9 | 8 (0.889, 81.3%) | 8 (0.889, 83.8%) | 2 (0.222, 20.4%) | 4 (0.444, 40.3%) | 8 (0.889, 82.5%) | 8 (0.889, 83.3%) |
| set_000590 | 17 | 14 (0.824, 81.3%) | 14 (0.824, 82.2%) | 9 (0.529, 50.6%) | 10 (0.588, 56.0%) | 14 (0.824, 82.6%) | 14 (0.824, 83.1%) |
| set_000787 | 20 | 17 (0.850, 82.4%) | 17 (0.850, 83.6%) | 13 (0.650, 63.4%) | 11 (0.550, 53.7%) | 17 (0.850, 83.2%) | 17 (0.850, 83.0%) |
| set_000925 | 20 | 17 (0.850, 82.7%) | 17 (0.850, 84.3%) | 12 (0.600, 58.2%) | 11 (0.550, 53.7%) | 17 (0.850, 83.3%) | 17 (0.850, 83.5%) |

Mean n/UB over 16 sets:

| config | mean n/UB | sets better than old | worse |
|---|---|---|---|
| old a120 | 0.8209 | - | - |
| (a) S1 only, 2 runs of 120 s | 0.8300 | 4 | 0 |
| (b) S1 + naive peel | 0.6126 | - | - |
| (c) S1 + naive peel + 50/50 | 0.6261 | - | - |
| (b3) S1 + drop-1 + warm, 120 s total | 0.8280 | 3 | 0 |
| (c3) S1 + drop-1 + warm + 50/50 | 0.8221 | 5 | 1 (set_000278: 13 vs 18, warm stage did not fit 18) |

Mean density of the layout giving n: old 81.5%, a 82.9%, b3 82.7%. Reading: S1 adds about +1.4 pt density, but n is an integer and the gain moves n on only 4 of 16 sets. b3 reaches the quality of two full runs with half the wall time. The 50/50 split (c3) gave no measurable n gain. Runs are not deterministic (multithreaded), so one set can flip by 1 (for example set_000033 n=8 fit in b and c but not in a).

## 5. CEILING: 1200 s, 8 sets, 6 workers, 50/50 split (600 s explore + 600 s compress)

Target n = ceil(0.90*UB), so the run answers "does n/UB >= 0.90 fit in 6000 mm?". `ceil.jsonl` = the raw 1200 s run: sparrow minimises the length for n_target; the final length is above 6000 on all 8 sets, so no run reached 0.90. `ceilfix*.jsonl` = post-processing to extract a real, validated n from that layout (drop 1 or 2 kits, warm start 120 s or 300 s). The two differ because `ceil` shows what the optimizer reached at the target n (density), while `ceilfix` converts that layout into an n that fits 6000 mm.

Best sparrow density (%) over time (first feasible density >= time t from `log.txt`; note that before 600 s the run is in the explore phase, and the compress phase starts at 600 s, so the values at 30 to 120 s are explore-only):

| set | UB | n_target | 30 s | 60 s | 120 s | 300 s | 600 s | 900 s | 1200 s | final len (mm) |
|---|---|---|---|---|---|---|---|---|---|---|
| 000278 | 21 | 19 | 80.85 | 81.34 | 81.91 | 83.48 | 83.99 | 85.60 | 86.16 | 6006 |
| 000400 | 36 | 33 | 80.61 | 81.50 | 82.16 | 83.98 | 84.57 | 85.50 | 85.85 | 6237 |
| 000041 | 32 | 29 | 78.35 | 79.78 | 80.02 | 81.15 | 81.39 | 83.41 | 83.99 | 6435 |
| 000033 | 9 | 9 | 81.51 | 82.08 | 82.24 | 83.32 | 83.49 | 85.18 | 85.45 | 6563 |
| 000459 | 16 | 15 | 79.35 | 79.91 | 80.55 | 81.77 | 81.85 | 83.06 | 83.27 | 6596 |
| 000096 | 7 | 7 | 79.67 | 80.23 | 80.55 | 80.55 | 81.85 | 83.05 | 83.21 | 6419 |
| 000264 | 11 | 10 | 79.51 | 80.80 | 81.53 | 82.18 | 82.26 | 84.17 | 84.56 | 6050 |
| 000070 | 41 | 37 | 79.34 | 80.45 | 81.51 | 82.25 | 82.82 | 85.04 | 85.61 | 6251 |
| mean | | | 79.9 | 80.8 | 81.3 | 82.3 | 82.8 | 84.4 | 84.8 | |

Per decade: +3.5 pt density from 120 s to 1200 s (about 1.1 pt per doubling, decreasing). The explore phase stalls between 120 and 600 s (+1.5 pt in 480 s); the compress phase (600 to 1200 s) adds +2.0 pt, so compress is where most of the late gain comes from (consistent with the S4 result that more compress time helps). For comparison, a normal 120 s run (80/20 or 50/50) ends at about 82 to 84% because it includes a compress phase.

Plot: `results/bench/sparrow_s1/ceiling_density_vs_time.png` (log time axis, red = 90%, dotted = 120 s).

Validated n after extraction (all layouts exact- and oracle-valid, some after `oracle_repair`):

| set | UB | n via naive peel of 1200 s layout (`ceil.jsonl`) | best of ceilfix (drop 1/2 + warm) | best validated over all my runs | implied n = floor(n_target*6000/len) (not validated) |
|---|---|---|---|---|---|
| 000278 | 21 | 17 | 18 (0.857) | 18 | 18 |
| 000400 | 36 | 22 | 31 (0.861, drop 2) | 31 | 31 |
| 000041 | 32 | 15 | 17 | 26 (a/b/c at 120 s) | 27 |
| 000033 | 9 | 3 | 8 (0.889) | 8 | 8 |
| 000459 | 16 | 6 | 13 (0.812, drop 2) | 13 | 13 |
| 000096 | 7 | 4 | 6 (0.857) | 6 | 6 |
| 000264 | 11 | 7 | 9 (0.818) | 9 | 9 |
| 000070 | 41 | 27 | 32 | 34 (120 s) | 35 |
| mean n/UB | | 0.56 | 0.80 | **0.842** | 0.849 |

Peeled n at intermediate times (30 to 1200 s snapshots) is stored in `ceil.jsonl` (`snaps`), but is as pessimistic as the naive peel and is not informative; use the density rows above. For the 8 ceiling sets the 120 s result (a) is 0.824 mean n/UB, so 1200 s adds about +1.8 to +2.5 pt of n/UB. The extraction ladder is crude (drop 1 or 2 kits only, one seed), so the n column is a lower bound; for set_000041 and set_000070 the ladder did not beat the 120 s runs, which shows the limitation of the extraction, not of sparrow.

## 6. Validity (exact validator + demo-checker oracle)

Every layout is checked with `nesting.validate` (exact) and `nesting.oracle.oracle_check_many` (original worker in node). Findings:

* Of 95 layouts (raw if fits, peeled) from a_s1, b_s3, c_s4, 91 passed both. 4 failed the oracle: GAP_VIOLATION (the known parallel-edge false positive) or OUT_OF_SHEET by <= 4e-4 mm; all 4 were repaired by `nesting.oracle_repair.repair` (max displacement 1.4e-4 mm) and then pass both checks. 0 repair failures in those. Also in the ceiling/ceilfix/b3/c3 runs the repair succeeded where used (set_000278 ceilfix, set_000096 a, set_000270 c3).
* Edge bug found: sparrow works in f32; items could end up to 4e-4 mm outside the sheet (OUT_OF_SHEET). From the b_s3 run onward I changed the conversion (`lib.to_sp/from_sp`): `strip_height = W + 2*sep - 0.004` and shift `sep - 0.002`, which gives a 0.002 mm inner margin on all four sides. The runs before that fix (S4, first rows of b_s3) used `convert.py` unchanged.
* The `oracle_repair` module was available and applied automatically to every layout that failed either check.

## 7. Verdict: is n/UB >= 0.90 reachable?

No, not with sparrow and compute alone. After 1200 s with 6 workers, the best sparrow density is about 84 to 86% (mean 84.8%), and the best validated n/UB on 8 representative sets is 0.842 (0.849 implied). To reach 0.90 the density would need to be about 86 to 90% depending on UB (for UB=9 to 41, density needed for 0.9*UB is about 0.9 * UB*A/(L*W), i.e. 0.86 to 0.89); none of the 8 runs got a feasible layout with n_target = ceil(0.9*UB) in 6000 mm (final lengths 6006 to 6596 mm; the closest, set_000278, 6006 mm for n=19 = 0.905*UB, missed by 6 mm; set_000264 is next with 6050 mm). The density gain is logarithmic (about +3.5 pt per 10x time), so another 10x (about 3 h per instance on 6 cores) would give roughly +3 pt, still marginal for 0.90 and impossible within 120 s. Practical conclusion: with 120 s the realistic target is 0.83 (S1 build + 6 workers + warm drop-1 or 2-run search); 0.90 needs a different algorithm (for example structure-aware module tiling) and not more sparrow time.

## 8. Caveats

* The machine was never clean. The old reference driver (`run.py b`, 600 s runs) was still running after the 60 min wait, so I proceeded as instructed; the other agent (H3) was also running sparrow. 1-minute load average at run start (it includes my 6 workers): a_s1 mean 9.0 (6.1 to 12.7), b_s3 8.4, c_s4 7.3, ceil 7.1. So 6 workers did not get 6 free cores; real clean-machine gains would be larger.
* The old a120 ran at load 20 to 190, so the old/new gap partly reflects machine load, not the build alone. The comparison (a) vs old is therefore "S1 + cleaner machine", as in the brief.
* One seed (0) and non-deterministic multithreading: n differs by at most 1 between configs on single sets; treat differences of 0.005 to 0.01 mean n/UB as noise.
* b2/b3/c3 use two sparrow processes (60+60 s) = 120 s total (plus about 1 to 3 s startup each). a uses 240 s wall per set.
* Ceiling extraction n (ceilfix) is a lower bound; `implied n` is a calculation, not a layout.
* Mixed conversion in the b_s3 file (before/after the edge fix) as noted in section 6. Intermediate (explore-phase) layouts are only a snapshot at the time of the next report.
