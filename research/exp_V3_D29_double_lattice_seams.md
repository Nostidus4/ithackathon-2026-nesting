# V3-D29: double-lattice body + solver-closed seams (offline, mm only)

Scripts: `experiments/v3_d29/` (`step0_orient.py`, `gen.py`, `shrink.py`, `pipe.sh`, `k3_pose.py`). Layouts and instances (official geometry) only under `results/bench/v3_d29/` (gitignored). Tools: `results/bench/int3_t300/bin/kas` (`validate`, `compact lp | lp+slp-rot`, `recompress` single window + `--then-lp` not used in the chain, LP afterwards via `compact`), M2 constructor `experiments/analysis/large_density_constructive.py` (patterns re-used from its saved per-type results). Large-only instances = `v3d27_set_000596_t8` / `_000227_t8` with L raised to 12000 for validation (`inst/i*_L12000.json`). No cargo build, 1-2 threads, nice 19. Numbers only; no coordinates.

## 0. Step 0: does the solver form P + rot180(P) pairs?
Nearest same-type neighbour (polygon distance) of every large piece in `int100_t300/bundle` layouts, rotation difference 180 +- 5 (anti), 0 +- 5 (par), other:

| set | type: n, anti / par / other |
|---|---|
| 596 | p1: 45, 0.51/0.02/0.47; p6: 30, 0.43/0.47/0.10; p8: 45, 0.49/0.16/0.36 |
| 227 | p0: 39, 0.62/0.33/0.05; p1: 52, 0.50/0.00/0.50; p2: 26, 0.00/0.92/0.08; p3: 26, 1.00/0/0; p6: 26, 1.00/0/0 |
| 295 | p1: 66, 1.00; p2: 132, 0.65/0.19/0.16; p6: 66, 0/0/1.00 |
| 441 | p1 .48/0/.52; p5 0/1.0/0; p7 .61/.26/.12; p8 .23/.27/.50 |
| 232 | p5 .25/0/.75; p7 0/.75/.25; p13 0/0/1.0 |

Finding: the claim "the solver does not form antiparallel pairs" is NOT supported. On 596 about half of the large pieces already have an antiparallel nearest neighbour (area-weighted ~0.47), and several types are 100 % antiparallel (227 p3, p6; 295 p1). What differs from the double lattice is not the presence of rot180 pairs but the pairing regularity (the solver has 0.49 anti / 0.36 other on p8, the lattice has 1.00 and a common row direction). Whether the missing 7.8 density points come from pair regularity is not shown by this number.

## 1-3. Results, 596 large-only (solver reference = its measured large-only density 0.7924 at 300 s, 733.2 mm for k=2, i.e. 366.6 mm/kit; k > 2 reference is that rate extrapolated, NOT a measured solver layout)

All rows: layouts exactly valid by `kas validate` (min gap 1.002-1.003 mm after the chain; constructed 1.0004).

| k | constructed | after LP | after LP+SLP-rot | seam windows + LP | solver ref | seam-window result - ref | overhead vs asymptote 342.6 x k |
|---|---|---|---|---|---|---|---|
| 2 | 1449.1 | 1149.1 | 917.0 | 764.6 | 733.2 | +31 | +79 |
| 4 | 2056.1 | 2056.1 | 1848.5 | 1590.3 | 1466.4 | +124 | +220 |
| 8 | 3439.8 | 3230.7 | 3229.2 | 3032.2 | 2932.8 | +99 | +291 |
| 15 | 5849.2 | 5714.9 | 5711.4 | 5511.3 | 5499.0 | +12 | +372 |

(k=15 constructed raw density 0.7907 at 5511 mm vs solver 0.7924.) Procedure for the "seam windows" column: LP, then `kas recompress` single sparrow window of 800 mm centred on each seam (section overlap centres) and on both ragged ends, cycling, target = extent - 10 mm each step (k=2: tries up to 60 steps), kept while valid and fits, then LP. k=15 chain: windows from the LP layout (centres 2400, 4420, 5300, 400): 5715 -> 5594 (12 steps) -> 5561 (4 more) -> LP 5511. The seam at ~2400 (type 8 | type 1) failed on every pass; gains came from the 4420 seam and the two ends (individual attribution not measured).
Alternative order (windows on the raw constructed layout, before any LP, 20 mm steps, k=15): 5849 -> 5829 -> LP 5715, i.e. no better than LP alone.
Control (k=15, 3 windows of 800 mm centred on body regions 1300 / 3300 / 3700 starting from the LP layout, 10 mm steps): 0 mm gained, LP afterwards 5713 (-2 mm). So the body is locally optimal for the sparrow objective at this scale; the gain comes from the seam/end windows.
Stopping point: after the second LP the sparrow could not reload the layout (`init_ok=false`, the known limitation; 4 later rounds each lost 20 s per window and gained nothing), so the chain stopped at 5511 although the seam windows were still succeeding when LP broke the reload. Not converged.

### 227 large-only (ref: 786.3 mm for k=2 at 300 s, 393 mm/kit; asymptote 377.9 mm/kit)
| k | constructed | LP | LP+SLP-rot | seam windows + LP | solver ref | overhead vs asymptote |
|---|---|---|---|---|---|---|
| 2 | 1660.5 | 1378.2 | 1275.7 | 1167.5 | 786.3 | +412 |
| 13 | 5777.1 | 5777.1 | 5680.7 | 5367.3 | 5110 | +454 |

## K3: fraction of body pieces still in their lattice pose (596, k=15, body = centroid >= 400 mm from both ends; 108 of 120 pieces)
* LP only: rotation unchanged (<= 1 deg) 100 %; relative pose to nearest same-type neighbour preserved within 1 mm / 5 mm / 20 mm: 3.7 % / 30.6 % / 50 %; absolute position within 1 mm: 0 %. (LP shifts the pieces by the squeeze; the lattice is intact in orientation, loosely in position.)
* After seam windows + LP: rotation unchanged 27.8 %; relative pose within 1 / 5 / 20 mm: 0 / 3.7 / 12 %; absolute 0 %. The 800 mm windows (4 windows cover ~3200 of 5500 mm) re-rotate most pieces, so the double lattice does not survive the solver's local tools except in the pure LP step. (k=8: rotation unchanged 23 %, rigid 5 mm 1.9 %; k=2 is all seam: 0 %.) Caveat: the windows here are wide; a narrower window (200-300 mm) would probably spare the body, not tested.

## Verdict
* K1 (596, k=2 < 733 mm): FAILED, 764.6 mm (+31) after the full chain; LP+SLP-rot alone 917.
* K2 (596, k=15 < 5499 and overhead < ~500): overhead criterion MET (372 mm), length criterion NOT met: 5511.3 vs 5499 (+12 mm, 0.2 %), at an unconverged state and against an extrapolated solver reference. At best a tie with the solver; H (shorter than the solver) is not shown. Overhead shrank steadily with k (79, 220, 291, 372 mm total; the constructed overhead without tools was 710 mm at k=15).
* K3: lattice pose does not survive the seam windows (28 % rotation kept, ~4 % relative position within 5 mm).
* 227: fails at both k (+381 mm at k=2, +257 mm at k=13).
So: H is not confirmed. The seam tools recover 54 % of the 710 mm seam overhead at k=15 (5849 -> 5511), enough to reach the solver's rate but not to beat it; a gain would need roughly another 100-300 mm from the seams or a faster body pattern, neither demonstrated.

## If H were pursued (open, not claimed)
Smallest product change: a lattice-seeded block generator for the large types (M2 patterns, sections slid together) as an extra candidate plan for the existing DP + tail + compaction (LP, then sparrow windows at seams and ends only, then LP, with the `init_ok` reload issue handled by running windows before the final LP). Small pieces: M2 counted 3.5x the needed void area on 596 but the void is dominated by ragged ends/seams; how the small pieces fit is open and was not run.

## Not done
No 4-kit or 13-kit solver-reference runs (references extrapolated from k=2); no 296/441/232/295 instances; no narrower-window or iterated LP-sparrow rounds past the reload failure; no individual seam attribution; no separate control at k=2/4/8/227; no section-order search beyond M2's `block()` (2 seeds, 100-200 evaluations, which already includes whole-section rot180, mirrored ends and the order permutations incl. low-count type at either end); small pieces not placed; no timing of the chain beyond "minutes of 1 thread".
