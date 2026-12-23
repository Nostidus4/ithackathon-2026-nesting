# exp_V3_L1: exact loss decomposition of our layouts

Script: `experiments/analysis/loss_decomposition.py` (1 thread, `nice -n 19`, ~6 min for 62 layouts).
Table: `results/dataset_analysis/loss_decomposition.csv` (one row per set, aggregates only).
Input: layouts `results/bench/int100_t300/bundle/set_*.json` (62), instances `data/official_repo/train` (read only).

## Definitions (all fractions of sheet area L*W = 6000*1500)
Identity (verified, max |residual| 4.4e-15): pieces + tail + gap_band + void(9 cells) = 1.
- pieces = sum of placed polygon areas / LW (= util; matches progress.tsv to 1e-6 in area).
- tail = (L - x_max) W / LW, x_max = rightmost vertex. tail_kits = (L - x_max)/(x_max/n).
- gap_band = area of [0,x_max]x[0,W] within 0.5 mm of a piece but outside all pieces (exact, shapely buffer(0.5) of the union, clipped). gap_closed = (sum perimeter*0.5 + pi*0.25 per piece)/LW (closed form; overshoots where a piece touches the border and where buffers overlap, undershoots at concave corners; in practice within 1% of gap_band on average).
- void = [0,x_max]x[0,W] minus pieces minus gap band (exact polygon). Width class by morphological opening of this polygon: narrow = not covered by any disc of diameter 10 inside the void-beyond-band; wide = covered by a disc of diameter >= 40; medium = in between. (Diameter is measured in the void beyond the band, so the physical piece-to-piece width is 1 mm larger.)
- Neighbour kind (raster, 2 mm, pixel-centre-in-polygon): for each void cell the nearest piece A, the nearest piece B != A (via proximity-colouring + EDT; exact only if B is of a different colour than A, pieces within 80 mm get different colours), and distance to the sheet border (top, bottom, left; the right edge of the used region is not a border). Take the two nearest of {A, B, border}: border among them -> border void; else both large -> LL; else LS (large-small or small-small). Large type = quantity*area share of kit >= 8 %. Raster fractions per width class are rescaled to the exact class area, so only the LL/LS/border split is raster-approximate.
- Validation: raster piece area vs util: max abs error 1.2e-3 over all 62 (set 021: 1.6e-5, 227: 2.2e-4); the reported areas themselves are exact shapely areas, not raster areas.

## A. Mean decompositions (fractions of sheet)
| component | dev-50 | weak 10 | strong 5 | weak - strong |
|---|---|---|---|---|
| pieces (util) | .8385 | .8060 | .8792 | -.0731 |
| integer tail | .0042 | .0134 | .0003 | +.0131 |
| gap band | .0135 | .0120 | .0166 | -.0047 |
| void LL narrow | .0110 | .0078 | .0155 | -.0077 |
| void LL medium | .0440 | .0525 | .0223 | +.0301 |
| void LL wide | .0080 | .0152 | .0004 | +.0148 |
| void LS narrow | .0154 | .0115 | .0249 | -.0135 |
| void LS medium | .0469 | .0516 | .0346 | +.0170 |
| void LS wide | .0082 | .0171 | .0011 | +.0160 |
| void border narrow | .0021 | .0021 | .0022 | -.0001 |
| void border medium | .0067 | .0083 | .0028 | +.0055 |
| void border wide | .0015 | .0026 | .0000 | +.0026 |
Sums = 1.000000. Strong 5 = 101, 070, 648, 173, 295. Weak 10 as specified. All 62: util .8364. 1 pp = 60 mm of length.
Reference means (all 62): n 19.1, mean kit length 369 mm, large types 4.1 covering 84 % of kit area, hull fill of large types 0.887, tail 0.084 kit lengths (weak 0.21, strong 0.008).

What explains weak vs strong (7.3 pp): medium void (LL+LS+border: +10.3 pp) and wide void (+3.3 pp) larger in weak sets; narrow void and gap band are LARGER in strong sets (-2.3 pp, -0.5 pp), i.e. strong sets trade medium/wide holes for narrow slivers (pieces nested tightly, many contacts). Tail contributes +1.3 pp. Note n is smaller (longer kits, 387 vs 223 mm) in weak sets, so the same absolute void counts more and tail granularity matters more.

## B. Spearman correlation with util (all 62; dev-50 in brackets)
tail -0.66 (-0.62); tail_kits -0.59 (-0.54); gap band +0.47 (+0.40); LL narrow +0.35; LL medium -0.56 (-0.52); LL wide -0.53 (-0.52); LS narrow +0.50 (+0.45); LS medium -0.16; LS wide -0.50 (-0.52); border narrow +0.14; border medium -0.51 (-0.41); border wide -0.45 (-0.38); hull fill of large types +0.34 (+0.32); large share -0.26; number of large types -0.16; mean kit length -0.42. Correlations of components with util are partly mechanical (components are fractions of a fixed total).

## C. Provable vs merely measured
- Provable: gap band given perimeter. Isolated piece needs perimeter*0.5 + pi*0.25 (convex-ish); no gap needed at the sheet border, so the closed form is an approximate (not rigorous) bound; gap_closed ~ gap_band (0.0134 vs 0.0133 mean) so the band is at its floor, and no headroom exists there. Pieces parts of the band could shrink only by reducing contact perimeter, which the 1 mm rule forbids.
- Integer tail: only the trivial bound 0 per instance; the expected half-kit-length for a continuous-density solver is NOT reached here (measured 0.08 kit lengths on average), so it is an upper bound on gain only for sets where n+1 kits are infeasible by area (not checked here).
- Everything else (void classes, LL/LS/border) is measured, no lower bound is proven. Medium void cannot be assumed removable: no packing bound ties void to piece shapes here.

## D. Counterfactual arithmetic (dev-50 means; arithmetic, NOT predictions)
Freed area is counted 1:1 as pieces unless stated (optimistic: ignores the new gap band).
| scenario | mean util | delta |
|---|---|---|
| baseline | .8385 | |
| (i) tail = 0 (util/(1-tail)) | .8420 | +0.35 pp |
| (i) tail = 0, freed area 1:1 | .8427 | +0.42 pp |
| (ii) wide LL void halved | .8425 | +0.40 pp |
| (iii) narrow void (all kinds) halved | .8528 | +1.43 pp |
| (iv) border void halved | .8437 | +0.51 pp |
| all four (i with ratio form) | .8654 | +2.69 pp |
Medium void (~10 pp) is the largest single loss, not in the scenarios; halving it would be +5.0 pp by the same arithmetic.

## Not done / caveats
- B (second nearest piece) uses a colouring heuristic; neighbour kind is approximate near large-void interiors.
- Border definition counts a cell as border void when the border is among its two nearest neighbours, which also captures slits next to the edge.
- No upper bound on achievable util per instance (see upper_bounds.py) was combined here.
