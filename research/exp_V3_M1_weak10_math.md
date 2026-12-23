# V3-M1: how far can the 10 weakest dev instances be raised? A chain of mathematical arguments

Analysis only. No solver run, no build, one Python thread under `nice -n 19`. Script `experiments/analysis/weak10_math.py` (`OMP_NUM_THREADS=1 nice -n 19 .venv/bin/python experiments/analysis/weak10_math.py`, 6 s), table `results/dataset_analysis/weak10_math.csv` (aggregates per instance, no coordinates). Reuses `load`, `min_width`, the buffer radius of `experiments/analysis/upper_bounds.py` (R8, `research/exp_V3_R8_instance_upper_bounds.md`) and the D20 void definitions (`experiments/analysis/void_map.py`, `research/exp_V3_D20_void_map.md`). Layouts: `results/bench/int100_t300/bundle` (300 s). Snapshot 23 Dec.

Labels: **[PROVEN]** a valid bound; **[EST]** estimate, built from measurements, not a bound; **[MEAS]** measured on the current layout.

## 0. Bottom line

1. The only proven ceiling is the gap-aware area bound B1, mean u_rig = **0.956** against current **0.806**. It certifies nothing about the integer step: n+1 is allowed on all 10 instances, n+2 on all 10, n+3 on 5 or 6. The shape-aware tightenings I can actually prove (vertical-line argument, 750 mm cross-section test) add nothing on 8 of 10 instances and one kit on the other 2 only in the sense of a weaker bound (section 2). Pocket arguments are not provable (R8 section 3, same conclusion here).
2. Everything beyond that is an estimate, and the estimates are small. Point estimate **0.8255** (+1 kit on the 4 instances whose n+1 plan is within compaction reach, mean +1.9 pp). Optimistic engine-class estimate **0.8497** (+1 kit on 8 of 10, mean +4.4 pp). The mechanism-free "dev-50 top-10 density" reading gives 0.8426 and the literature-ceiling reading gives 0.8838. None of the readings gives 0.90 on average; only the speculative literature reading puts 4 of 10 at 0.902-0.906 (441, 621, 513, 847).
3. The loss is not one thing. Four instances (441, 596, 232, 438) lose mostly to wide voids (>= 40 mm channels), five (621, 021, 422, 513, 847) to 20-40 mm channels, and 227 to integer rounding of the length (a 297 mm free tail that cannot hold a 461 mm kit). Narrow slivers < 20 mm are NOT in excess on any instance but 422 (by 0.05 pp).

## 1. L1 - rigorous gap-aware area bound [PROVEN]

**Border rule** (validator `kas/crates/kas-core/src/validate.rs`, R8 section 1): pairwise distance >= 1 mm (threshold 1 - 1e-6), and the only border condition is that each piece's bounding box lies in [0,6000]x[0,1500] with 1e-6 slack. There is no clearance to the border; a piece may touch it.

**Claim.** n <= floor( |sheet (+) B(r)| / sum_i q_i |P_i (+) B(r)| ), with r = 0.5 - 5e-7 (|sheet (+) B(r)| = LW + 2r(L+W) + pi r^2 = 9,007,500.78 mm2).
**Proof.** Two pieces at distance >= 1 - 1e-6 have disjoint open discs of radius r around them, so the sets P (+) B(r) are pairwise disjoint; each lies in sheet (+) B(r). Sum the areas. QED. Pieces are polygons; the buffer uses 64 segments per quarter circle (area error < 1e-3 mm2 per piece).

| set | n now | u now | n_B1 | u_B1 | n_B1 (R8 csv) | room |
|---|---|---|---|---|---|---|
| 227 | 13 | 0.7922 | 16 | 0.9750 | 16 | +3 |
| 441 | 22 | 0.7971 | 27 | 0.9782 | 27 | +5 |
| 596 | 15 | 0.8005 | 18 | 0.9606 | 18 | +3 |
| 621 | 16 | 0.8030 | 19 | 0.9536 | 19 | +3 |
| 232 | 12 | 0.8060 | 14 | 0.9404 | 14 | +2 |
| 438 | 12 | 0.8087 | 14 | 0.9434 | 14 | +2 |
| 021 | 20 | 0.8101 | 24 | 0.9721 | 24 | +4 |
| 422 | 13 | 0.8122 | 15 | 0.9372 | 15 | +2 |
| 513 | 18 | 0.8145 | 21 | 0.9502 | 21 | +3 |
| 847 | 19 | 0.8163 | 22 | 0.9451 | 22 | +3 |

Sanity checks (all run): n <= n_B1 on 10/10; n_B1 equals the R8 csv value on 10/10; the polygon area of the layout equals n * A_kit to 1e-9 relative on 10/10, and n * A_kit / 9e6 equals the reported u in `progress.tsv` to 6 digits on 10/10; the 5 mm area profile used in L4 sums to the polygon area (ratio 1.000000).

## 2. L2 - shape-aware tightening: what is proven and what is not

(a) **Cross-section test [PROVEN, vacuous].** A piece with minimum width over all rotations w_min > 750 mm could never share a vertical line with another such piece. Here the largest w_min per instance is 167-249 mm (csv `minw_max`; global max in the dataset 249 mm = 0.166 W), so no piece forces an exclusive cross-section and the 1D knapsack over chords reduces to the area bound. The smallest w_min per instance is 5.6-18.4 mm (small pieces), so no "thick band" argument exists either.

(b) **Vertical-line gap argument [PROVEN, weaker than B1].** On every vertical line, chords of different pieces are separated by >= 1 mm, so sum of chords + (k(x) - 1) <= 1500. Integrating over x and using that the x-projection of a piece is >= its w_min (min over rotations): n * A_kit + max(0, n * sum_i q_i w_min,i - 6000) * 1 mm <= 9e6. With sum q w_min = 1,450-2,763 mm per kit, the extra term is 20-50 k mm2, about one third of the 100-120 k mm2 that B1 charges, so the bound is never stronger. Result n_proj = n_B1 on 8 of 10, and 22/23 against B1's 21/22 on 513/847. Taking the min changes nothing: n_rig = n_B1 on all 10.

(c) **Pockets [NOT PROVEN].** "No piece can enter a concavity whose mouth is narrower than the minimum width" is false in general (a corner or spike of another piece enters a narrower mouth), and a rotation-robust version excludes almost nothing (R8). The R8 heuristic H1 (unusable pocket area where no disc of radius w_min/2 fits) gives dead area of 12-30 mm2 per kit here (csv `dead_kit_H1`), and n_H1 = n_B1 on all 10. So even as an estimate it moves nothing: the concavities of these pieces are not unreachable, they are just not filled in the layout.

(d) **Border effects [NOT PROVEN].** Polygon edges may lie flush with the border, so no unavoidable loss can be proven.

**n_max^rig = n_B1 on all 10; u_rig = 0.9556 on average.** An additional reference that is *not a bound*: with pairwise non-overlapping buffered convex hulls n would be floor(Sr / sum q |hull (+) B|) = 14, 23, 15, 17, 13, 12, 21, 12, 19, 20 (instances in table order). Our layouts are above it on 1 of 10 (422: 13 vs 12), tie on 2 (596, 438) and below on 7, so the engine's hull interlocking is modest; hull overlap is legal, so this is only a "no interlocking" yardstick.

## 3. L3 - required density per target [EST-free arithmetic]

Formulas: u_target(k) = (n+k) A_kit / 9e6; gap-inflated density = (n+k) A_buf / Sr; mean length per kit needed = 6000/(n+k); reduction relative to the layout's used length per kit X/n: 1 - (6000/(n+k)) / (X/n). X is the max x of the placed pieces (the free tail is counted as removable only if the kit arrangement is rescaled, as in doc 24).

| set | X/n (mm) | u(n+1) | gap dens. (n+1) | len/kit cut n+1 | u(n+2) | len/kit cut n+2 | len/kit cut n+3 |
|---|---|---|---|---|---|---|---|
| 227 | 438.7 | 0.853 | 0.866 | 2.3 % | 0.914 | 8.8 % | 14.5 % |
| 441 | 271.4 | 0.833 | 0.844 | 3.9 % | 0.870 | 7.9 % | 11.6 % |
| 596 | 400.0 | 0.854 | 0.864 | 6.2 % | 0.907 | 11.8 % | 16.7 % |
| 621 | 364.2 | 0.853 | 0.865 | 3.1 % | 0.903 | 8.5 % | 13.3 % |
| 232 | 496.1 | 0.873 | 0.884 | 7.0 % | 0.940 | 13.6 % | - (> B1) |
| 438 | 499.7 | 0.876 | 0.889 | 7.6 % | 0.943 | 14.2 % | - |
| 021 | 297.7 | 0.851 | 0.864 | 4.0 % | 0.891 | 8.4 % | 12.4 % |
| 422 | 455.4 | 0.875 | 0.891 | 5.9 % | 0.937 | 12.2 % | - |
| 513 | 330.8 | 0.860 | 0.869 | 4.5 % | 0.905 | 9.3 % | 13.6 % |
| 847 | 311.6 | 0.859 | 0.873 | 3.7 % | 0.902 | 8.3 % | 12.5 % |

Note that the "cut" for n+1 includes the free tail already present (227: 297 mm, 4.95 pp of the sheet), which is why 227 shows only 2.3 % although it needs a whole new kit's worth of length: the number measures the cut relative to the current layout, not the density jump. The raw density jump for n+1 is u(n+1) - u(n) = A_kit / 9e6 = 3.6-6.8 pp (227 6.1, 441 3.6, 596 5.3, 621 5.0, 232 6.7, 438 6.7, 021 4.1, 422 6.2, 513 4.5, 847 4.3).

## 4. L4 - empirical achievability envelope [MEAS]

**(i) Sliding windows** (full sheet height 1500, 5 mm bins, windows entirely inside [0, X]; window = one kit length 6000/n, and 1000 mm; density = covered area / window area):

| set | kit-length window max / med / min | 1000 mm max / P90 / med / min | density of used rect |
|---|---|---|---|
| 227 | 0.841 / 0.834 / 0.818 | 0.838 / 0.837 / 0.835 / 0.824 | 0.833 |
| 441 | 0.828 / 0.805 / 0.768 | 0.810 / 0.806 / 0.800 / 0.791 | 0.801 |
| 596 | 0.839 / 0.799 / 0.746 | 0.812 / 0.810 / 0.802 / 0.771 | 0.801 |
| 621 | 0.861 / 0.824 / 0.788 | 0.840 / 0.837 / 0.825 / 0.811 | 0.827 |
| 232 | 0.832 / 0.814 / 0.788 | 0.820 / 0.818 / 0.814 / 0.804 | 0.812 |
| 438 | 0.846 / 0.808 / 0.799 | 0.829 / 0.814 / 0.808 / 0.806 | 0.809 |
| 021 | 0.841 / 0.816 / 0.774 | 0.824 / 0.822 / 0.816 / 0.808 | 0.816 |
| 422 | 0.840 / 0.822 / 0.808 | 0.832 / 0.829 / 0.824 / 0.814 | 0.823 |
| 513 | 0.823 / 0.822 / 0.812 | 0.822 / 0.822 / 0.822 / 0.816 | 0.821 |
| 847 | 0.858 / 0.831 / 0.787 | 0.839 / 0.835 / 0.827 / 0.811 | 0.827 |

Reading: the layouts are nearly homogeneous. The best 1000 mm window is only 0.2-1.4 pp above the layout mean (mean 0.8 pp); the best single-kit-length window is 0.2-3.4 pp above. So the engine's densest local region on this piece mix is ~0.81-0.86, and the two ends are not the problem (below). The best window anywhere implies, after the end allowance, floor(rho S / A) = n on all 10: the layouts themselves contain no region dense enough to support n+1 if replicated.

**(ii) Ends and borders.** First/last 150 mm vs middle: ends lose 0.00-0.17 pp of the used rectangle (mean 0.06) - negligible. Border bands (D20 definition, outer 150 mm at the 300-1200 mm bulk density): excess 0.27-2.09 pp of the used rectangle (227 2.09, 621 1.40, 422 1.32, 847 1.24; others 0.3-0.9); density within 75 mm of the long borders is 0.68-0.85 vs 0.80-0.86 bulk. The tail beyond X: 227 4.95 pp of the sheet, 621 2.89, 847 1.34, 422 1.33, 232 0.79, 513 0.76, 021 0.75, 441 0.48, 438 0.07, 596 0.005.

**(iii) Pair/periodic densities** (not recomputed per instance; cited): R6 section 6 median hull efficiency of the best pair of large types 0.862 (below a single large piece's 0.886), D6 infinite-plane double lattice 0.924 which falls to 0.48-0.61 when cut into the 1500 mm strip (D8-E1), D3/D3b periodic repetition saturates at period/width ~1.00. Hence nothing above ~0.86 is evidenced locally for a strip.

**(iv) Literature ceiling.** Garment-like sets with a free strip end: 0.86-0.92 at zero gap (R8/D4 calibration, Sparrow garment densities 0.78-0.92); mandatory gap penalty measured 1.3 pp (D20), so about 0.847-0.907 with the gap. I use 0.907 as the speculative upper figure.

**Estimators used (all [EST]; formulas):**
- local: n_local = floor((best 1000 mm window - ends excess) * S / A_kit) -> n on all 10 (no gain).
- point: n+1 iff the logged excess of the n+1 plan E < 30 mm, else n. Reasoning: seeds, 300 -> 600 s and best-of-3 are measured to move util by +0.2-0.55 pp (P0), i.e. 0.3-0.7 % of the length, the order of E for these 4 instances (0.03-0.46 % of plan).
- optimistic (same engine class + rot8/S3 + time): n+1 iff E/(6000+E) <= 2.5 %. 2.5 % is the sum of measured width effects: rot8/S3 -1.2 to -1.3 % (D17/D22), 600 s vs 100 s ~0.7 %, best-of-3 ~0.4 %. These effects overlap and were measured on other instances, so it is optimistic by construction.
- top10: n at u = 0.8701, the mean u of the dev-50 top ten (doc 26). Different piece mixes; shown as a reference, not as a prediction.
- lit: n at u = 0.907, speculative (needs a different algorithm family, see 0).

## 5. L5 - integer conversion

E = smallest logged excess (mm) of the best n+1 plan (compact n+1 result, recompress LP, or phase B, parsed from the `.log`; matches the doc-26 table on 10/10). Fraction to remove = E/(6000+E). n+2 by scaling: required excess = (6000+E)(n+2)/(n+1) - 6000, valid only if the n+1 plan's kit length is held fixed.

| set | n | E (mm) [source] | % of plan | class | n+2 scaled: mm / % |
|---|---|---|---|---|---|
| 227 | 13 | 27.9 [compact] | 0.46 | n+1 within compaction reach (< 30 mm) | 458 / 7.1 |
| 441 | 22 | 192.2 [phase B] | 3.10 | n+1 needs a structural change (> 150 mm) | 461 / 7.1 |
| 596 | 15 | 302.3 [phase B] | 4.80 | n+1 needs a structural change | 696 / 10.4 |
| 621 | 16 | 24.8 [LP] | 0.41 | n+1 within compaction reach | 379 / 5.9 |
| 232 | 12 | 138.5 [phase B] | 2.26 | n+1 needs denser blocks (30-150 mm) | 611 / 9.2 |
| 438 | 12 | 141.0 [phase B] | 2.30 | n+1 needs denser blocks | 613 / 9.3 |
| 021 | 20 | 6.1 [LP] | 0.10 | n+1 within compaction reach | 292 / 4.6 |
| 422 | 13 | 141.1 [phase B] | 2.30 | n+1 needs denser blocks | 580 / 8.8 |
| 513 | 18 | 132.3 [phase B] | 2.16 | n+1 needs denser blocks | 455 / 7.0 |
| 847 | 19 | 1.8 [LP] | 0.03 | n+1 within compaction reach | 302 / 4.8 |

No instance is classed "impossible by L1/L2": n+1 <= n_rig everywhere. Counts: 4 within compaction reach, 4 need denser blocks, 2 need a structural change. n+2 needs 4.6-10.4 % and is outside every measured effect size. Caveats: phase-B excess values are early estimates ("not an optimum", doc 26); 227's log shows a failed plan load, so its 27.9 mm may be pessimistic or optimistic; 621, 021, 847 recorded "result does not fit / was rejected" at 24.8, 6.1, 1.8 mm.

## 6. L6 - verdict per instance and aggregate

Loss components, pp of the used rectangle (D20 definitions, void split by morphological opening of the void: channels < 20 mm, 20-40 mm, >= 40 mm; the top-10 dev-50 reference from D20 is narrow 8.9, 20-40 4.3, wide 0.9, border 0.20, ends 0.03). "Dominant" = largest excess over that reference, converted to pp of the sheet (`dominant_excess` in the csv). Integer rounding = the free tail.

| set | void (rect) | narrow < 20 | 20-40 | >= 40 | border excess | ends | tail (sheet) | dominant excess (pp of sheet) |
|---|---|---|---|---|---|---|---|---|
| 227 | 16.7 | 7.7 | 6.1 | 2.8 | 2.09 | 0.03 | 4.95 | tail / integer rounding (+4.9), then border (+1.8), wide (+1.8) |
| 441 | 19.9 | 6.8 | 7.8 | 5.3 | 0.33 | 0.11 | 0.48 | wide voids (+4.4), 20-40 (+3.5) |
| 596 | 19.9 | 4.4 | 9.2 | 6.4 | 0.27 | 0.11 | 0.00 | wide voids (+5.5), 20-40 (+4.9) |
| 621 | 17.3 | 5.9 | 7.8 | 3.6 | 1.40 | 0.00 | 2.89 | 20-40 channels (+3.4), tail (+2.8), wide (+2.7) |
| 232 | 18.8 | 5.6 | 7.3 | 5.9 | 0.69 | 0.17 | 0.79 | wide voids (+4.9), 20-40 (+3.0) |
| 438 | 19.1 | 6.7 | 5.7 | 6.7 | 0.77 | 0.08 | 0.07 | wide voids (+5.8), 20-40 (+1.4) |
| 021 | 18.4 | 8.2 | 8.2 | 2.0 | 0.66 | 0.02 | 0.75 | 20-40 channels (+3.9), wide (+1.1) |
| 422 | 17.7 | 9.0 | 7.0 | 1.8 | 1.32 | 0.06 | 1.33 | 20-40 channels (+2.6), tail (+1.2), border (+1.1) |
| 513 | 17.9 | 4.5 | 10.8 | 2.7 | 0.89 | 0.00 | 0.76 | 20-40 channels (+6.4) |
| 847 | 17.3 | 7.9 | 8.3 | 1.1 | 1.24 | 0.03 | 1.34 | 20-40 channels (+3.9), tail (+1.3), border (+1.0) |

Mean void 18.5 pp of the used rectangle; mandatory 1 mm gap 0.9-1.6 pp of it (csv `gap_loss_pp_rect`, overlaps the narrow group).

Verdict table. u_rig = B1 [PROVEN]. The u_est columns are [EST] and are not bounds.

| set | n / u now | E for n+1 | class | n_B1 | n_rig | u_rig | point n / u | optimistic n / u | top-10-density n / u | literature n / u | dominant loss |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 227 | 13 / 0.792 | 27.9 mm | compaction | 16 | 16 | 0.975 | 14 / 0.853 | 14 / 0.853 | 14 / 0.853 | 14 / 0.853 | integer rounding (tail 297 mm) |
| 441 | 22 / 0.797 | 192.2 | structural | 27 | 27 | 0.978 | 22 / 0.797 | 22 / 0.797 | 24 / 0.870 | 25 / 0.906 | wide voids |
| 596 | 15 / 0.800 | 302.3 | structural | 18 | 18 | 0.961 | 15 / 0.800 | 15 / 0.800 | 16 / 0.854 | 16 / 0.854 | wide voids |
| 621 | 16 / 0.803 | 24.8 | compaction | 19 | 19 | 0.954 | 17 / 0.853 | 17 / 0.853 | 17 / 0.853 | 18 / 0.903 | 20-40 mm channels + tail |
| 232 | 12 / 0.806 | 138.5 | denser blocks | 14 | 14 | 0.940 | 12 / 0.806 | 13 / 0.873 | 12 / 0.806 | 13 / 0.873 | wide voids |
| 438 | 12 / 0.809 | 141.0 | denser blocks | 14 | 14 | 0.943 | 12 / 0.809 | 13 / 0.876 | 12 / 0.809 | 13 / 0.876 | wide voids |
| 021 | 20 / 0.810 | 6.1 | compaction | 24 | 24 | 0.972 | 21 / 0.851 | 21 / 0.851 | 21 / 0.851 | 22 / 0.891 | 20-40 mm channels |
| 422 | 13 / 0.812 | 141.1 | denser blocks | 15 | 15 | 0.937 | 13 / 0.812 | 14 / 0.875 | 13 / 0.812 | 14 / 0.875 | 20-40 mm channels |
| 513 | 18 / 0.814 | 132.3 | denser blocks | 21 | 21 | 0.950 | 18 / 0.814 | 19 / 0.860 | 19 / 0.860 | 20 / 0.905 | 20-40 mm channels |
| 847 | 19 / 0.816 | 1.8 | compaction | 22 | 22 | 0.945 | 20 / 0.859 | 20 / 0.859 | 20 / 0.859 | 21 / 0.902 | 20-40 mm channels |

**Aggregate over the 10 (mean u):**

| quantity | mean u | gain over current |
|---|---|---|
| current (300 s) | 0.8061 | - |
| every "within compaction reach" instance gains one kit (= point estimate; 227, 621, 021, 847) | 0.8255 | +1.9 pp |
| optimistic estimate (adds 232, 438, 422, 513 at E/(6000+E) <= 2.5 %) | 0.8497 | +4.4 pp |
| dev-50 top-10 density reading (floor(0.8701 S / A)) | 0.8426 | +3.7 pp |
| literature-ceiling reading (0.907, speculative) | 0.8838 | +7.8 pp |
| u_rig (proven ceiling, B1) | 0.9556 | +14.9 pp |

For scale, a +1.9 pp mean on these 10 equals about +0.4 pp on dev-50 (10 of 50 files), and the optimistic +4.4 pp equals about +0.9 pp on dev-50. The gap from 0.838 to 0.90 on dev-50 cannot come from these 10 alone.

**Plain-language conclusion.** What is proven is only that no n here is blocked by area: each instance could in principle hold 2-5 more kits, so the mathematical ceiling says nothing about 0.90. What the measurements say is that these 10 layouts are uniformly ~0.80-0.83 dense with no dense region to copy, the two ends and border bands cost less than 2 pp, and the loss is in 20-40 mm channels and (on four instances) in wide voids >= 40 mm that the engine leaves open. Four instances (227, 621, 021, 847) are within 0.03-0.46 % of an extra kit: seeds, time or a better compaction can plausibly add it (mechanism: LP/contact compaction, avoid early exit on 227). Four (232, 438, 422, 513) need 2.2-2.3 % shorter blocks: reachable only if rot8/S3 style orientation restriction plus extra time stack (mechanism: denser blocks). Two (441, 596) need 3.1 % and 4.8 %: they carry the largest wide-void excess (5.3 and 6.4 pp vs 0.9 reference), so they need a structural change that refills holes or replaces the cluster around them (mechanism: structural moves, D22 E4 selective, mixed-library DP). A second kit on any of the 10 (n+2) needs 4.6-10.4 % and has no support in any measured effect.

## 7. Three falsifiable predictions on these 10 instances

1. **Seeds/time/compaction only.** With two extra seeds or 600 s at 300 s settings (no algorithm change), at least 3 of the 4 instances 227, 621, 021, 847 gain n+1, and none of the other 6 does (they need >= 2.2 % shorter plans, 4-8x larger than the seed/time effect of 0.3-0.7 % measured in P0). Falsified if one of the six gains a kit from seeds alone, or if two of the four fail.
2. **Block narrowing.** 232, 438, 422 and 513 gain a kit iff the arrangement's block width per kit falls by at least 2.2-2.3 % (equivalent to E <= 141 mm), for instance via rot8/S3 plus time; 441 needs >= 3.1 % and 596 >= 4.8 %. Prediction: a method that gives a median -1.3 % width (S3) gains none of these six alone, and one that gives -2.5 % gains the four but neither 441 nor 596. Falsified if S3 alone (no extra time) adds a kit on any of 232/438/422/513, or if a -2.5 % method fails to give n+1 on two or more of the four.
3. **Wide-void refill.** For 441 and 596 the gain from n to n+1 needs density in the used rectangle to rise by +2.6 pp and +4.0 pp (length cut 3.1 %, 4.8 %); if that comes from wide voids, their >= 40 mm void area must fall from 5.3 and 6.4 pp of the used rectangle to about 2.7 and 2.4 pp (top-10 reference 0.9). Prediction: any run that gives 441 or 596 a kit shows its wide-void share (D20 measure, same script) below those values; a run that reduces wide voids by less than half without a new kit confirms that the other loss groups (20-40 mm, 227-style tail) were not the binding ones. Falsified if 441 or 596 gains a kit with the wide-void share still above 4 pp.

## 8. What could not be proven or computed

- No proof that any of the n+1 / n+2 packings is impossible; B1 is the tightest valid bound I can justify, shape-aware refinements (cross-section, projection) are vacuous or weaker, pockets and borders are not provable.
- The point and optimistic estimates use the logged excess E, which for 6 instances is a phase-B early estimate, and the 2.5 % optimistic threshold stacks effects measured on other instances with overlapping effects. They are scenarios, not forecasts.
- Local window densities are for this solver's layouts; they are not an upper envelope of what the piece mix can do (R6: no per-instance best pair density was recomputed; only the cited medians).
- "Dominant loss" ranks excess over the dev-50 top-10 reference (different instances), uses a D20 void-opening split (a 40 mm channel too short for any piece still counts as usable void), and was not validated by an insertion experiment.
- Not computed: seam windows, per-instance pair/lattice density, concavity (hull minus piece) share, any n+2 argument beyond scaling.
