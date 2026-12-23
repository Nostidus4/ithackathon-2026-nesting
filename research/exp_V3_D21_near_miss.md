# V3-D21: near-miss closer (final stage: multi-candidate, iteration, load fix, rotation LP)

Status: code merged on branch `algo/v3-d21-near-miss`, everything behind flags, default behaviour unchanged. Only offline
measurements on dumped plans so far (2 solver threads). The paired full 300 s runs were replaced by the combined dev-50
run (user decision), so there is NO end-to-end n / util result in this note.

## What was built (all default-off)

| flag | meaning |
|---|---|
| `--final-k K` | final stage works on the K best distinct n+1 plans (Lawler-style partition of the DP: each used block is excluded in turn, `Lib::k_best_plans`); K LPs run in parallel, then sparrow rounds go best-first |
| `--rc-iter MM` | keep iterating sparrow/LP rounds on a plan while its residual is below MM mm (otherwise move to the next plan); later rounds load the compacted layout at separation `--rc-sep2` (1.0015), or with `--rc-iter-mode raw` restart from the raw plan with another seed and a 400 mm window offset |
| `--rc-retry` | use the new stage with K = 1 (enables the load-failure ladder below) |
| `--rc-slp` | after every LP also run the rotation SLP (free rotation only; never with `--rotations`) |
| `--rc-round S` | seconds of one sparrow round (0 = auto) |
| `--wall-margin S` | clock hard limit = `--time - S` (max wall in the bundle run was 299.2 s, the non-recompress path waits until `hard - 0.9 s`) |
| `--compact-method lp+slp-rot` | background/forced squeeze: LP, then rotation SLP from the LP result in the remaining time |
| `--compact-frac F` | (existing) cap of total squeeze time = F * time; 0.15 gives the 45 s cap seen on set_000021 |
| `kas rcstage`, `kas compact --compact-mode lp+slp-rot`, `kas recompress --rc-offset` | offline entry points |
| `KAS_DUMP_PLAN=DIR` | now also dumps the raw plan of the final stage (`*_rc*.json`) |

The old stage (`final_recompress`) is untouched and is still used unless one of `--final-k>1 / --rc-iter / --rc-retry / --rc-slp` is given.

## Root causes found

### slp-rot rejected by the exact check (fixed)
`slp.rs` added the second-order margins (arc drift, tilt cross term) to the right-hand side of the pair rows, i.e. it
LOOSENED the rows by up to ~1e-3 mm instead of tightening them (the extent / sheet rows had the correct sign). With
translation only the margins are 0, so SLP translation worked and only rotation failed, with violations of 0.001 mm and up.
Fix: rhs = max(d - tg - margin, 0) for pairs at the gap (the zero step must stay feasible; the remaining second-order error is
covered by the 0.0005 mm gap between LP gap 1.002 and verify gap 1.0015 plus step halving). Result on a plan (set_000565, n=17,
raw excess 22.6 mm): LP gain 47.3 mm, SLP-translation 50.1 mm, SLP-rot 139.7 mm; all outputs valid under `kas validate`
(min gap 1.0015). Offline LP -> SLP-rot is the table below. Open: SLP takes 4-75 s on 400-500 piece plans (LP 2-18 s).
Per R6b the angular ceiling is small in area terms, but in mm of length it is exactly what a 6-28 mm near miss needs.

### recompress "plan could not be loaded" on set_000026 / set_000227 (root cause found, mitigation implemented)
Reproduced on set_000026 (n=30 plan, 15 blocks, 62.9 mm raw excess; plan dumped with `KAS_DUMP_PLAN`). The failure is the
init feasibility separation (`init_ok=false`), independent of the separation (tried 1.005 ... 1.001), of the window and of the
thread count; with `KAS_RC_DEBUG` the leftover loss is a single pair of same-type pieces ~70 mm apart (loss 731), although
`kas validate` accepts the plan (min gap 1.003). The cause is the polygon simplification used when importing into sparrow
(`poly_simpl_tolerance` = 0.001): it is conservative and swallows the 0.003 mm slack of the seams that the exact slide
assembly leaves (`TARGET` = 1.003), so sparrow sees an overlap it cannot remove. Measured on that plan (init_ok):
tolerance 0.001 false, 0.0003 false, 0.0001 true, 0.00001 true (with `KAS_SIMPL_TOL`). `KAS_NO_NARROW` (no narrow-concavity
filling) does not help. Mitigation in the new stage: ladder (tol 0.001 -> 1e-4 -> 1e-5) when the raw load fails, the last rung
does not abort on a failed first window; `RecompressOpts.simpl_tol`. On set_000227 the 2-thread run did not reproduce the failure
(plan 97 mm raw, loaded), so for 227 the original failure is attributed to the same mechanism but NOT verified on its own plan.
Old stage when the load fails: falls back to the LP-only attempt and the run then ENDS EARLY (walls 217 s and 220 s for 026 / 227
in the bundle run: 80 s of 300 s unused).

## Offline table: residual (mm; negative = fits with that margin) after each method, plan dumps from earlier 2-thread runs

LP / LP+SLP run without a stop target (full compaction, so the number is the achievable gain); sparrow stages stop at L.
Plans are the raw assembled n-kit plans with the given excess over L. 2 threads, set_000565 etc. = official train sets
(no geometry stored). (s) = wall seconds. "not fit" = the stage ended above L.

| plan (set, n, raw excess mm) | LP | LP + SLP-rot | sparrow windows + LP (current stage) | new stage `--rc-retry` | new stage `--rc-iter 15 --rc-slp` |
|---|---|---|---|---|---|
| 847 n19 (3.5) | -74.4 (16 s) | -113.0 (74 s) | -3.0 (8 s) | -3.0 (9 s) | -3.0 (3 s) |
| 621 n16 (29.9) | -41.7 (3 s) | -124.7 (23 s) | -3.2 (9 s) | -3.2 (10 s) | -3.0 (11 s) |
| 565 n17 (22.6) | -24.7 (3 s) | -34.1 (8 s) | -3.0 (31 s) | -3.0 (25 s) | -1.4 (20 s) |
| 173 n19 (29.1) | -37.5 (5 s) | -41.1 (7 s) | -3.0 (46 s) | -3.0 (55 s) | -4.0 (21 s) |
| 128 n28 (16.0) | -22.0 (18 s) | -34.0 (72 s) | -41.7 (80 s) | -3.1 (53 s) | -4.0 (27 s) |
| 468 n24 (37.2) | -29.3 (6 s) | -34.8 (4 s) | -34.3 (65 s) | -3.0 (46 s) | -1.3 (20 s) |
| 621 n17 (78.1) | +58.8 (2 s) | +1.8 (19 s) | +58.8 (62 s, not fit) | +58.8 (87 s, not fit) | +4.4 (88 s, not fit) |
| 128 n22 (77.5) | -222.5 (42 s) | -223.8 (8 s) | -3.0 (3 s) | -3.0 (3 s) | -3.0 (4 s) |

Reading: (a) LP alone already fits 7 of 8 plans; on the one hard plan (621 n17, 78 mm) LP leaves 58.8 mm, LP + SLP-rot leaves
1.8 mm in 19 s, sparrow windows add nothing there. (b) LP + SLP-rot recovers more than LP on every plan (+1 to +83 mm). (c) the new-stage columns equal the old stage on the plans that already fit: the new stage is not worse, but these
plans are too easy to separate the methods; the hard plans of the real near-miss sets (847 33.6, 021 27.4, 705 25.3, 621, 227)
need the full-time combined run. (d) on real hard plans from 2-thread runs (set_000026 n30 raw 62.9 mm, set_000227 n14 raw 97.5 mm)
the new stage with load ladder + `--rc-slp` reached residuals 21.5 to 25 mm (026) and 47 mm (227) within 100 s at 2 threads; the
old stage cannot load the 026 plan at all.

## Checks run
* `cargo test --release -j 1 -- --test-threads 1` for kas-compose (10), kas, kas-blocks, sparrow: all pass (new test `k_best_plans_distinct_and_ordered`). kas-core `io_geom` tests need the official data files that are not in the worktree (3 failures, environmental, not run elsewhere).
* No-flag output identical to `results/bench/dev200/bin_m9_81c0773/kas` on set_000468 (`--time 100 --seed 0`, byte-identical files, both n=24), run with `--threads 2` (not 6; rule of the session).

## What did not work / limits
* `--final-k > 1`, `--rc-iter`, `--rc-iter-mode`, `--rc-sep2`: no measured benefit yet (no plan where they decide the outcome). A
  second sparrow pass on an LP-compacted layout still fails to load at 1.0015 on set_000026 (init_ok=false), the retry then falls
  back to the raw plan; the cause was not isolated.
* SLP is slow on large plans and is only wired into the final stage and the squeeze method string; its time is taken from the same
  budget (`--rc-slp` raises the LP share of a round to 30 %).
* Not measured: end-to-end n/util at 300 s, in-solver `--compact-method lp+slp-rot`, earlier start of the final stage
  (`--recompress-time` > 90) and a larger squeeze cap (`--compact-frac` > 0.15).

## Commands
Offline (2 threads): `kas compact --instance I --layout PLAN --out O --compact-mode lp|lp+slp-rot --compact-time 60`;
`kas recompress --instance I --layout PLAN --out O --time 60 --threads 2 --win-width 800 --win-pitch 800 --attempt 4 --step0 4 --widen 3 --sep 1.005 --then-lp --compact-time 25`;
`kas rcstage --instance I --layout PLAN --out O --time 90 --threads 2 [--rc-retry | --rc-iter 15 --rc-slp]`.
Plan dumps: `KAS_DUMP_PLAN=DIR kas ... --final-recompress --rc-retry` (bundle env KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9, 300 s, 2 threads).
