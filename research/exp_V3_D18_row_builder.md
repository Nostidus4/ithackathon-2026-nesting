# V3-D18: active row/column-building constructive layout for the large pieces (factory-style rows)

Issue #33. Branch `algo/v3-d18-row-builder` (from `algo/v3-d8-lattice-seed`). Scripts `experiments/v3_d18/`, results `results/bench/v3_d18/` (tables in `tables.md`).
Everything below was run on a shared, busy machine (load 12-14 from other agents); GLS runs are wall-clock limited, so their absolute numbers are noisier than usual. One seed per cell unless stated.

## 1. Algorithm as built (Python, numpy + shapely, no pyclipper)

* Geometry: original polygons only. Obstacles are the placed pieces buffered by 1.05 mm (quarter-circle approximated by 3 segments, so the true distance after contact is >= 1.014 mm). A move is an exact ray cast: every vertex of the mover cast along the direction against the obstacle edges, plus every obstacle vertex cast backwards against the mover edges (vectorised numpy); `settle` = alternate slide down / slide left until stable (bottom-left with exact contact). Every final layout is re-checked with shapely `distance` >= 1.0 and sheet bounds (all reported layouts passed; min distance 1.001-1.034).
* Poses: per type, long axis found from the minimum rotated rectangle; upright = long axis along y (two 180-degree related poses), lying = long axis along x (0/180); tilts {0, +-4, +-8} (T1) or {0, +-2, ..., +-8} (T2) degrees; "lifts" {0, 15, 35, 60} mm (raise the settled piece, restart from the right and slide left only) give the free y offset that interlocking 0/180 neighbours need.
* Score of a candidate = area of the two pockets it leaves (gap to the nearest obstacle on its left for every y, and below it for every x, wall/floor included, grid 5 mm, gap capped at 500 mm). Greedy (beam width 1; beam 3 tested in iteration 3). Optional variant: gaps thinner than `gmin` count fully, thicker ones with weight `lam` ("area no small piece can use").
* Two builders. (a) Row builder: rows built one after the other, each row ends when the next piece would end beyond a target length X_t, X_t searched upward (3% steps). (b) Column builder (used for all reported numbers, no search, 1-10 s): a column is a stack in y; the next piece starts at the top of the column at the far right, slides left until it touches the previous column / wall, then drops onto the stack; a column ends when nothing fits under y=1500, then the next column nests into the previous one's right profile. Types are chosen greedily by the pocket score.
* Row models: `upright` (3-4 pieces stacked across the 1500 height, 0/180 alternating), `lying` (8-10 stacked), `both` = upright columns plus "roofs": a lying piece may be placed on top of a column only if its right end stays within `roof_slack` mm of the right end of the upright pieces already placed (so it roofs existing columns instead of extending the layout). Portfolio per (set, N) = best valid width over {upright, lying, both x roof_slack 40/150/300} x {T1, T2} (10 variants; "light" portfolio = upright + both x 3 roof slacks with T2 only, used for the larger sets to save time).
* Stage 2: small types inserted largest first; candidate seeds on a 14 mm grid inside the free polygon (box minus buffered pieces), 24 angles, exact containment, up to 24 candidates per piece are settled (left/down ray cast) and the one with the smallest pocket waste is kept; pieces that fit nowhere spill to the right end (bottom-left from the far right). Then translation-only compaction with exact re-check.
* Stage 2 uses the "panel" set (all types with long side >= 300 mm and >= 1% of the kit area) as the row/column content, because after seeing the first Stage-2 picture (section 4) the >=5% set left many 140-200 mm-wide panels to be thrown into holes.

## 2. Stage 1: large-only (types >= 5% of kit area), rows vs GLS, equal wall time (60 s, 2 workers)

GLS = `blk batch` on a temporary large-only instance, k=N (temp files removed). "dens" = N * A_large / (1500 * width). Rows = best of the portfolio. Full table with variants in `results/bench/v3_d18/tables.md`.

| set | N | GLS width | GLS dens | rows width | rows dens | rows/GLS width |
|---|---|---|---|---|---|---|
| 000583 | 2 | 552 | 0.767 | 633 | 0.669 | 1.146 |
| 000583 | 4 | 1071 | 0.791 | 1173 | 0.722 | 1.095 |
| 000720 | 2 | 780 | 0.793 | 893 | 0.692 | 1.145 |
| 000720 | 4 | 1555 | 0.795 | 1788 | 0.691 | 1.150 |
| 000888 | 2 | 936 | 0.800 | 1032 | 0.725 | 1.103 |
| 000888 | 4 | 1841 | 0.814 | 1975 | 0.759 | 1.073 |
| 000287 | 2 | 906 | 0.794 | 1092 | 0.659 | 1.205 |
| 000287 | 4 | 1826 | 0.788 | 1980 | 0.727 | 1.084 |
| 000408 | 2 | 578 | 0.796 | 680 | 0.677 | 1.176 |
| 000408 | 4 | 1147 | 0.803 | 1226 | 0.751 | 1.069 |
| 000278 | 2 | 546 | 0.830 | 676 | 0.671 | 1.237 |
| 000278 | 4 | 1069 | 0.848 | 1224 | 0.741 | 1.145 |
| 000445 | 2 | 440 | 0.839 | 593 | 0.622 | 1.349 |
| 000445 | 4 | 869 | 0.850 | 1017 | 0.726 | 1.171 |
| 000101 | 2 | 342 | 0.814 | 435 | 0.641 | 1.272 |
| 000101 | 4 | 668 | 0.834 | 771 | 0.723 | 1.153 |

GATE 1 (rows density >= GLS on >= 5/8 sets): FAILED, 0/8 at N=2 and 0/8 at N=4. Rows are 7-35% wider than GLS (median ratio about 1.15). Both row models were evaluated: `lying` columns (8-10 stacked, 0/180) were never the best variant of a portfolio (e.g. 583 N=4: lying 1254 vs upright 1256 vs best both/T2/rs150 1173; 583 N=2: lying 832-834 vs 645-651), `upright` or `upright + roofs` won everywhere (per-instance best in the table file). Neither beats GLS, so "lying rows are at least as good as upright rows" (coordinator's crude test with free GLS) does not carry over to the constructive builder: the lying stacks interlock very well vertically (vertical pitch about 148 mm for a 185 mm piece, density about 0.86 inside a full stack) but a stack of ~9 pieces leaves 1500 - 9*148 = 170 mm unused and the number of pieces per column (10) rarely divides N * pieces per kit.

## 3. What the pictures show (Stage 1)

`fig_stage1_000583_N2.png`, `fig_stage1_000888_N2.png` (rows above, GLS below), `fig_stage1_000583_N4_both_col.png`.
* The constructive layouts do look like the factory photo: 3-4 upright bands, neighbours alternate 0/180 with 2-8 degree tilts, S-curves interlock, bands nest. Inside the used band the density is high (about 0.85-0.88: 9 pieces at pitch about 143 mm on a 415 mm band).
* The loss is vertical quantisation, not the interlock: 3 upright bands of 415 mm use only 1260 of 1500 mm (16% empty). The `roof` of lying pieces fills it only partly (2 of the ideal 3 roofs per 24 pieces) and costs the roof pieces' length: an idealised 3 bands + 3 roofs would give width about 1030 (my estimate from pitch 143 mm and roof length 420 mm, not built) for set 583 N=4, we got 1173-1248.
* GLS finds a mixed layout that uses the whole height: an upright column of 3 plus a roof on the left, and stacks of lying pieces on the right (fig 583 N=2), i.e. a different band structure per x-range, which my column builder cannot create because every column is built from the bottom up with the same piece-selection rule.
* Within a band, pairs interlock only on one side (the trouser panel has a straight side and a bumpy side): A->B (180-rotated) nests, B->A' leaves a gap of 20-50 mm. This is inherent to the shape, so the per-band pitch is about 143 mm instead of the 130 the best pair suggests.

Heuristic iterations done after looking at pictures: (1) lifts (free y offset) after seeing that same-orientation neighbours do not nest at floor level; (2) roofs after seeing the empty 16% top band; (3) panel-set (>= 300 mm) after the Stage-2 picture showed that medium panels were not rows; (4) iteration 3: "unusable waste" scoring and beam 3 (table below); none changed the picture materially.

Iteration 3 (large-only widths, light portfolio, mm): base / unusable-waste (gmin 60, lam 0.5) / beam 3

| set N | base | unusable | beam 3 |
|---|---|---|---|
| 000583 N=2 | 645 | 642 | 645 |
| 000583 N=4 | 1173 | 1148 | 1248 |
| 000408 N=2 | 680 | 678 | 674 |
| 000278 N=2 | 676 | 646 | 635 |
| 000888 N=2 | 1032 | 1037 | see log |

Mixed small gains (0-6%) on single runs; still far from GLS (546 for set 278). The remaining gap is the structure (section 3), not the pocket score.

## 4. Hole-size distribution (Stage 1 layouts, `experiments/v3_d18/holes.py`)

Free area inside [0, X] x [0, 1500]: 26-29% of the strip. It is not a set of isolated holes: the free polygon has 21-26 components but the largest one holds 60-81% of the free area (583 N=4: 288k of 464k mm2; 888 N=2: 252k of 397k, second 114k; 720 N=2: 317k of 392k), so small pieces see one connected maze of 20-60 mm wide gaps between the bands plus the top band, not pockets of usable shape. Per-hole usable-area analysis against the specific small types was only done through the Stage-2 insertion (next section); the "usable area by opening with the smallest inscribed radius" number is uninformative (0.84-0.99) because the smallest small pieces are a few mm wide.

## 5. Stage 2: panels + small pieces, N=2, full kit

First picture (>= 5% large set + insertion, set 583): the 4-5 mid-size panels (3-5% of the kit each, 350-390 mm long) were thrown into the free space and the spill region (`fig_stage2_000583_N2_panel.png` shows the final panel version): width per kit 751 vs about 660. Hence the "panel" row set (long side >= 300 mm).

Width per kit (mm), N=2, T=60 s for GLS arms, seed 0. Stage-2 start = my layout (panels in columns/roofs + exact insertion + compaction), warm = `blk warm` from that start (presep), ef = explore fraction.

| set | Stage-2 start | default blk | warm ef=0 | warm ef=0.5 | start/default | warm0/default | warm5/default |
|---|---|---|---|---|---|---|---|
| 000583 | 776 | 675 | 676 | 672 | 1.148 | 1.000 | 0.995 |
| 000720 | 729 | 618 | 628 | 614 | 1.180 | 1.017 | 0.994 |
| 000888 | 516 | 476 | 476 | 479 | 1.085 | 1.000 | 1.006 |
| 000287 | 602 | 509 | 524 | 512 | 1.184 | 1.029 | 1.006 |
| 000408 | 423 | 355 | 358 | 366 | 1.194 | 1.009 | 1.031 |
| 000278 | 366 | 323 | 317 | 315 | 1.132 | 0.980 | 0.973 |
| 000445 | 360 | 260 | 258 | 248 | 1.381 | 0.991 | 0.954 |
| 000101 | 239 | 199 | 202 | 202 | 1.205 | 1.019 | 1.016 |
| mean | | | | | 1.188 | 1.006 | 0.997 |

* Raw Stage 2 (construct + insert + compact) is 8.5-38% wider than the default block, mean +18.8%, 0/8 sets within 1%. In five sets (888, 408, 278, 445, 101) every small piece fitted into the holes of the panel layout without widening it (panel-only width = full width), so the panel layout itself is the bottleneck, not the insertion; in 583, 720, 287 some pieces spilled to the right end (unstructured, loose packing). Translation-only compaction gained nothing (the layout is already bottom-left stable).
* Warm polish: GLS compresses the structured start to the default width (mean ratio 1.006 with ef=0, 0.997 with ef=0.5). The structure survives (fig 000888: 4 upright bands + roofs remain recognisable, width 1032 -> 952 total = 476/kit = default). A second seed on the three sets where warm5 looked best: 445 0.954 / 0.973, 278 0.973 / 1.011, 720 0.994 / 1.008 (seed 0 / seed 1). Seed-to-seed noise of the default is about 1-2%, so only set 445 (largest panels, 20% of the kit) shows a consistent small advantage (-3%, n=2); not significant.
* GATE for Stage 3 (Stage 2 within 1% of or better than default on >= 3 sets): not met by the constructive layout (0/8). The polished layouts are within 1% on 4/8 (ef=0.5) but that is GLS, not the constructor. Stage 3 was therefore not run.

## 6. Why it fails and what is salvageable

* Quantisation: 1500 mm is 3.5-3.9 panel lengths; a pure upright band structure wastes about 16% at the top unless lying panels roof it; with the fixed kit counts the roofs can not be balanced against the band lengths by a greedy column builder.
* GLS already finds (and mixes) the same structure locally; a constructive start only reaches the same plateau after 60 s of compression. The seeded start is not worse than random but also not better, consistent with D6/D8: the GLS final width is set by its own search, not by the start.
* Not verified: N=4 Stage 2 (only N=2 was run), beam > 3, the Milenkovic-style clearance zone for small pieces (only scored as 'unusable waste' in iteration 3), compaction with rotation (none), and any time budget beyond 60 s. All GLS numbers are single seed (two for 3 sets) on a loaded machine.
* Possible next step if someone continues: choose the band structure by an explicit search (heights of upright bands + one lying band, counts from the kit) and then fill by the builder, or give the structured layout as a seed only for sets with a very large panel (445-like), where it was marginally better.
