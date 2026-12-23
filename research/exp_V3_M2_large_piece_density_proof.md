# V3-M2: what density of the LARGE pieces is provably achievable in a 1500 mm strip?

Offline, no solver, no builds; `.venv/bin/python`, 2 worker processes. Script `experiments/analysis/large_density_constructive.py`, table `results/dataset_analysis/large_density_constructive.csv` (aggregates only; rows: `type`, `block`, `kit`, `void`, `small`). No piece coordinates or renders are written anywhere. Instances 596, 227, 232, 441, 295; large type = share of kit area >= 8 % (596: types 1,6,8 = 90.7 %; 227: 0,1,2,3,6 = 88.4 %; 232: 5,7,13 = 57.9 %; 441: 1,5,7,8 = 85.6 %; 295: 1,2,6 = 85.1 %). Solver reference n = `n_best_known` of `upper_bounds.csv` (596:15, 227:13, 232:12, 441:22, 295:33); solver large-only density 0.770 raw / 0.778 gap-inflated = D27 row 596 a1 (k=2, T=60 s, width 754 mm).

## 0. Answer in five lines
1. **Existence (proven by explicit valid patterns): for every large type there is a strip-commensurate periodic packing, no piece crossing the border, 1 mm gap checked exactly, with raw density 0.825-0.957 (mostly 0.83-0.91), always from the DOUBLE lattice (P together with rot180(P)).** Single-orientation (single lattice) strips only reach 0.77-0.80, which is what the solver reaches (0.77). So the missing 6-9 points are the "piece plus its 180-degree partner" structure, not a better single-type lattice.
2. Per kit, the large set needs 342.6 / 377.9 / 275.9 / 244.0 / 159.0 mm of strip in the asymptotic (many-kit) construction, i.e. raw density 0.848 / 0.855 / 0.846 / 0.850 / 0.884 (gap-inflated 0.857 / 0.865 / 0.854 / 0.861 / 0.895) versus the solver's 0.770 on 596. That is **+7.8 points (596) of provable large-piece density, in the asymptote**.
3. **But the asymptote is not the sheet.** Joining one periodic section per type costs 550-920 mm of sheet length once (ragged section ends and seams, measured on exact assembled layouts). At the real kit counts the constructed large-only density is 0.745 (596, 15 kits), 0.728 (227, 13), 0.689 (232, 12), 0.749 (441, 22), 0.801 (295, 33), below the solver's large-only 0.77 where that is known. So **no instance shows a proven kit-count headroom**; 596 and 227 would need the end/seam overhead cut to <= 518 / 709 mm (smalls free) or <= 154 / 256 mm (smalls at 0.65 x share) to gain one kit (section 6).
4. The constructions sit at 0.94-1.035 of the hull-fill (area / convex-hull area) of their type, the plane double lattices at 1.01-1.06: interlocking beyond hull tiling is small. This suggests the large-piece headroom per period is bounded by a few points above what is built, but this is an estimate, not a proof.
5. Only the area bound with gap (R8 B1) is a proven upper bound I can offer (section 5). A construction worse than the solver proves nothing about the solver's optimality; here that applies to all five instances at sheet scale.

## 1. Method (what was computed, in order)
* Geometry: piece P at angle theta, Q = P rotated by theta+180 (allowed, no flipping). All distance tests are exact shapely `distance >= 1.0 (+1e-7)` on the original polygons, border test = bbox inside [0,1500].
* Screening (2 mm raster, FFT no-fit maps): a lattice with horizontal vector a = (wp,0) and row vector c = (cx,dy) is found for every theta (2 deg grid single, 3 deg grid double) and every wp: fold the pair-collision map modulo wp, take the upper envelope per phase cx, `dy*(cx) = max_j T[(j cx) mod wp]/j` (rows j=1..8 checked). Double lattice = single lattice of the dimer {P, Q+t}, t = 6 best contact positions per theta (ranked by area / hull of the dimer vertices, at least 25 mm apart). This is the D6 idea (lattices of one type) with rows aligned to the strip direction, so every lattice direction is covered by the theta sweep.
* Exact polish: scale up until exactly valid, then compass search over (theta, wp, cx, t) with dy re-minimised exactly (about 3000 exact validity checks per second). Lattice validity is checked for every neighbour whose bbox is within reach (not only 4 vectors; an earlier version with a fixed neighbour window produced a degenerate lattice with density 1e16 on one type, found and fixed before any number below was produced).
* C2 strip count: for every primitive horizontal period w = i a + j c (|i|,|j| <= 5, |w| <= 3200 mm) rotate the whole lattice so w is horizontal; rows are spaced z_y (completion of the basis); count pieces whose bbox lies in [0,1500] at the best vertical offset y0 (all touch-border offsets tried). The pattern is a SUBSET of an exactly valid lattice, hence valid inside; border via bbox. Density = count x area / (|w| x 1500). Then the 4 best patterns per type were rebuilt as an explicit patch of 3 periods plus neighbours and re-verified pairwise with shapely (column `patch_min_dist`, `patch_violations`: min distance 1.0003-1.053, 0 violations in all 19 types).
* C3: asymptote = sum over types of q x area / (best strip density x 1500) mm per kit (full periods only, no end effects). Finite blocks: for k kits, q k consecutive pieces (x order, best phase) of each type's pattern (variants ranked by section extent, both 180-degree orientations, three vertical offsets), sections slid together left to right with exact distance >= 1.0 (bisection), order and variants chosen by random local search (120 evaluations). Every assembled layout was re-verified pairwise (min distance 1.0001-1.0005, 0 violations, bounds inside [0,1500]).
* All rasters (2 mm) are only for screening and for the C5 void maps; every density reported as "valid" comes from the exact check.

## 2. C1 / C2 per large type (raw density; gap-inflated = raw x `band_ratio`, band_ratio = area(P + 0.5 mm offset)/area(P) = 1.009-1.029)
Columns: hull-fill = area / convex-hull area; plane single / plane double = best lattice on the infinite plane found; strip single / strip double = best strip-commensurate pattern (C2); period and pieces per period of the best strip pattern.

| set | type | share | hull-fill | plane single | plane double | strip single | strip double (best) | period mm / pieces | strip best / hull-fill |
|---|---|---|---|---|---|---|---|---|---|
| 596 | 1 | 0.351 | 0.834 | 0.821 | 0.880 | 0.780 | **0.863** | 433 / 10 | 1.035 |
| 596 | 6 | 0.185 | 0.915 | 0.850 | 0.924 | 0.799 | **0.859** | 1382 / 40 | 0.939 |
| 596 | 8 | 0.371 | 0.834 | 0.821 | 0.888 | 0.773 | **0.828** | 431 / 9 | 0.993 |
| 227 | 0 | 0.220 | 0.910 | 0.843 | 0.929 | 0.800 | **0.862** | 1310 / 42 | 0.947 |
| 227 | 1 | 0.130 | 0.883 | 0.883 | 0.938 | 0.860 | **0.904** | 236 / 18 | 1.024 |
| 227 | 2 | 0.170 | 0.834 | 0.821 | 0.885 | 0.773 | **0.826** | 377 / 10 | 0.990 |
| 227 | 3 | 0.211 | 0.877 | 0.816 | 0.906 | 0.780 | **0.865** | 445 / 10 | 0.987 |
| 227 | 6 | 0.152 | 0.860 | 0.809 | 0.881 | 0.775 | **0.825** | 270 / 8 | 0.959 |
| 232 | 5 | 0.212 | 0.877 | 0.821 | 0.908 | 0.771 | **0.831** | 462 / 9 | 0.948 |
| 232 | 7 | 0.188 | 0.877 | 0.820 | 0.905 | 0.795 | **0.864** | 438 / 10 | 0.985 |
| 232 | 13 | 0.179 | 0.832 | 0.821 | 0.875 | 0.769 | **0.845** | 428 / 10 | 1.016 |
| 441 | 1 | 0.219 | 0.910 | 0.843 | 0.924 | 0.810 | **0.871** | 1259 / 46 | 0.957 |
| 441 | 5 | 0.098 | 0.915 | 0.849 | 0.929 | 0.805 | **0.902** | 353 / 15 | 0.985 |
| 441 | 7 | 0.379 | 0.832 | 0.819 | 0.881 | 0.775 | **0.828** | 323 / 13 | 0.996 |
| 441 | 8 | 0.258 | 0.877 | 0.818 | 0.903 | 0.778 | **0.845** | 364 / 11 | 0.964 |
| 295 | 1 | 0.571 | 0.877 | 0.816 | 0.907 | 0.771 | **0.866** | 490 / 9 | 0.988 |
| 295 | 2 | 0.081 | 0.987 | 0.919 | 0.959 | 0.899 | **0.957** | 168 / 48 | 0.970 |
| 295 | 6 | 0.199 | 0.882 | 0.886 | 0.939 | 0.862 | **0.911** | 361 / 20 | 1.032 |

Reading: (a) single-orientation strips 0.77-0.81 (0.86-0.90 only for the most compact shapes: 227-1, 295-2, 295-6) reproduce the solver's 0.77; (b) the double lattice adds 5-9 points on the plane and 4-9 points in the strip; (c) the strip costs 1-6 points against the plane double lattice (e.g. 596-1: 0.880 -> 0.863, 596-6: 0.924 -> 0.859). That difference is the pure cost of the 1500 border plus integrality of the row count, and it is much smaller than D8's 0.48-0.61, because D8 cut a rotated plane lattice naively and used 8-20 pieces, while here the period is the strip direction and the number of rows is tuned (rows are 4-8 pieces tall because the pieces are 140-220 mm wide in the strip direction, not 2-3). Caveats: the plane numbers are a search (2 deg, 2 mm screening then exact polish), so the true plane optimum can only be higher; D6 reports up to 0.92-0.95 single-lattice for other, more compact types, so "single 0.82" is a statement about THESE shapes.
Theory (cited, not applied): [Kuperberg & Kuperberg 1990](https://link.springer.com/article/10.1007/BF02187800): every convex plane body has a double-lattice packing of density >= sqrt(3)/2 = 0.866 (translates of K and of -K = rot180). It does not apply to our non-convex pieces directly, but it is exactly the structure that wins here, and for the hull of a piece it explains why a double lattice is the natural candidate. For non-convex polygons only algorithms exist, e.g. [Densest translational lattice packing of non-convex polygons](https://dl.acm.org/doi/pdf/10.1145/336154.336214) (translations only, so "single lattice"); I found no density bound for them.

## 3. C3: mixed construction for the large set (one periodic section per type)
Asymptotic length per kit (full periods, from the best strip pattern of each type) and finite exact blocks (`L` = sheet length used by all large pieces of k kits, all layouts verified exactly):

| set | asym mm/kit | asym raw | asym gap | k=2 | k=4 | k=8 | k=16 | k=32 | fit slope mm/kit | overhead mm (L_kmax - k x asym) | large-only at solver n |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 596 | 342.6 | 0.848 | 0.857 | L 1544 (0.376) | 2056 (0.565) | 3553 (0.654) | 6261 (0.742) | - | 338.4 | 779 | n=15: L 5851, 0.745 |
| 227 | 377.9 | 0.855 | 0.865 | 1661 (0.389) | 2383 (0.542) | 4017 (0.643) | 6965 (0.742) | - | 368.5 | 918 | n=13: L 5769, 0.728 |
| 232 | 275.9 | 0.846 | 0.854 | 1304 (0.358) | 1846 (0.506) | 2970 (0.629) | 5142 (0.726) | - | 271.5 | 728 | n=12: L 4064, 0.689 |
| 441 | 244.0 | 0.850 | 0.861 | 1083 (0.383) | 1644 (0.504) | 2616 (0.634) | 4638 (0.715) | - | 252.8 | 734 | n=22: L 6089 (> 6000), 0.749 |
| 295 | 159.0 | 0.884 | 0.895 | 622 (0.452) | 958 (0.587) | 1623 (0.693) | 2968 (0.758) | 5639 (0.798) | 166.9 | 552 | n=33: L 5791, 0.801 |

(Densities in brackets are raw large-only densities over the block length. The solver's 596 k=2 block is 754 mm = 0.770; my k=2 block is 1544 mm, i.e. the construction is far worse at small k and says nothing about the solver there.) The overhead is one-off: each section end is ragged by about 300-380 mm (e.g. 596 k=16: type 1 section 2462 mm for 2080 ideal, type 6 1416/1106, type 8 2606/2296), because row stagger inside each periodic pattern produces a staircase end, and two different staircases do not mate. Not done: mixed columns (a subset-sum of column heights across types) and type bands along x; the quantisation is bad for bands (only 5-8 rows fit), but I did not compute them.

## 4. C4 upper-side arguments
(i) Hull fill. If pieces could not enter each other's concavities at all the density would be <= hull-fill x (hull packing density), i.e. about the hull-fill value (0.83-0.99). Measured: strip best / hull-fill = 0.94-1.035, plane double / hull-fill = 1.01-1.06 (one 0.97), plane single / hull-fill 0.93-1.00. So the constructions use almost no interlocking beyond tiling the hulls; where > 1 (596-1 1.035, 227-1 1.024, 295-6 1.032, 232-13 1.016) pieces enter each other's concavities by 2-6 % of area. This is evidence that large headroom above these constructions is unlikely for these shapes, not a proof (the hull argument is a theorem only for pieces that cannot enter concavities, which is false here).
(ii) Valid inequalities: the only one I can prove is the area bound with gap (R8 B1; for the large set raw density <= 1/band_ratio = 0.97-0.99, border bonus negligible). My attempts at a border-layer bound failed: a polygon edge can lie flush with the border (D20's 0.84-point edge loss is empirical), and a bound by "area / minimal enclosing strip cell" is not valid because pieces interleave across cells. **I have no proven upper bound that is tighter than B1.** The Kuperberg bound is a lower bound only.
(iii) Gap cost, exact: area(P + 0.5 mm) / area(P) = 1.009-1.016 for the big types (1.029 for the small 295-2), so gap-inflated density = raw x 1.01 (0.4-1.6 points).

## 5. C5: voids and the small pieces (necessary conditions only)
Layouts of the large pieces of n = solver-n kits (section 3, last column) rasterised at 2 mm over the full 6000 x 1500 sheet; void = not covered by a piece (no gap added); disc "opening" = void area where a disc of radius rho fits (outside of the sheet counted as free, i.e. permissive). Small pieces = the non-large types of the same kit, area with 0.5 mm offset, inscribed radius r_in (polylabel).

| set | void / sheet | void area mm2 | small area needed (with 0.5 mm offset) | void ratio (void / needed) | void with disc r>=10 / 20 / 40 mm | r_in of the small types | share of void admitting a disc r_in+... (per type, min-max) |
|---|---|---|---|---|---|---|---|
| 596 (n=15) | 0.267 | 2.41 M | 0.69 M | 3.5 | 2.18 M / 1.96 M / 1.54 M | 5.7-35.5 mm | 0.64-0.92 |
| 227 (n=13) | 0.290 | 2.61 M | 0.86 M | 3.0 | 2.33 M / 2.11 M / 1.95 M | 7.1-49.6 | 0.68-0.91 |
| 232 (n=12) | 0.529 | 4.76 M | 3.11 M | 1.5 | 4.62 M / 4.39 M / 4.25 M | 8.3-67.7 | 0.86-0.97 |
| 441 (n=22) | 0.233 | 2.10 M | 0.34 M | 6.1 | 1.76 M / 1.43 M / 1.28 M | 6.1-47.7 | 0.55-0.88 |
| 295 (n=33) | 0.217 | 1.96 M | 1.29 M | 1.5 | 1.71 M / 1.46 M / 1.29 M | 6.1-24.5 | 0.73-0.90 |

(Column 8: for each small type, the area of void in which a disc of radius r_in + 1 mm fits, as a fraction of the void; per-type need / that area is 0.00-0.25 on 596/227/441 and up to 0.22 on 295.) Necessary condition 1 (total void >= small area with gap) holds with factor 1.5-6.1, but on 232 and 295 only 1.5 and the void is dominated by the ragged ends and seams (about 1.2 M of the 2.4 M on 596), i.e. exactly the part a better construction would remove, so these factors shrink if the overhead is removed. Condition 2 (channels at least as wide as each small type's inscribed disc) is passed by every small type, but it is an indicator only (the non-disc part of a small piece may need more room) and it says nothing about whether the thin slivers BETWEEN the lattice rows (the 14 % in-pattern void) can hold the long thin smalls (e.g. 596 type 4: 38 x 413 mm bbox). Whether a rigid large-piece skeleton can host the smalls without loosening is unresolved (not tested; needs placing them).

## 6. C6 verdict per instance
Capacity model: kits per 6000 mm = floor((6000 - overhead) / mm-per-kit), mm-per-kit = asymptotic large length (smalls free) or large length x (1 + 0.65 s/(1-s)), s = small area share (assumption from D2's "0.65 x area share", not re-measured); overhead = measured 550-920 mm, or an assumed 300 / 0 mm. "Break-even overhead" = largest overhead that still allows solver n + 1 kits.

| set | solver n | asym large mm/kit | measured overhead | kits: smalls free / smalls 0.65 (measured overhead) | same at overhead 300 / 0 | break-even overhead for n+1 (smalls free / 0.65) | verdict |
|---|---|---|---|---|---|---|---|
| 596 | 15 | 342.6 | 779 | 15 / 14 | 16-15 / 17-16 | 518 / 154 mm | headroom unresolved: asymptotic +7.8 points of large-piece density is proven, but one-off overhead eats it; +1 kit requires removing 260-620 mm of overhead |
| 227 | 13 | 377.9 | 918 | 13 / 12 | 15-13 / 15-14 | 709 / 256 | unresolved, same pattern |
| 232 | 12 | 275.9 | 728 | 19 / 12 | 20-14 / 21-14 | 2413 / 718 | smalls are 42 % of the kit, so the large skeleton says little: unresolved |
| 441 | 22 | 244.0 | 734 | 21 / 20 | 23-22 / 24-23 | 387 / 211 | construction large-only (n=22: 6089 mm) does not even fit: absent (below solver) |
| 295 | 33 | 159.0 | 552 | 34 / 30 | 35-32 / 37-33 | 595 / -21 | absent with the 0.65 model (needs negative overhead), marginal with smalls free |

So: **the headroom is real per period (the asymptotic large-only density is 0.846-0.884 against the solver's 0.770 on 596, and every number is an exactly verified pattern), but at kit counts of 12-33 per sheet the one-off section-end overhead of the simple construction removes all of it, so a kit-count gain is NOT shown for any of the five instances.** The remaining lever is the section ends/seams (a better join between sections, or letting the small pieces absorb the ragged ends), not the large-type lattices: a structure that kept the asymptote with <= 300 mm overhead would give, if the smalls were free, +1 kit on 596, +2 on 227, +1 on 441; with the smalls at 0.65 cost it would only equal the solver (596: 15, 227: 13, 441: 22) and +1 would need overhead <= 154 / 256 / 211 mm. None of that has been constructed.

## 7. What was not done / limits
* Not done: mixed columns / type bands (C3 subset-sum), exact placement of the small pieces into the voids, any relative rotation other than 180 degrees between two pieces of a type, patterns with row phases that vary from row to row (only lattice subsets; non-lattice staggers could be denser), dimers from the 6 best contact positions per 3 degrees only (so the double-lattice numbers are a lower bound and may be improved), screening grids 2 deg / 2 mm.
* Constructions are lower bounds on the achievable density; nothing here proves the solver is optimal or suboptimal. The solver's large-only density is known only for 596 at k=2 (0.770, D27 row); the other four are compared with the solver's FULL-kit n, not with a large-only measurement.
* Capacity table rests on an assumed smalls-cost model (0.65) and on two assumed overheads (300 / 0 mm) that were not constructed.
* Compute: about 45 minutes of 2 worker processes; screening 10-60 s per type, exact polish included.
