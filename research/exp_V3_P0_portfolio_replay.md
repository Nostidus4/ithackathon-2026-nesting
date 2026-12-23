# V3-P0 — Replay of existing logs: is there headroom for a portfolio / per-file selector?

Step "P0" of [27_algorithm_portfolio.md](27_algorithm_portfolio.md) section 6. Offline analysis of results already on disk. No solver was run, nothing was built, no geometry is read (only per-set aggregates from `results/dataset_analysis/sets.csv` and `pieces.csv`). Everything below is produced by `experiments/analysis/portfolio_replay.py` (stdlib python, about 5 s, one thread); the numbered sections 1 and 2 are its verbatim output.

Definitions are those of 27 section 3: u(i,s,r) = n A_i / (6000 x 1500), U(i,s) = mean over seeds, SBS, VBS, headroom = VBS - SBS, seed oracle = mean_i max_r u - mean_i mean_r u. At block level the score is -log(width), so "ratio" means width ratio (below 1 is narrower, better). Bootstrap CIs are 95 percent, resampling files (4000 resamples, fixed seed). Sample sizes at block level are tiny (6 or 8 files, 2 or 3 seeds), so every block-level statement is a description of those files, not an estimate for the population.

## 0. Summary (what was computed)

1. Full-layout level. The only complete-solver configurations with several seeds under equal conditions are (a) kas M9 vs sparrow on fresh150 (2 seeds, 100 s, 8 threads) and (b) M9-new vs M9-base on mini30 (2 seeds, 100 s, 8 threads). In (a) sparrow is never better than kas on any file by seed-mean (0/150), so headroom is exactly 0 and the portfolio has nothing to add; kas+kas (best of two seeds) gains +0.212 pts over a single kas run, kas+sparrow gains 0. In (b) the two configurations are nearly the same algorithm: VBS - SBS = 0.092 pts (2-seed means), the seed oracle of M9-new alone is +0.267 pts and of M9-base +0.330 pts, the mixed pair new+base is 0.094 pts below new+new (CI [-0.340, +0.080]), and a cross-fit selector (choose per file on one seed, evaluate on the other) gains 0.000. The number of files where n differs between the two configs in one seed (5 and 4 of 30) is the same as between two seeds of the same config (4 and 5 of 30).
2. Block level (D16/D17/D9, 8 groups of 6-8 files). Mixed pairs of runs (two different strategies) behave like an average of the two same-strategy pairs. No mixed pair was clearly narrower than the better of its two same-strategy pairs. The best same-strategy pair (e.g. S3+S3 at k=2: median 0.9844 of default+default; rot8+rot8: 0.9862; poles_lo+poles_lo: 0.9847) is narrower than default+S3 / default+rot8 / default+poles_lo (0.9905 / 0.9922 / 0.9869), and each of those mixed pairs is wider than the corresponding same-strategy pair on 7/8, 5/6 and 6/6 files respectively. The cross-fit per-file selector over strategies changes log-width by -0.44 % to +0.39 % (8 groups, mean +0.08 %, 0 of 8 CIs excluding zero in the favourable direction, 1 of 8 excluding zero in the unfavourable direction).
3. Per-file winner agreement between seeds is at chance level (all 8 groups; n of 6-8 files), and rank correlations of instance features with the per-file effect are not distinguishable from what shuffling produces after allowing for the 15 collinear features x 14 targets examined (16 cells above threshold vs 6.0 expected under shuffling, 95th percentile 12). The signs flip between k=2 and k=3 for the same arm on the same files (e.g. rot8 vs max_dim: -0.94 at k=2, +0.77 at k=3).
4. Verdict: on the data that exist, there is no evidence that a selector or a mixed-strategy portfolio beats the same strong configuration with another seed. This is absence of evidence at low power, not evidence of absence; see section 4 for the smallest measurement that would settle it.

## Data inventory (what was used, what was not)

Used (paths relative to the main checkout `/Users/mac/Documents/ITHackathon`):

| Source | Content | Used for |
|---|---|---|
| `results/bench/compare_fresh150/runs.jsonl`, `compare_fresh150_s1/runs.jsonl` | kas and sparrow, 150 files, T=100 s, sparrow 8 workers, seeds 0 and 1 (kas n cross-checked equal to `results/bench/fresh150/s0|s1/summary.jsonl` on 150/150) | F1, F1b |
| `results/bench/kas_m9/mini_{new,base}_s{0,1}/summary.jsonl` | M9 new and base, 30 files, T=100 s, seeds 0,1 | F2 |
| `results/bench/quality/t100_s1`, `t100_s2`, `t300_s0`, `t600_s0` (`summary.jsonl`) | M9 new, same 30 files, extra seed, rerun of seed 1, 300 s, 600 s | F2b |
| `results/bench/dev200/s0/summary.jsonl` | M9 new and base, 200 files, seed 0, T=100 s | F3 (1 seed) |
| `results/bench/compare/runs.jsonl` (T=100 rows) | kas and sparrow on 113 of the dev200 files, seed 0 | F3b (1 seed) |
| `results/bench/int100_t300/bundle/progress.tsv` | V3-INT 300 s / 5 threads vs M9 100 s / 8 threads (`base_n_100s`), 62 sets | F4, confounded |
| `results/dataset_analysis/sets.csv`, `pieces.csv` | kit area, n types, area shares, convexity, etc. | u and features |
| `.claude/worktrees/v3-d16/results/bench/v3_d16/{screen,grid,two}/**/results.jsonl` | D16 strategies default, S1, S3, S3_t3, S6, two-stage; 8 files, seeds 0,1; k=2 T=60 and k=3 T=120 | block groups D16-k2, D16-k3 |
| `.claude/worktrees/v3-d17/results/bench/v3_d17/**/results.jsonl` | D17 default, rot4, rot8, clone8, m6_*, swapsim2, quick arms; 6 files; k=2 T=60 seeds 0,1,2; k=3 T=180 seeds 0,1 | D17-k2, D17-k3, D17-quick |
| `.claude/worktrees/v3-d9/results/bench/v3_d9/**/results.jsonl` | D9 engine flags; 6 files; k=2 T=120; seeds 0,1 (sequential, and interleaved i2 arms) and 2,3 (interleaved) | D9-A, D9-B, D9-C |

Found but not usable for this question: `results/bench/eval200/s0`, `results/bench/full1000/*`, `results/bench/fresh150/s{0,1}` as the only config (one config, so no portfolio; fresh150 two-seed kas is covered through `compare_fresh150*`); `results/bench/dev50_t300` (empty); `results/bench/int100_t300/base300` (empty); `results/bench/quality/t300_s1` (5 files, interrupted); the D16 screen-only arms S2, S4, S4m, S5, S7 (4 files, seed 0 only, no replicate); D17 arms adapt, jam, ord_large, pen0.4 (3 files, seed 0 only); D9 k3/k4 arms (different k and T from the k=2 arms; not comparable); the many single-config experiment directories under `results/bench` (hybrid, lns, nfp_blf, overlap_min, module_tiling, kas_gate2, h3*, ...), which were run on varying subsets with one config and seed each and were not inspected beyond listing. The "S3_t3" arm of D16 is S3 with the 3 percent large-piece threshold instead of 5 percent (a variant of S3, not a new strategy). Two-stage = 42 s S3 then 18 s free compress (total 60 s, as D16 `twostage`).

Equal-condition rules applied: only runs with the same files, k, T (block) or the same nominal time and threads (full layout) are compared. Remaining confounds: M9-new stops at about 97 s wall and M9-base at about 80 s although both are `--time 100`; D16 and D9-A arms ran one after another on a shared machine (not interleaved; D9-A default ran first under heavy load, evals/s about half of later runs); D9-B and D9-C are interleaved; F4 mixes 300 s/5 threads with 100 s/8 threads and is reported separately.

## 1. Full-layout level (n kits per file; u = n*A/(6000*1500))

### F1. fresh150, kas vs sparrow, T=100 s, 8 threads, seeds 0,1 (equal conditions)

- sources: results/bench/compare_fresh150/runs.jsonl (seed 0), compare_fresh150_s1/runs.jsonl (seed 1); kas n cross-checked equal to results/bench/fresh150/s0|s1/summary.jsonl rust_validate.n on 150/150 files.
- sparrow had 3 no_feasible runs in seed 0 (u=0, counted as 0 as in the definition).
- which kas binary: the M9-era "new" configuration (fresh150 was run before V3 work); not re-verified here.
- files used: 150; configs: kas(M9), sparrow; seeds: [0, 1]

| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |
|---|---:|---|---:|---:|
| kas(M9) | 0.82356 | 0.82387, 0.82325 | 0.00212 | 0 |
| sparrow | 0.77321 | 0.76521, 0.78121 | 0.01509 | 3 |

SBS = kas(M9) 0.82356; VBS = 0.82356; headroom VBS-SBS = 0.00000 util (0.000 pts)

Marginal contribution dVBS(b | all other configs):
- kas(M9): dVBS = 0.05035 util (5.035 pts), strictly better on 117/150 files (by seed-mean U)
- sparrow: dVBS = 0.00000 util (0.000 pts), strictly better on 0/150 files (by seed-mean U)

Files where configs differ in n (by seed, and by seed-mean u):
- kas(M9) vs sparrow: per seed [107, 108] of 150; by seed-mean: 117
- same config kas(M9), seed 0 vs 1: n differs on 16 of 150 files
- same config sparrow, seed 0 vs 1: n differs on 41 of 150 files

Best-of-two with equal budget (2 runs), mean util over files; mixed = average over all (seed,seed') pairs with different seeds:

| pair | mean best-of-two util | vs best same-config pair: diff (95% CI over files) | files mixed>same / <same |
|---|---:|---|---:|
| (single run, SBS kas(M9)) | 0.82356 | | |
| kas(M9)+kas(M9) | 0.82568 | | |
| sparrow+sparrow | 0.78830 | | |
| kas(M9)+sparrow | 0.82356 | -0.00212 [-0.00321, -0.00115] vs kas(M9)+kas(M9) | 0 / 16 |

Cross-fit per-file selector (pick best config per file on seed r, evaluate on seed r'; fixed baseline = SBS config chosen on seed r; averaged over 2 ordered seed pairs):
- selector 0.82356, fixed 0.82356, difference 0.00000 util [95% CI 0.00000, 0.00000]; selector deviates from fixed config on 0.0 files on average

Winner stability across seeds (untied files only; chance = from marginals, p = file-shuffle permutation):
- seeds 0,1: n_untied=98, agreement 1.000, expected by chance 1.000, perm p=1.000

Reproducibility of the file-level preference d = u(A)-u(B) between seeds:
- kas(M9) - sparrow: Spearman(d_seed_a, d_seed_b) = 0.564; sign agreement of nonzero d = 1.000; sd of d (total) 0.08523; cov(d_a,d_b) = -0.0000195 -> file-specific preference sd ~ 0.00000 (0 if cov<=0), mean d = 0.05035

#### F1: Spearman(feature, d = u(kas(M9)) - u(sparrow)), files = 150

| feature | rho (seed-mean d) | rho seed 0 | rho seed 1 |
|---|---:|---:|---:|
| kit_area | -0.325 | -0.359 | -0.263 |
| n_types | 0.207 | 0.175 | 0.185 |
| n_pieces | 0.207 | 0.175 | 0.193 |
| ub_kits | 0.327 | 0.364 | 0.256 |
| top3_area_share | -0.087 | -0.078 | -0.051 |
| largest_piece_share | 0.238 | 0.266 | 0.159 |
| max_dim | -0.245 | -0.270 | -0.235 |
| max_dim_over_1500 | -0.245 | -0.270 | -0.235 |
| max_min_width | -0.262 | -0.269 | -0.262 |
| mean_convexity | 0.117 | 0.079 | 0.107 |
| hull_ratio | -0.010 | 0.022 | 0.029 |
| buf_ratio | 0.437 | 0.479 | 0.330 |
| mean_nverts | -0.246 | -0.239 | -0.231 |
| frac_convex_types | 0.133 | 0.141 | 0.079 |
| frac_mirror_sym | 0.185 | 0.187 | 0.150 |

(sparrow valid in both seeds on 147/150 files; the 3 invalid files contribute to headroom as u=0 for sparrow.)

### F1b. fresh150 restricted to files where sparrow is valid in both seeds

- same data as F1, files with a sparrow no_feasible run removed.
- files used: 147; configs: kas(M9), sparrow; seeds: [0, 1]

| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |
|---|---:|---|---:|---:|
| kas(M9) | 0.82382 | 0.82388, 0.82376 | 0.00190 | 0 |
| sparrow | 0.78084 | 0.78083, 0.78085 | 0.00725 | 0 |

SBS = kas(M9) 0.82382; VBS = 0.82382; headroom VBS-SBS = 0.00000 util (0.000 pts)

Marginal contribution dVBS(b | all other configs):
- kas(M9): dVBS = 0.04297 util (4.297 pts), strictly better on 114/147 files (by seed-mean U)
- sparrow: dVBS = 0.00000 util (0.000 pts), strictly better on 0/147 files (by seed-mean U)

Files where configs differ in n (by seed, and by seed-mean u):
- kas(M9) vs sparrow: per seed [104, 108] of 147; by seed-mean: 114
- same config kas(M9), seed 0 vs 1: n differs on 15 of 147 files
- same config sparrow, seed 0 vs 1: n differs on 38 of 147 files

Best-of-two with equal budget (2 runs), mean util over files; mixed = average over all (seed,seed') pairs with different seeds:

| pair | mean best-of-two util | vs best same-config pair: diff (95% CI over files) | files mixed>same / <same |
|---|---:|---|---:|
| (single run, SBS kas(M9)) | 0.82382 | | |
| kas(M9)+kas(M9) | 0.82572 | | |
| sparrow+sparrow | 0.78809 | | |
| kas(M9)+sparrow | 0.82382 | -0.00190 [-0.00288, -0.00100] vs kas(M9)+kas(M9) | 0 / 15 |

Cross-fit per-file selector (pick best config per file on seed r, evaluate on seed r'; fixed baseline = SBS config chosen on seed r; averaged over 2 ordered seed pairs):
- selector 0.82382, fixed 0.82382, difference 0.00000 util [95% CI 0.00000, 0.00000]; selector deviates from fixed config on 0.0 files on average

Winner stability across seeds (untied files only; chance = from marginals, p = file-shuffle permutation):
- seeds 0,1: n_untied=98, agreement 1.000, expected by chance 1.000, perm p=1.000

Reproducibility of the file-level preference d = u(A)-u(B) between seeds:
- kas(M9) - sparrow: Spearman(d_seed_a, d_seed_b) = 0.636; sign agreement of nonzero d = 1.000; sd of d (total) 0.03544; cov(d_a,d_b) = 0.0006546 -> file-specific preference sd ~ 0.02559 (0 if cov<=0), mean d = 0.04297

### F2. mini30, M9 new vs base, T=100 s, 8 threads, seeds 0,1 (equal conditions except wall: new 97 s, base 80 s)

- sources: results/bench/kas_m9/mini_{new,base}_s{0,1}/summary.jsonl (32 rows each incl. non-mini; common files kept).
- base stops at about 80 s wall, new at about 97 s (they are not equal in used time).
- files used: 30; configs: M9-new, M9-base; seeds: [0, 1]

| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |
|---|---:|---|---:|---:|
| M9-new | 0.82459 | 0.82354, 0.82564 | 0.00267 | 0 |
| M9-base | 0.82122 | 0.81954, 0.82291 | 0.00330 | 0 |

SBS = M9-new 0.82459; VBS = 0.82551; headroom VBS-SBS = 0.00092 util (0.092 pts)

Marginal contribution dVBS(b | all other configs):
- M9-new: dVBS = 0.00429 util (0.429 pts), strictly better on 6/30 files (by seed-mean U)
- M9-base: dVBS = 0.00092 util (0.092 pts), strictly better on 2/30 files (by seed-mean U)

Files where configs differ in n (by seed, and by seed-mean u):
- M9-new vs M9-base: per seed [5, 4] of 30; by seed-mean: 8
- same config M9-new, seed 0 vs 1: n differs on 4 of 30 files
- same config M9-base, seed 0 vs 1: n differs on 5 of 30 files

Best-of-two with equal budget (2 runs), mean util over files; mixed = average over all (seed,seed') pairs with different seeds:

| pair | mean best-of-two util | vs best same-config pair: diff (95% CI over files) | files mixed>same / <same |
|---|---:|---|---:|
| (single run, SBS M9-new) | 0.82459 | | |
| M9-new+M9-new | 0.82726 | | |
| M9-base+M9-base | 0.82452 | | |
| M9-new+M9-base | 0.82632 | -0.00094 [-0.00340, 0.00080] vs M9-new+M9-new | 1 / 2 |

Cross-fit per-file selector (pick best config per file on seed r, evaluate on seed r'; fixed baseline = SBS config chosen on seed r; averaged over 2 ordered seed pairs):
- selector 0.82459, fixed 0.82459, difference 0.00000 util [95% CI 0.00000, 0.00000]; selector deviates from fixed config on 1.0 files on average

Winner stability across seeds (untied files only; chance = from marginals, p = file-shuffle permutation):
- fewer than 3 files with a strict (untied) winner in both seeds: not computable

Reproducibility of the file-level preference d = u(A)-u(B) between seeds:
- M9-new - M9-base: Spearman(d_seed_a, d_seed_b) = 0.166; sign agreement of nonzero d = 1.000; sd of d (total) 0.01454; cov(d_a,d_b) = 0.0000114 -> file-specific preference sd ~ 0.00338 (0 if cov<=0), mean d = 0.00337

#### F2: Spearman(feature, d = u(M9-new) - u(M9-base)), files = 30

| feature | rho (seed-mean d) | rho seed 0 | rho seed 1 |
|---|---:|---:|---:|
| kit_area | -0.059 | -0.128 | -0.072 |
| n_types | 0.211 | 0.013 | 0.314 |
| n_pieces | 0.142 | -0.050 | 0.307 |
| ub_kits | 0.064 | 0.124 | 0.082 |
| top3_area_share | -0.179 | -0.063 | -0.129 |
| largest_piece_share | -0.017 | -0.013 | 0.008 |
| max_dim | 0.096 | -0.075 | 0.076 |
| max_dim_over_1500 | 0.096 | -0.075 | 0.076 |
| max_min_width | 0.080 | -0.144 | 0.128 |
| mean_convexity | 0.069 | -0.247 | 0.498 |
| hull_ratio | -0.083 | 0.167 | -0.442 |
| buf_ratio | 0.151 | 0.130 | 0.183 |
| mean_nverts | -0.184 | 0.082 | -0.460 |
| frac_convex_types | 0.167 | 0.017 | 0.230 |
| frac_mirror_sym | 0.203 | 0.205 | 0.028 |

### F2b. mini30 M9-new: extra seeds / replicates / longer time (same files)

files common to all of these: 30; M9-new at 100 s unless stated; sources results/bench/kas_m9/mini_new_s{0,1}, results/bench/quality/t100_s{1,2}, t300_s0, t600_s0 (quality/t300_s1 has only 5 files and is not used).

| run | mean util | files differing from s0 (n) |
|---|---:|---:|
| s0 (mini_new_s0) | 0.82354 | 0 |
| s1 (mini_new_s1) | 0.82564 | 4 |
| s1 rerun (quality/t100_s1) | 0.82563 | 3 |
| s2 (quality/t100_s2) | 0.82228 | 4 |
| t300 s0 | 0.82809 | 4 |
| t600 s0 | 0.82982 | 6 |

- mean of the 4 100-s runs: 0.82427
- best-of-2 over 100-s runs (mean over all 6 combinations): 0.82703 (gain over mean single run 0.00276)
- best-of-3 over 100-s runs (mean over all 4 combinations): 0.82778 (gain over mean single run 0.00350)
- single 300-s run: 0.82809 (gain over mean 100-s run 0.00382); single 600-s run: 0.82982 (gain 0.00554).
- same seed 1 run twice: n differs on 3/30 files, mean util 0.82564 vs 0.82563 (solver is not bit-deterministic, so a "same seed" rerun is another independent draw).
- confounds: 300 s / 600 s runs use 3x / 6x the time of one 100-s run, the same 8 threads; best-of-k over 100-s runs uses k x 100 s serially.

### F3. dev200, M9 new vs base, seed 0, T=100 s, 8 threads (one seed)

- source: results/bench/dev200/s0/summary.jsonl (cfg field; ALLDONE row ignored). Wall: new 97 s, base 80 s.
- one seed: no seed oracle, no cross-fit, VBS is optimistic.
- files used: 200; configs: M9-new, M9-base; seeds: [0]

| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |
|---|---:|---|---:|---:|
| M9-new | 0.82031 | 0.82031 | n/a | 0 |
| M9-base | 0.82011 | 0.82011 | n/a | 0 |

SBS = M9-new 0.82031; VBS = 0.82242; headroom VBS-SBS = 0.00211 util (0.211 pts)
(single seed: VBS is optimistic because it selects on the same noisy run)

Marginal contribution dVBS(b | all other configs):
- M9-new: dVBS = 0.00231 util (0.231 pts), strictly better on 12/200 files (by seed-mean U)
- M9-base: dVBS = 0.00211 util (0.211 pts), strictly better on 8/200 files (by seed-mean U)

Files where configs differ in n (by seed, and by seed-mean u):
- M9-new vs M9-base: per seed [20] of 200; by seed-mean: 20

### F3b. dev200 subset (113 files), M9 new / base / kas(compare) / sparrow, seed 0, T=100 s, 8 threads (one seed)

- sources: dev200/s0/summary.jsonl and results/bench/compare/runs.jsonl (T=100 rows, 113 files for both solvers). compare/ "kas" rows are a separate kas run (not identical to dev200 "new" n); sparrow 1 no_feasible run counted as 0.
- one seed per config.
- files used: 113; configs: M9-new, M9-base, sparrow, kas(compare); seeds: [0]

| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |
|---|---:|---|---:|---:|
| M9-new | 0.82307 | 0.82307 | n/a | 0 |
| M9-base | 0.82165 | 0.82165 | n/a | 0 |
| sparrow | 0.75997 | 0.75997 | n/a | 1 |
| kas(compare) | 0.81795 | 0.81795 | n/a | 0 |

SBS = M9-new 0.82307; VBS = 0.82515; headroom VBS-SBS = 0.00208 util (0.208 pts)
(single seed: VBS is optimistic because it selects on the same noisy run)

Marginal contribution dVBS(b | all other configs):
- M9-new: dVBS = 0.00168 util (0.168 pts), strictly better on 5/113 files (by seed-mean U)
- M9-base: dVBS = 0.00148 util (0.148 pts), strictly better on 2/113 files (by seed-mean U)
- sparrow: dVBS = 0.00000 util (0.000 pts), strictly better on 0/113 files (by seed-mean U)
- kas(compare): dVBS = 0.00036 util (0.036 pts), strictly better on 1/113 files (by seed-mean U)

Files where configs differ in n (by seed, and by seed-mean u):
- M9-new vs M9-base: per seed [12] of 113; by seed-mean: 12
- M9-new vs sparrow: per seed [90] of 113; by seed-mean: 90
- M9-new vs kas(compare): per seed [12] of 113; by seed-mean: 12
- M9-base vs sparrow: per seed [87] of 113; by seed-mean: 87
- M9-base vs kas(compare): per seed [13] of 113; by seed-mean: 13
- sparrow vs kas(compare): per seed [88] of 113; by seed-mean: 88

#### F3b: Spearman(feature, d = u(kas(compare)) - u(sparrow)), files = 113

| feature | rho (seed-mean d) | rho seed 0 |
|---|---:|---:|
| kit_area | -0.288 | -0.288 |
| n_types | 0.049 | 0.049 |
| n_pieces | 0.074 | 0.074 |
| ub_kits | 0.282 | 0.282 |
| top3_area_share | -0.019 | -0.019 |
| largest_piece_share | 0.227 | 0.227 |
| max_dim | -0.101 | -0.101 |
| max_dim_over_1500 | -0.101 | -0.101 |
| max_min_width | -0.208 | -0.208 |
| mean_convexity | 0.127 | 0.127 |
| hull_ratio | -0.181 | -0.181 |
| buf_ratio | 0.328 | 0.328 |
| mean_nverts | -0.170 | -0.170 |
| frac_convex_types | 0.024 | 0.024 |
| frac_mirror_sym | 0.125 | 0.125 |

#### F3: Spearman(feature, d = u(M9-new) - u(M9-base)), files = 200

| feature | rho (seed-mean d) | rho seed 0 |
|---|---:|---:|
| kit_area | -0.110 | -0.110 |
| n_types | -0.143 | -0.143 |
| n_pieces | -0.162 | -0.162 |
| ub_kits | 0.108 | 0.108 |
| top3_area_share | 0.201 | 0.201 |
| largest_piece_share | 0.121 | 0.121 |
| max_dim | -0.005 | -0.005 |
| max_dim_over_1500 | -0.005 | -0.005 |
| max_min_width | -0.003 | -0.003 |
| mean_convexity | -0.038 | -0.038 |
| hull_ratio | 0.020 | 0.020 |
| buf_ratio | 0.005 | 0.005 |
| mean_nverts | -0.108 | -0.108 |
| frac_convex_types | 0.066 | 0.066 |
| frac_mirror_sym | 0.153 | 0.153 |

### F4 (CONFOUNDED). 62 sets, V3-INT 300 s/5 threads vs M9 100 s/8 threads, one run each

- source: results/bench/int100_t300/bundle/progress.tsv (62 rows; column base_n_100s is the M9 100-s n recorded there).
- time budget and thread count differ, so this is NOT an equal-condition comparison; it shows how much the two runs differ, not a portfolio value.
- files used: 62; configs: V3-INT 300s/5thr, M9 100s/8thr (base_n_100s); seeds: [0]

| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |
|---|---:|---|---:|---:|
| V3-INT 300s/5thr | 0.83642 | 0.83642 | n/a | 0 |
| M9 100s/8thr (base_n_100s) | 0.82106 | 0.82106 | n/a | 0 |

SBS = V3-INT 300s/5thr 0.83642; VBS = 0.83642; headroom VBS-SBS = 0.00000 util (0.000 pts)
(single seed: VBS is optimistic because it selects on the same noisy run)

Marginal contribution dVBS(b | all other configs):
- V3-INT 300s/5thr: dVBS = 0.01535 util (1.535 pts), strictly better on 18/62 files (by seed-mean U)
- M9 100s/8thr (base_n_100s): dVBS = 0.00000 util (0.000 pts), strictly better on 0/62 files (by seed-mean U)

Files where configs differ in n (by seed, and by seed-mean u):
- V3-INT 300s/5thr vs M9 100s/8thr (base_n_100s): per seed [18] of 62; by seed-mean: 18

## 2. Block level (width of k-kit blocks; lower is better)

Data: results.jsonl of worktrees v3-d16, v3-d17, v3-d9 (under .claude/worktrees/*/results/bench/v3_d{16,17,9}); width = the `width` field (final block width). Widths are only compared inside one group (same files, k, T). Score = -log(width).

### D16-k2 (k=2, T=60 s)

- D16 orientation strategies, 8 files x seeds 0,1, T=60 (screen+grid logs; two-stage = 42 s S3 + 18 s free, total 60 s). D16 arms ran sequentially on a shared machine (not interleaved).
- files: 8 (101, 278, 287, 408, 445, 583, 720, 888), seeds [0, 1], arms 6: default, S1, S3, S6, S3_t3, two(S3 42s+free 18s)

Per-arm mean width ratio vs reference arm `default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| S1 | 0.9935 | 0.9906 | [0.9819, 0.9994] | 7 / 0 / 1 |
| S3 | 0.9882 | 0.9880 | [0.9815, 0.9963] | 7 / 0 / 1 |
| S6 | 0.9981 | 0.9995 | [0.9840, 1.0121] | 4 / 0 / 4 |
| S3_t3 | 0.9890 | 0.9856 | [0.9711, 0.9966] | 8 / 0 / 0 |
| two(S3 42s+free 18s) | 0.9858 | 0.9851 | [0.9695, 0.9984] | 7 / 0 / 1 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default: 0.0069, S1: 0.0058, S3: 0.0112, S6: 0.0092, S3_t3: 0.0116, two(S3 42s+free 18s): 0.0062

Cross-fit selector over key arms (default, S3, S1, S6, S3_t3, two(S3 42s+free 18s)): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): -0.0024 (width ratio selector/fixed 0.9976; below 1 = selector narrower), 95% CI of the log change [-0.0066, +0.0017]; selector deviates from the fixed arm on 5.0/8 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=8, agreement 0.250, expected by chance 0.219, perm p=0.571

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default vs S3: Spearman -0.310, sign agreement 0.625, cov(d_a,d_b) = -0.000053, var(d) = 0.000177
- default vs S1: Spearman 0.429, sign agreement 0.875, cov(d_a,d_b) = 0.000149, var(d) = 0.000227
- default vs S6: Spearman 0.595, sign agreement 0.625, cov(d_a,d_b) = 0.000145, var(d) = 0.000264
- default vs S3_t3: Spearman 0.690, sign agreement 0.625, cov(d_a,d_b) = 0.000170, var(d) = 0.000232
- default vs two(S3 42s+free 18s): Spearman 0.524, sign agreement 0.750, cov(d_a,d_b) = 0.000134, var(d) = 0.000241
- S3 vs S1: Spearman 0.310, sign agreement 0.750, cov(d_a,d_b) = 0.000029, var(d) = 0.000250
- S3 vs S6: Spearman 0.643, sign agreement 0.625, cov(d_a,d_b) = 0.000277, var(d) = 0.000361
- S3 vs S3_t3: Spearman -0.500, sign agreement 0.500, cov(d_a,d_b) = -0.000011, var(d) = 0.000142
- S3 vs two(S3 42s+free 18s): Spearman -0.143, sign agreement 0.500, cov(d_a,d_b) = -0.000001, var(d) = 0.000089
- S1 vs S6: Spearman 0.405, sign agreement 0.750, cov(d_a,d_b) = 0.000466, var(d) = 0.000602
- S1 vs S3_t3: Spearman 0.405, sign agreement 0.625, cov(d_a,d_b) = 0.000024, var(d) = 0.000180
- S1 vs two(S3 42s+free 18s): Spearman 0.619, sign agreement 0.625, cov(d_a,d_b) = 0.000159, var(d) = 0.000209
- S6 vs S3_t3: Spearman 0.619, sign agreement 0.500, cov(d_a,d_b) = 0.000499, var(d) = 0.000640
- S6 vs two(S3 42s+free 18s): Spearman 0.714, sign agreement 0.750, cov(d_a,d_b) = 0.000423, var(d) = 0.000465
- S3_t3 vs two(S3 42s+free 18s): Spearman 0.095, sign agreement 0.500, cov(d_a,d_b) = -0.000023, var(d) = 0.000125

Best-of-two (2 runs, widths): ratio vs `default`+`default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default+default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/8/0 |
| default+S3 (mixed) | 0.9905 | 0.9912 | [0.9878, 0.9993] | 7/0/1 |
| default+S1 (mixed) | 0.9957 | 0.9925 | [0.9826, 1.0024] | 6/0/2 |
| default+S6 (mixed) | 0.9999 | 0.9971 | [0.9843, 1.0036] | 4/0/4 |
| default+S3_t3 (mixed) | 0.9893 | 0.9875 | [0.9774, 0.9993] | 8/0/0 |
| default+two(S3 42s+free 18s) (mixed) | 0.9892 | 0.9876 | [0.9757, 1.0014] | 6/0/2 |
| S3+S3 (same) | 0.9844 | 0.9855 | [0.9819, 0.9922] | 7/0/1 |
| S3+S1 (mixed) | 0.9893 | 0.9876 | [0.9826, 0.9936] | 8/0/0 |
| S3+S6 (mixed) | 0.9899 | 0.9892 | [0.9815, 0.9946] | 7/0/1 |
| S3+S3_t3 (mixed) | 0.9842 | 0.9842 | [0.9774, 0.9929] | 8/0/0 |
| S3+two(S3 42s+free 18s) (mixed) | 0.9842 | 0.9847 | [0.9757, 0.9963] | 7/0/1 |
| S1+S1 (same) | 0.9914 | 0.9904 | [0.9805, 0.9975] | 7/0/1 |
| S1+S6 (mixed) | 0.9927 | 0.9903 | [0.9784, 1.0002] | 6/0/2 |
| S1+S3_t3 (mixed) | 0.9874 | 0.9863 | [0.9774, 0.9982] | 7/0/1 |
| S1+two(S3 42s+free 18s) (mixed) | 0.9889 | 0.9852 | [0.9757, 0.9908] | 7/0/1 |
| S6+S6 (same) | 0.9999 | 0.9973 | [0.9811, 1.0114] | 4/0/4 |
| S6+S3_t3 (mixed) | 0.9883 | 0.9869 | [0.9774, 1.0008] | 6/0/2 |
| S6+two(S3 42s+free 18s) (mixed) | 0.9853 | 0.9865 | [0.9751, 0.9983] | 7/0/1 |
| S3_t3+S3_t3 (same) | 0.9813 | 0.9828 | [0.9716, 0.9960] | 8/0/0 |
| S3_t3+two(S3 42s+free 18s) (mixed) | 0.9866 | 0.9847 | [0.9722, 0.9965] | 7/0/1 |
| two(S3 42s+free 18s)+two(S3 42s+free 18s) (same) | 0.9837 | 0.9851 | [0.9729, 1.0005] | 6/0/2 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default+S3 | default+default | 0.9905 | [0.9878, 0.9993] | 7/0/1 |
| default+S3 | S3+S3 | 1.0056 | [1.0017, 1.0108] | 1/0/7 |
| default+S1 | default+default | 0.9957 | [0.9826, 1.0024] | 6/0/2 |
| default+S1 | S1+S1 | 1.0017 | [1.0009, 1.0051] | 1/0/7 |
| default+S6 | default+default | 0.9999 | [0.9843, 1.0036] | 4/0/4 |
| default+S6 | S6+S6 | 1.0007 | [0.9912, 1.0052] | 3/0/5 |
| default+S3_t3 | default+default | 0.9893 | [0.9774, 0.9993] | 8/0/0 |
| default+S3_t3 | S3_t3+S3_t3 | 1.0050 | [1.0007, 1.0091] | 0/0/8 |
| default+two(S3 42s+free 18s) | default+default | 0.9892 | [0.9757, 1.0014] | 6/0/2 |
| default+two(S3 42s+free 18s) | two(S3 42s+free 18s)+two(S3 42s+free 18s) | 1.0031 | [1.0009, 1.0046] | 1/0/7 |
| S3+S1 | S3+S3 | 1.0006 | [0.9980, 1.0065] | 4/0/4 |
| S3+S1 | S1+S1 | 0.9997 | [0.9945, 1.0014] | 4/0/4 |
| S3+S6 | S3+S3 | 1.0024 | [0.9996, 1.0108] | 2/0/6 |
| S3+S6 | S6+S6 | 0.9945 | [0.9851, 1.0004] | 6/0/2 |
| S3+S3_t3 | S3+S3 | 0.9972 | [0.9956, 1.0001] | 6/0/2 |
| S3+S3_t3 | S3_t3+S3_t3 | 1.0014 | [0.9999, 1.0044] | 2/0/6 |
| S3+two(S3 42s+free 18s) | S3+S3 | 1.0004 | [0.9941, 1.0023] | 4/0/4 |
| S3+two(S3 42s+free 18s) | two(S3 42s+free 18s)+two(S3 42s+free 18s) | 0.9996 | [0.9959, 1.0028] | 4/0/4 |
| S1+S6 | S1+S1 | 1.0002 | [0.9978, 1.0027] | 4/0/4 |
| S1+S6 | S6+S6 | 0.9986 | [0.9889, 1.0046] | 4/0/4 |
| S1+S3_t3 | S1+S1 | 0.9979 | [0.9915, 1.0000] | 6/0/2 |
| S1+S3_t3 | S3_t3+S3_t3 | 1.0016 | [1.0005, 1.0059] | 1/0/7 |
| S1+two(S3 42s+free 18s) | S1+S1 | 0.9985 | [0.9871, 1.0011] | 5/0/3 |
| S1+two(S3 42s+free 18s) | two(S3 42s+free 18s)+two(S3 42s+free 18s) | 1.0022 | [0.9919, 1.0034] | 2/0/6 |
| S6+S3_t3 | S6+S6 | 0.9972 | [0.9746, 0.9998] | 7/0/1 |
| S6+S3_t3 | S3_t3+S3_t3 | 1.0038 | [1.0005, 1.0059] | 0/0/8 |
| S6+two(S3 42s+free 18s) | S6+S6 | 0.9968 | [0.9729, 1.0016] | 5/0/3 |
| S6+two(S3 42s+free 18s) | two(S3 42s+free 18s)+two(S3 42s+free 18s) | 1.0023 | [0.9979, 1.0046] | 3/0/5 |
| S3_t3+two(S3 42s+free 18s) | S3_t3+S3_t3 | 1.0015 | [1.0005, 1.0057] | 1/0/7 |
| S3_t3+two(S3 42s+free 18s) | two(S3 42s+free 18s)+two(S3 42s+free 18s) | 0.9987 | [0.9960, 1.0034] | 5/0/3 |

### D16-k3 (k=3, T=120 s)

- D16, k=3, T=120, same 8 files, seeds 0,1.
- files: 8 (101, 278, 287, 408, 445, 583, 720, 888), seeds [0, 1], arms 4: default, S1, S3, S6

Per-arm mean width ratio vs reference arm `default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| S1 | 0.9969 | 0.9932 | [0.9845, 0.9998] | 7 / 0 / 1 |
| S3 | 0.9870 | 0.9859 | [0.9781, 0.9934] | 8 / 0 / 0 |
| S6 | 0.9928 | 0.9893 | [0.9828, 0.9962] | 7 / 0 / 1 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default: 0.0137, S1: 0.0097, S3: 0.0077, S6: 0.0120

Cross-fit selector over key arms (default, S3, S1, S6): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): +0.0031 (width ratio selector/fixed 1.0031; below 1 = selector narrower), 95% CI of the log change [-0.0001, +0.0059]; selector deviates from the fixed arm on 4.5/8 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=8, agreement 0.250, expected by chance 0.297, perm p=0.777

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default vs S3: Spearman 0.167, sign agreement 0.750, cov(d_a,d_b) = 0.000017, var(d) = 0.000101
- default vs S1: Spearman 0.548, sign agreement 0.625, cov(d_a,d_b) = 0.000041, var(d) = 0.000207
- default vs S6: Spearman 0.357, sign agreement 0.875, cov(d_a,d_b) = 0.000036, var(d) = 0.000179
- S3 vs S1: Spearman 0.286, sign agreement 0.500, cov(d_a,d_b) = 0.000051, var(d) = 0.000138
- S3 vs S6: Spearman 0.238, sign agreement 0.625, cov(d_a,d_b) = 0.000025, var(d) = 0.000091
- S1 vs S6: Spearman 0.381, sign agreement 0.750, cov(d_a,d_b) = 0.000046, var(d) = 0.000145

Best-of-two (2 runs, widths): ratio vs `default`+`default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default+default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/8/0 |
| default+S3 (mixed) | 0.9930 | 0.9910 | [0.9839, 0.9952] | 7/0/1 |
| default+S1 (mixed) | 0.9986 | 0.9960 | [0.9904, 1.0023] | 5/0/3 |
| default+S6 (mixed) | 0.9930 | 0.9928 | [0.9874, 0.9998] | 7/0/1 |
| S3+S3 (same) | 0.9880 | 0.9877 | [0.9797, 0.9912] | 7/0/1 |
| S3+S1 (mixed) | 0.9893 | 0.9896 | [0.9824, 0.9988] | 7/0/1 |
| S3+S6 (mixed) | 0.9880 | 0.9889 | [0.9822, 0.9950] | 7/0/1 |
| S1+S1 (same) | 0.9970 | 0.9942 | [0.9853, 1.0064] | 5/0/3 |
| S1+S6 (mixed) | 0.9907 | 0.9915 | [0.9874, 1.0027] | 6/0/2 |
| S6+S6 (same) | 0.9894 | 0.9899 | [0.9807, 0.9995] | 7/0/1 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default+S3 | default+default | 0.9930 | [0.9839, 0.9952] | 7/0/1 |
| default+S3 | S3+S3 | 1.0037 | [1.0019, 1.0054] | 1/0/7 |
| default+S1 | default+default | 0.9986 | [0.9904, 1.0023] | 5/0/3 |
| default+S1 | S1+S1 | 1.0015 | [0.9964, 1.0074] | 3/0/5 |
| default+S6 | default+default | 0.9930 | [0.9874, 0.9998] | 7/0/1 |
| default+S6 | S6+S6 | 1.0029 | [1.0002, 1.0062] | 1/0/7 |
| S3+S1 | S3+S3 | 1.0029 | [0.9971, 1.0054] | 3/0/5 |
| S3+S1 | S1+S1 | 0.9962 | [0.9916, 1.0029] | 5/0/3 |
| S3+S6 | S3+S3 | 1.0013 | [0.9988, 1.0045] | 2/0/6 |
| S3+S6 | S6+S6 | 0.9995 | [0.9955, 1.0016] | 5/0/3 |
| S1+S6 | S1+S1 | 0.9992 | [0.9955, 1.0021] | 5/0/3 |
| S1+S6 | S6+S6 | 1.0010 | [0.9979, 1.0042] | 2/0/6 |

### D17-k2 (k=2, T=60 s)

- D17 search modifications, 6 files x seeds 0,1,2, k=2 T=60.
- files: 6 (278, 408, 445, 583, 720, 888), seeds [0, 1, 2], arms 10: default, clone8, m6_10, m6_25, m6_50, m6_75, rot4, rot4_clone8, rot8, swapsim2

Per-arm mean width ratio vs reference arm `default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| clone8 | 0.9932 | 0.9938 | [0.9827, 1.0054] | 4 / 0 / 2 |
| m6_10 | 1.0004 | 1.0000 | [0.9908, 1.0090] | 3 / 0 / 3 |
| m6_25 | 0.9993 | 0.9989 | [0.9895, 1.0078] | 3 / 0 / 3 |
| m6_50 | 0.9971 | 0.9964 | [0.9876, 1.0044] | 4 / 0 / 2 |
| m6_75 | 0.9999 | 0.9979 | [0.9849, 1.0088] | 3 / 0 / 3 |
| rot4 | 0.9871 | 0.9900 | [0.9826, 1.0004] | 5 / 0 / 1 |
| rot4_clone8 | 0.9905 | 0.9896 | [0.9813, 0.9968] | 5 / 0 / 1 |
| rot8 | 0.9865 | 0.9885 | [0.9804, 0.9985] | 5 / 0 / 1 |
| swapsim2 | 0.9977 | 0.9964 | [0.9902, 1.0012] | 5 / 0 / 1 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default: 0.0035, clone8: 0.0061, m6_10: 0.0051, m6_25: 0.0059, m6_50: 0.0068, m6_75: 0.0057

Cross-fit selector over key arms (default, rot8, rot4, clone8, swapsim2, m6_50): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): +0.0039 (width ratio selector/fixed 1.0039; below 1 = selector narrower), 95% CI of the log change [-0.0004, +0.0086]; selector deviates from the fixed arm on 4.0/6 files; ordered seed pairs 6.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=6, agreement 0.167, expected by chance 0.167, perm p=0.696
- seeds 0,2: n_untied=6, agreement 0.000, expected by chance 0.167, perm p=1.000
- seeds 1,2: n_untied=6, agreement 0.167, expected by chance 0.167, perm p=0.666

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default vs rot8: Spearman 0.238, sign agreement 0.778, cov(d_a,d_b) = 0.000040, var(d) = 0.000192
- default vs rot4: Spearman 0.105, sign agreement 0.556, cov(d_a,d_b) = -0.000019, var(d) = 0.000288
- default vs clone8: Spearman 0.467, sign agreement 0.667, cov(d_a,d_b) = 0.000065, var(d) = 0.000249
- default vs swapsim2: Spearman 0.067, sign agreement 0.556, cov(d_a,d_b) = -0.000004, var(d) = 0.000101
- default vs m6_50: Spearman 0.276, sign agreement 0.667, cov(d_a,d_b) = 0.000021, var(d) = 0.000161
- rot8 vs rot4: Spearman -0.105, sign agreement 0.333, cov(d_a,d_b) = -0.000003, var(d) = 0.000117
- rot8 vs clone8: Spearman 0.162, sign agreement 0.667, cov(d_a,d_b) = 0.000021, var(d) = 0.000097
- rot8 vs swapsim2: Spearman -0.238, sign agreement 0.444, cov(d_a,d_b) = -0.000076, var(d) = 0.000242
- rot8 vs m6_50: Spearman 0.067, sign agreement 0.667, cov(d_a,d_b) = 0.000063, var(d) = 0.000164
- rot4 vs clone8: Spearman 0.010, sign agreement 0.556, cov(d_a,d_b) = -0.000006, var(d) = 0.000132
- rot4 vs swapsim2: Spearman -0.105, sign agreement 0.444, cov(d_a,d_b) = -0.000075, var(d) = 0.000258
- rot4 vs m6_50: Spearman 0.086, sign agreement 0.556, cov(d_a,d_b) = -0.000005, var(d) = 0.000234
- clone8 vs swapsim2: Spearman -0.143, sign agreement 0.444, cov(d_a,d_b) = -0.000045, var(d) = 0.000271
- clone8 vs m6_50: Spearman -0.219, sign agreement 0.333, cov(d_a,d_b) = 0.000005, var(d) = 0.000136
- swapsim2 vs m6_50: Spearman -0.105, sign agreement 0.444, cov(d_a,d_b) = -0.000071, var(d) = 0.000269

Best-of-two (2 runs, widths): ratio vs `default`+`default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default+default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/6/0 |
| default+rot8 (mixed) | 0.9922 | 0.9921 | [0.9855, 0.9986] | 5/0/1 |
| default+rot4 (mixed) | 0.9943 | 0.9933 | [0.9848, 1.0010] | 5/0/1 |
| default+clone8 (mixed) | 0.9983 | 0.9952 | [0.9856, 1.0017] | 3/0/3 |
| default+swapsim2 (mixed) | 0.9988 | 0.9972 | [0.9928, 1.0001] | 4/0/2 |
| default+m6_50 (mixed) | 0.9977 | 0.9976 | [0.9914, 1.0036] | 4/0/2 |
| rot8+rot8 (same) | 0.9862 | 0.9891 | [0.9822, 0.9990] | 5/0/1 |
| rot8+rot4 (mixed) | 0.9875 | 0.9894 | [0.9813, 0.9992] | 5/0/1 |
| rot8+clone8 (mixed) | 0.9899 | 0.9910 | [0.9831, 1.0001] | 5/0/1 |
| rot8+swapsim2 (mixed) | 0.9920 | 0.9914 | [0.9831, 0.9990] | 5/0/1 |
| rot8+m6_50 (mixed) | 0.9914 | 0.9909 | [0.9843, 0.9970] | 5/0/1 |
| rot4+rot4 (same) | 0.9884 | 0.9891 | [0.9795, 0.9993] | 5/0/1 |
| rot4+clone8 (mixed) | 0.9918 | 0.9918 | [0.9807, 1.0030] | 5/0/1 |
| rot4+swapsim2 (mixed) | 0.9914 | 0.9920 | [0.9831, 1.0014] | 5/0/1 |
| rot4+m6_50 (mixed) | 0.9937 | 0.9922 | [0.9828, 0.9999] | 5/0/1 |
| clone8+clone8 (same) | 0.9949 | 0.9940 | [0.9841, 1.0030] | 4/0/2 |
| clone8+swapsim2 (mixed) | 0.9965 | 0.9942 | [0.9839, 1.0023] | 5/0/1 |
| clone8+m6_50 (mixed) | 0.9971 | 0.9951 | [0.9849, 1.0033] | 5/0/1 |
| swapsim2+swapsim2 (same) | 0.9979 | 0.9941 | [0.9843, 1.0002] | 4/0/2 |
| swapsim2+m6_50 (mixed) | 0.9975 | 0.9961 | [0.9876, 1.0030] | 4/0/2 |
| m6_50+m6_50 (same) | 0.9942 | 0.9962 | [0.9861, 1.0082] | 4/0/2 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default+rot8 | default+default | 0.9922 | [0.9855, 0.9986] | 5/0/1 |
| default+rot8 | rot8+rot8 | 1.0037 | [0.9993, 1.0060] | 1/0/5 |
| default+rot4 | default+default | 0.9943 | [0.9848, 1.0010] | 5/0/1 |
| default+rot4 | rot4+rot4 | 1.0040 | [1.0017, 1.0073] | 1/0/5 |
| default+clone8 | default+default | 0.9983 | [0.9856, 1.0017] | 3/0/3 |
| default+clone8 | clone8+clone8 | 1.0011 | [0.9987, 1.0038] | 1/0/5 |
| default+swapsim2 | default+default | 0.9988 | [0.9928, 1.0001] | 4/0/2 |
| default+swapsim2 | swapsim2+swapsim2 | 1.0009 | [0.9999, 1.0086] | 2/0/4 |
| default+m6_50 | default+default | 0.9977 | [0.9914, 1.0036] | 4/0/2 |
| default+m6_50 | m6_50+m6_50 | 1.0025 | [0.9954, 1.0064] | 2/0/4 |
| rot8+rot4 | rot8+rot8 | 1.0009 | [0.9968, 1.0029] | 2/0/4 |
| rot8+rot4 | rot4+rot4 | 0.9998 | [0.9981, 1.0029] | 3/0/3 |
| rot8+clone8 | rot8+rot8 | 1.0028 | [0.9987, 1.0044] | 2/0/4 |
| rot8+clone8 | clone8+clone8 | 0.9971 | [0.9932, 1.0008] | 4/0/2 |
| rot8+swapsim2 | rot8+rot8 | 1.0029 | [0.9981, 1.0059] | 2/0/4 |
| rot8+swapsim2 | swapsim2+swapsim2 | 0.9954 | [0.9931, 1.0032] | 4/0/2 |
| rot8+m6_50 | rot8+rot8 | 1.0036 | [0.9966, 1.0052] | 1/0/5 |
| rot8+m6_50 | m6_50+m6_50 | 0.9956 | [0.9845, 1.0041] | 4/0/2 |
| rot4+clone8 | rot4+rot4 | 1.0035 | [1.0008, 1.0040] | 1/0/5 |
| rot4+clone8 | clone8+clone8 | 0.9978 | [0.9943, 1.0013] | 4/0/2 |
| rot4+swapsim2 | rot4+rot4 | 1.0032 | [0.9995, 1.0060] | 1/0/5 |
| rot4+swapsim2 | swapsim2+swapsim2 | 0.9979 | [0.9907, 1.0049] | 4/0/2 |
| rot4+m6_50 | rot4+rot4 | 1.0038 | [0.9989, 1.0066] | 1/0/5 |
| rot4+m6_50 | m6_50+m6_50 | 0.9942 | [0.9891, 1.0047] | 4/0/2 |
| clone8+swapsim2 | clone8+clone8 | 1.0005 | [0.9966, 1.0036] | 3/0/3 |
| clone8+swapsim2 | swapsim2+swapsim2 | 1.0005 | [0.9937, 1.0060] | 3/0/3 |
| clone8+m6_50 | clone8+clone8 | 1.0008 | [0.9968, 1.0057] | 2/0/4 |
| clone8+m6_50 | m6_50+m6_50 | 0.9981 | [0.9948, 1.0039] | 4/0/2 |
| swapsim2+m6_50 | swapsim2+swapsim2 | 1.0010 | [0.9987, 1.0062] | 3/0/3 |
| swapsim2+m6_50 | m6_50+m6_50 | 0.9994 | [0.9941, 1.0062] | 3/0/3 |

### D17-k3 (k=3, T=180 s)

- D17 confirm, k=3 T=180, 6 files x seeds 0,1.
- files: 6 (278, 408, 445, 583, 720, 888), seeds [0, 1], arms 2: default, rot8

Per-arm mean width ratio vs reference arm `default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| rot8 | 0.9931 | 0.9910 | [0.9826, 0.9973] | 6 / 0 / 0 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default: 0.0086, rot8: 0.0086

Cross-fit selector over key arms (default, rot8): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): +0.0025 (width ratio selector/fixed 1.0025; below 1 = selector narrower), 95% CI of the log change [+0.0006, +0.0050]; selector deviates from the fixed arm on 1.5/6 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=6, agreement 0.500, expected by chance 0.611, perm p=1.000

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default vs rot8: Spearman -0.429, sign agreement 0.500, cov(d_a,d_b) = -0.000030, var(d) = 0.000125

Best-of-two (2 runs, widths): ratio vs `default`+`default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default+default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/6/0 |
| default+rot8 (mixed) | 0.9933 | 0.9944 | [0.9905, 0.9992] | 5/0/1 |
| rot8+rot8 (same) | 0.9900 | 0.9914 | [0.9858, 0.9985] | 5/0/1 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default+rot8 | default+default | 0.9933 | [0.9905, 0.9992] | 5/0/1 |
| default+rot8 | rot8+rot8 | 1.0040 | [0.9990, 1.0059] | 1/0/5 |

### D17-quick (k=2, T=60 s)

- D17 quick round, k=2 T=60, 6 files (287 in place of 278) x seeds 0,1.
- files: 6 (287, 408, 445, 583, 720, 888), seeds [0, 1], arms 4: default, void25, m6_50_void25, rot8_m6_50_void25

Per-arm mean width ratio vs reference arm `default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| void25 | 1.0090 | 1.0080 | [0.9953, 1.0197] | 2 / 0 / 4 |
| m6_50_void25 | 1.0056 | 1.0041 | [0.9940, 1.0127] | 2 / 0 / 4 |
| rot8_m6_50_void25 | 0.9950 | 0.9951 | [0.9849, 1.0053] | 4 / 0 / 2 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default: 0.0043, void25: 0.0061, m6_50_void25: 0.0050, rot8_m6_50_void25: 0.0060

Cross-fit selector over key arms (default, void25, m6_50_void25, rot8_m6_50_void25): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): -0.0015 (width ratio selector/fixed 0.9985; below 1 = selector narrower), 95% CI of the log change [-0.0098, +0.0047]; selector deviates from the fixed arm on 2.0/6 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=6, agreement 0.667, expected by chance 0.500, perm p=0.337

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default vs void25: Spearman 0.771, sign agreement 0.833, cov(d_a,d_b) = 0.000111, var(d) = 0.000156
- default vs m6_50_void25: Spearman 0.600, sign agreement 1.000, cov(d_a,d_b) = 0.000065, var(d) = 0.000105
- default vs rot8_m6_50_void25: Spearman 0.143, sign agreement 0.500, cov(d_a,d_b) = 0.000039, var(d) = 0.000169
- void25 vs m6_50_void25: Spearman 0.600, sign agreement 0.500, cov(d_a,d_b) = 0.000097, var(d) = 0.000137
- void25 vs rot8_m6_50_void25: Spearman 0.714, sign agreement 0.833, cov(d_a,d_b) = 0.000152, var(d) = 0.000305
- m6_50_void25 vs rot8_m6_50_void25: Spearman 0.657, sign agreement 1.000, cov(d_a,d_b) = 0.000210, var(d) = 0.000250

Best-of-two (2 runs, widths): ratio vs `default`+`default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default+default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/6/0 |
| default+void25 (mixed) | 1.0007 | 1.0012 | [0.9975, 1.0053] | 2/0/4 |
| default+m6_50_void25 (mixed) | 1.0007 | 1.0010 | [0.9947, 1.0074] | 2/0/4 |
| default+rot8_m6_50_void25 (mixed) | 0.9989 | 0.9960 | [0.9869, 1.0023] | 3/0/3 |
| void25+void25 (same) | 1.0032 | 1.0069 | [0.9957, 1.0218] | 2/0/4 |
| void25+m6_50_void25 (mixed) | 1.0036 | 1.0044 | [0.9941, 1.0155] | 2/0/4 |
| void25+rot8_m6_50_void25 (mixed) | 0.9973 | 0.9958 | [0.9869, 1.0034] | 4/0/2 |
| m6_50_void25+m6_50_void25 (same) | 1.0045 | 1.0052 | [0.9922, 1.0189] | 2/0/4 |
| m6_50_void25+rot8_m6_50_void25 (mixed) | 0.9942 | 0.9952 | [0.9866, 1.0047] | 4/0/2 |
| rot8_m6_50_void25+rot8_m6_50_void25 (same) | 0.9973 | 0.9942 | [0.9832, 1.0022] | 5/0/1 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default+void25 | default+default | 1.0007 | [0.9975, 1.0053] | 2/0/4 |
| default+void25 | void25+void25 | 0.9984 | [0.9831, 1.0018] | 4/0/2 |
| default+m6_50_void25 | default+default | 1.0007 | [0.9947, 1.0074] | 2/0/4 |
| default+m6_50_void25 | m6_50_void25+m6_50_void25 | 0.9962 | [0.9888, 1.0025] | 4/0/2 |
| default+rot8_m6_50_void25 | default+default | 0.9989 | [0.9869, 1.0023] | 3/0/3 |
| default+rot8_m6_50_void25 | rot8_m6_50_void25+rot8_m6_50_void25 | 1.0010 | [0.9988, 1.0057] | 1/0/5 |
| void25+m6_50_void25 | void25+void25 | 1.0008 | [0.9866, 1.0053] | 3/0/3 |
| void25+m6_50_void25 | m6_50_void25+m6_50_void25 | 1.0001 | [0.9952, 1.0024] | 3/0/3 |
| void25+rot8_m6_50_void25 | void25+void25 | 0.9887 | [0.9782, 1.0004] | 4/0/2 |
| void25+rot8_m6_50_void25 | rot8_m6_50_void25+rot8_m6_50_void25 | 1.0003 | [0.9990, 1.0057] | 2/0/4 |
| m6_50_void25+rot8_m6_50_void25 | m6_50_void25+m6_50_void25 | 0.9867 | [0.9842, 0.9993] | 5/0/1 |
| m6_50_void25+rot8_m6_50_void25 | rot8_m6_50_void25+rot8_m6_50_void25 | 1.0012 | [0.9960, 1.0057] | 1/0/5 |

### D9-A (k=2, T=120 s)

- D9 engine flags, sequential (default ran first under heavy load: evals/s about half of later runs), 6 files x seeds 0,1, k=2 T=120. default vs ctrl_old are the same config (old binary), so their difference is a noise floor.
- files: 6 (190, 278, 565, 596, 648, 720), seeds [0, 1], arms 10: default, ctrl_old, ef0.2, ef0.35, ef0.7, poles_lo, samples_hi, samples_lo, simd, simpl003

Per-arm mean width ratio vs reference arm `default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| ctrl_old | 0.9994 | 0.9995 | [0.9969, 1.0022] | 3 / 0 / 3 |
| ef0.2 | 0.9994 | 0.9988 | [0.9915, 1.0054] | 3 / 0 / 3 |
| ef0.35 | 0.9998 | 0.9996 | [0.9978, 1.0013] | 4 / 0 / 2 |
| ef0.7 | 0.9968 | 0.9930 | [0.9829, 0.9993] | 5 / 0 / 1 |
| poles_lo | 0.9837 | 0.9848 | [0.9711, 0.9996] | 5 / 0 / 1 |
| samples_hi | 0.9920 | 0.9932 | [0.9844, 1.0031] | 4 / 0 / 2 |
| samples_lo | 0.9960 | 0.9962 | [0.9911, 1.0016] | 5 / 0 / 1 |
| simd | 0.9948 | 0.9943 | [0.9839, 1.0042] | 4 / 0 / 2 |
| simpl003 | 0.9900 | 0.9936 | [0.9808, 1.0101] | 4 / 0 / 2 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default: 0.0069, ctrl_old: 0.0053, ef0.2: 0.0040, ef0.35: 0.0051, ef0.7: 0.0087, poles_lo: 0.0055

Cross-fit selector over key arms (default, ctrl_old, poles_lo, samples_hi, simpl003): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): +0.0023 (width ratio selector/fixed 1.0024; below 1 = selector narrower), 95% CI of the log change [-0.0003, +0.0051]; selector deviates from the fixed arm on 2.5/6 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=6, agreement 0.500, expected by chance 0.361, perm p=0.303

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default vs ctrl_old: Spearman -0.543, sign agreement 0.167, cov(d_a,d_b) = -0.000013, var(d) = 0.000029
- default vs poles_lo: Spearman 0.829, sign agreement 0.667, cov(d_a,d_b) = 0.000166, var(d) = 0.000218
- default vs samples_hi: Spearman -0.086, sign agreement 0.667, cov(d_a,d_b) = 0.000006, var(d) = 0.000148
- default vs simpl003: Spearman 0.600, sign agreement 1.000, cov(d_a,d_b) = 0.000124, var(d) = 0.000237
- ctrl_old vs poles_lo: Spearman 1.000, sign agreement 0.667, cov(d_a,d_b) = 0.000173, var(d) = 0.000233
- ctrl_old vs samples_hi: Spearman 0.086, sign agreement 0.833, cov(d_a,d_b) = 0.000032, var(d) = 0.000121
- ctrl_old vs simpl003: Spearman 0.829, sign agreement 1.000, cov(d_a,d_b) = 0.000163, var(d) = 0.000224
- poles_lo vs samples_hi: Spearman -0.200, sign agreement 0.667, cov(d_a,d_b) = -0.000002, var(d) = 0.000153
- poles_lo vs simpl003: Spearman 0.029, sign agreement 0.500, cov(d_a,d_b) = 0.000029, var(d) = 0.000152
- samples_hi vs simpl003: Spearman 0.657, sign agreement 1.000, cov(d_a,d_b) = 0.000080, var(d) = 0.000097

Best-of-two (2 runs, widths): ratio vs `default`+`default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default+default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/6/0 |
| default+ctrl_old (mixed) | 1.0005 | 1.0006 | [0.9984, 1.0030] | 3/0/3 |
| default+poles_lo (mixed) | 0.9869 | 0.9878 | [0.9754, 1.0011] | 5/0/1 |
| default+samples_hi (mixed) | 0.9975 | 0.9948 | [0.9856, 1.0015] | 4/0/2 |
| default+simpl003 (mixed) | 0.9912 | 0.9935 | [0.9872, 1.0022] | 4/0/2 |
| ctrl_old+ctrl_old (same) | 0.9995 | 1.0003 | [0.9964, 1.0051] | 4/0/2 |
| ctrl_old+poles_lo (mixed) | 0.9869 | 0.9874 | [0.9754, 0.9999] | 5/0/1 |
| ctrl_old+samples_hi (mixed) | 0.9963 | 0.9946 | [0.9856, 1.0019] | 4/0/2 |
| ctrl_old+simpl003 (mixed) | 0.9912 | 0.9932 | [0.9872, 1.0013] | 4/0/2 |
| poles_lo+poles_lo (same) | 0.9847 | 0.9855 | [0.9746, 0.9972] | 5/0/1 |
| poles_lo+samples_hi (mixed) | 0.9845 | 0.9872 | [0.9754, 1.0018] | 5/0/1 |
| poles_lo+simpl003 (mixed) | 0.9855 | 0.9876 | [0.9743, 1.0028] | 5/0/1 |
| samples_hi+samples_hi (same) | 0.9918 | 0.9917 | [0.9824, 1.0010] | 5/0/1 |
| samples_hi+simpl003 (mixed) | 0.9859 | 0.9912 | [0.9848, 1.0029] | 4/0/2 |
| simpl003+simpl003 (same) | 0.9887 | 0.9931 | [0.9824, 1.0083] | 4/0/2 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default+ctrl_old | default+default | 1.0005 | [0.9984, 1.0030] | 3/0/3 |
| default+ctrl_old | ctrl_old+ctrl_old | 1.0008 | [0.9975, 1.0026] | 2/0/4 |
| default+poles_lo | default+default | 0.9869 | [0.9754, 1.0011] | 5/0/1 |
| default+poles_lo | poles_lo+poles_lo | 1.0016 | [1.0002, 1.0051] | 0/0/6 |
| default+samples_hi | default+default | 0.9975 | [0.9856, 1.0015] | 4/0/2 |
| default+samples_hi | samples_hi+samples_hi | 1.0024 | [0.9995, 1.0075] | 1/0/5 |
| default+simpl003 | default+default | 0.9912 | [0.9872, 1.0022] | 4/0/2 |
| default+simpl003 | simpl003+simpl003 | 1.0013 | [0.9940, 1.0060] | 2/0/4 |
| ctrl_old+poles_lo | ctrl_old+ctrl_old | 0.9886 | [0.9715, 1.0012] | 5/0/1 |
| ctrl_old+poles_lo | poles_lo+poles_lo | 1.0008 | [1.0000, 1.0048] | 1/0/5 |
| ctrl_old+samples_hi | ctrl_old+ctrl_old | 0.9948 | [0.9869, 1.0011] | 4/0/2 |
| ctrl_old+samples_hi | samples_hi+samples_hi | 1.0024 | [0.9988, 1.0074] | 2/0/4 |
| ctrl_old+simpl003 | ctrl_old+ctrl_old | 0.9925 | [0.9837, 1.0026] | 4/0/2 |
| ctrl_old+simpl003 | simpl003+simpl003 | 1.0013 | [0.9931, 1.0060] | 2/0/4 |
| poles_lo+samples_hi | poles_lo+poles_lo | 1.0008 | [0.9997, 1.0046] | 1/0/5 |
| poles_lo+samples_hi | samples_hi+samples_hi | 0.9942 | [0.9887, 1.0035] | 4/0/2 |
| poles_lo+simpl003 | poles_lo+poles_lo | 1.0014 | [0.9991, 1.0056] | 1/0/5 |
| poles_lo+simpl003 | simpl003+simpl003 | 0.9990 | [0.9822, 1.0020] | 4/0/2 |
| samples_hi+simpl003 | samples_hi+samples_hi | 1.0016 | [0.9936, 1.0031] | 2/0/4 |
| samples_hi+simpl003 | simpl003+simpl003 | 0.9974 | [0.9937, 1.0031] | 4/0/2 |

### D9-B (k=2, T=120 s)

- D9 poles replicate, interleaved, 6 files x seeds 2,3, k=2 T=120.
- files: 6 (190, 278, 565, 596, 648, 720), seeds [2, 3], arms 3: default_s23, poles_lo_s23, poles_vlo_s23

Per-arm mean width ratio vs reference arm `default_s23` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| poles_lo_s23 | 0.9920 | 0.9871 | [0.9691, 1.0003] | 5 / 0 / 1 |
| poles_vlo_s23 | 0.9934 | 0.9944 | [0.9799, 1.0097] | 3 / 0 / 3 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: default_s23: 0.0065, poles_lo_s23: 0.0078, poles_vlo_s23: 0.0115

Cross-fit selector over key arms (default_s23, poles_lo_s23, poles_vlo_s23): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): +0.0025 (width ratio selector/fixed 1.0025; below 1 = selector narrower), 95% CI of the log change [-0.0034, +0.0078]; selector deviates from the fixed arm on 3.0/6 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 2,3: n_untied=6, agreement 0.500, expected by chance 0.333, perm p=0.362

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- default_s23 vs poles_lo_s23: Spearman 0.829, sign agreement 0.833, cov(d_a,d_b) = 0.000218, var(d) = 0.000235
- default_s23 vs poles_vlo_s23: Spearman 0.771, sign agreement 0.667, cov(d_a,d_b) = 0.000148, var(d) = 0.000270
- poles_lo_s23 vs poles_vlo_s23: Spearman 0.143, sign agreement 0.667, cov(d_a,d_b) = 0.000018, var(d) = 0.000174

Best-of-two (2 runs, widths): ratio vs `default_s23`+`default_s23` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| default_s23+default_s23 (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/6/0 |
| default_s23+poles_lo_s23 (mixed) | 0.9950 | 0.9906 | [0.9752, 1.0014] | 5/0/1 |
| default_s23+poles_vlo_s23 (mixed) | 0.9961 | 0.9943 | [0.9824, 1.0045] | 3/0/3 |
| poles_lo_s23+poles_lo_s23 (same) | 0.9926 | 0.9874 | [0.9687, 1.0009] | 5/0/1 |
| poles_lo_s23+poles_vlo_s23 (mixed) | 0.9898 | 0.9896 | [0.9744, 1.0045] | 5/0/1 |
| poles_vlo_s23+poles_vlo_s23 (same) | 0.9895 | 0.9927 | [0.9805, 1.0082] | 4/0/2 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| default_s23+poles_lo_s23 | default_s23+default_s23 | 0.9950 | [0.9752, 1.0014] | 5/0/1 |
| default_s23+poles_lo_s23 | poles_lo_s23+poles_lo_s23 | 1.0036 | [0.9994, 1.0068] | 1/0/5 |
| default_s23+poles_vlo_s23 | default_s23+default_s23 | 0.9961 | [0.9824, 1.0045] | 3/0/3 |
| default_s23+poles_vlo_s23 | poles_vlo_s23+poles_vlo_s23 | 1.0015 | [0.9963, 1.0071] | 2/0/4 |
| poles_lo_s23+poles_vlo_s23 | poles_lo_s23+poles_lo_s23 | 1.0036 | [0.9973, 1.0060] | 1/0/5 |
| poles_lo_s23+poles_vlo_s23 | poles_vlo_s23+poles_vlo_s23 | 0.9960 | [0.9914, 1.0031] | 4/0/2 |

### D9-C (k=2, T=120 s)

- D9 combos, interleaved, 6 files x seeds 0,1, k=2 T=120.
- files: 6 (190, 278, 565, 596, 648, 720), seeds [0, 1], arms 4: i2_default, i2_pl, i2_pl_sp, i2_pl_sp_sh

Per-arm mean width ratio vs reference arm `i2_default` (paired by file and seed; <1 narrower = better); median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:

| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |
|---|---:|---:|---|---:|
| i2_pl | 0.9894 | 0.9912 | [0.9796, 1.0046] | 4 / 0 / 2 |
| i2_pl_sp | 0.9953 | 0.9976 | [0.9915, 1.0061] | 4 / 0 / 2 |
| i2_pl_sp_sh | 0.9898 | 0.9911 | [0.9862, 0.9973] | 5 / 0 / 1 |

Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: i2_default: 0.0102, i2_pl: 0.0045, i2_pl_sp: 0.0059, i2_pl_sp_sh: 0.0045

Cross-fit selector over key arms (i2_default, i2_pl, i2_pl_sp, i2_pl_sp_sh): pick per file on seed r, evaluate on seed r'. Mean change of log-width vs the fixed best arm (chosen on seed r): -0.0044 (width ratio selector/fixed 0.9956; below 1 = selector narrower), 95% CI of the log change [-0.0097, +0.0005]; selector deviates from the fixed arm on 3.0/6 files; ordered seed pairs 2.

Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):
- seeds 0,1: n_untied=6, agreement 0.333, expected by chance 0.333, perm p=0.697

Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):
- i2_default vs i2_pl: Spearman 0.486, sign agreement 0.500, cov(d_a,d_b) = 0.000111, var(d) = 0.000217
- i2_default vs i2_pl_sp: Spearman 0.143, sign agreement 0.500, cov(d_a,d_b) = -0.000011, var(d) = 0.000117
- i2_default vs i2_pl_sp_sh: Spearman -0.200, sign agreement 0.667, cov(d_a,d_b) = -0.000012, var(d) = 0.000074
- i2_pl vs i2_pl_sp: Spearman 0.771, sign agreement 0.833, cov(d_a,d_b) = 0.000153, var(d) = 0.000174
- i2_pl vs i2_pl_sp_sh: Spearman 0.486, sign agreement 0.500, cov(d_a,d_b) = 0.000193, var(d) = 0.000218
- i2_pl_sp vs i2_pl_sp_sh: Spearman 0.486, sign agreement 0.833, cov(d_a,d_b) = 0.000095, var(d) = 0.000150

Best-of-two (2 runs, widths): ratio vs `i2_default`+`i2_default` (best of two seeds); median over files, bootstrap 95% CI over files; W/T/L = files narrower/tie/wider than ref pair:

| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |
|---|---:|---:|---|---:|
| i2_default+i2_default (same) | 1.0000 | 1.0000 | [1.0000, 1.0000] | 0/6/0 |
| i2_default+i2_pl (mixed) | 0.9984 | 0.9947 | [0.9832, 1.0025] | 5/0/1 |
| i2_default+i2_pl_sp (mixed) | 0.9997 | 1.0007 | [0.9972, 1.0052] | 4/0/2 |
| i2_default+i2_pl_sp_sh (mixed) | 0.9974 | 0.9963 | [0.9900, 1.0016] | 5/0/1 |
| i2_pl+i2_pl (same) | 0.9948 | 0.9930 | [0.9808, 1.0034] | 5/0/1 |
| i2_pl+i2_pl_sp (mixed) | 0.9974 | 0.9934 | [0.9832, 0.9997] | 6/0/0 |
| i2_pl+i2_pl_sp_sh (mixed) | 0.9959 | 0.9929 | [0.9793, 1.0033] | 5/0/1 |
| i2_pl_sp+i2_pl_sp (same) | 0.9989 | 0.9993 | [0.9956, 1.0034] | 5/0/1 |
| i2_pl_sp+i2_pl_sp_sh (mixed) | 0.9976 | 0.9956 | [0.9895, 0.9998] | 6/0/0 |
| i2_pl_sp_sh+i2_pl_sp_sh (same) | 0.9956 | 0.9945 | [0.9853, 1.0027] | 5/0/1 |

Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):

| mixed | vs | median ratio | 95% CI | W/T/L |
|---|---|---:|---|---:|
| i2_default+i2_pl | i2_default+i2_default | 0.9984 | [0.9832, 1.0025] | 5/0/1 |
| i2_default+i2_pl | i2_pl+i2_pl | 1.0020 | [0.9991, 1.0042] | 1/0/5 |
| i2_default+i2_pl_sp | i2_default+i2_default | 0.9997 | [0.9972, 1.0052] | 4/0/2 |
| i2_default+i2_pl_sp | i2_pl_sp+i2_pl_sp | 1.0013 | [1.0003, 1.0026] | 0/0/6 |
| i2_default+i2_pl_sp_sh | i2_default+i2_default | 0.9974 | [0.9900, 1.0016] | 5/0/1 |
| i2_default+i2_pl_sp_sh | i2_pl_sp_sh+i2_pl_sp_sh | 1.0018 | [0.9989, 1.0048] | 1/0/5 |
| i2_pl+i2_pl_sp | i2_pl+i2_pl | 1.0019 | [0.9960, 1.0035] | 1/0/5 |
| i2_pl+i2_pl_sp | i2_pl_sp+i2_pl_sp | 0.9980 | [0.9834, 1.0009] | 5/0/1 |
| i2_pl+i2_pl_sp_sh | i2_pl+i2_pl | 0.9999 | [0.9963, 1.0034] | 3/0/3 |
| i2_pl+i2_pl_sp_sh | i2_pl_sp_sh+i2_pl_sp_sh | 1.0007 | [0.9895, 1.0048] | 1/0/5 |
| i2_pl_sp+i2_pl_sp_sh | i2_pl_sp+i2_pl_sp | 0.9981 | [0.9900, 1.0008] | 5/0/1 |
| i2_pl_sp+i2_pl_sp_sh | i2_pl_sp_sh+i2_pl_sp_sh | 1.0017 | [0.9966, 1.0050] | 1/0/5 |

### Features vs per-file strategy effect (rank correlations only)

Effect = mean over seeds of log(width_arm / width_ref) per file (negative = arm better). Spearman rho with each feature; n = number of files in the group (6 or 8). With n=8 |rho| >= 0.74 and with n=6 |rho| >= 0.89 are needed for a two-sided p<0.05, and 15 features x 14 targets were examined, so a few such values are expected by chance (null count below).

| feature | D16-k2:S3 | D16-k2:S1 | D16-k2:S6 | D16-k2:two(S3 42s+free 18s) | D16-k3:S3 | D16-k3:S1 | D16-k3:S6 | D17-k2:rot8 | D17-k2:rot4 | D17-k2:clone8 | D17-k3:rot8 | D9-A:poles_lo | D9-A:simpl003 | D16-pooled(k2,k3):S3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| kit_area | 0.31 | 0.14 | -0.88 | 0.43 | -0.10 | -0.26 | -0.74 | 0.54 | 0.09 | 0.54 | -0.94 | 0.31 | 0.31 | 0.21 |
| n_types | 0.54 | 0.00 | -0.26 | 0.51 | 0.23 | -0.66 | -0.20 | 0.12 | -0.09 | 0.32 | -0.64 | 0.32 | 0.00 | 0.75 |
| n_pieces | 0.59 | 0.08 | -0.22 | 0.60 | 0.16 | -0.67 | -0.24 | 0.09 | 0.03 | 0.37 | -0.60 | 0.60 | 0.31 | 0.72 |
| ub_kits | -0.31 | -0.14 | 0.88 | -0.43 | 0.10 | 0.26 | 0.74 | -0.54 | -0.09 | -0.54 | 0.94 | -0.38 | -0.41 | -0.21 |
| top3_area_share | -0.55 | -0.14 | 0.69 | -0.43 | -0.31 | 0.50 | 0.33 | -0.20 | 0.49 | -0.09 | 0.60 | -0.71 | -0.37 | -0.76 |
| largest_piece_share | -0.43 | 0.00 | 0.71 | -0.57 | 0.24 | 0.50 | 0.88 | -0.60 | -0.37 | -0.71 | 1.00 | -0.26 | -0.31 | -0.19 |
| max_dim | -0.10 | 0.64 | 0.52 | -0.12 | 0.26 | 0.29 | 0.83 | -0.94 | -0.37 | -0.71 | 0.77 | -0.14 | 0.43 | 0.12 |
| max_dim_over_1500 | -0.10 | 0.64 | 0.52 | -0.12 | 0.26 | 0.29 | 0.83 | -0.94 | -0.37 | -0.71 | 0.77 | -0.14 | 0.43 | 0.12 |
| max_min_width | -0.12 | 0.21 | -0.74 | -0.26 | 0.29 | 0.38 | 0.00 | -0.26 | -0.89 | -0.77 | 0.31 | -0.60 | -0.31 | 0.12 |
| mean_convexity | 0.24 | 0.36 | -0.40 | 0.14 | 0.19 | -0.10 | -0.17 | -0.03 | -0.26 | -0.03 | -0.14 | 0.09 | 0.37 | 0.24 |
| hull_ratio | -0.31 | -0.12 | 0.50 | -0.17 | -0.12 | 0.24 | 0.31 | -0.26 | 0.03 | -0.20 | 0.31 | -0.89 | -0.66 | -0.29 |
| buf_ratio | 0.07 | 0.00 | 0.79 | 0.00 | 0.24 | -0.14 | 0.67 | -0.66 | -0.09 | -0.31 | 0.60 | 0.31 | 0.03 | 0.31 |
| mean_nverts | 0.43 | -0.07 | -0.76 | 0.55 | -0.48 | -0.52 | -0.90 | 0.83 | 0.54 | 0.77 | -0.89 | 0.71 | 0.09 | 0.07 |
| frac_convex_types | 0.02 | 0.18 | 0.72 | -0.04 | 0.05 | -0.16 | 0.73 | -0.66 | 0.09 | -0.49 | 0.83 | -0.26 | 0.26 | 0.17 |
| frac_mirror_sym | -0.22 | -0.16 | 0.81 | -0.23 | -0.05 | -0.01 | 0.63 | -0.49 | 0.26 | -0.31 | 0.77 | -0.77 | -0.37 | -0.12 |

Cells with |rho| >= threshold (0.74 for n=8, 0.89 for n=6): observed 16 of 210; under file-label shuffling the mean count is 6.0 (95th percentile 12). (The shuffle treats features of different files as independent, so it is only a rough guide: several features are correlated.)


## 3. Reading of the numbers

Full layout.
- fresh150 kas vs sparrow (equal conditions, 2 seeds): mean util 0.82356 vs 0.77321; sparrow better on 0 of 150 files by seed-mean, so SBS = VBS and dVBS(sparrow | kas) = 0. A diversified partner has to be competitive on some files; this one is not. kas seed oracle: +0.212 pts (2 seeds); sparrow seed oracle +1.509 pts (inflated by 3 invalid seed-0 runs; +0.725 pts on the 147 files valid in both seeds).
- mini30 M9-new vs M9-base: the two share almost all of their code path; 8 of 30 files differ in seed-mean u, which is about the same as the seed-to-seed churn of one config (4 and 5 of 30 files). Per-file preference d = u(new) - u(base): Spearman between seeds 0.166, estimated file-specific preference sd 0.003 vs mean d 0.003. The VBS - SBS gap (0.092 pts) is lower than the seed oracle of either config alone (0.267 / 0.330 pts), and the equal-budget mixed pair is not better than new+new.
- F2b (new config, same 30 files): the mean of four 100-s runs is 0.82427; best of two 100-s runs 0.82703 (+0.276 pts), best of three 0.82778 (+0.350 pts), one 300-s run 0.82809 (+0.382 pts), one 600-s run 0.82982 (+0.554 pts). Seed 1 run twice gave n different on 3 of 30 files (the solver is not bit-deterministic). Together with 4 files differing between seeds of the same config, this is the baseline a portfolio would have to beat. Confound: longer runs use 3x/6x the time of one 100-s run.
- dev200 (one seed): VBS - SBS = 0.211 pts for new/base (20 of 200 files differ), matching the C1 figure in 27; with one seed this includes selection on noise, and the 2-seed mini30 value is 0.092 pts. F3b adds sparrow and a second kas run on 113 files: dVBS(sparrow) = 0, headroom 0.208 pts (one seed, optimistic).
- F4 (confounded): V3-INT 300 s/5 threads is better on 18 of 62 files and never worse than the M9 100 s figure; mean +1.535 pts. This measures budget plus algorithm, not portfolio value.
- Feature rank correlations on the full-layout contrast kas - sparrow (150 files) are moderate (buf_ratio +0.44, ub_kits +0.33, kit_area -0.33, in both seeds), but kas wins everywhere, so they say where the margin is larger, not which solver to choose.

Block level.
- Per-arm effects are of the same size as seed noise: median |log width| difference between two seeds of the same arm is 0.35-1.4 percent; the arm effects vs default are 0.7-1.6 percent (S3 0.988 at k=2, 0.987 at k=3; rot8 0.9865 at k=2, 0.9931 at k=3; poles_lo 0.9837).
- Same-strategy vs mixed pairs (budget 2 runs, ratio to default+default): see the best-of-two tables. The strongest same-strategy pairs are narrower than mixed pairs that include default; mixed pairs between two variants of the same family (S3+S3_t3, S3+two-stage, rot8+rot4) are within 0.3 percent of the same pairs, with CIs containing 1 except S3+S3_t3 vs S3+S3 (0.9972, CI [0.9956, 1.0001], 6/2 files; S3_t3 is a threshold variant of S3). In D17-quick, the pair m6_50_void25+rot8_m6_50_void25 is narrower than m6_50_void25+m6_50_void25 (0.9867) but that is the weak arm paired with the stronger one.
- Winner stability: agreement between seeds vs chance (D16-k2 0.25/0.22; D16-k3 0.25/0.30; D17-k2 0.17, 0.00, 0.17 for the 3 seed pairs vs 0.17; D17-k3 0.50/0.61; D17-quick 0.67/0.50; D9-A 0.50/0.36; D9-B 0.50/0.33; D9-C 0.33/0.33) with permutation p-values 0.30-1.00. At n=6-8 only a near-perfect agreement could reach significance, so this is low power.
- Two-arm preference reproducibility: the file-level difference default vs poles_lo has Spearman 0.83 between seeds in D9-A (0.83 again in the independent seeds 2,3 of D9-B), but poles_lo is narrower on 5 of 6 files, i.e. the persistent part is the size of the benefit, not a change of sign. The pure replicate pair default vs ctrl_old (same config, old binary) gives Spearman -0.54 and sign agreement 0.17, a noise reference.
- Cross-fit selector: change of log-width vs the fixed best arm, by group: D16-k2 -0.24 %, D16-k3 +0.31 %, D17-k2 +0.39 %, D17-k3 +0.25 % (CI [+0.06 %, +0.50 %], unfavourable), D17-quick -0.15 %, D9-A +0.23 %, D9-B +0.25 %, D9-C -0.44 %; all other CIs contain 0.

## 4. Verdict and what would settle it

Verdict (computed, with the caveats above):
- Headroom in util over the single best configuration, full layout, equal conditions: 0 for kas vs sparrow (fresh150); 0.092 pts for M9-new vs M9-base (mini30, 2 seeds; 0.211 pts on dev200 with one seed). Both are below the seed oracle of the best configuration alone (0.212 pts on fresh150 kas, 0.267 pts on mini30 new; and 0.276 / 0.350 pts for best of 2 / 3 independent 100-s runs on mini30), which is the baseline to beat. On the existing full-layout data a portfolio of the compared configurations does not beat re-running the same configuration with another seed.
- At block level the strategies measured are all variants of the same Sparrow engine and mostly improve all files in the same direction (S3, rot8, poles_lo narrower on 5-8 of 6-8 files). Mixed pairs do not beat the strongest same-strategy pair. A per-file selector using seed-r outcomes to choose for seed r' has mean effect about zero (+0.08 % across 8 groups).
- Not shown by these data: a pair of strategies that wins on different files in a way that persists across seeds. The data cannot exclude such a pair, because there are only 6-8 files per group, 2-3 seeds, and the strategies tested were chosen as improvements of one engine, not as different algorithms (no complete-layout configuration with a different search family and competitive quality exists in the logs).
- No block width ratio was converted to a number of kits; widths are screening measures (27 says the final criterion is DP assembly and exact validation). A 1 percent narrower block is not translated into util here.

Smallest additional measurements that would settle it, in order of cost:
1. Block level, same-engine strategies (about 5 CPU-hours single-job time; the runs are independent jobs): 24 files (the 8 D16 files plus 16 more, covering the diagnostic groups of 27 section 6 and the dev-50 weak set), strategies F (default free), S (S3), R (S3 + rot8 or free + rot8, as D17), k=2, T=60, 4 seeds each (96 jobs x 3 arms = 288 runs of 60 s). Use the same 4 seeds for all arms and interleave arms per (file, seed) so that load affects all equally. This supports the per-file persistence test with 4 seeds and about 24 files; with the observed paired-ratio spread of about 0.7 percent a CI half-width of 0.3 percent needs about 20 files.
2. Add k=1 and the DP assembly of stored blocks for the same 24 files for pairs SS, FF, SF, SR (P1 of 27), reporting n and util, not width. This converts the block-level result into kits and is the quantity the proposal needs.
3. Full-layout comparison with equal conditions: two complete configurations that actually differ (for example the current V3-INT configuration and a variant with S3 initialisation or free rotation), 300 s / 5 threads, 3 seeds each, on the 11 diagnostic files of 27 section 6 plus 19 further files (30 files x 2 configs x 3 seeds x 300 s, about 15 h of wall at one run at a time). Compare with best-of-two of the same configuration and with the cross-fit selector as in sections 1 and 2.
4. Cheap check on what already exists: re-run P0 after the current D22/D23 results are logged in the same format, adding the new arms as extra rows in the same script (the script reads `results.jsonl` with the same keys).

## 5. Limits of this analysis

- 6-8 files per block group and 2-3 seeds; every CI is wide; correlations with 15 features x 14 targets were all examined (no model fitted; multiple comparisons not corrected, which is why the shuffle count is reported).
- Features are strongly collinear (kit_area and ub_kits are mirror images; max_dim and max_dim_over_1500 are identical), so the 210 feature cells are not independent.
- The "same seed" columns are not bit-reproducible (the solver is not deterministic): seed 1 of M9-new run twice gave 3 of 30 files with different n.
- Mixed best-of-two values average over all (seed, seed') pairs with different seeds, same-arm values over all distinct seed pairs, so both are expected values of a two-run budget; the per-file comparison of a mixed pair with "the better of two same-strategy pairs" was not used, because it uses four runs.
- Block runs are on different files in different groups and sometimes under different machine load (flagged above); only within-group comparisons are made.
- F1 winner statistics are trivial (kas wins every file) and F2 has too few untied files to compute agreement.

## 6. Reproduce

    python3 experiments/analysis/portfolio_replay.py --out /path/to/body.md

Run from the repository root; reads only the files listed in the inventory and writes only the optional `--out` file.
