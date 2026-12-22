# V3-D19: sparrow separator as the final compactor across block seams

Branch `algo/v3-d19-seam-recompress` (from `algo/v3-d15-final-compact`). Everything below is MEASURED unless tagged otherwise. Raw numbers: `results/v3_d19/stage1.json` (full rows), `results/v3_d19/stage1_table.json` (compact); script `experiments/v3_d19/stage1.py`.

## What was built (new code paths only; default solver behaviour unchanged)
* `sparrow/src/optimizer/recompress.rs`: warm-start a `Separator` from a given solution, widen the strip by `--widen` mm at the right end (no item moves), separate once (all items free) to make the warm start feasible under sparrow's separation, then shrink: adaptive step (start `--step0` mm, x1.5 after a success, x0.5 after a failure, floor 0.05 mm), shrink at a random split position (inside the window in window mode), `separate()` with a per-attempt wall cap (`--attempt`), keep the best feasible solution. Window mode: only items whose centroid x lies in `[lo, hi]` may move (`SeparatorWorker::free_x`, a 3-line filter in `move_items`; `None` = all free = old behaviour).
* `kas-blocks/src/recompress.rs`: kas layout (any n-kit plan) -> sparrow warm start (`to_sparrow_layout`) -> result back through `from_sparrow`. Modes: whole sheet, one right-hand window (`--window MM`), moving windows left to right (`--win-width W --win-pitch P`, time split evenly, a window result is kept only if the extent shrank).
* `kas recompress --instance I --layout PLAN --out O --time S [--threads N] [--attempt S] [--window MM | --win-width W --win-pitch P] [--step0 MM] [--widen MM] [--sep MM] [--then-lp --compact-time S]`. Prints one JSON line. `--then-lp` = D15 LP compaction on the result (keeps the better of the two).
* Not integrated into `sched.rs` (Stage 2 not run, see verdict).

## Stage 1: 6 real n+1 plans (D15 dumps of the 2-thread, 100 s runs), `--threads 2`, one process at a time, machine load 9-17
Gain = extent reduction in mm (needed = excess). LP = D15's LP alone (`results/v3_d15/dumps_eval.json`). "sep" = gain of the sparrow part alone (before the LP), "tot" = sep + LP.
| set | excess | LP alone | whole 20 s (tot) | whole 60 s +LP (sep / tot) | window right 2000 mm, 60 s +LP (sep / tot) | moving 800 mm windows, 60 s +LP (sep / tot) | moving 800 mm, 150 s +LP (sep / tot) |
|---|---|---|---|---|---|---|---|
| 173 | 118.7 | 26.4 | 10.9 | 34.5 / 58.1 | 6.8 / 38.3 | 18.8 / 43.9 | 23.2 / 47.1 |
| 287 | 87.8 | 40.6 | 5.9 | 16.7 / 44.0 | 11.3 / 46.0 | 32.9 / 56.1 | 37.0 / 56.0 |
| 408 | 79.1 | 62.1 | 11.1 | 28.0 / 67.1 | 3.9 / 63.8 | 24.1 / 69.9 | 41.2 / **77.8** (1.2 mm short) |
| 583 | 92.1 | 34.4 | 1.3 | 8.5 / 45.0 | 8.0 / 41.2 | 34.1 / 58.0 | 39.7 / 61.4 |
| 621 | 78.1 | 19.3 | -2.8 | 1.0 / 24.2 | -2.1 / 19.3 | 0.0 / 19.3 | 8.8 / 28.7 |
| 888 | 84.4 | 33.7 | 0 | 0 (init failed) | n/a | n/a | n/a |
| mean of the 5 evaluable (excl. 888) | 89.2 | 36.6 | 5.3 | 47.7 (1.30x LP) | 41.7 (1.14x) | 49.4 (1.35x) | **54.2 (1.48x LP)** |

* Plans brought to <= 6000: **0 of 6**. Best: set_000408 at excess 1.2 mm (moving windows, 150 s, then LP).
* All outputs are valid except for the sheet bound: the exact validator reports only `OUT_OF_SHEET` codes and min gap >= 1.002 mm, i.e. the recompressed layouts are overlap-free; they just do not fit. (Nothing fits, so no n+1 layout was produced.)
* Whole-sheet sparrow alone, 20 s: gains 0-11 mm (random-split shrink of a 250-300 piece sheet; each success is a few mm and the attempts are slow). Whole-sheet needs the budget; moving windows get the same effect with 3-5x less work per attempt (attempts 40-175 vs 20-30).
* The sparrow part and the LP are complementary: sep gains 17-41 mm and the LP then adds another 9-46 mm (e.g. set_000173 34.5 + 23.6). LP alone gains 19-62.
* Gate (GO = >= 2 of 6 plans <= 6000 and valid, OR mean gain >= 1.5x LP): **not met** by the letter. 0/6 fit. Mean ratio is 1.48x on the 5 evaluable plans at 150 s of 2 threads (1.35x at 60 s); counting set_000888 (not loadable) at LP's gain it is 1.41x, at 0 it is 1.25x.

## Where overlap remains / failure analysis
* set_000888 cannot even be loaded: `separate()` at the widened strip (+15 mm, sep 1.0..1.005 tried) does not reach zero loss in 30 s; debug output shows two clusters of deeply colliding items (loss 9684 and 4725-4881 on items near x = 220-310 and x = 2150-2300). Likely cause (not verified): the exact-contact slides in the composer let a piece enter a narrow concavity of a neighbour that sparrow's importer closes (`narrow_concavity_cutoff_ratio`), so the plan is infeasible in sparrow's own (inflated) model although it is exact-valid.
* Second pass on an already LP-compressed plan does not work: pass-2 attempts on set_000408/287 never got past the initial separation (0 attempts), even with `--sep 1.0015` (LP leaves exactly 1.002 mm gaps everywhere and f32/simplified shapes make that "colliding"). Hence the order must be sparrow first, LP last, once. set_000621 gets almost nothing from sparrow (0 successes at 60 s), so its gain is LP-only.
* The gain is real but costs 60-150 s of 2 threads. The tail phase has ~20 s x 8 threads at best, and 60 s moving windows only reach 1.35x LP. Time-matched at 8 threads the window loop could be parallelised per window (not done).

## Verdict
**KILL by the pre-registered gate** (0/6 plans <= 6000; mean 1.48x at 150 s, below 1.5x), but a near miss: sparrow windows followed by LP beats LP alone on 5 of 5 loadable plans (+30 % to +45 % over LP at 60 s/150 s), and brought set_000408 to 1.2 mm of closing. It would only matter if (1) the n+1 excess at 8 threads is smaller than the 78-119 mm of these 2-thread plans (D15 baseline says 15-110 mm), and (2) 60-150 s of compaction budget can be found. Not worth a Stage 2 integration at the current numbers; if revisited, parallelise windows, make the init separation robust (888), and try a min-gap-aware final polish for the last 1-2 mm.

## Commands run
`kas/target/release/kas recompress --instance data/official_repo/train/<set>.json --layout <D15 dump> --out /tmp/... --time 20 --threads 2 --attempt 5` (whole20); `... --time 60 --attempt 5 --then-lp` (whole60); `... --time 60 --attempt 5 --window 2000 --then-lp` (win2000; a first version of the window mode failed its init because pinned items could not resolve sub-1.005 mm gaps, fixed by separating all items once before pinning); `... --time 60 --attempt 4 --win-width 800 --win-pitch 800 --step0 4 --then-lp` and `--time 150` (moving). Driver: `python3 experiments/v3_d19/stage1.py KAS PLAN_DIR TRAIN_DIR OUT LABEL ...`. Plans: D15 dumps (not committed).

## Unverified / caveats
* Stage 2 (paired full-solver runs) not run (gate not met). No integration in `sched.rs`.
* Single seed (0) per cell; wall-clock-limited runs on a loaded machine (load 9-17), so each number is noisy; no repeated seeds. The 150 s results were measured once.
* Plans are from 2-thread, 100 s runs (excess 78-119 mm); 8-thread plans (15-110 mm) were not tested.
* `cargo test --release -j 2`: kas e2e (11), kas-compose (8), kas-blocks (3) pass; `kas-core/tests/io_geom.rs` has 3 failures (`No such file or directory` for data files absent from this worktree; kas-core was not touched). Later test binaries were not run because cargo stops at the first failing target.
