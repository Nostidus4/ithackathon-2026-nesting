# V3-R6b: Parallelism-defect diagnostic (is the narrow-channel void recoverable by small joint rotations?)

Script: `experiments/analysis/parallelism_defect.py` (python from `.venv`, shapely 2.2, 1 thread, ~2 min, no solver, aggregate output only).
Data: 50 dev layouts of `results/bench/int100_t300/bundle` (first 50 rows of progress.tsv; "10 lowest / 10 highest" = by the util column there). Layouts store placed vertices directly; instance files not needed.

## 1. Method
- Narrow channel void N: void inside [0,X_used]x[0,1500] minus its morphological opening of radius 10 mm (same definition as D20, i.e. void in channels narrower than 20 mm), recomputed on these layouts. 1 mm mandatory gap bands are inside N.
- Straight runs: consecutive edges merged while all intermediate vertices stay within 0.3 mm of the chord; runs >= 50 mm kept (also reported for both edges >= 100 mm).
- Facing pair: two runs of different pieces, outward normals opposed (angle between edges <= 30 deg), projection overlap >= 30 mm, min gap < 20 mm, no crossing. Record: angle, overlap, min/max gap (measured along the normal of edge e), wedge excess area = integral of (gap - 1 mm) over the overlap. Records whose gap quad is < 90 % void (another piece intrudes) are dropped (about 40 per layout out of ~490); overlapping records are deduplicated (none needed).
- Rotation-recoverable area: records with angle 0.3-4 deg, area of the wedge excess (above the 1 mm line) clipped to N. Upper bound: assumes the edges become parallel at 1 mm for free; ignores that rotating a piece disturbs its other neighbours, and that the freed sliver must still be coalesced by translation.
- Complement is a disjoint partition of N: wedge classes, 1 mm bands of accepted pairs, sheet-border strip (<20 mm from the rectangle boundary), other.

## 2. Angle histogram (all 50 layouts; per layout means; weights = overlap length share and wedge-excess area share)
Both edges >= 50 mm (records per layout ~452):

| angle (deg) | records/layout | overlap share | wedge-area share | wedge area (pp of used area) |
|---|---:|---:|---:|---:|
| < 0.1 | 28.2 | 14.5 % | 2.7 % | 0.069 |
| 0.1-0.3 | 17.1 | 4.8 % | 2.3 % | 0.060 |
| 0.3-1 | 49.3 | 12.8 % | 5.9 % | 0.151 |
| 1-2 | 58.0 | 12.5 % | 8.6 % | 0.224 |
| 2-4 | 82.2 | 17.1 % | 18.1 % | 0.468 |
| 4-8 | 105.1 | 19.6 % | 25.8 % | 0.668 |
| > 8 (to 30) | 112.1 | 18.7 % | 36.5 % | 0.944 |

Both edges >= 100 mm (records per layout ~126): overlap shares 28.4 / 6.5 / 16.1 / 13.6 / 14.6 / 14.1 / 6.7 %; wedge-area shares 6.1 / 3.4 / 9.4 / 11.1 / 20.4 / 26.7 / 22.9 %; wedge pp 0.046 / 0.026 / 0.072 / 0.086 / 0.156 / 0.204 / 0.176.
Reading: only 19 % of facing overlap length is parallel within 0.3 deg; wedge AREA is dominated by large angles (62 % above 4 deg), which a 0.3-4 deg rotation cannot close.

## 3. Rotation-recoverable estimate (item 3), pp of used area; fraction of narrow void N

| quantity | all50 | bottom10 | top10 |
|---|---:|---:|---:|
| total void | 15.8 | 18.3 | 12.9 |
| narrow void N (< 20 mm) | 7.84 | 6.65 | 9.08 |
| recoverable wedge, 0.3-4 deg, clipped to N (edges >= 50 mm) | 0.79 (10.1 % of N) | 0.71 (10.6 %) | 0.89 (9.8 %) |
| same, analytic (no clipping) | 0.84 (10.8 %) | 0.85 (12.8 %) | 0.93 (10.2 %) |
| same, both edges >= 100 mm | 0.30-0.31 (about 4 %) | 0.28-0.34 | 0.31 |
| of which purely angular part (area above the min gap) | 0.25 (3.2 %) | 0.24 (3.6 %) | 0.29 (3.2 %) |
| of which translational part ((min gap - 1 mm) x length) | 0.59 | 0.61 | 0.64 |

The purely angular part is what rotation alone would remove; the translational part (parallel-ish edges that merely sit more than 1 mm apart) is also something plain LP compaction should take. The D20 reference (8.0 pp narrow, 17.4 pp void) was measured on older dev200 layouts; these int100_t300 layouts are denser (void 15.8), N 7.84.

## 4. Complement: where the rest of N goes (pp of used area, all50 / bottom10 / top10)

| bucket | all50 | bottom10 | top10 |
|---|---:|---:|---:|
| (a) parallel within 0.3 deg, min gap > 2 mm (translation-only) | 0.12 | 0.03 | 0.12 |
| parallel within 0.3 deg, gap <= 2 mm (already tight) | 0.01 | 0.00 | 0.01 |
| rotation-recoverable wedges 0.3-4 deg | 0.79 | 0.71 | 0.89 |
| wedges > 4 deg (30 deg cap) | 1.12 | 1.24 | 0.99 |
| mandatory 1 mm bands of the accepted straight pairs | 0.37 | 0.31 | 0.45 |
| (c) piece-sheet-border strip (< 20 mm from rectangle edge, not in a pair) | 0.72 | 0.73 | 0.77 |
| (b) other: non-straight / short-edge contours, occluded or non-facing pairs, incl. their own 1 mm bands | 4.72 | 3.64 | 5.85 |
| total = N | 7.84 | 6.65 | 9.08 |

Total mandatory-gap loss over all contours is 1.36 pp (perimeter x 0.5 mm), so about 1.0 pp of bucket (b) is just the 1 mm gap along curved/short contours; net (b) is about 3.7 pp.
Reading: (a) is tiny (0.12 pp), so LP/translation compaction is converged on straight parallel edges. (b) dominates (60 % of N): the narrow channels are mostly along curved or short-edge contours and corner/notch regions, where a straight-edge rotation argument does not apply. (c) is 0.7 pp (9 %).

## 5. Sanity check (item 5)
Per layout, analytic wedge-quad area (including the 1 mm band) of accepted records vs the raster void area inside the same quads: all50 2.977 vs 2.963 pp (99.5 %). Three layouts (lowest, median, highest util): 3.217/3.205, 3.168/3.157, 1.620/1.611 pp. So the quad geometry matches the raster; the accepted straight facing pairs cover 2.4 pp of the 7.84 pp narrow void (31 %), the rest is in (b)/(c). Note the raster check validates areas, not that the straight-run merging misses nothing.

## 6. Verdict
KILL the rotation-aware polish. Recoverable wedge area is 0.79 pp of used area = 10 % of the sub-20 mm void (decision rule: < 15 % = kill; the 40 % / 3 pp threshold is missed by a factor of about 4). Only 0.25 pp (3 %) is purely angular, and edges >= 100 mm give 0.3 pp. Even an ideal rotation polish would add at most about +0.8 pp util (more likely +0.2 to +0.3 pp after neighbour disturbance), far from the +6 pp gap. What dominates instead: (b) curved / short-edge / corner contours (about 60 % of N), then wedges at angles > 4 deg (1.1 pp), then the sheet border (0.7 pp). Parallel-but-loose edges (a) are only 0.12 pp, so compaction is converged.

## 7. Caveats and what was not measured
- Upper bound by construction (free rotation to parallel at 1 mm, neighbours ignored); the true gain is smaller.
- Straight runs only (>= 50 mm, 0.3 mm collinearity tolerance, facing angle <= 30 deg). Curved-curved mating (concave/convex arcs with equal radii, i.e. non-straight boundary matching) is NOT measured; bucket (b) is where it would sit, but it was not decomposed (no curvature-match test). Rotation could in principle help there too; this study cannot say.
- Gap measured along edge e's normal (not perpendicular to both); error under 4 % for angles <= 15 deg.
- N uses a 10 mm opening on a polygon buffer (8 segments per quarter), a few percent of boundary error; a 40 mm wide void channel connected to a thin wedge will cut the wedge at the opening boundary.
- Records occluded by a third piece (about 40 per layout) are excluded from the wedge classes and fall in (b).
- Only one solver output per instance (int100_t300, 300 s); other solver settings could leave different defect statistics. Dev-50 only, not the full 1000.
- No simulation of an actual SLP/rotation move was run, so the real recoverable area (after neighbour coupling) is unmeasured.
