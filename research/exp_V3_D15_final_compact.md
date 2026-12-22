# V3-D15: final per-piece compaction of the composed sheet (squeeze n+1 under 6000)

Issue #32, branch `algo/v3-d15-final-compact`. Motivation: `research/exp_V3_D14_mm_audit.md` (assembled layouts still have individually movable pieces). Everything below is MEASURED unless tagged ESTIMATED. Raw results: `results/v3_d15/*.json`; scripts: `experiments/v3_d15/`.

## What was built (all behind flags, default behaviour unchanged)
* `kas-compose/src/compact.rs`: greedy compaction. `xpush` = sweep pieces by increasing x, slide each left to exact distance TARGET (1.003 mm; sphere tracing + bisection with `exact_polygon_distance`, bbox pruning), to convergence. `full` adds, per piece, y shifts (0.5-8 mm, both signs, and slide-to-contact up/down) and rotations (0.5, 1, 2 deg about the centroid), accepted only if the piece's right edge ends >= 0.02 mm further left after the follow-up x-push; rounds repeat. Deterministic, deadline-aware, self-verifying (returns the input if its own pairwise check fails).
* `kas-compose/src/lp.rs`: LP compaction, Li-Milenkovic style, translation only. Pieces are split once into convex parts (ear clipping + greedy convex merge). For every pair of parts closer than `R = tg + 2 sqrt2 * trust` the separating line through their closest points gives a constraint linear in the two translations that stays valid for any translation; one LP minimises the right extent (+ tiny left-push term) with trust region 5 mm, y inside the sheet, x >= 0; apply, exact check (halve step up to twice), re-linearise until gain < 0.05 mm. Solver: `clarabel` (interior point; new dependency of kas-compose). Separation used in the LP: 1.002 mm, exact check requires >= 1.0015 (checker needs 1.0).
* `kas-compose/src/slp.rs`: sequential LP with vertex-to-feature constraints and optional rotation (small-motion model `v(p) = dt + dtheta J (p - c)`, drift and tilt-cross-term margins, adaptive trust region, rotation variable scaled by 100).
* `lib.rs`: `compose_squeeze_until` (plans for more kits whose DP length exceeds L by <= slack are assembled, compacted with stop at L - 0.01, accepted only if the compacted extent <= L), `SqueezeMethod` (greedy | lp | lp+greedy | slp | slp-rot). `sched.rs`: after every compose, if the flag is on and no equal result was tried before (fingerprint of the block library), try to squeeze; commit goes through `finalize_layout` + exact validator, unchanged. Also covers the tail phase because tail composes call the same function.
* CLI: `--final-compact`, `--compact-slack MM` (60), `--compact-time S` (12, cap of one compaction), `--compact-method` (lp). Offline: `kas compact --instance I --layout L --out O --compact-mode xpush|full|lp|lp+full|slp|slp-rot [--compact-time S]` (prints a JSON line; output goes through `finalize_layout`). Hook: `KAS_DUMP_PLAN=DIR` writes each assembled n+1 plan before compaction (measurement only).
* Tests: 8 unit tests in kas-compose (no overlap, monotone extent, idempotent, deterministic, deadline/stop_at, convex-part area, LP/SLP validity); `cargo test --release` passes for the workspace.

## Stage 1: offline compaction of the 50 dev-50 baseline layouts (results/bench/dev200/s0/new, n-kit layouts), used length reduction in mm
| mode | mean mm | median | min | max | mean s | max s | valid, same n |
|---|---|---|---|---|---|---|---|
| xpush | 14.6 | 14.1 | 0.6 | 37.0 | 1.9 | 6.5 | 50/50 |
| full | 21.2 | 19.3 | 1.1 | 50.7 | 7.6 | 23.9 | 50/50 |
| lp | 54.6 | 47.6 | 16.0 | 125.9 | 9.8 | 26.1 | 50/50 |
| lp+full | 54.6 | 47.6 | 16.0 | 125.9 | 1.3 | 3.1 | 50/50 |

`lp+full` = LP then greedy; `mean s` of that row is the greedy part only; greedy after LP adds 0.03 mm median. 100% of outputs validate with `kas validate` and keep n. Runtimes were taken under machine load 10-25 (other benchmarks running), so seconds are pessimistic. Per-set table in `results/v3_d15/stage1.json`.
Relative length: LP median 47.6 mm = 0.79% of 6000; x-push 0.24%; full greedy 0.32%.
ESTIMATED flips if the n-layout gain transferred to the n+1 plan (compare with the baseline phase-B excess of the same set): x-push 1 of 50 sets, full greedy 2, LP 7 (set_000173, 408, 583, 720, 809, 847, 888). Stage 2/dump results below show the transfer is much worse than 1:1.

## Stage 2: full solver, `--time 100 --seed 0 --threads 2`, flag (`--final-compact --compact-slack 120 --compact-time 12 --compact-method lp`) vs no flag, same binary, sequential, alternating order; 16 dev-50 sets with the smallest baseline excess
| set | UB | n base | n flag | util base | util flag | excess (phase B, base log) | compactions: n, excess before -> after, s | squeeze commit | valid | load b/f |
|---|---|---|---|---|---|---|---|---|---|---|
| set_000888 | 15 | 12 | 12 | 0.7838 | 0.7838 | 68.9 | 12: 41->-4, 2.4s; 13: 116->76, 4.0s; 13: 116->62, 8.5s (+6 more) (total 58.2s) | True | True | 11.8/11.9 |
| set_000408 | 20 | 16 | 16 | 0.7890 | 0.7890 | 110.37 | 16: 63->-2, 9.2s; 17: 109->58, 12.0s; 17: 96->31, 12.0s (+2 more) (total 50.5s) | True | True | 11.8/11.8 |
| set_000468 | 29 | 24 | 24 | 0.8237 | 0.8237 | 165.81 | 24: 37->-3, 1.6s (total 1.6s) | True | True | 11.7/11.7 |
| set_000847 | 23 | 19 | 19 | 0.8163 | 0.8163 | 185.28 | 19: 90->40, 12.1s; 19: 93->43, 12.1s; 19: 4->-1, 0.9s (total 25.0s) | True | True | 11.9/11.7 |
| set_000583 | 10 | 8 | 8 | 0.7346 | 0.7346 | 73.74 | 9: 119->67, 8.4s; 9: 92->59, 5.8s; 9: 98->64, 11.7s (+2 more) (total 33.2s) | False | True | 12.0/11.5 |
| set_000173 | 22 | 19 | 19 | 0.8363 | 0.8363 | 128.1 | 19: 29->-1, 1.8s; 20: 119->93, 5.3s (total 7.1s) | True | True | 11.6/11.4 |
| set_000295 | 36 | 32 | 32 | 0.8812 | 0.8812 | 152.19 | 32: 113->41, 12.0s; 32: 113->66, 9.6s; 32: 8->-2, 0.8s (total 22.4s) | True | True | 9.9/10.1 |
| set_000720 | 11 | 9 | 9 | 0.7652 | 0.7652 | 205.9 |  (total 0.0s) | False | True | 10.6/11.7 |
| set_000026 | 33 | 28 | 28 | 0.8252 | 0.8252 | 129.46 | 28: 111->22, 12.0s; 28: 114->-2, 8.2s (total 20.3s) | True | True | 11.3/11.1 |
| set_000565 | 20 | 17 | 17 | 0.8179 | 0.8179 | 170.61 | 17: 23->-2, 1.2s (total 1.2s) | True | True | 11.6/11.6 |
| set_000809 | 17 | 14 | 14 | 0.7860 | 0.7860 | 213.66 | 14: 70->6, 9.0s; 14: 70->22, 10.0s (total 19.0s) | False | True | 11.9/11.7 |
| set_000128 | 33 | 28 | 28 | 0.8261 | 0.8261 | 188.53 | 22: 78->-2, 11.1s; 28: 73->23, 12.0s; 28: 73->23, 12.0s (+1 more) (total 41.5s) | True | True | 11.5/11.7 |
| set_000801 | 39 | 33 | 33 | 0.8345 | 0.8345 | 125.08 | 29: 46->-4, 4.5s; 33: 118->46, 12.0s; 33: 43->-2, 7.2s (total 23.8s) | True | True | 11.8/11.6 |
| set_000287 | 14 | 11 | 11 | 0.7697 | 0.7697 | 77.23 | 12: 115->83, 5.9s; 12: 109->64, 4.2s; 12: 116->83, 5.7s (+8 more) (total 52.0s) | False | True | 11.2/11.7 |
| set_000621 | 19 | 16 | 16 | 0.8030 | 0.8030 | 94.16 | 16: 30->-0, 1.1s; 17: 118->87, 2.9s; 17: 105->82, 2.5s (+12 more) (total 31.5s) | True | True | 11.0/11.6 |
| set_000549 | 11 | 9 | 9 | 0.7560 | 0.7560 | 273.8 |  (total 0.0s) | False | True | 11.0/11.7 |

flag vs base: wins 0, ties 16, losses 0; kits gained 0

Result: 16 ties, 0 wins, 0 losses, 0 invalid. NOTE the setup is weaker than the 8-thread baseline the sets were selected on: with 2 threads there are only 2 block slots of 1 worker (`plan w=1 slots=2`) instead of 4 slots of 2 workers, and the n+1 plan excess at phase B is 69-274 mm instead of 15-110 mm. `load b/f` is the 1-min load average at the start of each run (machine shared with other benchmarks; 8 cores). Load was > 12 for part of the runs (max wait per run 8 min, then run anyway; the first 5 runs (888, 408, 468) used a 30 min cap).
Squeeze commits that appear ("squeeze committed") are n equal to the final n of the base run (it reached the same n earlier through compaction, not more kits).

## Method comparison on real n+1 plans (assembled, not compacted; dumps from the stage-2 flag runs)
Only plans within slack and with n = base n + 1 exist for 6 of the 16 sets (the coordinator's list: 173, 408, 583, 888 are covered; 468 and 847 never produced an n+1 plan within slack at 2 threads). mm gained (extent reduction); success needs gain >= excess.
| set | n+1 | excess | xpush | full greedy | LP | SLP transl. | SLP rot | LP s | LP gain on the n-layout (stage 1) |
|---|---|---|---|---|---|---|---|---|---|
| set_000173 | 20 | 118.7 | 5.8 | 5.8 | 26.4 | 26.3 | 0.4 | 10.7 | 88.5 |
| set_000287 | 12 | 87.8 | 13.2 | 13.2 | 40.6 | 40.5 | 2.4 | 5.9 | 98.7 |
| set_000408 | 17 | 79.1 | 9.2 | 21.5 | 62.1 | 63.4 | 1.2 | 12.6 | 73.7 |
| set_000583 | 9 | 92.1 | 13.9 | 15.7 | 34.4 | 34.2 | 2.9 | 13.7 | 77.8 |
| set_000621 | 17 | 78.1 | 10.4 | 10.5 | 19.3 | 19.1 | 2.4 | 2.1 | 50.7 |
| set_000888 | 13 | 84.4 | 19.2 | 21.0 | 33.7 | 34.5 | 1.4 | 5.0 | 83.6 |
SLP translation runs 6-41 s (slower than LP, same gain). 0 of 6 plans rescued by any method (best LP 62 mm vs excess 79). The LP gain on an n+1 plan is only 25-85% (median ~40%) of its gain on the n-kit layout of the same set: the DP picks the tightest block sequence, so less loose material remains than in a generic n layout.

## SLP with rotation: negative / unresolved
Implemented per the orchestrator spec (see slp.rs). On the same 6 plans it gains only 0.4-2.9 mm, and on set_000888's n layout 5 mm vs 87 mm translation-only. Cause: the exact check (the gate) rejects the first-order steps: violations of 0.001-0.1 mm persist even with rot trust 0.02 deg and trust 0.5 mm (curved 80-vertex pieces); the adaptive trust shrink then gives up. I did not find the exact cause (the tilt cross term and arc drift margins did not remove it); treat the rotation model as unvalidated, not as evidence that rotation cannot help. The greedy 0.5-2 deg rotations did contribute (full vs xpush: +6.6 mm mean offline) but little on n+1 plans.

## Verdict
* Literal criterion (>= 1 kit on >= 2 of 16 sets, no losses, no invalid): **KILL at this operating point** (0 gains, 2 threads, 100 s).
* But the technique itself is real: LP compaction gains 2.6x the greedy moves (median 47.6 vs 19.3 mm offline; 54.6 vs 21.2 mean) and every output validates. It is too small to close the n+1 excess of the 2-thread runs (>= 69 mm, plans 78-119 mm). At 8 threads the n+1 excess is 15-110 mm (baseline logs); if n+1 plans compress like the 6 measured (LP 19-62 mm), only the sets with excess below ~35-60 mm flip (ESTIMATED 2 of the coordinator's six: 888 and 408; 583/173 would not). That needs a paired 8-thread run on an idle machine, which was not possible here (2-thread cap, load 10-25).
* Cost of the flag: 1-13 s of one extra core per attempted squeeze (LP), one attempt per distinct block library; harmless when it fails (fallback path untouched, commit still gated by finalize_layout + validator).
* Suggested follow-up: (1) paired 8-thread `--time 100/300` run of `--final-compact --compact-method lp` on dev-50 (command below); (2) make the LP faster (warm start, restrict to the right 30% of the sheet, larger trust) since rescued plans need all gain within the time budget; (3) fix/validate the rotation model before judging rotation.

`python3 experiments/v3_d15/stage2.py kas/target/release/kas SETS.json OUT --train data/official_repo/train --time 100 --threads 8 --slack 120 --compact-time 20 --method lp`

## Unverified / caveats
* No paired run at 8 threads; stage 2 is under-powered by design of the 2-thread cap. Timing under load 10-25.
* Default path identity: the no-flag code path is unchanged (wrapper calls the old function), checked by reading, and stage-2 base runs were valid; I did not compare byte-identical outputs (threads make runs non-deterministic anyway).
* Circle pieces are compacted as their circumscribed proxy polygons (conservative); no circle instance was tested.
