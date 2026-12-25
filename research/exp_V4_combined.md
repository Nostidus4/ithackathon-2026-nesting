# V4 combined configuration (branch algo/v4-combined, base algo/v3-d25-void-rebuild)

Numbers only. Date 2026-12-23. Machine was not idle (a VM at ~200 % CPU and other builds were running), so timings are noisy.

## One-line command

    kas --input I --output O --time 300 --seed S --threads N --preset v4

(env `KAS_PRESET=v4` is equivalent). The preset supplies defaults only; any explicit flag or env var overrides it. Without the preset the new code paths are off (all new flags default to 0/false, `KAS_EXPLORE_STALL` unset).
The effective configuration is printed once to stderr (line `kas: preset v4 effective: ...`).

Preset content = base command (KAS_ROTBIAS=8, KAS_POLES=32:0,8:0.8,4:0.9, KAS_ORIENT=s3, KAS_ORIENT_SCHED=0.7:0,0.3:free, --final-compact --compact-slack 120 --compact-time 20 --compact-method lp, --final-recompress --recompress-time 110 --recompress-slack 120, --rc-retry --rc-slp --rc-lp-first, --lp-wall 1e-4, --wall-margin 5) plus:

| Addition | Flag / env (switch off with) | Preset value |
|---|---|---|
| final-stage candidates K | `--final-k` | 3 (base command had 1; needed so the filter/ordering has something to order) |
| (a) excess filter, smallest first, no block-count preference | `--rc-max-excess MM` (0 = off) | 80 |
| (b) wide margin portfolio, one chain per thread | `--rc-wide-margins 1` (0 = off) | on; margins {2e-6,5e-5,1e-4,2e-4,5e-4,7e-4,1e-3,2e-3}, evenly spaced subset when threads < 8 (5 threads: 2e-6,1e-4,5e-4,7e-4,2e-3) |
| (c) near-miss extra rounds | `--rc-near MM` (0 = off) | 15 |
| (d) adaptive start | `--rc-adaptive 1` (0 = off), `--rc-chain-est S` | on, estimate 35 s |
| E2 exploration stall cut | `KAS_EXPLORE_STALL=n` (0/unset = off), `KAS_EXPLORE_STALL_LOG=1` | 3 |
| orientation S3 schedule | `KAS_ORIENT`, `KAS_ORIENT_SCHED` | unchanged, separately switchable |

(e) already holds in the base: with `--rc-lp-first` the sparrow windows (phase 2) run only after every LP portfolio round; nothing added.
Already in base and NOT duplicated: `--rc-lp-first` runs up to 3 LP(+SLP) passes per chain and stops a chain when a pass gains < 0.05 mm.

## What was implemented (files)

- `kas/crates/kas/src/main.rs`: preset, new flags, effective-config print.
- `kas/crates/kas/src/sched.rs`: `WIDE_MARGINS`, `wide_chains()`, `portfolio(.., round)`, phase 0 filter + near-miss rounds, adaptive start, `recompress_plan_exists(.., slack)`, candidate filter in `final_recompress_k`.
- `kas/crates/sparrow/src/config.rs`, `optimizer/explore.rs`, `optimizer/mod.rs`: stall cut-off.

Details:
- (a) Phase-0 order = raw excess ascending; plans above `rc-max-excess` dropped only if some plan at or below exists. Same filter on the K assembled candidates (and the old "more blocks within 10 mm" reorder is skipped when the filter is on).
- (b) per-candidate time cap with wide margins: clamp(0.6 * left / min(#cands, 2), 18, 60) s (base: clamp(0.6 * left / #cands, 8, 50)).
- (c) after a candidate's round 0, while 0 < residual <= rc-near, up to 2 more portfolio rounds from the best chain's output: round 1 = margins not used in round 0 (padded to the thread count with repeats), pass order swapped (SLP before LP) in odd rounds, LP/SLP trust (and rotation trust) multiplied by a per-chain factor in {0.5,2,1,3,0.3,1.5}, stop gain 0.01 mm. The y-jitter variant was not implemented (it would break the >= 1.0015 mm verified gaps the LP starts from). The next candidate is tried only after these rounds (if more candidates exist the extra rounds are limited to 70 % of the remaining time).
- (d) the stage starts at `max(recompress_time, 2 * rc_chain_est + 20)` s before the end when a plan within `rc-max-excess` exists (checked every 3 s). The chain estimate is a constant (35 s, from the 18-50 s measured today), not measured online; with the preset 2*35+20 = 90 < recompress-time 110, so the early start never fires with the preset values at 300 s. It only matters if `--recompress-time` is lowered.
- E2: the failure counter is the existing per-width infeasible pool (cleared on every width shrink); at n consecutive failures at the same width exploration returns the best feasible solution. The unused part of the exploration time limit is added to the compression time limit of the same block run (`run_block`), so each job's total budget and the slot schedule are unchanged (no time is returned to other jobs; slots run their jobs sequentially with fixed budgets). Compression's time-based shrink decay uses the extended limit. Log line `[EXPL-STALL] cut after ... moved to compression`.

## Verified (actually run)

- `cargo test --release -p kas-compose -p kas-blocks`: 4 + 3 + 10 tests ok, 0 failed.
- `cargo test --release -p kas --test e2e -- --test-threads=1`: 11 passed, 0 failed (217.6 s, first build of the code; re-run on the final build: 11 passed, 218.4 s; kas bin unit tests 4 passed).
- Offline (set_000227, raw plan `results/bench/v3_d25/dump_a2/set_000227_n14_ex68.1_rc0.json`, 68.1 mm over), `kas rcstage --threads 5 --time 100 --preset v4`: residual -0.12 mm (-0.11 in the first build), 43.5 s (60 s in the first run), winner margin 7e-4, `kas validate` valid, n = 14, min_gap 1.0015. Chains (mm left): 2e-6: 8.42, 1e-4: 1.80, 5e-4: 0.79, 7e-4: -0.12, 2e-3: 2.28. Not compared against the base margin set on the same plan (7e-4 is also in the base set), so this does not show an advantage of the wide set.
- Same plan with `--threads 2` (chains 2e-6, 2e-3): round 0 -> 1.86 mm; near-miss rounds 1, 2 -> 1.86, 1.70 mm (round 2 with perturbed trust gained 0.16 mm in 18.7 s); not closed. This is the only exercise of the near-miss path.
- Identity without preset: v4 binary vs `results/bench/int3_t300/bin/kas`, same flags/env, seed 0, 4 threads, 40 s on set_000227: same commit sequence (n=11 at the same min_gap 1.0030664923708046, n=13 at the same min_gap 1.0030042814086648, same compaction/recompress messages). Phase-B excess differed (183.0 vs 128.3 mm, wall-clock dependent). Not compared: final numbers.
- Block level (E2), `blk batch --sets set_000227,set_000596 --k 2 --seeds 0 --t 60 --workers 2 --jobs 1 --orient 0.7:0,0.3:free`, env ROTBIAS=8 POLES, interleaved base/stall/base/stall, final sp_width (mm):

  | set | base r1 | stall r1 | base r2 | stall r2 |
  |---|---|---|---|---|
  | 227 | 883.2 | 872.3 | 878.9 | 883.3 |
  | 596 | 779.2 | 772.4 | 777.5 | 771.4 |

  The cut fired in 2 of 4 stall runs, both at width 894.214, saving 0.8 s and 0.1 s of a 21 s exploration phase. At T = 60 the cut saves almost nothing; evals per run varied 11-27 M between identical runs (machine load), above the noise floor of the comparison. Nothing concluded.
- Full 300 s runs, `--threads 5 --preset v4` (validated with `kas validate`):

  | set | seed | n | kits needed | raw excess of the n+1 plans (mm) | best residual (mm) | stage start | CPU user/sys (s) | max RSS |
  |---|---|---|---|---|---|---|---|---|
  | 227 | 0 | 13 | 14 | 114.8 / 115.2 / 115.2 | 52.1 | 183.6 s | 1032.7 / 22.7 | 526 MB |
  | 621 | 0 | 16 | 17 | 77.6 / 77.6 / 79.8 | 19.3 (after sparrow round) | 183.6 s | 639.3 / 23.1 | 254 MB |
  | 227 | 1 | 13 | 14 | 119.7 / 118.0 | 65.8 | 192.7 s | 727.2 / 24.0 | - |
  | 621 | 1 | 16 | 17 | ~71.4 / 71.5 | 21.6 (round 0), 29-32 after sparrow | - | 946.3 / 29.3 | - |

  No set gained a kit in these four runs (valid, n = 13 and 16, same as the base DP commit at 1.6 s). The block search delivered raw plans of 71-120 mm excess, far above the 68 mm plan used offline, so the final stage could not close them. Near-miss rounds never triggered in real runs (best residuals 19-66 mm > 15 mm). The excess filter did nothing on 227 (every plan > 80, all kept). The early start did not fire (see (d)). No base-binary 300 s run on the same seeds was made today, so no comparison.

## Not verified

- Any gain over the base command in real runs; any effect of the filter at 80 mm (621 seed 0 had all plans below 80 mm; seed 1 ~71 mm).
- Near-miss rounds in a real run; their value is a plateau-escape of ~0.16 mm in the single offline test.
- E2 at 300 s budgets (job exploration phases are longer there) and its effect on kits/final plan; E2 interaction with the S3 -> free schedule (each stage is its own `run_block`, so the cut applies per stage with its own saved time).
- Adaptive start (inactive under preset values).
- dev-50 behaviour of `--final-k 3`.

## Ablation plan for tomorrow (dev-50, >= 2 seeds, 300 s, 5-6 threads)

Arms (all with `--preset v4` and one item switched off):
1. v4 full
2. v4 without E2: `KAS_EXPLORE_STALL=0`
3. v4 without wide margins: `--rc-wide-margins 0` (base 5 margins)
4. v4 without excess filter: `--rc-max-excess 0`
5. v4 without near-miss rounds: `--rc-near 0`
6. v4 without adaptive start: `--rc-adaptive 0` (expected identical to arm 1 at recompress-time 110; useful only with `--recompress-time 60`)
7. v4 with `--final-k 1`
8. v4 without orientation schedule: `KAS_ORIENT=off`
9. base command (no preset), the reference.
Report per arm: mean util, kits gained/lost per set vs arm 9, final-stage residual table (raw excess, residual after round 0, after near-miss), CPU seconds, E2 cut count and seconds saved (`KAS_EXPLORE_STALL_LOG=1`). Seeds 0 and 1 minimum; the noise floor is ~0.5 % at block level.
