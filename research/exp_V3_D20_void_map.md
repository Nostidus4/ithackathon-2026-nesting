# V3-D20: void map of the 50 baseline layouts (dev50, s0/new)

Script: experiments/analysis/void_map.py. Numbers: results/dataset_analysis/void_map.json. Read-only analysis, one process, no coarsening needed (max 1.1 s/layout).

Verification: layouts store placed vertices directly. All 50: 0 overlapping pairs (intersection area > 1e-3 mm2), all inside [0,6000]x[0,1500]. Density is measured inside [0,X_used]x[0,1500] (mean 0.826; mean util over the full sheet 0.821). Bottom-10 / top-10 are by the `util` field of dev50.json. All values are means over sets.

## 1. Density by y band (all50 / bottom10 / top10)
| band (mm) | all50 | bottom10 | top10 |
|---|---|---|---|
| 0-75 | 0.745 | 0.671 | 0.793 |
| 75-150 | 0.849 | 0.806 | 0.876 |
| 150-300 | 0.834 | 0.795 | 0.870 |
| 300-600 | 0.830 | 0.793 | 0.862 |
| 600-900 | 0.837 | 0.813 | 0.865 |
| 900-1200 | 0.832 | 0.803 | 0.863 |
| 1200-1350 | 0.836 | 0.816 | 0.866 |
| 1350-1425 | 0.843 | 0.809 | 0.879 |
| 1425-1500 | 0.752 | 0.683 | 0.806 |

The void is NOT a wall effect in general: only the outermost 75 mm on each side is thin (0.75 vs bulk 0.833, i.e. a 0.84 pp loss of the sheet from both strips together; 1.5-2x worse in the bottom-10). From 75 mm inward the density is flat and equal to the bulk (the 75-150 bands are even slightly above it).

## 2. Density by x
| | all50 | bottom10 | top10 |
|---|---|---|---|
| left 150 mm | 0.814 | 0.745 | 0.852 |
| right 150 mm | 0.817 | 0.768 | 0.854 |
| middle | 0.827 | 0.793 | 0.859 |
| CV of 25 mm profile | 0.125 | 0.141 | 0.098 |
| worst 150 mm window | 0.755 | 0.703 | 0.790 |
| 10th pct of 150 mm windows | 0.784 | 0.745 | 0.822 |

End loss is small (0.06 pp all50, 0.19 pp bottom-10). Seam detection: not reliable. The autocorrelation of the x-profile gives periods anywhere from 300 to 2750 mm (peak 0.2-0.9), so there is no common block period; I did not extract seam windows. The only seam-related evidence is the CV of 0.10-0.14 and the worst 150 mm window about 7 pp (all50) below the mean, which suggests local dips of that size exist but I cannot attribute them to seams.

## 3. Void width spectrum
Void = 17.4 % of the used rectangle (bottom-10 20.9 %, top-10 14.1 %). Share of void area that survives opening with disk radius r (i.e. lies in channels at least 2r wide):

| r (mm) | width | all50 | bottom10 | top10 |
|---|---|---|---|---|
| 2 | 4 | 0.956 | 0.978 | 0.921 |
| 5 | 10 | 0.826 | 0.896 | 0.736 |
| 10 | 20 | 0.540 | 0.697 | 0.369 |
| 20 | 40 | 0.155 | 0.321 | 0.063 |
| 40 | 80 | 0.005 | 0.023 | 0.000 |

Mandatory-gap area (perimeter x 0.5 mm / used area): 1.34 pp (bottom-10 1.19, top-10 1.52). Note this estimate is the area within 0.5 mm of the boundaries; the real gap is a 1 mm channel between two pieces, so it is consistent, and it is small. Most void (about 46 % in all50, 30 % in bottom-10, 63 % in top-10) is thinner than 20 mm, and nearly all of it (>95 %) is wider than 4 mm, so it is not gap-only slack: it is thin slivers between piece contours that no piece can occupy.

## 4. Unfilled concavities (hull minus piece, minus area covered by other pieces), share of used area
| class | all50 | bottom10 | top10 |
|---|---|---|---|
| large (>=5 % of kit area) | 7.26 pp | 7.12 | 6.47 |
| medium (1-5 %) | 1.43 | 1.95 | 0.76 |
| small (<1 %) | 0.18 | 0.31 | 0.04 |
| total | 8.86 | 9.37 | 7.27 |

Caveat: a hull concavity is partly outside the piece's natural neighbourhood (the hull's convex gap at a corner can overlap the neighbouring piece's own concavity, and the same void cell can lie in the hulls of two pieces), so the 8.9 pp is an upper-biased figure and overlaps the void (it is a subset of the void, counted per piece, with possible double counting between hulls).

## 5. Budget, in percentage points of the used rectangle (overlapping, need not sum)
| item | all50 | bottom10 | top10 |
|---|---|---|---|
| total void | 17.4 | 20.9 | 14.1 |
| mandatory gap loss | 1.3 | 1.2 | 1.5 |
| wall-band excess (outer 150 mm bands at bulk density) | 0.33 | 0.58 | 0.20 |
| (outer 75 mm strips only, all50) | 0.84 | - | - |
| end loss (150 mm each end vs middle) | 0.06 | 0.19 | 0.03 |
| narrow-channel void (<20 mm) | 8.0 | 6.3 | 8.9 |
| of which < 4 mm | 0.77 | 0.46 | 1.12 |
| void in channels >= 40 mm wide | 2.7 | 6.7 | 0.9 |
| of which >= 80 mm | 0.09 | 0.49 | 0.0 |
| void 20-40 mm (remainder) | about 6.7 | about 7.9 | about 4.3 |
| unfilled concavities (subset of void) | 8.9 | 9.4 | 7.3 |

The narrow, wide and 20-40 groups partition the void; gap loss is inside the narrow group; concavities overlap all groups.

## 6. Arithmetic bounds (not predictions)
Starting from mean density 0.826 (bottom-10 0.791, top-10 0.859): (a) bringing the outer 150 mm bands to the bulk (300-1200) density would add 0.33 pp, giving 0.830 (bottom-10 0.797, top-10 0.861); counting only the outer 75 mm strips the gain would be 0.84 pp. (b) Filling every void region at least 40 mm wide completely would add 2.7 pp, giving 0.853 (bottom-10 0.858, top-10 0.868); doing both gives at most about 0.856 (bottom-10 0.864, top-10 0.870). Even then, 8 pp more than the baseline (about 0.90) is not reachable from these two sources: 0.90 would require recovering the 20-40 mm channels and the sub-20 mm slivers (about 14.7 pp of void in the all50 average is narrower than 40 mm), i.e. changing the contour interlocking itself (relative placement of neighbours), not filling holes or fixing walls. The set-level picture differs: in the bottom-10, wide void (6.7 pp) is the largest recoverable item, while in the top-10 almost none (0.9 pp) remains.

## Not computed / uncertain
- Seam windows (no common period found; see section 2).
- Concavity figures are upper-biased (hull double counting).
- Pieces are polygons in all layouts (circles come already as vertices in the placements); no separate treatment.
- "Wide void" counts void by disk opening, so a 40 mm channel too short to host any real piece is still counted as usable; the bound (b) is therefore generous.
