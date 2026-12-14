# KAS M9 - circles in the block search, k=3/4 blocks, full time budget, tail step (2026-12-14)

Code: `kas/crates/{kas-core,kas-blocks,kas-compose,kas}` (see section 6). Raw data: `results/bench/kas_m9/` (`q0_default/`, `mini_new_s0/`, `mini_new_s1/`, `mini_base_s0/`, `mini_base_s1/` with a log + `summary.jsonl` per run, `compare_all.txt`, `eqcompute.json`, scripts `run_set.sh`, `check_py.py`, `compare.py`, `phaseb_stats.py`). Offline script: `experiments/m9/eqcompute.py`.

## 1. Circles (task 1)
- **Official spelling** (docs/competition/de_thi.md, "Thong tin tung loai manh" + the worked example): a circle piece is `{"id":"C1","quantity":1,"radius":50}`; `radius` (integer >= 1) *replaces* `vertices`; there is no other key. Output uses `center` instead of `vertices`. The solver parser (`kas_core::io::parse_instance`) already keyed on `radius` only, so the parser was right. The synthetic set `data/synthetic_q0/` additionally carried a guessed `"shape":"circle"` key: removed from `generate.py` and the 4 circle files (q0_01..04), README updated (the key was harmless to the parser, but the files now match the official format exactly).
- **Representation**: circles are *not* sent to sparrow as exact circles. `kas_core::model::circle_proxy` builds a circumscribed regular m-gon (radius r/cos(pi/m)), centred at the origin = area centroid, so sparrow's rotation about the origin is a rotation about the circle centre. m = 48 (area overhead 1/cos^2(pi/48)-1 = 0.43 %); m grows in steps of 8 when 2R would exceed the sheet width (r = 749 on W = 1500 needs m = 72; with m = 32 the polygon would not even fit the strip and the job would fail). `materialise_proxy` (same polygon, rotated by `theta`) is used by `kas-blocks::x_range` and `kas-compose::PolyGroup`, so block width and the DP offsets are computed on the same polygons sparrow separated; the real circle lies inside its proxy, so proxy gap >= 1.003 implies real gap >= 1.003. Output, `validate` and `safety` still use the exact circle (`materialise` -> `[centre]`, MODEL_CONTRACT v1.1 note added).
- **Guard**: the old guard (`ub > 500 || > 400 pieces/kit || circle`) is gone. New: skip the search only if `ub * pieces_per_kit > 40000` or `pieces_per_kit > 1500` (the 10x10 mm / UB 90000 degenerate case still keeps the shelf fallback). Everything else is bounded by time: sparrow jobs have the job deadline, `compose_best_until`/`Lib::assemble_until` take a deadline (abort -> None) and use a pruned slide (only polygons within 3 max block widths of the right end) once more than 600 polygons are placed (small instances unaffected, identical results), the DP uses parent pointers instead of cloned sequences (O(kmax*ne^2)), and the watchdog (hard + 1.5 s) remains.
- **Result (q0, section 4)**: circle instances now get real block search: q0_01 14 kits (shelf 5, UB 17), q0_02 7 (3, UB 9), q0_03 8 (3, UB 9), q0_04 4 (2, UB 4, reaches UB in 2 s). All valid.

## 2. Schedule inside the same `--time` (task 2)
Flags: `--no-k34`, `--no-tail`, `--job-frac F` (default 0.8), `--jobs k2s0,k1s0,k3s0,k4s0` (explicit phase-A list), existing `--no-rot180`, `--workers-per-job`, `--threads`.
- **Phase A (0 .. job_frac*time, default 80 s)**: 4 jobs x 2 workers. Default job list (`--k34`, default on) = `k2s0, k1s0, k3s0, k4s0`; with `--no-k34` the ACC-2 list `k2s0, k1s0, k2s1, k1s1`. So the k=3/4 blocks are *fresh* sparrow runs that **replace the second-seed k=1/k=2 jobs: equal compute** (the offline Q4 table compared 6 jobs with 4). Recompose (DP + rot180 + assemble + finalize) after every improvement, at most every 1.5 s.
- **Phase B (when all phase-A jobs are done, until time - 3 s reserve, default 17 s)** (`--tail`, default on): `plan_tail` builds the library, takes the cheapest plan for n+1 kits and its excess e over L. The blocks used most (by copies x width) are warm-compressed (sparrow warm start from the block itself, explore 0 s, compress to the deadline, one job per slot, key `(k, seed)` is replaced only by a *narrower* result, recompose on every improvement). If e <= 0.5 % of L (H4 rule of research/07) the job gets a target block width `w - (e/c + 0.3 mm)` (c = number of copies of that block in the plan) and stops when reached ("targeted"); otherwise plain warm compression without target. `--no-tail` removes phase B entirely (the run then ends at job_frac*time).
- **Hierarchical k=4 from two k=2 blocks (Q4b) was not implemented**: Q4 showed +1 kit at best (not worth a stage) and a hierarchical block of two k=2 blocks only adds information if compression makes it narrower than its parts, which 17 s of warm compress will not do.
- Deadlines: wall max 97.5 s at `--time 100` (jobs end at time - 3 s, final compose/finalize/write ~0.1 s). The watchdog, SIGTERM handling and panic retry are unchanged.

### Why fresh k3/k4 instead of seeds (offline, equal compute, `experiments/m9/eqcompute.py`, stored H3e + Q4 blocks, DP + rot180, mini_30)
| 4-job library | n/UB | sum n | vs ACC-2 jobs |
|---|---|---|---|
| A k1s0,k2s0,k1s1,k2s1 (ACC-2) | 0.8479 | 601 | - |
| B k1s0,k2s0,k3,k4 | 0.8537 | 605 | +4/-0 |
| C k2s0,k2s1,k3,k4 | 0.8537 | 605 | +4/-0 |
| D k1s0,k2s0,k2s1,k3 | 0.8520 | 604 | +3/-0 |
| E k1s0,k2s0,k1s1,k3 | 0.8520 | 604 | +3/-0 |
| F k1s0,k2s0,k2s1,k4 | 0.8504 | 603 | +2/-0 |
| G k1s0,k2s0,k3 (3 jobs) | 0.8520 | 604 | +3/-0 |
| H 6 jobs (all) | 0.8537 | 605 | +4/-0 |
B was chosen (k1 retained as the cheapest, most reliable block). Caveat: one draw of k3/k4 (seed 0, produced under load 11-19), library picked after seeing the table.

## 3. mini_30 results (task 4) - `kas --time 100`, one instance at a time, 1 pass = 30 sets
`new` = defaults (k3/k4 + tail, job_frac 0.8); `base` = `--no-k34 --no-tail --job-frac 0.8` (= ACC-2 configuration, same binary). ACC-2 and H3e are the earlier runs (different binary build).

| run | sum n | mean n/UB | invalid (Rust exact / Python exact / node oracle) | max wall (s) | mean load at start* |
|---|---|---|---|---|---|
| H3e (Python) | 600 | 0.8471 | 0 | - | - |
| ACC-2 s0 (earlier) | 601 | 0.8502 | 0/0/0 | 80.43 | 10.2 |
| **new s0** | **602** | **0.8510** | 0/0/0 | 97.34 | 8.9 |
| **new s1** | **604** | **0.8531** | 0/0/0 | 97.33 | 9.0 |
| base s0 | 599 | 0.8468 | 0/0/0 | 80.42 | 8.5 |
| base s1 | 602 | 0.8503 | 0/0/0 | 80.68 | 9.2 |

*the 1-minute load average is dominated by kas itself (8 threads); runs were started only after the load had fallen below 4 (checked with `uptime` before each pass); background processes were Chrome/Discord/Zalo. Another agent's experiments did not overlap with these passes as far as `ps` showed.

Paired new - base (same seed): s0 +3 kits (+4/-1 sets), s1 +2 kits (+3/-1). Mean over the 2 seeds: new 603.0 kits / 0.8521, base 600.5 / 0.8486: **+2.5 kits = +0.0035 n/UB (+0.4 %)**. The base seed-to-seed spread alone is 3 kits (599 vs 602), ACC-2's 601 lies inside it, so with 2 paired passes the effect is *suggestive, not statistically established* (sign consistent in both seeds, per-set +/-1 is within sparrow's seed noise). Seed 2 and ACC-3 were not run (stopped at the orchestrator's request).

Per set (n; UB is the Rust floor(L*W/a_set)):

| set | UB | H3e | ACC-2 | new s0 | new s1 | base s0 | base s1 |
|---|---|---|---|---|---|---|---|
| set_000033 | 9 | 8 | 8 | 8 | 8 | 8 | 8 |
| set_000037 | 34 | 28 | 27 | 28 | 28 | 27 | 28 |
| set_000041 | 32 | 27 | 27 | 26 | 27 | 27 | 27 |
| set_000048 | 10 | 8 | 8 | 8 | 8 | 8 | 8 |
| set_000070 | 41 | 35 | 35 | 35 | 35 | 35 | 35 |
| set_000096 | 7 | 6 | 6 | 6 | 6 | 6 | 6 |
| set_000101 | 35 | 30 | 30 | 30 | 30 | 29 | 30 |
| set_000136 | 35 | 29 | 29 | 29 | 29 | 29 | 29 |
| set_000249 | 17 | 14 | 14 | 14 | 15 | 14 | 14 |
| set_000264 | 11 | 9 | 9 | 9 | 9 | 9 | 9 |
| set_000270 | 13 | 11 | 11 | 11 | 11 | 11 | 11 |
| set_000278 | 21 | 19 | 19 | 19 | 19 | 19 | 19 |
| set_000293 | 15 | 13 | 13 | 13 | 13 | 13 | 13 |
| set_000400 | 36 | 32 | 32 | 32 | 32 | 32 | 32 |
| set_000412 | 25 | 21 | 21 | 21 | 21 | 21 | 21 |
| set_000459 | 16 | 13 | 13 | 13 | 13 | 13 | 13 |
| set_000486 | 23 | 20 | 20 | 20 | 20 | 20 | 20 |
| set_000537 | 9 | 8 | 8 | 8 | 8 | 8 | 8 |
| set_000572 | 30 | 25 | 25 | 25 | 25 | 25 | 25 |
| set_000590 | 17 | 15 | 15 | 15 | 15 | 15 | 15 |
| set_000688 | 33 | 29 | 29 | 29 | 29 | 29 | 29 |
| set_000693 | 38 | 33 | 33 | 34 | 34 | 33 | 33 |
| set_000787 | 20 | 17 | 17 | 17 | 17 | 17 | 17 |
| set_000824 | 42 | 36 | 36 | 36 | 37 | 36 | 36 |
| set_000837 | 21 | 18 | 18 | 18 | 18 | 18 | 18 |
| set_000853 | 41 | 33 | 33 | 33 | 33 | 33 | 34 |
| set_000863 | 19 | 16 | 16 | 16 | 16 | 16 | 16 |
| set_000903 | 14 | 11 | 12 | 12 | 12 | 11 | 12 |
| set_000925 | 20 | 17 | 18 | 18 | 17 | 18 | 17 |
| set_000979 | 24 | 19 | 19 | 19 | 19 | 19 | 19 |
|  |  |  |  |  |  |  |  |
| run | | | sets | | | sum | n | | | mean |

Phase B statistics (`phaseb_stats.py`): the n+1 plan was within the 0.5 % tail window in only 2 of 60 runs (set_000041 s0, e = 17.6 mm; set_000693 s1, e = 5.6 mm). set_000693 s1: the targeted warm compression succeeded and committed n = 34 at 92.2 s (the only commit after 80 s in 60 runs, i.e. the tail step is functional). set_000041 s0: not reached (n = 26, and 26 vs 27 in ACC-2/base - that difference is phase-A randomness, not phase B). In the other 58 runs the next kit was 50-550 mm away (typically ~170 mm = one kit), plain compression there never produced a commit. **So with 17 s the tail step is worth about +0.5 kit per 60 runs; its value on the full distribution needs dev-200.**

## 4. Robustness on data/synthetic_q0 (task 3) - `kas --time 100`, 18 instances, default flags
18/18 valid on all three checkers (Rust exact validator 0 invalid, Python `nesting.validate` exact 0 invalid, node oracle 0 invalid), rc = 0 for all, **max wall 97.5 s**, no panic (grep for `panicked`/`failed`/`watchdog` over all q0 and mini_30 logs: 0 hits; q0_04 finished in 2 s because it reached UB = 4).

| instance | UB | shelf fallback | kas n | note |
|---|---|---|---|---|
| q0_01 | 17 | 5 | 14 | 10 % circles |
| q0_02 | 9 | 3 | 7 | 30 % circles |
| q0_03 | 9 | 3 | 8 | circles only |
| q0_04 | 4 | 2 | 4 | tiny circles + r = 749 (m = 72); UB reached at 2 s |
| q0_05 | 15 | 4 | 12 | |
| q0_06 | 18 | 5 | 15 | |
| q0_07 | 45 | 18 | 38 | |
| q0_08 | 19 | 5 | 16 | mirror pairs |
| q0_09 | 50 | 19 | 42 | 256 vertices |
| q0_10 | 44 | 13 | 38 | |
| q0_11 | 37 | 6 | 33 | |
| q0_12 | 41 | 11 | 34 | |
| q0_13 | 65 | 19 | 53 | |
| q0_14 | 16 | 4 | 14 | |
| q0_15 | 29 | 26 | 26 | single type x 40: the block search did **not** beat the shelf (shelf is already good for one convex-ish type) |
| q0_16 | 14 | 6 | 13 | near-degenerate edges |
| q0_17 | 5 | 4 | 4 | |
| q0_18 | 9 | 3 | 8 | coordinates offset by 1e5 |
Sum n = 379, mean n/UB = 0.8577 (not a score; the set is not representative). Observed: the circle instances reach 0.78-0.88 of UB, consistent with the circumscribed-polygon overhead (0.43 % area) plus circle packing density.

## 5. Why the real run gains +2.5 kits but the offline library predicted +4 (explanation, partly not verified)
1. **Same blocks vs re-drawn blocks.** The offline comparison A vs B shares the k1/k2 blocks (seed 0) and differs only in the extra blocks, so it is a paired difference of a *single* draw. In the real passes all four jobs are re-randomised (sparrow is non-deterministic through timing); base s0 vs base s1 already differ by 3 kits (5 sets differ by 1 kit), as large as the offline effect.
2. **Winner's curse.** The library B was selected after looking at table 2 and the k=3/k=4 draw (Q4, seed 0) was one sample; the sets that gained offline (693, 853, 903, 925) flip between runs: 853 is 34 offline, 33 in both new passes and 33/34 in base; 925 is 18 offline, 18 in new s0 and 17 in new s1. 693 and 903 do reproduce in both new passes (693: 34, 34 vs base 33, 33; 903: 12, 12 vs base 11, 12), 
   i.e. the robust part of the gain is about 2 sets.
3. **Equal-compute accounting.** Offline "+k3k4" meant 6 jobs; the equal-compute variant (B) was never run before, and 4 of the 6 jobs' value came from keeping both k1/k2 seeds (rescuing near-miss sets like 925/693 per H3f). In the real run the dropped second seeds lose that rescue for some sets (e.g. 041 in s0: 26 vs 27).
4. Q4's k3/k4 were produced under load 11-19, so they were, if anything, pessimistic - this would work in the other direction; not quantified.
Differences per set among the 4 real passes and the offline A/B (only sets where something differs; columns offA offB new0 new1 base0 base1):
```
set_000037 [28, 28, 28, 28, 27, 28]    set_000693 [33, 34, 34, 34, 33, 33]
set_000041 [27, 27, 26, 27, 27, 27]    set_000824 [36, 36, 36, 37, 36, 36]
set_000070 [36, 36, 35, 35, 35, 35]    set_000853 [33, 34, 33, 33, 33, 34]
set_000101 [30, 30, 30, 30, 29, 30]    set_000903 [11, 12, 12, 12, 11, 12]
set_000249 [14, 14, 14, 15, 14, 14]    set_000925 [17, 18, 18, 17, 18, 17]
```
(offA/offB for set_000070 are 36 but all real runs give 35 in every configuration: the offline DP is built from H3e blocks measured under another load/seed draw; one more indication that block-level randomness is bigger than the library effect.)

## 6. Files changed
- `kas/crates/kas-core/src/model.rs`: `circle_sides`, `circle_proxy`, `materialise_proxy` (additive; `kas/MODEL_CONTRACT.md` v1.1 note). Test `circle_proxy_circumscribes_and_fits_sheet` in `kas-core/tests/io_geom.rs`.
- `kas/crates/kas-blocks/src/run.rs` (circles -> proxy polygons in `to_sparrow_instance`), `convert.rs` (extent via `materialise_proxy`).
- `kas/crates/kas-compose/src/lib.rs`: proxy polygons, DP with parent pointers (same tie-breaking), `assemble_until`/`compose_best_until` with deadline and pruned slide for > 600 placed polygons.
- `kas/crates/kas/src/sched.rs` (phase B `plan_tail`/`run_warm`, job lists, new guard, deadline-aware compose), `main.rs` (`--no-k34`, `--no-tail`, `--jobs`).
- Tests `kas/crates/kas/tests/e2e.rs`: `circles_are_searched_within_deadline` (q0_01/03/04, --time 12, wall <= 12.6, valid, no skip, n > shelf for q0_03/04), `schedule_variants_respect_deadline` (5 flag combinations at --time 10, wall <= 10.6).
- `data/synthetic_q0/{generate.py,README.md,q0_01..04.json}` (circle key), `experiments/m9/eqcompute.py`, `results/bench/kas_m9/*`.
- `cargo test --release --offline --workspace -- --test-threads 1`: all pass (e2e 7/7 in 136 s, kas-blocks 3/3, kas-core io_geom 7/7 and validate_safety 6/6).

## 7. Caveats / not done
- 2 seeds only; effect +2.5 kits (+0.0035 n/UB) is inside noise for a 30-set, 2-pass paired test; dev-200 needed to confirm. No seed 2, no ACC-3 (stopped on request).
- The tail step rarely triggers (2/60) with the 0.5 % rule; one clear success, no failure attributable to it. A larger phase B (smaller job_frac) was not tested; the data show most commits occur in the first 70 s, so a shorter phase A with more time for targeted tail compress is the obvious next experiment (cost: k3/k4 quality at T < 80 is unknown).
- Hierarchical blocks were not implemented. k=3/k=4 blocks have their own width/quality profile (Q4a: not narrower per kit than k=2); they help only through tail granularity.
- Circle m = 48 was not tuned (m = 32 / 64 / 96 untested); the circumscribed m-gon costs 0.43 % of circle area. Circle instances were only tested on the 4 synthetic sets, one pass each.
- q0_15 (single type, 40 pieces/kit): block search gave nothing over the shelf.
- the earlier ACC-2 run and the new runs use different builds; the `base` passes (same binary, flags off) are the proper paired baseline. `--no-k34 --no-tail --job-frac 0.8` reproduces the ACC-2 configuration (599 and 602 kits vs ACC-2 601).
