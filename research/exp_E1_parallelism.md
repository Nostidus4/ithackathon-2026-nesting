# E1 - parallelism at job level vs worker level (Track 1, 14/12)

**Question** (09b F5): `move_items_multi` keeps only the best worker per iteration; is 8x`--workers 1` (independent seeds) better than 4x2 or 2x4 at 8 threads total?

**Setup**: sparrow_s1 nightly+simd binary, T=40 s (20 explore / 20 compress), blocks k=1 and k=2, 6 mini_30 sets (small UB: 096, 033, 537; large UB: 070, 853, 824), 3 reps (distinct seeds), 3 configs, 108 groups, 648 sparrow runs, 0 failures. Each group = J concurrent processes. Script `experiments/e1/e1run.py`, analysis `experiments/e1/e1analyze.py`, raw `results/bench/e1/e1.jsonl` (uptime per group), summary `e1_summary.txt`.
Widths are normalised per (set,k) by the mean of all runs of that (set,k) (ratio < 1 = narrower than average), then averaged.

| k | J x w | groups | best-of-group | median job | mean job | total Mevals/s (all jobs) |
|---|---|---|---|---|---|---|
| 1 | 8 x 1 | 18 | 0.9917 | 1.0039 | 1.0052 | 61.3 |
| 1 | 4 x 2 | 18 | **0.9861** | 0.9930 | 0.9937 | 66.7 |
| 1 | 2 x 4 | 18 | 0.9862 | 0.9917 | 0.9917 | 57.0 |
| 2 | 8 x 1 | 18 | 0.9902 | 1.0088 | 1.0072 | 31.8 |
| 2 | 4 x 2 | 18 | **0.9820** | 0.9909 | 0.9914 | 32.3 |
| 2 | 2 x 4 | 18 | 0.9831 | 0.9885 | 0.9885 | 24.5 |

Paired (per set,k,rep; n=36; bootstrap 95% CI): best-of-group width ratio 8x1 - 4x2 = **+0.0069** [+0.0038, +0.0101] (8x1 better in 9/36); 2x4 - 4x2 = +0.0006 [-0.0026, +0.0038] (ns); 8x1 - 2x4 = +0.0063 [+0.0021, +0.0105].
By UB group: small-UB sets favour w>=2 (0.980/0.978 vs 0.992 for 8x1); large-UB sets are mixed (k=2: 0.981 4x2 vs 0.985 8x1 vs 0.989 2x4).

**Verdict**: hypothesis F5 (job-level > worker-level) is **not supported**. Even best-of-8 independent seeds (8x1) is ~0.7% wider than best-of-4 with 2 workers; per-job quality of w=1 is 1.0% worse than w=2, more than best-of-8 vs best-of-4 seed gain (~0.3%). 4x2 ~ 2x4 (indistinguishable; 2x4 has lower evals/s at k=2, so no reason to prefer it). **Recommendation: keep J=4 x w=2 (H3e default).** Do not switch to w=1; w=2->4 shows no measurable gain, so keep more seeds for diversity.
For scale: H3e measured T20->T80 (4x compute) at about -1% width/kit, so a 0.7% loss is not negligible.

**Caveats**: (1) machine not quiet: load averages at group start were 4-14 (mean 12; the 8 threads themselves contribute ~8; other-user background processes on the host were present at the start, load ~3-4 at idle, a foreign `second-look` venv process used ~50% of a core). (2) 6 sets only, 3 reps; per-(set,k) normalisation; noise cv ~0.6% per job. (3) T=40 only; behaviour at T=80 may differ. (4) "total Mevals/s" is parsed from the sparrow log (sum of evals/s x separation time) and includes work later discarded by worker-level selection, so it is not a quality measure. (5) Blocks only, not full layouts; no validator run on E1 output (not final layouts).
