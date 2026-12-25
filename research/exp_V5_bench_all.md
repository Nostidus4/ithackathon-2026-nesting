# exp_V5_bench_all - unified benchmark, 16 sets, 120 s/set, seed 0

Problem: sheet 6000x1500, maximise the number n of COMPLETE kits, 1 mm gap, free rotation, no mirror. util = n*A_kit/(L*W). Sets: `experiments/v5_bench_all/sets.txt` (4 per regime R1..R4, regimes from `results/dataset_analysis/regime_features.csv`).

## Commands
- Arms 1-5 and 8 (earlier): `experiments/v5_bench_all/run_all.sh` (python arms via `experiments/harness/bench.py --time 120 --seed 0 --workers 4`; kas via `run_kas.py`).
- Arm 6: `PYTHONPATH=src .venv/bin/python experiments/v5_bench_all/run_whole.py sparrow [sets]` (run in two parts: first 4 sets, then the other 12 with `sets` given; csv parts merged as `sparrow_part1.csv` + `sparrow_part2.csv` -> `sparrow.csv`).
- Arm 7: `PYTHONPATH=src .venv/bin/python experiments/v5_bench_all/run_whole.py ps`.
- Aggregate: `PYTHONPATH=src .venv/bin/python experiments/v5_bench_all/aggregate.py` -> `results/bench/v5_all/table.md`, `summary.csv`.
- Logs/uptime: `results/bench/v5_all/run.log`, per-row `uptime_start/uptime_end` in each csv. Layouts: `results/bench/v5_all/<arm>/` and `<arm>/<set>.json`.

## Protocol for arms 6 and 7 (whole-sheet strip packing, adaptive n in ONE 120 s budget per set)
Strip packing for a fixed multiset (n kits), length minimised; feasible iff length <= 6000 and `nesting.validate` valid.
- n0 = ceil(0.80*UB_area). Slices of 35 s while >=55 s remain, otherwise all remaining time minus 3 s (typically 3 slices, 35+35+45).
- After a slice: feasible -> best=n, next = min(UB, max(n+1, floor(n*6000/len))); infeasible -> next = max(best+1, min(n-1, floor(n*6000/len))). Stop if next already tried/known infeasible or <= best; if >=40 s remain at that point, retry best+1 once with all remaining time.
- Output = largest n with a valid layout; validated with `nesting.validate` and `kas validate --json` (all 16 valid in both arms, kas_valid True). Wall per set 116-119 s including validation.
- Sparrow: `-t slice --workers 6 -s 0`, converter `sp_convert.py` (copy of experiments/sparrow_ref/convert.py: sep 1.005, strip_height W+2*sep). Binary is exp_D's. Differs from exp_D (which used 2 workers, one 120 s run per n, several n per set, ~2-3x the time per set).
- PackingSolver: `packingsolver_irregular`, objective open-dimension-x, rectangle bin 6000x1500, spacing 1.0, free rotation [0,360], LS direct-trigonometry only (tree search flags off), same flags as `experiments/analysis/multisolver_ps.py` (D5 race; the converter logic is reused, placements rebuilt as T = (x,y)+Rot*centroid and validated). It is single-threaded (no thread option), so it used 1 core vs 6 for sparrow. When PS finds no solution in the 6000 bin it writes `null` certificate: no length is available, so the next n is simply n-1 (coarser search than sparrow).

## Results (n per set; table.md has the full table)
See `results/bench/v5_all/summary.csv` and `table.md`. Mean util: shelf .332, nfp_blf .748, nfp_sa .735, tiling .778, overlap .723, sparrow .783, PS .781, kas .826. kas W/T/L on n: shelf 16/0/0, nfp_blf 15/1/0, nfp_sa 16/0/0, tiling 13/3/0, overlap 16/0/0, sparrow 11/5/0, PS 12/4/0.

## Caveats
- Single seed (0); n has +-1 kit noise, especially near the 6000 boundary. Differences of 1 kit between whole-sheet sparrow/PS/tiling are within noise.
- Machine load was not zero: load average at run start ranged ~3 to ~9-10 (see run.log; sparrow part 2 started at 9.3, PS ended at 9.9, other sessions were active). Arms 2-5 used 4 workers, kas/sparrow 6 threads, PS 1 thread. Not a strictly controlled comparison.
- kas: 8 of 16 sets (set_000507, 751, 819, 557, 149, 689, 228, 760; kas.csv column `reused`) reuse outputs of an identical-config earlier run (results/bench/v5_p8_time/D110, kas --time 110 --threads 6) rather than being re-run here; their runtime comes from that run.
- Sparrow arm was run in two sessions (4 + 12 sets) after an interruption; identical protocol/code. A first aborted attempt on 2 sets was discarded; protocol was revised once (retry of best+1 with leftover time) before the final run.
- Sparrow n0/slice protocol is my design, not exp_D's; the slice split is not tuned. The 120 s budget is shared across several n, so each n gets only 35-45 s.
