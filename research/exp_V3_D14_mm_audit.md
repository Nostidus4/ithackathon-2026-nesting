# V3-D14: millimetre-slack audit of the kas pipeline

Read-mostly audit; no existing file touched. Every number is tagged MEASURED (ran it) or ESTIMATED (derived / read from code).
Scratch: `/private/tmp/claude-501/s/553273331523/scratchpad/d14/` (`nn.py` NN distances, `push.py` greedy left-push, `dxan.py`, `ap.py`).

## Bottom line

1. The *threshold-level* slack (SEP 1.005 vs 1.0, slide target 1.003, f32 YS, jitter, clamp, sparrow offset arcs, strip margins, DP width padding) is **negligible: well under 1 mm per sheet in total** (ESTIMATED, code-read + MEASURED min gaps 1.003). Nothing to gain by tuning those constants.
2. There IS a real, much larger slack: **pieces in the final assembled layout are individually movable to the left**. A greedy exact left-push (each piece slides left until distance 1.0005 mm to its neighbours, order by x, repeated to convergence) shortens the used length by **1.2 to 43 mm (0.02% to 0.77%; mean 0.32%; median 0.25%)** on 10 baseline layouts, and every pushed layout passes `kas validate` (min_gap 1.0005, valid, same n). The slack accrues roughly uniformly along x (about 0.5% of length per block region), so it is a block/seam compaction effect, not an edge effect.
3. Applying it to the n+1 composition would flip about 1 set of dev-50 at the mean gain (19 mm), 2 at 25-33 mm, 5 at the best-case 46 mm (dev-50 sets with excess <= g: see table). Modest but cheap (~150 lines Rust, no solver time).

## Q1. Geometry fidelity inside sparrow / jagua-rs

Read from `jagua-rs-2.0.0` (crates.io source in `~/.cargo/registry/src/*/jagua-rs-2.0.0`) and kas code.

| Item | Where | Finding |
|---|---|---|
| Min separation | `jagua-rs/src/io/import.rs:49-54` | `offset = separation/2`; each item is inflated by SEP/2 = 0.5025 mm (Inflate mode, items), the strip is deflated by the same. Two inflated polygons not overlapping => distance >= SEP. |
| Offset op | `jagua-rs/src/geometry/shape_modification.rs:403-421` | `geo::Buffer` with `LineJoin::Round(0.1)` (0.1 rad per arc segment). Arc vertices lie ON the true arc, so chords are slightly INSIDE the true offset at convex corners: clearance deficit <= r(1-cos 0.05) ~ 0.0006 mm per piece (ESTIMATED), i.e. <= ~0.0013 mm per pair, absorbed by the 0.005 margin (SEP 1.005). Not an outer approximation, adds no slack. |
| Simplification | `sparrow/src/config.rs:97` `poly_simpl_tolerance: Some(0.001)`; `shape_modification.rs:25-60`, `original_shape.rs:35-48` | Area-ratio tolerance 0.1%; in Inflate mode result is a SUPERSET (outward only) and its bbox never exceeds the original. Extra clearance ~ 0.001*A/P per piece: p10/median/p90 of A/P over 100 pieces of 8 dev sets = 5.9/23.4/43.5 mm => 0.006/0.023/0.044 mm mean outward displacement (ESTIMATED from MEASURED A/P, `ap.py`). Small. |
| Narrow-concavity closing | `config.rs:98` `(0.01, 0.01)`; `original_shape.rs:39-45` | Closes concavities up to 1% of diameter and 1% of area with a straight edge (Inflate => superset). Local extra "dead" area up to 0.01*A/P = 0.06/0.23/0.44 mm equivalent (ESTIMATED). It forbids interlocking into narrow notches; this is real but local and algorithmic (a different knob; the D9 branch exposed `KAS_SIMPL_TOL` only for the simplification tolerance, see below). |
| Surrogates / poles | `config.rs:90-93`, `sp_surrogate.rs` | Poles are inscribed circles used for fail-fast collision tests (pole in shape => inside); they only accelerate rejection, they do not change feasibility. No slack. (read, not measured) |
| f32 | `kas-blocks/src/lib.rs:12-14` | SEP margin 0.005 mm, YS 0.003 mm. f32 error at x~500 is ~3e-5 mm; at x=6000 ~5e-4 mm. Margin dominates. |
| strip fit | `jagua-rs/src/probs/spp/entities/problem.rs:52-63` | `fit_strip` pads x_max by 1.00001 (0.005 mm on a 500 mm block) plus offset; but kas measures block width from true vertices (`kas-blocks/src/convert.rs:60-75`, `x_range`), so this padding never reaches the DP. |

D9 (`.claude/worktrees/v3-d9/research/exp_V3_D9_engine_flags.md`): I read the header/setup only (knobs `KAS_SAMPLES`, `KAS_POLES`, `KAS_SIMPL_TOL`; 12 paired runs, noise ~0.7-1% per run so only effects >= ~0.6% detectable). I did not extract a simplification result from it; given the estimate above (<= 0.05 mm per piece) a simplification-tolerance change cannot be worth more than a few tenths of a mm per contact chain. Not re-run.

## Q2. Nearest-neighbour distances on 10 baseline layouts (MEASURED, `nn.py`, shapely 2.2)

Layouts `results/bench/dev200/s0/new/<set>.json` (these are the committed n-kit layouts, not the n+1 plan). "pairs" = piece pairs with distance < 3 mm.

| set | n kits | pieces | min NN | median NN (mm) | pairs<1.01 | 1.01-1.05 | 1.05-1.3 | 1.3-3 | xmax (mm) |
|---|---|---|---|---|---|---|---|---|---|
| 000847 | 19 | 532 | 1.0030 | 1.107 | 17 | 72 | 253 | 406 | 5922.01 |
| 000295 | 32 | 1056 | 1.0030 | 1.063 | 44 | 192 | 856 | 825 | 5995.96 |
| 000173 | 19 | 570 | 1.0030 | 1.153 | 38 | 45 | 233 | 396 | 5967.16 |
| 000408 | 16 | 512 | 1.0031 | 1.111 | 19 | 72 | 252 | 364 | 5942.92 |
| 000468 | 24 | 336 | 1.0031 | 1.111 | 46 | 96 | 144 | 96 | 5959.02 |
| 000888 | 12 | 276 | 1.0030 | 1.211 | 22 | 24 | 96 | 192 | 5921.06 |
| 000583 | 8 | 312 | 1.0030 | 1.120 | 14 | 24 | 112 | 230 | 5633.37 |
| 000720 | 9 | 279 | 1.0031 | 1.168 | 7 | 23 | 149 | 208 | 5919.51 |
| 000565 | 17 | 391 | 1.0030 | 1.076 | 24 | 68 | 185 | 220 | 5942.92 |
| 000598 | 7 | 259 | 1.0031 | 1.061 | 21 | 40 | 166 | 175 | 5990.39 |

Reading: the global minimum sits exactly at 1.003 (the slide target), but only 5-27% of pieces have NN < 1.01 and only 19-43% have NN < 1.05; the typical "adjacent" pair is at 1.05-1.3 mm. So contacts are not saturated in x: horizontal slack exists.

### Greedy left-push (MEASURED, `push.py`)
Algorithm: repeat passes; pieces ordered by xmin; for each, slide left (sphere-tracing step `max(d-1.0005, 0.05)`, then 14 bisections at first contact) until distance 1.0005 mm to any other piece or x=0; stop when a pass moves nothing. Pure x translations, vertices otherwise untouched. Validated with `kas validate --instance data/official_repo/train/<set>.json --output out_<set>.json --json`: all 10 `valid:true`, `n_errors:0`, `min_gap` 1.0005, same n.

| set | xmax before | xmax after | gain mm | gain % | excess (log) | note |
|---|---|---|---|---|---|---|
| 000847 | 5922.01 | 5905.02 | 17.0 | 0.287 | 35.99 | converged |
| 000295 | 5995.96 | 5989.48 | 6.5 | 0.108 | 58.85 | 8 passes |
| 000173 | 5967.16 | 5941.55 | 25.6 | 0.429 | 49.30 | converged |
| 000408 | 5942.92 | 5929.82 | 13.1 | 0.220 | 21.73 | 8 passes |
| 000468 | 5959.02 | 5957.81 | 1.2 | 0.020 | 33.65 | 8 passes |
| 000888 | 5921.06 | 5888.59 | 32.5 | 0.549 | 15.46 | converged |
| 000583 | 5633.37 | 5590.01 | 43.4 | 0.769 | 42.19 | converged (10 passes) |
| 000720 | 5919.51 | 5892.42 | 27.1 | 0.458 | 69.08 | 8 passes |
| 000565 | 5942.92 | 5929.66 | 13.3 | 0.223 | 75.14 | 8 passes |
| 000598 | 5990.39 | 5983.26 | 7.1 | 0.119 | 808.00 | 8 passes |

Mean piece displacement 6-25 mm (max 25-114 mm). Per-x-bin mean displacement (`dxan.py`) rises almost linearly: 888 from 6 mm (x<500) to 38 mm (x>5500); 583 from 3 to 38 mm; 847 from 3 to 19 mm. I.e. slack is spread over the whole sheet (about 3 mm per ~500 mm), consistent with per-block / per-seam looseness. The first bin (first block, flush at x=0) already moves ~3-6 mm on average, so at least part of it is INTRA-block looseness (sparrow compress stops at a feasible width; non-critical pieces are not jammed), not only seams. I could not split intra-block vs seam exactly (block boundaries are not in the output JSON; the snapshot `blocks` field needs a full run). Open item.

Caveat: this is the n-kit layout. The relevant layout is the n+1 composition (not produced). Transfer to it is ESTIMATED by taking the same fractional gain.

## Q3. Seams, walls, margins

| Question | Answer (code) |
|---|---|
| Blocks abutted by bbox or true contact? | True contact. `assemble_until` (`kas-compose/src/lib.rs:216-231`) slides each block left from `placed.bb[2]+GAP+0.01` in 3 mm steps (`STEP`) until the first pair closer than `TARGET = 1.003` by `exact_polygon_distance`, then 14 bisections (resolution 3/2^14 = 0.0002 mm). So seams interlock as far as a rigid horizontal translation allows. MEASURED: log `min_gap=1.00300..` on every commit, global min NN 1.0030-1.0031 on all 10 layouts. Seam slack in the threshold sense: 1.003 - 1.0005 = 0.0025 mm per seam (MEASURED/ESTIMATED), ~0.03 mm per sheet. |
| Fixed margin between blocks? | No fixed margin. Only `GAP + 0.01` as the slide START, which is irrelevant as the slide goes left to contact. |
| Rigid-slide limitation | The mover is rigid and only translates in x; a seam can never use a notch deeper than the first contact. This is the structural cause of the 0.1-0.8% slack in Q2 (pieces of block B can move into voids of block A individually). |
| safety clamp | `kas-core/src/safety.rs:21-60`: rigidly shifts pieces protruding from [0,L]x[0,W] by at most 1e-3 mm. Cost <= 1e-3 mm, only where needed. |
| jitter | `safety.rs:117-170`: each piece gets an extra rotation of 1e-8..5e-8 rad about its centroid (levels 1e-9 apart), re-shifted to stay in bbox limit. Displacement ~ 5e-8 * radius(<=300 mm) = <= 1.5e-5 mm. Cost: effectively 0 per sheet. (`JIT_MARGIN=2.0` only picks which pieces need distinct levels.) |
| Strip top/bottom margin | `kas-blocks/src/run.rs:89` `strip_height = W + 2*SEP - 2*YS`, convert subtracts SEP-YS: pieces can touch y = YS = 0.003 and y = 1500-0.003 (MEASURED ymin 0.003-0.13, ymax 1499.87-1499.997; the 0.128 etc. just means no piece touches). Loss 0.003 mm in height, irrelevant. |
| First block flush at x=0? | Yes: `normalise_block` sets xmin=0 (`convert.rs:69-75`), MEASURED xmin = 0.0000 on all 10. |
| Can last piece touch x=6000? | Yes: `compose_best_until` accepts `hi <= l` with l = 6000 exactly (`lib.rs:316-318`, no padding). |

## Q4. DP / tail

* DP widths are the exact vertex extent `xmax-xmin` of the placed (materialised) block (`convert.rs:60-75`), not sparrow strip width, not padded. `Lib::min_extent` (`kas-compose/src/lib.rs:167-215`) uses `length = x_last_origin + width`.
* Offsets: `pair_offset` = `slide_left` to target 1.003, same procedure as assembly. h3f note (`research/exp_H3f_tail_slack.md`): DP pair offsets equal the real assembly on 12 instances (0 mm difference).
* `excess` (`sched.rs:339-349`, `excess_for`, `lib.rs:249-253`) = DP length of the cheapest n+1 plan minus l, same exact widths, no padding. Note: the log value is printed at the START of phase B, so later tail improvements are not reflected (ESTIMATED staleness).
* One structural gate: `dp_compose` / `compose_best_until` only assemble plans with DP length <= l (`lib.rs:243, 311`). Since assemble slides against the union of all placed polygons (could be shorter than the pairwise-DP sum; h3f says equal in practice), and no compaction runs afterwards, any plan with excess in (0, slack] is never assembled. A final compaction stage needs this gate relaxed to `length <= l + slack_cap` and the true extent checked after compaction.
* Tail (`sched.rs:319-390`): narrows dominant blocks by `excess/c + 0.3` mm and re-runs sparrow compress; applies only when excess <= 0.5% of L (30 mm). It works at block level, so a final compaction would be complementary (same order of size: 15-45 mm).

## Q5. Slack table (per 6000 mm sheet)

| # | Source | mm / sheet | Label | Safe vs checker (>= 0.999999) | Change to remove |
|---|---|---|---|---|---|
| 1 | SEP 1.005 vs 1.000 (sparrow margin) | ~0.1-0.2 (0.0045 x ~20-40 contacts in the tightest chain) | ESTIMATED | Yes down to ~1.002 (f32 + arc deficit 0.0013) | `kas-blocks/src/lib.rs:11` const; but would require re-tuning; not worth it |
| 2 | slide TARGET 1.003 vs 1.0005 | ~0.03 (0.0025 x ~10 seams) | MEASURED min gap 1.003 / ESTIMATED sum | Yes | `kas-compose/src/lib.rs:12` const |
| 3 | Offset arc chord, f32, YS, clamp, jitter, fit_strip pad | < 0.01 total | ESTIMATED | n/a (already inside the margins) | none |
| 4 | Simplification superset (0.1% area) | 0.006-0.044 mm per piece, a few tenths mm per chain | ESTIMATED | Safe to remove, but needs engine knob (`KAS_SIMPL_TOL` exists on the D9 branch) and costs sparrow speed | knob only; gain too small to verify |
| 5 | Concavity closing (1%/1%) | local, <= 0.06-0.44 mm equivalent per notch; sheet-level effect unknown | ESTIMATED | Safe | `config.rs:98` const; D9-style paired test needed, noise 0.7-1% would hide it |
| 6 | Loose pieces in the assembled layout (intra-block + seam interlock) | **1.2-43 mm, mean 19, median 15 (0.32% / 0.25% of length)** | **MEASURED** (10 layouts, all validated) | Yes: pushed to 1.0005 mm exact, `kas validate` valid | New `compact_left()` in `kas-compose` (or `kas-core`), ~150 lines Rust: iterate pieces by xmin, per-piece slide with `exact_polygon_distance` (already exists, `kas-core/src/geom.rs`), same bbox pruning as `too_close` (`lib.rs:42-77`); call it in `compose_best_until` after `assemble_until`; relax the gate `p.length <= l` to `<= l + ~50`; run before `finalize_layout` so jitter/clamp/validate still apply. Cost: python 1-12 s for 300-1000 pieces, Rust expect << 1 s. |
| 7 | Block top/bottom/first/last edge margins | 0.003 | MEASURED | Yes | none |

Further untested extension of #6 (not measured): also allow small y moves / rotations in the compaction (a real "separator" polish); likely larger than the pure x-push.

## Dev-50: how many sets gain a kit if slack is removed (ESTIMATED)

Method: excess = last `phase B ... excess=` per set in `results/bench/dev200/s0/new/<set>.log` for the 50 sets of `results/dataset_analysis/dev50.json` (MEASURED from logs; value is at phase-B start). A set gains a kit if excess <= recovered mm. Sorted smallest excess: 15.46 (888), 21.73 (408), 33.65 (468), 35.99 (847), 42.19 (583), 49.30 (173), 58.85 (295), 69.08 (720), 70.58 (026), 75.14 (565) ...

| recovered mm | sets gaining a kit (of 50) | meaning |
|---|---|---|
| items 1-5 only (< 1) | 0 | threshold constants are worthless |
| 15 (median push gain 0.25%) | 0 (888 at 15.46 just misses) | |
| 19 (mean 0.32%) | 1 (888) | |
| 25-33 | 2 (888, 408) | |
| 46 (best-case 0.77% as set_000583) | 5 (+468, 847, 583) | upper end, not typical |
| 60 | 7 | beyond what was measured |

Per-set check on the 10 measured sets using each set's own gain scaled to the n+1 length (gain% x 6000): only 888 (33 mm vs 15.5) and 583 (46 mm vs 42.2) would flip, i.e. 2 of 10, both assuming the gain transfers to the n+1 layout. Honest range for dev-50: +1 to +3 kits sets (2-6% of sets), i.e. about +0.02 to +0.06 kit/set. Real, safe, cheap, but not a game-changer; stacking it on tail blocks narrowing (which attacks the same excess) is plausible since both are independent mm sources.

## Commands run (about 15 runs)
* read: `kas/crates/{kas-blocks,kas-compose,kas-core}/src/*.rs`, `sparrow/src/config.rs`, `jagua-rs-2.0.0/src/{io/import.rs,geometry/shape_modification.rs,geometry/original_shape.rs,probs/spp/entities/problem.rs,probs/spp/io/import.rs}`, `.claude/worktrees/v3-d9/research/exp_V3_D9_engine_flags.md` (header), `research/exp_H3f_tail_slack.md`.
* `python3.12 -m venv v && pip install shapely numpy` in the scratch dir.
* `v/bin/python nn.py <10 sets>` (1 s).
* `v/bin/python push.py <set> 8` x10 (chain.sh) then `kas validate ... --json` on each; `push.py set_000583 30`, `push.py set_000847 40`, `set_000888 40`, `set_000173 40` (convergence check, each <= 12 s, 1 thread).
* `dxan.py`, `ap.py` (analysis only), log grep for `excess=`.
