# V3-D23: structure-changing moves inside blocks (interim write-up)

Branch `algo/v3-d23-structure-moves` (from `algo/v3-int-bundle` 3a3d9c4). Source: `kas/crates/sparrow/src/optimizer/structure.rs` (new), hooks in `explore.rs`, `compress.rs`, `mod.rs`, knobs in `config.rs`. All behind env flags; absent = old code path (no RNG draw is added when flags are off: the explore hook is guarded by `lns_n > 0`, the compress hook by `lns_n > 0 || raster_n > 0`).

## Methods
* **A. Group ruin-and-recreate (`KAS_LNS=g`)**: seed piece (random large / one of the 4 right-most / most concave large piece) + its g nearest neighbours (by boundary gap estimate) are removed and re-placed with a new neighbour relation: cyclic permutation of the group's centroid slots, or uniform re-sampling of positions in the group's bounding box (50/50), each piece with probability 1/2 getting a random allowed rotation. Then normal GLS separation runs. Used (i) in exploration instead of the pairwise swap with probability `KAS_LNS_EXPL_P` (default 0.5), (ii) in compression after `KAS_STRUCT_STALL` (default 3) consecutive failed shrink attempts, with probability `KAS_STRUCT_P` (default 0.25), applied to the shrunk layout before `separate` (accepted = the separation reaches zero loss = standard sparrow acceptance, the best layout is only replaced by a feasible narrower one).
* **B. Raster penetration relocation (`KAS_RASTER=n`, `KAS_RASTER_CELL` mm (8), `KAS_RASTER_CUT` (0.5))**: same stall trigger as A(ii). Once per invocation: occupancy-count grid of the whole block (cell 8 mm), a piece chosen (75 %: weighted by free cells within 40 mm of its bbox among larger-than-median pieces; 25 %: one of the 4 right-most), removed from the map; for up to 6 rotations (current, +180, 4 random allowed) its raster mask is slid over every valid centroid cell; positions with overlap <= 50 % of the mask are candidates; the best n spatially separated ones (> 0.4 diameter apart, not near its current spot) are each handed to separation (layout restored between candidates); first success wins. Map build cost measured: ~20 ms per call (smoke test), 25 calls in the 16 ras runs.

## Protocol
8 sets (232, 438, 422, 441, 227, 621, 468, 173), k=2, T=60 s, 2 workers, seeds 0 and 1 (16 pairs), `blk batch --jobs 1`, arms interleaved per (seed, set) by `experiments/v3_d23/run_d23.sh`; baseline env `KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9`, treatment = baseline + flag. Machine shared; evals/s is therefore NOT comparable across arms run at different times. Results `results/bench/v3_d23/k2/<arm>/` (gitignored). Analysis: `experiments/v3_d23/summ_d23.py ROOT BASE ARMS..` (ratio = width/width_base, bootstrap CI of geo-mean, W/T/L with 0.5 % band).

Arms: `lns` = `KAS_LNS=3`; `lns2` = `KAS_LNS=3 KAS_STRUCT_STALL=1 KAS_STRUCT_P=0.5 KAS_LNS_EXPL_P=1.0`; `ras` = `KAS_RASTER=4 KAS_STRUCT_STALL=2 KAS_STRUCT_P=0.25`. `default` (first run, older binary build, 10:41-11:13) and `default_b` (same code as lns2/ras, run last 11:47-12:02) are two runs of the identical baseline config.

## Results (k=2, T=60 s, 16 pairs)
Versus `default` (first baseline run):
| arm | median ratio | geo-mean | 95 % CI | W/T/L (0.5 % band) |
|---|---|---|---|---|
| lns | 0.9974 | 0.9959 | [0.9914, 0.9997] | 5/8/3 |
| lns2 | 0.9969 | 0.9983 | [0.9943, 1.0030] | 7/7/2 |
| ras | 0.9985 | 0.9960 | [0.9920, 0.9999] | 5/10/1 |
| default_b (same config as default) | 0.9983 | 0.9957 | [0.9912, 0.9998] | 4/10/2 |

Versus `default_b` (baseline re-run, adjacent in time to lns2/ras):
| arm | median ratio | geo-mean | 95 % CI | W/T/L |
|---|---|---|---|---|
| lns | 1.0000 | 1.0001 | [0.9962, 1.0040] | 4/7/5 |
| lns2 | 1.0009 | 1.0026 | [0.9982, 1.0074] | 4/7/5 |
| ras | 0.9997 | 1.0003 | [0.9983, 1.0029] | 1/14/1 |

The baseline re-run alone differs from the first baseline run by 0.9957 (CI excludes 1): that is the run-to-run / machine-load drift of this design, and it is as large as every apparent gain. Against either baseline no arm reaches the keep gate (ratio <= 0.99 with CI excluding 1). Conclusion: no measurable effect of A or B on width at k=2, T=60 s; effect, if any, is below ~0.5 %.

Move statistics (all 16 runs of the arm): lns: exploration group moves 37 tried / 11 recovered feasibility, compression 2 tried / 0 accepted (stall rule 3 + p 0.25 almost never fires, since a failed attempt costs seconds). lns2: exploration 79/23, compression 60/7 (11.7 % of compression structure attempts succeed; successes are narrower-by-one-step accepts, i.e. the normal acceptance). ras: 25 invocations, 33 candidates tried (1.3 per call: few positions pass the 50 % overlap cut), 6 successes (18 % of candidates). Raster cost: ~20 ms map build per call, negligible; the time cost is the separation runs (each candidate = one full separation attempt, same price as an ordinary failed compress attempt). evals/s ratios in the table are dominated by load drift (default_b/default evals/s = 1.39); per-arm vs default_b: lns 0.74, lns2 0.88, ras 0.90 (noisy; separate attempts do not change evals per second by construction, so these mostly reflect load).

## Why little effect (analysis, not tested further)
* Void analysis says the loss is contour interlocking in narrow channels (<40 mm: 14.7 of 17.4 pp); relocating one piece into an existing hole cannot remove such channels, and permuting 3-4 neighbours rarely finds a better relation than GLS already has after many separations.
* The compression phase accepts only strictly feasible narrower layouts at a width reduced by 0.001-0.05 %; a structure move that first adds overlap must be repaired inside the same separation budget (strike limit 5 x 100 iterations), so most attempts fail like ordinary ones (88 % failure for LNS in compression).
* Raster candidates are few and 8 mm cells cannot resolve gaps (items already sit 1 mm apart), so "moderate overlap" candidates are mostly the neighbour's own interior.

## Not done / unverified
* k=3 T=180 confirmation not run (no variant passed the k=2 screen). No improved variant of B (more candidates, lower cell size, larger P) was run; time quota. Suggested: `KAS_RASTER=6 KAS_RASTER_CELL=5 KAS_STRUCT_STALL=1 KAS_STRUCT_P=0.5 KAS_RASTER_CUT=0.7`.
* "Default output unchanged vs the bundle binary" was argued from the code path (flags off draw no RNG and take no new branches) but NOT verified with a full `kas` run.
* `cargo test --release`: sparrow (1), kas-blocks (3+9), kas-compose/kas (4) pass; `kas-core` tests `instances_match_python`, `malformed_inputs_never_panic`, `write_output_matches_python` fail because they read data files that are absent in this worktree (No such file or directory) - unrelated to this change (kas-core untouched).
* Interaction with D22 orientation-restricted types: moves use `allowed_poses`/`convert_sample_to_closest_feasible`, so restricted rotation sets are respected by construction; not tested on that branch.
