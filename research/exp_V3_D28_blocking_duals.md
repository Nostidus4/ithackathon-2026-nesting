# V3-D28: small-piece blocking test (interim, numbers only)

Method: final 300 s layouts (int100_t300 bundle) -> LP compaction (translation LP, clarabel; `kas lpx` in worktree v3-d28, branch algo/v3-d28-lp-duals, uncommitted) = L0. Remove a group, LP-compact again -> L1; G_potential = L0 - L1. Small type = quantity x area < 8 % of kit area per type. LP only (no SLP-rot) for all G numbers. Control = random pieces of equal total area (5 draws; overshoot of area up to ~+0.5 percentage points on slices), drawn from all pieces ("All") or from large pieces only ("Large"). LP caveat: the stock LP stalls because clarabel returns x = -2e-9 for wall pieces and the exact check rejects it (on 227: 5658.28 stalled vs 5656.81 converged); all numbers use `wall_margin = 2e-6`. LP iteration cap (60 x trust 5 mm) is handled by continuing the LP until it stops on its own (021, 232); 227 all-small was verified converged (+0.9 mm on a re-run).

## Small share and L0
| set | pieces | small pieces | small types | small share of kit | L0 (mm) |
|---|---|---|---|---|---|
| 227 | 299 | 130 | 5/10 | 11.6 % | 5656.8 |
| 021 | 500 | 340 | 7/11 | 23.9 % | 5888.8 |
| 232 | 324 | 252 | 13/16 | 42.1 % | 5889.7 |
| 847 | not run yet | | | | |

## (1) G_potential, real small pieces vs equal-area random controls (mm)
| set | group | area share | G small | G random All (mean, min-max) | G random Large (mean, min-max) |
|---|---|---|---|---|---|
| 227 | all small | 11.65 % | 278.8 (4.9 % of L0) | 120.4 (100.8-158.6) | 102.9 (76.7-130.3) |
| 227 | slice 6 | 1.17 % | 31.3 | 15.1 (7.3-24.9) | 15.5 (7.8-19.6) |
| 227 | slice 9 | 0.92 % | 26.2 | 12.7 (6.5-18.6) | 13.8 (6.1-19.6) |
| 021 | all small | 23.86 % | 600.4 (10.2 %) | 675.5 (604.6-772.4) | 709.7 (624.4-770.7) |
| 021 | slice 6 | 2.22 % | 43.0 | 18.7 (8.8-30.3) | 10.1 (4.5-14.7) |
| 021 | slice 7 | 2.07 % | 42.2 | 14.7 (8.0-30.3) | 10.1 (4.5-14.7) |
| 232 | all small | 42.10 % | 1473.1 (25.0 %) | 1716.6 (1634-1838) | 2025.2 (1912-2142) |
| 232 | slice 0 (3 draws so far) | 5.37 % | 155.0 | 82.4 (77-90) | 61.8 (31-102) |

Slices (G in mm, 500 mm slices, small pieces whose bbox centre lies in the slice): 227: 15.2, 6.6, 24.8, 24.7, 25.6, 9.1, 31.3, 26.1, 26.1, 26.2, 24.7, 7.0. 021: 38.9, 24.3, 36.5, 2.8, 36.7, 24.4, 43.0, 42.2, 24.3, 35.8, 2.2, 34.8. Noise floor (remove nothing, LP again): 0.02 mm.

## (2) single-piece removal (small pieces of the best 2 slices)
- 227 (slices 6 and 9, 25 pieces): top singles 5.7, 5.7, 5.4, 5.4, 4.9, 4.4, 4.3, 4.2 mm; median 0.61. CORRECTION: the 48.7 mm is the sum of singles over BOTH slices together (25 pieces), to be compared with 31.3 + 26.2 = 57.5 mm for the two slice groups, not with one slice. Per slice (section below) the sum of singles / group gain is 0.68 (slice 3), 0.64 (slice 8), 0.99 (slice 6) on 227 and 0.23-0.45 on 021, i.e. the singles add up to LESS than the group (positive interaction), except 227 slice 6 where they add up to about the group.
- 021: so far 13 pieces: top 5.4, 2.6, 2.4, 1.9, 1.4, 1.1; median 0.11; sum 15.0 (slice total 43.0).

## (3)/(4) re-insertion (raster fill, 1 mm, 24 rotations, gap 1.003, then LP; all pieces back and `kas validate` valid)
227: slice 6 (14 pieces): at limit L0 only 8 placed (53 % of area); all 14 need limit L0+100; after LP L2 = 5726.1, G_real = -69.3 mm. Slice 9 (11 pieces): 9/11 at L0, all at L0+100; G_real = -79.9 mm.
227 all small frozen-large test: large pieces frozen at L1 = 5378.0 mm; re-insertion of all 130 small: 83/130 fit within L0 (66.8 % of area); all 130 only with limit L0+400 (extent 6000.0 before LP); after LP L2 = 5973.2 (valid, 13 kits, min gap 1.002). Length the naive re-insertion needs for the small pieces: 5973.2 - 5378.0 = 595 mm = 0.90 x (area share x L0 = 659 mm). The solver's own layout needs 278.8 mm = 0.42 x 659. (D27 large-only density factor 0.64-0.74 was measured for a different block construction.)
021 / 232 re-insertion: not finished.

## Reading so far (interim)
- 227 and per-slice on 021 / 232: removing the real small pieces frees 2 to 4 times what the same area of random pieces frees. All-small on 021 and 232 frees no more than (even slightly less than) random pieces of equal area, so at the 24-42 % scale the effect is mostly proportional to area.
- Gain per area is highly uneven across slices (2 to 43 mm on 021 for 1 to 3 % area).
- Naive raster re-insertion is far worse than the solver (-70 to -80 mm, i.e. longer than L0, on 227 slices), so G_real <= 0 here is an insertion-quality limit, not proof that no re-placement exists.

## Same-slice controls (pre-registered slices 3 and 8, plus 227 best slice 6; 5 draws each, equal area, LP, mm)
A = small pieces of the slice; B = random pieces of the same slice (all types); C = large pieces of the same slice; D = random from the whole sheet. Small share of the slice is about 1 % of kit area on 227 and 1-1.7 % on 021.

| set / layout | slice | A small | B same-slice random | C same-slice large | D whole-sheet random |
|---|---|---|---|---|---|
| 227 (13 kits) | 3 | 24.7 | 11.5 (7.1-15.7) | 10.7 (7.0-17.9) | 14.4 (5.1-21.7) |
| 227 | 8 | 26.1 | 9.7 (5.9-17.9) | 9.6 (6.5-16.3) | 14.7 (4.2-26.5) |
| 227 | 6 (best, chosen after) | 31.3 | 19.3 (6.3-62.7) | 20.4 (8.7-44.4) | 13.7 (8.3-20.2) |
| 021 | 3 | 2.8 | 6.6 (0.7-13.6) | 19.6 (9.8-31.5) | 5.2 (0.5-14.5) |
| 021 | 8 | 24.3 | 32.5 (18.2-48.0) | 26.8 (11.9-44.6) | 10.3 (4.2-17.5) |
| 227 14-kit plan | 3 | 1.0 | 4.7 (1.0-11.0) | 4.1 (1.3-10.7) | 3.3 (1.1-6.9) |
| 227 14-kit plan | 8 | 2.1 | 5.5 (0.5-21.9) | 2.2 (1.7-2.9) | 2.2 (1.4-3.7) |
| 227 14-kit plan | 0 (best of 12, chosen after) | 4.1 | 3.5 (0.7-10.6) | 4.1 (0.8-7.2) | 1.8 (1.0-2.7) |

Reading: on the 13-kit 227 layout the small pieces of a slice free 2-2.6 times what equal-area random pieces of the SAME slice free (and of large pieces of that slice), so there it is not only spatial concentration. On 021 slice 8 (24.3 vs 32.5 / 26.8) and on the 14-kit 227 plan the small pieces do NOT beat same-slice random pieces; slice 3 of 021 is a slice where small pieces free almost nothing (2.8 mm) while large pieces of that slice free 19.6. Several controls have wide ranges (draws contain few, large pieces), 5 draws only.

## Interaction and R_k per slice, small pieces (R_k = best subset gain with |S| <= k divided by G(W); R_1 and R_2 exhaustive only where marked, otherwise among the top-10 singles; R_3, R_4 from greedy forward selection among the top-12 singles plus 3 random subsets, so all R_k for k >= 2 are LOWER bounds)
| layout | slice | n small | G(W) mm | sum singles | I = G(W) - sum | R1 | R2 | R3 | R4 | pairs exhaustive |
|---|---|---|---|---|---|---|---|---|---|---|
| 227 13-kit | 3 | 11 | 24.7 | 16.8 | +7.9 | 0.22 | 0.30 | 0.58 | 0.83 | yes |
| 227 13-kit | 8 | 10 | 26.1 | 16.7 | +9.4 | 0.21 | 0.29 | 0.55 | 0.77 | yes |
| 227 13-kit | 6 | 14 | 31.3 | 30.9 | +0.4 | 0.17 | 0.33 | 0.48 | 0.58 | no |
| 021 | 3 | 31 | 2.8 | 1.3 | +1.6 | 0.14 | 0.91 | 0.95 | 1.00 | no |
| 021 | 8 | 31 | 24.3 | 5.7 | +18.6 | 0.10 | 0.28 | 0.33 | 0.54 | no |
| 227 14-kit plan | 3 | 12 | 1.0 | 2.0 | -1.0 | 0.62 | 0.77 | 0.93 | 0.97 | yes |
| 227 14-kit plan | 8 | 11 | 2.1 | 3.2 | -1.1 | 0.61 | 0.72 | 0.83 | 0.94 | yes |
| 227 14-kit plan | 0 | 13 | 4.1 | 1.4 | +2.7 | 0.11 | 0.35 | 0.53 | 0.87 | no |

On the 13-kit 227 layout a single small piece frees at most 5.4 mm (R1 about 0.2) and R4 = 0.6-0.8 (greedy lower bound): coordinated groups of 3-4 small pieces recover most of a slice's gain, pairs only about 30 %. 021 slice 8 is the clearest interaction case (24.3 mm for the group vs 5.7 summed singles; best 4-subset found 13.1 mm).

## 14-kit plan of 227 (results/bench/v3_d28/227_n14/p0.jsonl; base = LP+SLP-rot of v3_d30/t_ctrl227.json, 322 pieces, 6000.60 mm; piece indices = file order)
- Single removal of all 322 pieces (LP): 330 records (some repeats); max 4.9 mm (large pieces 93, 230: piece3; 241, 103: piece6), median 0.17; the best small single is 1.26 mm, mean small 0.16 mm vs mean large 0.74 mm (140 small, 182 large).
- Pairs (354 neighbouring pieces among those with single gain > 0.5 mm, within 40 mm), triples, quads (neighbouring extensions of the best): the large gains are groups of LARGE pieces forming a full-height column: triples {149,151,152}: 37.2 mm, {103,105,106}: 36.2, {57,59,60}: 35.7 (each = piece6 + 2 x piece0, 22 % of kit area, singles sum 2.6 mm); quad {141,149,151,152}: 39.6. These gains equal the width of the removed column, so this is a cross-section effect of removing large pieces, not evidence about small pieces. Best all-small groups: pairs {266,267} 1.42 mm, {312,313} 1.23, {174,175} 1.18, all with interaction -1.0 (sub-additive). No small triple/quad was tested.
- Interaction I over 354 groups: max +36.3, min -3.7; 199 of 354 have I > +0.3 mm.
- LP+SLP-rot on the top 10 groups: singles 3.3-4.9 mm (same as LP), quads about 38-40 mm (39.5, 40.2, ...), pair {289,294} 3.1 vs 2.0 LP, triple {282,289,294} 4.2 vs 1.9 LP.
- Another experiment found {230,277} 14.7 vs 7.4 summed singles and {276,277,279} 28.0 vs 8.4; my neighbouring-pair search did not include those triples (I tested pairs among pieces within 40 mm only after a 0.5 mm single-gain filter), so those are not in p0.jsonl unless they appeared as neighbours.

## Unfinished / resume tomorrow
- 227 14-kit plan: R_k for LARGE pieces per slice (P4_KIND=large run queued), small-triple/quad search, the specific groups from the other experiment.
- 021 slice 6, 232 slices 3 and 8 (queued in the same chain), 847 not started.
- Re-insertion for 021 and 232; SLP-rot only measured for the 14-kit top 10 groups.
- Part 2 (LP-dual critical chain): not run. Scripts exist (scripts/p2.py), untested.
- Code is uncommitted on branch algo/v3-d28-lp-duals in worktree .claude/worktrees/v3-d28.
