# V4 three offline checks (A: public free-rotation garment results, B: block ends vs interiors, C: score-definition audit)

Offline, single thread, no solver runs. Script: `experiments/analysis/three_checks.py` (venv `.venv`); CSVs: `results/dataset_analysis/three_checks_{B_bands,B_sets,C_sets,C_means}.csv`. Aggregates only; no official geometry copied.

## A. Public garment-like results (local clone `external/sparrow`, files `data/experiments/benchmark_runs/*-results.zip`, `data/records/*.svg`, `data/input/*.json`)

Method: parsed `*_bench_stdout.log` in each zip (10 batches x 5 runs = 50 runs per instance, "cmpr" = density after compression phase), 1200 s limit per run, 16 cores. Hardware (`data/experiments/README.md`): AMD Ryzen 9 7950X, 64 GB, Ubuntu 20.04 under WSL2. Densities are strip-packing density of a single set (strip width fixed, length minimised, zero gap), not multi-kit.

| instance | pieces | rotation set in input | mean of 50 runs | best of 50 | record svg |
|---|---|---|---|---|---|
| swim | 48 | {0,180} | 78.30 % | 79.83 % | 79.826 % |
| trousers | 64 | {0,180} | 91.79 % | 92.29 % | n/a in svg |
| shirts | 99 | {0,180} | 89.72 % | 90.86 % | 90.920 % |
| dagli | 30 | {0,180} | 89.23 % | 89.79 % | n/a |
| mao | 20 | {0,90,180,270} | 86.09 % | 86.77 % | n/a |
| marques | 24 | {0,90,180,270} | 90.91 % | 91.40 % | n/a |
| albano | 24 | {0,180} | 89.46 % | 89.67 % | n/a |

Free rotation: the only continuous-rotation inputs shipped are `swim_c.json` and `gardeyn0..9_c.json`; no results for them are stored locally (no `swim_c` result, log or svg anywhere under `external/` or the repo). Hence there is no locally stored published density with continuous rotation. A web lookup of the arXiv page (2509.13329) did not state continuous-rotation garment results either (abstract only; full text not read). Undetermined.

One sentence: every locally documented garment density uses discrete 2- or 4-angle rotation (best 92.3 % trousers, 90.9 to 91.4 % shirts/marques, 78 to 80 % swim); the highest published free-rotation garment density could not be determined from local files, and a dense packing of about 20 to 100 garment pieces reaches roughly 86 to 92 % at zero gap in these benchmarks (swim, 48 pieces with large pieces, is the 79 % outlier).

## B. Do block ends hold more void than interiors?

Layouts: `results/bench/int100_t300/bundle/set_*.json` (62 valid sets; 50 of them the dev-50 list). Block-copy recovery with `hetero_blocks.recover_auto`; "exactly recovered" = tightest tolerance ladder level 0, coverage >= 0.95, every copy contains an exact integer number of kits: **30 of 62 sets** (23 of dev-50). Void = medium+wide void (opening of diameter >= 10 mm of the sheet-minus-0.5mm-buffered-pieces, within x <= x_max). Per copy: x-extent of its pieces cut into 10 equal bands, full sheet height; void density = void area / band area. Tail units excluded. 439 copies (351 in dev-50 subset).

Void density by band (all exact sets): 0.166, 0.084, 0.109, 0.123, 0.136, 0.138, 0.116, 0.102, 0.091, 0.172.

| group | sets | copies | end bands (b0+b9) | interior (b1..b8) | ratio (bootstrap 95 % CI over sets) | ceiling, pp of sheet (95 % CI) |
|---|---|---|---|---|---|---|
| all exact | 30 | 439 | 0.169 | 0.112 | **1.50 (1.31 to 1.73)** | 1.12 (0.74 to 1.52) |
| dev-50 exact | 23 | 351 | 0.167 | 0.108 | 1.55 (1.32 to 1.82) | 1.18 (0.72 to 1.65) |

Reading against the pre-registration: ratio is 1.5, below the 2x trigger, so the "worth testing" condition is not met; but the implied ceiling (end bands brought to the interior density) is 1.1 pp (CI 0.7 to 1.5), not < 0.5 pp. Caveats: (i) the end bands include seam void that is shared with the neighbouring copy and part of it is the mandatory 1 mm clearance plus the unavoidable edge profile, so 1.1 pp is an upper bound of what a wrap-around cell could recover; (ii) only 30/62 sets recover exactly (selection toward simple translation-copy layouts); (iii) the interior itself is not flat (band 1 is lowest, 0.084, band 5 highest), so "interior density" is a mean of a non-uniform profile.

## C. Score definition audit

Same 62 layouts (valid), instances from `data/official_repo/train` (area per kit = sum of piece area x quantity). All complete-kit counts match placed pieces exactly (no incomplete-kit pieces in any layout), so convention 4 equals convention 1.

| convention | dev-50 mean | all 62 mean |
|---|---|---|
| (1) n A_kit / (6000 x 1500) (ours) | 0.8385 | 0.8364 |
| (2) used length n A_kit / (x_max x 1500) | 0.8420 | 0.8412 |
| (3) pieces inflated by 0.5 mm (gap counted as used) | 0.8522 | 0.8498 |
| (4) all placed piece area | 0.8385 | 0.8364 |
| (5) (2)+(3) | **0.8557** | 0.8547 |
| (6) per-set best of available runs | 0.8385 | 0.8364 |

(6): the only second run of the same sets is `bundle/slept/progress_before_fix.tsv` (pre-fix run); it never beats the final run on any set, so best-of equals (1). No other results directory holds a repeated 300 s run on the dev-50 sets (sparrow/fresh150 comparisons use other sets and 100 s).

Official formula: `data/official_repo/README.md` contains no scoring formula or script (only the problem statement: "place as many complete sets as possible on a 6000 x 1500 mm fabric, rotating pieces freely but never flipping them, with at least 1 mm between any two pieces"). The formula in the task statement is therefore not verifiable from the repository.

Nearest to 0.89: convention (5) at 0.856, still 3.4 pp short. No combination of these definitions reaches 0.89; a definitional difference alone does not explain the competitor's figure (it would need either a different sheet length, a different n, or a better packing).
