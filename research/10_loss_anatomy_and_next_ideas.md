# 10 — Loss anatomy of the composed KAS layouts and ranked next ideas (2026-12-14)

Data: the 30 ACC-2 outputs `results/bench/kas_gate2/acc2/set_*.json` (n = 601, mean n/UB 0.8502, mean density rho = n·A/(xmax·1500) = 0.8288), inputs `data/official_repo/train/<set>.json`.
Labels: **[M]** measured here · **[E]** earlier experiment (file cited) · **[H]** hypothesis/estimate. Nothing here ran sparrow or kas; all scripts are single-threaded (~3 s/set).

Reproduce (all from repo root):
```
PYTHONPATH=src .venv/bin/python experiments/analysis/loss_anatomy.py            # per-set raster anatomy -> results/bench/loss_anatomy/per_set.jsonl (30 sets, ~100 s CPU total)
.venv/bin/python experiments/analysis/loss_anatomy_agg.py > results/bench/loss_anatomy/tables.txt
.venv/bin/python experiments/analysis/loss_anatomy_pairs.py        # self-pair convexity probe (~26 s)   -> pairs.jsonl, pairs_summary.txt
.venv/bin/python experiments/analysis/loss_anatomy_pairs_cross.py  # cross-type pair probe (~70 s)       -> pairs_cross.json, pairs_cross_summary.txt
.venv/bin/python experiments/analysis/loss_anatomy_elasticity.py   # offline DP width->n/UB elasticity   -> elasticity.txt
```

## 1. Definitions (documented choices)
* Unit: **n/UB points** = area / (A_kit·UB) · 100, so `n/UB + kerf + free + tail − rounding = 100`. "rho-pts" = percent of the used strip [0, xmax]×1500.
* Rasterised at 2 mm (PIL polygons, with a uniform inward shrink calibrated per set so that raster piece area equals exact area: raster rho 0.8296 vs exact 0.8288). Partition fractions are rescaled to sum to the exact total.
* **kerf** = union(piece ⊕ 0.5 mm) − pieces. **free** = strip − union(piece ⊕ 0.5 mm) (space where another piece, also ⊕ 0.5, could still sit).
* free is cross-classified by: *hull* (inside the 0.5-buffered convex hull of some placed piece = "unrecovered concavity", else "between hulls"); *width* (morphological opening: <8 mm = sliver, 8–20 mm = pocket, ≥20 mm = hole); *location* (edge_y = within 30 mm of top/bottom sheet edge; left = x<30 mm; seam = ±20 mm around each block boundary; else interior).
* Blocks are inferred from output order (a kit has Q placements; if the next Q placements all share a set_id it is a k=1 block, else a k=2 block of 2Q). 375 blocks, 12.5/set (149 k=1, 226 k=2). Checked by an assert that the partition covers all placements.
* Seam "excess" = (free fraction in the seam band − free fraction in the interior) × band area. Same for edge_y.

## 2. Where the 17.6 points go [M]
Check of the budget: 85.02 (n/UB) + 1.35 (kerf) + 16.21 (free) + 0.79 (tail) − 3.37 (UB rounding) = 100.0. So density loss = 1.35 + 16.21 = **17.56** (Opus: 17.7), tail 0.79 (0.6), rounding 3.37 (3.4).

| Slice of the 17.56 pts | pts | comment |
|---|---|---|
| kerf ring (0.5 mm) | 1.35 | rule-imposed |
| free, block interior | 12.02 | |
| free, seam bands (7.6% of strip) | 2.58 | of which **excess over interior density 1.60** |
| free, top/bottom 30 mm bands (4% of strip) | 1.47 | excess over interior 0.92 |
| free, left 30 mm | 0.14 | excess 0.07 |

| Cross-cut | pts |
|---|---|
| free inside some piece's convex hull ("unrecovered concavity") | 7.79 |
| free between hulls | 8.42 |
| holes ≥ 20 mm wide | 8.46 |
| pockets 8–20 mm | 5.38 |
| slivers < 8 mm (practically unfillable) | 2.36 |

Answers to the four questions:
* **(a) waste inside blocks vs (b) seams.** Composition is lossless: width-weighted standalone block density 0.8285 vs composed rho 0.8288 (diff −0.03 rho-pts); xmax − Σ block widths = −0.3 mm per boundary (no interlock, no extra loss) [M; confirms L4c]. But the seam band is **not** lost "extra": it is the same wall effect every block already pays. Seam bands are 34% empty vs 13% in the interior; excess = **1.6 rho-pts ≈ 8.3 mm of length per boundary ≈ 100 mm/set**, scales with boundary count (corr(seam excess, #blocks) = 0.82; k=1-only sets 2.0 pts with 13.6 blocks, sets with k=2 1.3 pts with 11.9). This also explains why k=2 blocks are denser than k=1 (width-weighted 0.8344 vs 0.8179): half the walls per kit. H3d's measured 4–13 mm recovered/boundary [E] brackets the 8.3 mm budget.
* **(c) top/bottom edges:** 1.47 pts total, 0.92 excess (the 30 mm band is 36% empty). Hard to remove (curved piece boundaries cannot be flush to a straight wall). Left wall negligible (0.07). Tail 0.79.
* **(d) concavity.** Sum(hull − piece)/strip = 10.9 pts (piece/hull = 0.884). Neighbours inside a piece's hull recover only 2.0 pts (hull overlap); 7.8 pts stays empty inside hulls (+ kerf). Hull-level packing is rho = 0.884 × 0.938 (Σhull/strip = 0.938, hull union 0.918). Across sets, rho falls with set concavity: rho = 0.903 − 0.638·concavity (r = −0.61, 30 sets). So concavity is real and costs ~0.6 rho-pt per concavity point, but it is not something a different composition can remove on its own; whatever unrecovered concavity there is, it sits in the interior (6.4 of 7.8 pts).
* Floor estimate [H]: kerf 1.35 + edges ~0.9 + slivers 2.4 ≈ 4.7 pts are close to unavoidable; the addressable pool is ≈ 12–13 pts, almost all inside blocks (interior 12.0 incl. slivers).

### Holes [M]
Per set: 345 holes ≥ 20 mm wide (8.2% of the strip, 1.74 kit-areas in total), median 1224 mm² (0.34% of a kit), p90 4649 mm², p99 12 431 mm², max 5.2% of a kit. Of these 306/set are bigger than the smallest piece of the kit. The two smallest piece types (0.13% and 0.34% of kit area) fit (raster, 15° steps, +2 mm conservative) into ~390 and ~250 distinct fit-regions per set (never 0 in any set). Pieces < 3% of kit area carry only 11.7% of the kit area. Conclusion: shape-wise there are plenty of holes, but the area that the *extra* kit could put in them is capped at ≈ 0.12 kit (see idea R1).

### Which pieces dominate waste [M] (free area attributed to the nearest piece; crude)
| Piece area / kit | piece types | area share % | waste share % | waste/area % |
|---|---|---|---|---|
| < 1% | 132 | 3.4 | 12.4 | 68.6 |
| 1–3% | 63 | 8.3 | 14.0 | 31.9 |
| 3–8% | 79 | 33.0 | 32.7 | 18.8 |
| 8–15% | 48 | 39.2 | 31.5 | 15.2 |
| ≥ 15% | 12 | 16.0 | 9.4 | 11.1 |

Waste is roughly proportional to area for the 3–15% pieces (72% of area, 64% of waste); tiny pieces are over-represented (3.4% area → 12.4% waste) — expected, they are what remains after the big ones are placed, so I would not read this as "tiny pieces are the problem". Convex pieces (<5% concavity) also look bad (46.8% waste/area) for the same reason; piece-level concavity does not correlate with waste/area (r = −0.20), while set-level concavity does (r = −0.61).

## 3. Calibration of what a density gain is worth [M]
`loss_anatomy_elasticity.py` re-runs the 1-D DP on the stored H3e library (best-of-2-seed T80 k=1 and k=2 widths, gap −0.3 mm). Baseline reproduces ACC-2: sum 602 vs 601, mean 0.8496 vs 0.8502. Scaling all block widths by (1−δ):

| width δ | ≈ rho-pts | sum n (601) | mean n/UB | gain |
|---|---|---|---|---|
| 0.5% | 0.4 | 606 | 0.8545 | +0.49 |
| 1.0% | 0.8 | 608 | 0.8594 | +0.99 |
| 1.5% | 1.2 | 610 | 0.8621 | +1.25 |
| 2.0% | 1.7 | 614 | 0.8665 | +1.69 |
| 3.0% | 2.5 | 622 | 0.8759 | +2.64 |
| 4.0% | 3.3 | 627 | 0.8847 | +3.51 |

So ≈ **1.0–1.2 n/UB points per rho-point**. This disagrees with the brief's "+3 pts ⇒ +10 kits, +4 pts ⇒ 0.869": the DP says +3 rho-pts (δ≈3.6%) ≈ +20–25 kits, n/UB ≈ 0.88, and +4 rho-pts ≈ 0.89. (A floor model that only uses the observed leftover tail reproduces +10 at +3, but it is too pessimistic: the library has parity/mix freedom, and independently H3e shows k=1-only width −1.6% ⇒ +1.62 pts.) Also: 1% fewer mm of block width is worth about as much as 1 n/UB pt, which is how all estimates below are converted.

Re-reading H3d with this: it recovered 4–13 mm/boundary ≈ 50–100 mm/set = 0.8–1.7% of length ≈ +0.8–1.7 n/UB pts in expectation ≈ +1.5 kits over its 6 sets; it observed +0 in 5 sets, −2 in one (control bug). That is **inconclusive (underpowered), not negative**.

## 4. Candidate improvements

### I1. Periodic / two-sided-ghost block compression (targets the seam wall effect) — rank 1
* Mechanism: while compressing a k=1 or k=2 block, the container is periodic in x with period P: pieces near the left wall also collide with the block's copies shifted by ±P (ghost copies). The objective is the period P instead of a flat-walled bbox width, so repeated blocks interlock on both sides. DP/compose then use period-P chains (A, A, A, …; A-rot180 chains separately), with plain blocks only at the two ends/tail.
* Gain [H, grounded in M]: seam excess = 1.6 rho-pts ≈ 100 mm/set. Realising 50–70% ⇒ +0.8–1.2 n/UB pts (≈ +5–7 kits on mini_30); upper bound ≈ +1.5–1.8.
* Cost: ~0 extra time if built into the block search (ghost collisions double the checks near the walls only); if done as post-pass with fixed neighbour copies, 15–25 s sequentially per block family (2 families, can run in parallel).
* Risks: needs engine support (jagua-rs has no periodic container; the pinned-neighbour trick via `external/sparrow_lns` is the no-engine-change route, iterate 2×: Jacobi fixed point on the neighbour copies); periodic cells are less flexible than free blocks (not measured); composition is then constrained to chains of the same cell (loses mix freedom unless the library contains several periodic cells, k=1/2 × rot); tail/parity still needs plain blocks.
* Falsification (cheap, ≈ 8 sets × 2 min, run when the machine is free): H3d-style but with **both** neighbours pinned, on existing best k=1 blocks, same total compute as the 80 s baseline. Go if median period/standalone-width ≤ 0.985 (≥ 6 mm for a 420 mm block); kill if ≥ 0.995. Because H3d already showed 4–13 mm per one-sided boundary, a two-sided version should reach the upper end.
* Differs from H3d: both sides pinned (the flat left wall of the block is the one H3d did not attack on its own side), and judged by period, not by n on 6 sets.

### I2. Seam-band parallel window polish (post-compose) — rank 2
* Mechanism: after DP, in each of the ~12 seams free the ~10–15 pieces within ±60–100 mm of the boundary, pin the rest, and minimise the window's right edge with sparrow's compress (windows are disjoint ⇒ run 8 in parallel; savings add because everything to the right shifts left). Targets exactly the 8.3 mm/boundary budget.
* Gain [H]: per-seam saving s mm ⇒ ≈ 12·s mm per set; s = 3 mm ⇒ 36 mm ⇒ +0.6 n/UB pt; s = 5 mm ⇒ +1.0.
* Cost: the whole spare budget (current job_frac 0.8 ⇒ ~15 s unused + part of block time); L4b measured 14.5 s per window round, 48% accepted; with 8 threads ≈ 20–25 s per full sweep over 12 seams, so 2 sweeps.
* Differs from L4b: L4b windows were chosen for the n+1 tail gap and each gained a median 25 mm/300 s; here the windows are at the seams where free fraction is 2.6× the interior, and every seam counts (not only the one closing the n+1 gap), so many small savings accumulate.
* Risk: L4b's own numbers (25 mm/300 s per window, which would be ~1 mm/14 s) are close to the required s ⇒ this may be too slow. Falsify: 3 sets × 12 seams × 1 round (≈ 3 min with 8 threads): median saving per window ≥ 3 mm ⇒ go; < 1.5 mm ⇒ kill.

### I3. Richer block library for tail granularity (k=3,4, hier, rot180) — rank 3 (already measured)
* Measured [E, Q4]: +k3,k4,hier2 +rot180: 0.8545 vs H3f_rot 0.8479 (+0.5–0.7 pts, +5 kits, 0 sets worse) at +25–75% compute; it acts on the *tail/granularity* (0.8–3.4 pts of rounding+tail), not on density. By §3, equal-compute gain may be smaller. Falsify on dev-200 with equal compute (replace one k=1 seed by k=3). It composes with I1/I2.

### I4. Use the spare time for a global warm-start compress of the composed layout — rank 4
* Mechanism: after DP (~85 s today), run sparrow compress from the composed layout for 10–15 s on all pieces.
* Gain [H]: S1 law is +1.1 pt/doubling cold; the composed layout is already at 0.829 (≈ equal to ~330 s of cold sparrow), 15 s more is ≈ 0.06 doubling ⇒ +0.1 rho-pt ≈ +0.1 n/UB (more only if it removes seam waste, which I2 attacks more directly). Cost 15 s; risk low (H1 was +0.8 with a weaker engine, i.e. no catastrophic outcomes, but also nothing large).
* Falsify: `--compress-only` 15 s on 5 composed layouts, require xmax reduction ≥ 25 mm (0.4%). Probably fails; mention only because it costs nothing to try once.

### Rejected (with evidence)
* **R1 hole filling then recompress.** Upper bound: only pieces < 3% of a kit (11.7% of kit area) can plausibly go into existing holes, so the (n+1)-th kit gains ≤ 0.12 kit-length ≈ 45 mm ⇒ ≤ +0.5 n/UB even if everything fits; shape-wise they fit (hundreds of fit-regions), but GHFI 0/30 [E, L4b] and the "bottleneck is large-piece density" argument still hold. Not repeated.
* **R2 pair / cluster pieces into meta-pieces (Elkeran-style pairwise clustering [elkeran2013, DOI 10.1016/j.ejor.2013.06.020; abstract only, algorithm not read]).** Probe [M, 24 rotations × 48 slide directions, gap 1 mm, first-contact]: area-weighted hull ratio single piece 0.886 vs best self-pair (incl. rot180) 0.879 (56 types, 15 sets; only 20% of types improve, by +0.028 on average); cross-type pairs among the 6 largest types: 0.846 vs 0.877 for the two pieces' separate hulls (150 pairs, 10 sets; only 10% improve by > 1 pt). So pairing two pieces by sliding does not reduce hull concavity; sparrow already finds the existing neighbour nesting (2.0 pts hull overlap). Caveat: straight-line first-contact slides only, no deep concave insertion, no triples; so this refutes the cheap form, not every clustering.
* **R3 half-height / 2-row blocks, lattice / double-lattice patterns.** No evidence in these data that they help: wall effects exist at every block regardless of height, density is flat in k (Q4a), k=2 beats k=1 only through fewer walls. A double-lattice reference is not verified in the repo bibliography, so I do not cite it. Only revisit if I1 works (a periodic cell is the lattice idea in 1-D).
* **More time per block / job_frac 0.8 → 0.95.** H3e: T20→T80 = −0.92% width for 2 doublings, i.e. ≈ −0.46%/doubling ⇒ 0.8→0.95 ≈ +0.1 n/UB.

## 5. Ranked recommendation
1. **I1 periodic / two-sided pinned block** (+0.8–1.2 n/UB, ~0 s extra, real engineering) — run its kill test first.
2. **I2 seam-band window polish** (+0.5–1.0 if ≥ 3–5 mm per seam in the available time; cheap test; reuses LNS code). If I1 is built, I2 largely overlaps; if I1 stalls, I2 is the fallback.
3. **I3 library enrichment** (+0.5, already measured, confirm on dev-200 at equal compute).
4. I4 warm compress (+0.1).
Everything else (hole filling, meta-pieces, 2-row, lattice) is not supported by the numbers above. The ceiling from seam removal is ~+1.5–1.8; the other big pool (interior 12 pts: unrecovered concavity 6.4 + inter-hull gaps 5.6) is just "better packing search" and I found no cheap structural lever for it — only compute (−0.46% width per doubling).

## 6. Uncertainties
* Single run (seed 0), 30 sets; class thresholds (30 mm edge, ±20 mm seam, 8/20 mm opening) are arbitrary; seam/edge "excess" assumes the interior density is the right reference (a free-form block also has its own walls).
* 2 mm raster with calibrated shrink: totals match to 0.1 pt but small-hole and fit counts are ±1–2 px sensitive (I report a conservative +2 mm variant).
* Waste attribution by nearest piece is crude. Per-block densities come from block bboxes inferred from output order.
* Elasticity from the DP uses H3e T80 library widths (seeds 0,1) and uniform width scaling; real gains from I1/I2 are non-uniform (only seam-adjacent length).
* Pair probes use only straight first-contact slides; they cannot see deep interlocks.
* The discrepancy with the brief's "+3 pts ⇒ +10 kits" should be settled by running `kas`'s DP (`replay`) with widths scaled — a trivial CPU job.
