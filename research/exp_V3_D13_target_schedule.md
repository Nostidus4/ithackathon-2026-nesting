# V3-D13: Threshold-targeted 300 s schedule (squeeze the n+1 composition)

Branch `algo/v3-d13-target-schedule` (base = main 95f80a9, no D9 flags needed). Flag `--schedule target300` (+ `--round-secs`, default 30); default behaviour unchanged.

## Current schedule (read from `kas/crates/kas/src/sched.rs`)
At 8 threads: w=2 workers per job, 4 slots, jobs `k2s0,k1s0,k3s0,k4s0` (`ORDER_K34`), each job gets `job_frac`=0.8 of `--time` (half explore, half compress); phase B (`--tail`) gets the last ~20 %: `plan_tail` takes the cheapest plan for n+1 and warm-compresses the top-4 blocks; targeted (stop at width) only if excess <= 0.5 % of L, otherwise plain compression. DP + exact-finalize runs whenever blocks improve (every >=1.5 s). Early stop at UB. Earlier C2 (phase A 60 %, window 2 %, seeded tail) was already negative at 100 s (1/62/0).

## Implemented
`kas/crates/kas/src/sched.rs`, `main.rs`. With the flag: phase A = 40 % of the budget (k2s0; k1s0 at half a slot then a 2nd k2 seed; k3s0; k4s0). Phase B = rounds of `--round-secs` s: `plan_round` takes the cheapest plan for inc.n+1 in the DP, assigns the 4 slots to its blocks by copies x width (`assign_slots`), warm-compresses them (fresh seeds each round), re-plans after every round; a round ends early when n+1 is committed (then n+2 is targeted). The last round takes the remainder. Commit rule unchanged (only exact-valid layouts with strictly more kits), so the result is never worse than after phase A. Logs: `phase A end ... excess(n+1)`, `round ...`, `target summary`. Unit tests `target_tests` (slot layout, slot assignment); `cargo test --release` in kas/ passes (data/official_repo symlinked for the io tests).
Default check: set_000888, 40 s, seed 0, main binary vs new binary without flag: both n=12, same log structure (phase B excess 85.04 vs 84.21 mm, threads are non-deterministic).

## Measurement
300 s, seed 0, sequential, `caffeinate -i`, base then flag back to back per set (`experiments/v3_d13/run.sh`, `analyze.py`), all 16 layouts validated with `kas validate` (0 invalid). Machine load was 12-20 (3 other experiments), so absolute numbers are depressed; load stayed > 12, so only the **8 smallest-excess dev-50 sets** were run (the 6 median-excess sets and 2 further near-threshold sets were skipped; run stopped after set 8 of 16).

| set | ub | n base300 | n flag300 | exA (n+1, mm, t=120 s) | exB (n_final+1, mm) | n after A | load start b/f |
|---|---|---|---|---|---|---|---|
| 000408 | 20 | 17 | 17 | 15.05 | 336.67 | 16 | 12.9/13.3 |
| 000468 | 29 | 24 | 24 | 31.96 | 31.96 | 24 | 14.3/14.0 |
| 000583 | 10 | **9** | **8** | 64.88 | 50.36 | 8 | 15.8/14.4 |
| 000847 | 23 | 19 | 19 | 24.11 | 9.38 | 19 | 13.3/13.6 |
| 000888 | 15 | 12 | 12 | 85.62 | 43.30 | 12 | 20.4/16.1 |
| 000173 | 22 | 19 | 19 | 18.27 | 12.15 | 19 | 14.6/13.9 |
| 000295 | 36 | 32 | 32 | 63.61 | 10.61 | 32 | 14.0/14.8 |
| 000720 | 11 | 9 | 9 | 95.15 | 55.43 | 9 | 12.3/13.9 |

Gains 0, losses 1 (set_000583), 7 ties. Wall 297-298 s in all runs.

## Result: KILL (GO needed >= 1 kit on >= 3 near-threshold sets and no loss)
* The squeeze does shrink the target composition, but slowly: excess fell 24 -> 9.4 mm (847), 64 -> 10.6 (295), 18 -> 12 (173), 65 -> 50 (583), 86 -> 43 (888) over 180 s, i.e. a few mm per 30 s round with diminishing returns. It got within 10-12 mm of the threshold on three sets but never crossed. A warm restart repeats sparrow's whole shrink schedule each round and finds little beyond what the first one found.
* The shorter phase A costs the large blocks: on set_000583 the baseline's k3/k4 jobs only produced n=9 at 209 s (second half of their 240 s runs); the flag run had 120 s jobs and ended at 8. After phase A, flag n equalled base n on 7 of 8 sets, so 180 s of squeezing never beat the baseline's 120 s of extra phase-A time plus 60 s phase B.
* Baseline's own excess at the start of its phase B (240 s) was already 8.7 mm (847, targeted), 32.7 (468), 34.5 (173), 34.3 (295), 75 (720), 284 (408): the long phase-A runs reach about the same excess as the flag's phase A + squeeze, consistent with the earlier finding that compression quality, not re-targeting, is the limit.
* Not tested: the 6 median-excess sets (hopeless >6 % would be none: median excess ~2.4 %), k1/k2-only plans with extra fresh seeds, phase A 60 %, round length other than 30 s, 1-worker attempts (8 parallel). Single seed, loaded machine: small effects are not excluded, but the loss on 583 and 0 gains meet the KILL rule.
* Useful by-product: the `--schedule target300` code and its logging (excess after A and after B) can be reused for diagnostics; default is unchanged.
