# V4: feasibility of heterogeneous / interlocking blocks (offline, numbers only)

Script: `experiments/analysis/hetero_blocks.py` (modes `q1`, `lib`, `summary`, `stats`, `res`, `recover`). Outputs: `results/dataset_analysis/hetero_blocks.csv` (per set, merged), `hetero_blocks_q1.csv`, `hetero_blocks_lib.csv`, `hetero_blocks_pairs.csv`, `hetero_blocks_selfcheck.csv` (aggregates only, no coordinates). Single thread, `nice -n 19`, no solver run (total runtime about 10 min of one core, finished well before 23:50). Layouts: `results/bench/int100_t300/bundle` (62 sets, 50 of them dev-50). Units: pp = percentage points of the 6000 x 1500 sheet; 1 pp = 60 mm of sheet length.

## 0. Verdict in one paragraph

Mixing block types that the solver can already produce does not help: over 1725 block pairs (58 sets) the best mixed periodic arrangement beats the best homogeneous one by at most 0.96 mm per kit (1 pair above 0.5 mm, none above 1 mm), median -8 mm. The void that a seam-only change could touch is about 2.2 pp (medium+wide), 19 % of the medium+wide void; 70 % (8.2 pp) is inside block copies and is the same hole repeated in every copy (95 % persistence on cleanly recovered layouts). A hard ceiling (remove the whole seam void) would close n+1 on 23 of 50 dev-50 sets (+2.0 pp), but that is unattainable; with a pre-registered "seams reach the sample's 25th-percentile quality" benchmark the ceiling is 13 of 50 (+1.2 pp), and empirically measured hetero gain closes 0 sets. Decision: NOT feasible as "more / mixed block types"; at most feasible for a 5-set subgroup that needs under 1 mm per kit, worth <= +0.3 pp on dev-50 and with a low prior. Details and the one confirm experiment in section 5.

## 1. Method

* Pose recovery: every placed polygon is mapped to its instance polygon by a Kabsch fit (max residual 7e-11 mm), giving piece type, angle (deg) and centroid.
* Block-copy recovery (`recover`): copies are sets of pieces related by an x-translation or a 180-degree point rotation. Seed = the first m unassigned pieces by centroid x (m scanned from 1 kit to 4 kits + 6); all other copies are found by anchoring the rarest piece type and matching every seed piece in a KD-tree (centroid distance <= tol, angle <= tol, >= 80-85 % of the seed matched); best m by number of pieces covered by >= 2 copies. Remaining pieces = tail unit. A tolerance ladder (1.5 mm/0.6 deg, 4/1.5, 8/3, 15/6) is used because the layouts produced by whole-sheet compaction ("squeeze", 25 `squeeze committed` in the logs; 25 layouts needed tolerance above 1.5 mm) are no longer exact translates.
* Validation: composition check = every non-tail copy contains exactly k x kit composition (k = pieces/pieces-per-kit). Exact level (tol 1.5 mm): 0 bad of 463 copies. Examples: set 227 -> 13 copies of a k=1 block (11 rotated 180 relative to the seed), 299 pieces, 0 bad; 596 -> 7 copies of k=2 plus a k=1 tail; 021 -> 10 copies of k=2. Recovery failed or was partial (coverage < 0.95 of pieces in repeated copies) on 20 of 62 layouts; for blurred layouts (levels 1-3, 25 sets) the composition check fails on 8/25, 16/37, 78/115 copies, so zone splits of those 25 are approximate. The DP block width/period reproduces the actual layout: predicted extent of a unit from the profile model minus actual extent has median -0.06 mm (72 % of 338 units within 3 mm; p10 -36 mm for partial or blurred units).
* Void: exactly as `loss_decomposition.py` (void = sheet up to x_max minus 0.5 mm-buffered pieces; medium+wide = opening with a 10 mm disc, wide = 40 mm). Reproduces `loss_decomposition.csv` (227: 11.99, 021: 14.25, 596: 17.48 pp). Zones are assigned on a 1 mm raster (void pixels are rescaled so zone areas sum to the exact area): for each void pixel the nearest piece pixel to the left and to the right in the same row is found; owners = block copies. Left or right none = end; owners differ = seam; same owner = interior (of a tail unit = "tail unit", unclassified). Margin variant: interior pixels within 20 mm of their own copy's left/right envelope count as seam. Resolution check at 0.5 mm: zone shares move by <= 0.035 pp (e.g. 227 seam 3.43 vs 3.46); raster area vs exact area: mean 1.4 %, max 4.3 % (before rescaling).
* Q3 profiles: rows every 0.5 mm; right profile of the 1 mm-buffered union of the block, left profile of the block; tightest x-translation s(A,B) = max over rows of (R_A - L_B); sequence arithmetic on cycles over {A, rotA, B, rotB} (all simple cycles of length <= 4, per-kit pitch = sum s / sum k). Sampling error: features thinner than 0.5 mm in y can be missed (<= ~0.5 mm in s). No y shift, no flip, no interpenetration.
* Library (Q3): all non-sparrow layouts of the same 62 sets under `results/bench/**/set_<id>*.json` including raw n+1 plan dumps: 644 layouts, 474 recovered, 170 rejected (coverage < 0.8 or composition mismatch). 5.5 distinct blocks per set on average (58 sets with >= 2).
* Q4 inputs: `kas` logs in the bundle: raw excess of n+1 plans (`compact n=N+1 excess a -> b`, `skip ... excess~a`, `recompress ... excess~a`, `phase B ... next plan excess=a`), compaction results b.

## 2. Q1 - where the void is (medium+wide void, pp of sheet; dev-50 total 11.5 pp vs 9.8 + 1.8 = 11.6 in the known decomposition)

| group (sets) | total | (a) interior of copies | (b) seam strict | (b) seam + 20 mm margin | (c) sheet ends | unclassified (tail unit) | wide only: total / interior / seam |
|---|---|---|---|---|---|---|---|
| all (62) | 11.61 | 8.17 | 2.18 | 2.27 | 0.20 | 1.06 | 1.84 / 1.27 / 0.31 |
| dev-50 (50) | 11.52 | 7.88 | 2.13 | 2.22 | 0.20 | 1.32 | 1.77 / 1.14 / 0.30 |
| weak 10 | 14.72 | 10.65 | 3.04 | 3.15 | 0.23 | 0.80 | 3.49 / 2.33 / 0.82 |
| strong 5 (101, 070, 648, 173, 295) | 6.13 | 4.73 | 1.11 | 1.17 | 0.07 | 0.22 | 0.16 / 0.06 / 0.09 |
| cleanly recovered only (30, tol 1.5 mm, 0/463 bad copies) | 12.23 | 9.09 | 2.94 | 3.09 | 0.20 | 0.00 | 1.81 / 1.42 / 0.38 |

* Seams are 19 % (clean subset 24 %) of the medium+wide void; interior 70 % (74 %). The reviewer's "seams about 2.5 %" is consistent (2.2-3.1 pp, medium+wide only; narrow void and the 1 mm band at seams are not included and cannot be removed by pairing).
* Void between copies of different block types (cross-unit seams, the only place where heterogeneity exists today) is 0.30 pp (all), 0.33 (dev-50): heterogeneous seams already exist and are a small part of the total.
* The weak sets have all of their excess in the interior (10.7 vs 4.7 pp for strong), not in seams (3.0 vs 1.1): seam-only changes cannot explain the weak/strong gap (weak minus strong: interior +5.9 pp, seam +1.9 pp).
* Caveat: 9 of 10 weak sets are exact recoveries (438 is blurred, coverage 0.52); 4 of the 5 strong sets are blurred squeeze layouts (their seam value already contains what compaction recovered).

## 3. Q2 - repetition

Persistence = share of interior medium+wide void pixels (aligned by the copy transform, tolerance 2 px) that are void in >= 80 % of the copies of the same block type; pair overlap = share of copy j's interior void lying within 2 px of copy 0's.

| group | persistence | pair overlap with copy 0 |
|---|---|---|
| cleanly recovered (30) | 0.95 | 1.00 |
| weak 10 | 0.95 | 1.00 |
| all with >= 3 copies (55 sets) | 0.87 | 0.95 |
| strong 5 (blurred) | 0.83 | 0.90 |

So about 95 % of the 8-9 pp interior void is one hole pattern stamped once per copy (about 14 copies on clean layouts): a second, different block type changes it only if that block itself has a lower internal void, which is the block-design problem the solver already searched (1200 s equals 300 s). It is untouched by seam pairing.

## 4. Q3 - diversity and complementarity

* Blocks: 644 layouts, 474 recovered, 5.5 distinct blocks per set; 1725 pairs (955 of different k, 770 of the same k).
* Gain G(A,B) = min(best homogeneous per-kit period of A-family, of B-family) - best mixed periodic cycle containing both (mm per kit, rotations allowed, vertical shift 0). Positive means the mix wins.

| statistic | value |
|---|---|
| max G | 0.96 mm/kit (set 278, k=3 with k=2; widths 1030 vs 689 mm) |
| 99th / 90th percentile / median / min | -0.00 / -0.21 / -8.0 / -125.8 |
| pairs with G > 0.01 / 0.5 / 1 / 2 / 5 mm | 9 (0.5 %) / 1 / 0 / 0 / 0 |
| same-k pairs, max G | 0.40 |
| different-k pairs, max G | 0.96 |
| mean per-kit period, best homogeneous / best mixed | 356.2 / 371.6 mm |

The best mixed cycle is almost always the best homogeneous cycle or worse; the width difference between A and B is already accounted for because the comparison is per kit over the whole cycle. Answer to "is there a set where A|B beats both A|A and B|B by more than the width cost": no (max 0.96 mm per kit, 0.1 % of pairs above 0.5 mm). The DP already combines k1/k2/k3/k4 and rot180 with exactly this interlock rule, so existing mixtures are covered. Limitation: the library contains blocks the same solver produced (different seeds/configs); complementary blocks designed for each other are not in it (see section 6).

## 5. Q4 - upper bound, Q5 decision

Bound. With n kits, S = copies - 1 seams (mean 9.8, clean subset 13.6) and heterogeneous gain g_i >= 0 mm at seam i, the length saved is dL <= sum_i g_i <= A_seam / 1500, where A_seam is the seam medium+wide void area (mean 2.2 pp x 60 = 130 mm, median 107 mm, 14.5 mm per seam). An extra kit is possible only if dL >= r, the residual excess of the best n+1 plan after the existing compaction. Gain in util if closed = util/n (about 3.5 pp for that set).

Residual r (logs): only 19 of 62 sets have a compacted n+1 plan; r = b: quantiles over those 19 = 7.8 / 13.2 / 26.1 / 49.7 / 89.8 / 95.6 mm (min, p10, p25, p50, p75, p90). For the other sets the best raw n+1 plan is >= 100 mm in excess (raw median 158.6 mm; 43 sets have no plan within 100 mm); r for them is estimated as raw - 65 mm (65 = max compaction gain observed), an optimistic floor.

Interpenetrating blocks / what compaction already recovers: at the final n, whole-sheet compaction closed raw excess on 31 sets (gain median 31.9, max 75 mm, = 22 % of the seam void length). On n+1 plans compaction removes on average 34 % (36 % dev-50) of the raw excess per call (max gain per set median 27.5 mm; 12 of 175 calls hit TIMEOUT, 32 of 693 skips were time-cap). So the interpenetration stage is already working at a gain of 22-34 mm out of 107-130 mm of seam void; the mix residual r is what is left after it and is what the table below uses, so the part compaction harvests is not double counted (assumption: seam void of the final n layout is representative for the n+1 plan; for squeezed final layouts this already excludes what compaction recovered, which makes the ceiling slightly optimistic for them).

Closure of n+1 (dev-50 = 50 sets):

| assumption on what the hetero change captures | sets closed (dev-50) | dev-50 util gain |
|---|---|---|
| measured hetero gain of the 1725 library pairs (gain/kit x n; mean 1.0 mm, max 18.2 mm per sheet) | 0 | 0 |
| any source saving 2 / 5 mm | 0 / 0 | 0 |
| any source saving 10 / 20 / 40 mm | 2 / 3 / 8 | +0.16 / +0.25 / +0.64 pp |
| 10 % / 20 % / 50 % of seam void | 4 / 9 / 18 | +0.29 / +0.72 / +1.53 pp |
| benchmark: each set reaches the sample q25 per-seam void (8.0 mm per seam; capturable 55 mm per set) | 13 | +1.20 pp |
| 100 % of seam void (impossible: also removes rigid-piece gaps) | 23 | +2.05 pp |

Counting only the 19 sets that have real compaction data, 100 % / 50 % / 20 % of seam void closes 15 / 11 / 8 of them; the required capture phi = r / seam void has quartiles 0.11 / 0.36 / 0.73 (min 0.05, max 1.4). Closed sets from raw-minus-65 estimates (43 sets) are optimistic.

Per-kit need: for the compacted sets r/n in mm per kit is 0.37 (705), 0.48 (021), 0.59 (196), 0.74 (847), 0.81 (000), then 1.16 and up; five sets need <= 1 mm/kit, 10 need <= 2. The best library gain is 0.96 (set 278, not one of these) and in these five sets the best pair gain is -0.10, -1.09, +0.23, -0.18, -0.74 mm/kit: all below the need.

Decision (Q5).
* Mixing / "more block types" from the existing builder: not feasible. Evidence: max 0.96 mm per kit over 1725 pairs, 0 closures, median pair is 8 mm per kit worse.
* Complementary design (blocks designed to interlock) can only act on 2.2 pp of seam void; even the optimistic benchmark gives +1.2 pp (13 of 50 sets), with measured capture so far at 0.8 % of the seam void (1.0 of 128 mm), the credible range is +0.0 to +0.3 pp.
* Feasible only for subgroup S = {705, 021, 196, 847, 000} (r/n <= 1 mm/kit; 4 of 5 in dev-50): at most +0.29 pp dev-50 mean if all five closed, +3.5 pp on each such set.
* Cheapest confirm experiment (no whole-sheet solve): for these five sets, run only the block builder (`KAS_DUMP_PLAN`-style dump of k=1/2 blocks) with about 20 seeds each (seconds per block), put the blocks through `hetero_blocks.py lib` unchanged. Pre-registered success: for at least 2 of the 5 sets some pair has mixed-cycle gain G >= r/n of that set (0.37, 0.48, 0.59, 0.74, 0.81 mm per kit), and the claim is checked with the self-consistency check (predicted vs actual extent within 3 mm). If not met, stop the direction. My prior for success is low (< 10 %): existing pairs for 021/705/847/000 are at -0.1 to -1.1.
* Otherwise nothing to run: do not spend 1000-file runs on this direction. The remaining lever by this analysis is the interior void (70 %, repeated), i.e. block design, not block pairing.

## 6. Limitations and what I could not determine

* Block composition (dp mix) is not in the bundle logs; copies are recovered from poses. 25 compaction-blurred layouts (including 4 of 5 strong sets) have approximate zone splits (composition check fails on 102 of 640 copies overall; only the 30 sets with 0 bad copies are fully validated). The 20 unrecovered/partial layouts put 1.06 pp into the "unclassified" column.
* Seam is defined row-wise (horizontal neighbour owners) and covers medium+wide void only; narrow void at seams and diagonal contacts are not counted.
* Library gains compare only blocks the same solver generated, with arbitrary cut of the fundamental domain at seams (centroid-based); self-consistency (A|A periodic prediction vs actual) is within 3 mm for 72 % of units, so absolute gains below about 1 mm are within noise. A truly complementary pair, designed rather than sampled, is not testable offline here.
* Q4 residuals for 43 sets rely on raw minus 65 mm; raw n+1 plans in 43 sets were not within 100 mm so the capture needed there is large. Counts use mixed raw sources (compact calls, skips, recompress, phase B).
* No timed runs; no claim about wall-clock behaviour of a hetero DP; k = 3/4 results are those present in the stored layouts.
