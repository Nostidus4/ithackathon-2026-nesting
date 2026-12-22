# V3-D12: loss anatomy of the worst dev-50 sets (util / convexity outliers)

Issue #27, branch `algo/v3-d12-worst-sets`. Scripts: `experiments/v3_d12/` (common.py, features.py, decomp.py, render.py, conv.sh, conv_an.py, fix.sh). Raw tables: `results/bench/v3_d12/{features,decomp,conv_an}.txt`. Per-block layouts and PNGs are kept local (official geometry, not committed).

## 1. Features (baseline = dev-200 s0 `new`, kas default 100 s)
W10 = 10 lowest util/convexity, B5 = 5 highest. Correlation util~convexity over dev-50 = 0.22.

| set | n | UB | util | cvx | u/cvx | types | pcs | long/W | W/short | top3 | A_kit/W (mm) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 000583 | 8 | 10 | .735 | .883 | .832 | 16 | 39 | .28 | 8.1 | .56 | 551 |
| 000720 | 9 | 11 | .765 | .896 | .854 | 14 | 31 | .27 | 42 | .56 | 510 |
| 000287 | 11 | 14 | .770 | .892 | .863 | 7 | 18 | .30 | 9.3 | .86 | 420 |
| 000888 | 12 | 15 | .784 | .908 | .864 | 10 | 23 | .27 | 10.9 | .47 | 392 |
| 000549 | 9 | 11 | .756 | .871 | .868 | 15 | 32 | .29 | 12.9 | .46 | 504 |
| 000809 | 14 | 17 | .786 | .882 | .891 | 15 | 36 | .27 | 13.0 | .61 | 337 |
| 000227 | 13 | 16 | .792 | .882 | .898 | 10 | 23 | .30 | 8.0 | .53 | 366 |
| 000795 | 12 | 15 | .781 | .869 | .898 | 16 | 38 | .29 | 7.7 | .41 | 390 |
| 000621 | 16 | 19 | .803 | .891 | .901 | 11 | 19 | .31 | 8.5 | .61 | 301 |
| 000459 | 13 | 16 | .795 | .880 | .903 | 11 | 22 | .30 | 10.1 | .72 | 367 |
| B5 000422 | 13 | 16 | .812 | .818 | .993 | 16 | 37 | .30 | 7.9 | .72 | 375 |
| B5 000648 | 21 | 25 | .830 | .831 | .999 | 15 | 33 | .29 | 13.9 | .56 | 237 |
| B5 000445 | 24 | 28 | .854 | .853 | 1.001 | 8 | 18 | .34 | 7.9 | .86 | 213 |
| B5 000101 | 30 | 35 | .840 | .835 | 1.005 | 9 | 20 | .30 | 12.1 | .88 | 168 |
| B5 000268 | 16 | 19 | .829 | .780 | 1.063 | 11 | 26 | .33 | 6.7 | .70 | 311 |

Means W10 / B5: util .777/.833, convexity .885/.824, n 11.7/20.8, UB 14.4/24.6, A_kit/W 414/261 mm, top3 area share .58/.75, types 12.5/11.8, long side/W .288/.310.
No piece is long: the largest piece's long side is < 0.34 W everywhere, 2.95-3.7 fit across the width, so there is no "one long piece forces a band" cause. The distinguishing features of W10 are few kits (n ~ 12 vs 21, kit width 414 vs 261 mm, i.e. a kit is 7-9 % of the sheet), many small/mid types with a flatter area distribution (top3 .58 vs .75) and more convex pieces. u/cvx is therefore largely a size effect, not a shape effect: with few, wide kits the 1-kit / small-k blocks have to be used and the integer rounding loses a larger share.

## 2. Loss decomposition from the baseline layout (decomp.txt)
Used length = max x. Block groups inferred from kit x-extents (tolerance 100 mm; heuristic).
- W10 mean: block-interior density n*A/(used*1500) = 0.792; tail loss 2.0 % of length (0.21 of one kit width); B5: density 0.836, tail 0.31 % (0.06 kit).
- Of the 22.3 pt W10 loss, about 20.8 pts are interior density (block quality) and about 1.5-2 pts tail; B5: 16.4 pts vs 0.3. So both groups lose mostly inside blocks; W10 loses ~4 pts more of density and ~1.7 pts more to the tail (set_000583 tail 6.1 %, 000549 3.6 %).
- Blocks used by the DP: W10 baseline layouts are almost all copies of one k=1 or k=2 block (583, 549, 809, 459, 888: 1x k=1; 720, 227, 795, 621: k=2; 287: 3x k=3 plus 2 singles). B5: k=3/4 blocks (445, 101), k=1 for 648/268.
- n+1: required mean width 6000/(n+1) vs achieved used/n = +4.6 to +9.6 % for W10 (B5 +3.1 to +7.4 %); but the kas phase-B log (final library, 100 s, 8 threads) reports the best n+1 plan exceeds 6000 by only 15-186 mm for W10 (583: 42, 720: 69, 888: 15, 809: 93, 549: 114), i.e. 0.3-3 % of length, while for B5 it is 118-345 mm. The committed layout is a plan from the first seconds (library not yet recomposed), so n+1 is much closer than the committed layout suggests.

## 3. Convergence (blk batch, seed 0, 2 workers, 1 process, T = explore T/2 + compress T/2)
Width per kit in mm (best block, normalised width / k). 60 / 240 / 900 s. T=240 was run on the 6 worst sets, T=900 on 3 sets and k=1,2,3 only (budget; 10 sets x 4 k x 1200 s would be ~13 h).

| set | k=1 | k=2 | k=3 | k=4 |
|---|---|---|---|---|
| 000583 | 683.6/669.5/650.3 | 679.8/664.3/660.3 | 677.2/666.6/662.2 | 682.4/678.8/- |
| 000720 | 606.9/607.7/600.7 | 620.5/608.7/611.1 | 616.7/613.2/606.9 | 623.1/615.9/- |
| 000888 | 467.7/465.7/464.5 | 475.9/474.6/473.6 | 486.2/483.6/479.9 | 476.7/473.0/- |
| 000287 | 522.2/522.3/- | 507.7/506.8/- | 511.3/510.4/- | 513.9/506.2/- |
| 000549 | 613.5/612.2/- | 609.7/605.6/- | 613.8/609.3/- | 621.1/614.6/- |
| 000809 | 406.1/404.9/- | 407.2/400.3/- | 414.6/408.1/- | 409.8/405.3/- |

Others at T=60 only (k1..k4): 227 438/447/445/447; 795 481/481/474/475; 621 367/360/362/365; 459 445/446/447/449.

DP over the best block widths (unbounded knapsack on widths; seams and tail ignored, so optimistic by the seam gaps) - minimum length for n+1 kits (needs <= 6000):

| set | n | T60 | T240 | T900 |
|---|---|---|---|---|
| 000583 | 8 | 6095 | **5984** | **5852** |
| 000720 | 9 | 6069 | 6077 | 6007 |
| 000888 | 12 | 6080 | 6054 | 6039 |
| 000287 | 11 | 6092 | 6074 | - |
| 000549 | 9 | 6097 | 6056 | - |
| 000809 | 14 | 6091 | 6009 | - |
| 227/795/621/459 | | 6138/6169/6122/6222 | - | - |

Reading: only set_000583 is clearly not converged (k=1: 684 -> 670 -> 650, -5 %); it reaches n+1=9 by DP at 240 s and 900 s (slack 16 and 148 mm). The others drift 0.3-1.5 % from 60 to 240 s and 0.2-1.2 % from 240 to 900 s (720, 888): nearly flat, n+1 stays 0.1-0.9 % over 6000 mm even at 900 s (720: 6007, 888: 6039). 809 reaches 6009 at 240 s. So n+1 is "within noise" for 6 of 6 sets that were run at 240 s but only 583 crosses the line in these runs. Seed noise between k values (+-1-2 %) is as large as the time effect, which suggests best-of-seeds and block-library breadth matter as much as raw time.

## 4. Visual diagnosis (layout_*.png, local)
- 583, 888, 549: the baseline layout is 8-13 literal copies of one k=1 block (identical layout repeated). Each kit is a cloud of ~25-40 slender, slightly tilted trapezoids and small pieces: waste is diffuse voids (1-4 mm slivers and small wedges between pieces at different tilts), no big void and no band. Ragged block boundaries are visible at every seam (rounded corner pieces leave notches); in 583 the final 6 % (370 mm) is an empty tail.
- 720: dense with many different tilt angles, thin violet/purple long sticks (the long pieces, 0.27 W) placed vertically in the seams, small orange squares fill gaps; waste is again diffuse.
- 287 (only 7 types, 3 big families: red, blue, green slender pieces) - parallel columns of the same piece with one tilt; voids at column ends and near top/bottom walls, 2 singles at the right + tail 1.8 %.
- B5 (445, 101): obvious structure; 101 puts the long green pieces vertically as stiff columns along the walls and fills the interior with a compact orange/blue cluster; 445 uses straight orange columns. These sets have a dominant piece family (top3 .86-.88) that tiles in columns; W10 sets have a flat mix, so columns do not exist and the packing depends on the compressor finding irregular fits.

## 5. Causes and targeted fixes
1. Cause A (583, partly 809/549): block library not converged at 100 s in the baseline plus the DP picking early 1-kit copies. Tested: blk T=240 / 900 shows 583 gets n+1 by DP (see above). Full-solver test: `kas --time 300 --threads 2` and `--time 100 --threads 2` (paired, validated with `kas validate`): n identical in all 4 sets (583: 8/8, 720: 9/9, 809: 14/14, 888: 12/12; 0 invalid, min_gap 1.003). Reason: with 2 threads kas plans w=1, slots=2, so each block job gets one worker for 240 s instead of blk's two workers; its phase B excess for n+1 stayed 73 mm (583), 134 (809), 76 (888), 199 (720) at 300 s. So the larger budget as spent by kas on 2 threads does not reproduce the blk-T240 result; the blk result needs 2 workers per block and the best-width selection per k.
2. Cause B (all W10): few wide kits -> rounding; flat type mix -> no columns; remaining loss is diffuse interior voids. Rotations: restricting to 0/90/180/270 or 0/180 in blk (583, 888, k=1,2, T=60, seed 0) gave widths/kit within noise of free rotation (583 k1: 682.6 / 689.4 vs 683.6 free; 888 k1: 468.0 / 467.1 vs 467.7; k=2 within 0.4 %), so rotation freedom is not the limiter.
3. Not tested: best-of-seeds on the blocks in the dominant k only, recomposing the committed layout from the final library (the log suggests n+1 plan exists 15-114 mm over for 5 W10 sets), per-set time shifting to the bottleneck block.

## Verdict
No fix gives a validated n+1 layout. The W10 gap is mostly interior block density (not shape, not a long piece, not rotations); it is partially a compute/seed-noise gap for sets with few kits (583 clearly), and n+1 sits within 0.3-1.5 % of 6000 mm at 240-900 s for most of them, which is within the noise of seeds. Everything above is seed 0 only, one run per cell.
