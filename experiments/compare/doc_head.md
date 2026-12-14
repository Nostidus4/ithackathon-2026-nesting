# Fair comparison kas vs sparrow under equal wall budgets (E-A, E-B)

Date 2026-12-15. Code: `experiments/compare/{runner,postcheck,analyze,write_doc}.py`, `go.sh`. Raw data: `results/bench/compare/{runs.jsonl,postcheck.jsonl,out/,out_repaired/,bin/kas}`.

## Method
- Same machine (8 cores), one solver instance at a time, kas and sparrow interleaved per instance; mean 1-min load at start is reported per row (it includes the other solver's previous run, so ~6-9 is expected, not foreign load).
- **kas**: frozen binary `results/bench/compare/bin/kas` built after the exit-fix (`research/exp_kas_exit_fix.md`), default config, `--time T --seed 0`, default threads = 8.
- **sparrow** (v0.3.0, external/sparrow), `--workers 8`, seed 0 (retry seed 1), conversion exactly as `experiments/sparrow_ref/convert.py` (sep 1.005, strip_height W+2 sep, shift back). Sparrow solves a *fixed-n* strip problem, so n is found by a short search whose TOTAL wall is <= T:
  - up to 3 sparrow runs on n-kit instances (demand = quantity*n); runs 1-2 get s=(T-1)//3 s each, run 3 gets all the remaining budget int(T-0.5-elapsed-0.25) (skipped if < 2 s);
  - n0 = floor(0.80*UB); next n = max(n+1, floor(n*6000/len)) after a feasible run, max(best+1, min(n-1, floor(n*6000/len))) after an infeasible one; if the search has converged, the remaining budget retries best+1 with seed 1;
  - feasible = strip length <= 6000 and exact Python validator valid; reported n = largest feasible n (0 if none; never happened);
  - wall counted = sum of sparrow subprocess walls (conversion/validation between runs, ~0.05-0.3 s, is outside and recorded as `wall_total_incl_overhead`). Max measured sparrow wall slightly exceeds T in some runs (see table), because `-t` excludes process start/finalisation.
- Validation of every output: Python exact validator (`nesting.validate`), node oracle (`nesting.oracle_check_many`); outputs the oracle flags while exact-valid are repaired with `nesting.oracle_repair.repair`. "raw" rows = n of exact-valid output; "after repair" rows count an output as 0 if still oracle-invalid.
- E-B: mini_30, T in {10,30,60,100}. E-A: first 100 of `dev` (split.json order) + all mini_30 = 113 sets, T=100 (the mini_30 T=100 runs are shared with E-B; 17 of mini_30 lie in the first 100 dev).
- Statistics: paired per-instance difference of n/UB (kas - sparrow), mean and bootstrap 95% CI (10 000 resamples, seed 0), win/tie/loss by n.
- Baselines A/B/C/shelf: existing CSVs of results/bench on mini_30 (120 s, seed 0, measured under heavy load / 2 workers earlier; NOT re-run, so only reference points).
