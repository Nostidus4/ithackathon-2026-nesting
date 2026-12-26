Runs: 22, invalid: 0, machine tags: ['kaggle'], cores: [4], budgets: [240.0]

### Free, no limits: per dataset (efficiency %, over seeds)

| dataset | n seeds | mean | sd | min | max | valid |
|---|---|---|---|---|---|---|
| 228 (dev) | 4 | 84.79 | 0.41 | 84.30 | 85.25 | True |
| 232161 (dev) | 4 | 85.49 | 0.16 | 85.36 | 85.69 | True |
| 44720 (dev) | 4 | 88.53 | 0.12 | 88.39 | 88.69 | True |
| Z80252 (dev) | 4 | 89.19 | 0.16 | 88.98 | 89.33 | True |
| 282626 | 1 | 90.20 | nan | 90.20 | 90.20 | True |
| 54304 | 1 | 86.37 | nan | 86.37 | 86.37 | True |
| 9968 | 1 | 82.95 | nan | 82.95 | 82.95 | True |
| IN51 | 1 | 88.99 | nan | 88.99 | 88.99 | True |
| PPJ-QJM-002-100CT | 1 | 86.36 | nan | 86.36 | 86.36 | True |
| V3207-BLUE | 1 | 83.78 | nan | 83.78 | 83.78 | True |

Pooled per-dataset sd (RMS over datasets with >= 2 seeds): 0.24 points

### Pooled efficiency per seed (sum of kit area / sum of fabric area)

| seed | dev (4) | all 10 |
|---|---|---|
| 0 | 87.17 | - (4 datasets) |
| 1 | 86.87 | 86.56 (10 datasets) |
| 2 | 86.74 | - (4 datasets) |
| 3 | 87.08 | - (4 datasets) |
(all 10: fewer than 2 complete seeds, sigma estimated by propagating per-dataset sd, unmeasured datasets assumed = RMS of the measured ones)


sd of pooled efficiency between seeds: dev (n=4 seeds) 0.19 points, all 10 (n=1 seeds) 0.08 points

### Smallest gain detectable with n seeds (percentage points of pooled efficiency)

Model: gain = mean over n runs of new minus mean over n runs of old, runs independent, per-run sd = sigma above. MDE = (z_alpha + z_beta) * sigma * sqrt(2/n), one-sided alpha=5 %, power 80 % (z sum = 2.49). "2-sigma rule" = 2*sigma*sqrt(2/n). sigma from the few seeds measured, so itself uncertain.

| n seeds | dev (sigma=0.19) MDE | dev 2-sigma | all 10 (sigma=0.08) MDE | all 10 2-sigma |
|---|---|---|---|---|
| 1 | 0.69 | 0.55 | 0.27 | 0.22 |
| 3 | 0.40 | 0.32 | 0.16 | 0.12 |
| 5 | 0.31 | 0.25 | 0.12 | 0.10 |

Seeds needed (paired runs per arm) to detect +0.2 points: dev MDE rule 12, 2-sigma rule 8; all 10 MDE rule 2, 2-sigma rule 2

### Other modes / limits (one seed each)

| mode | limits | seed | dataset | eff % | markers | valid |
|---|---|---|---|---|---|---|

### Where the fabric is lost (free, no limits, all seeds; fabric = length*layers*W)

**By number of sets in the marker**

| group | markers | fabric share % | weighted eff % | share of lost fabric % |
|---|---|---|---|---|
| 1 | 5 | 0.02 | 87.49 | 0.02 |
| 2 | 12 | 1.41 | 87.23 | 1.37 |
| 3 | 26 | 10.16 | 86.03 | 10.75 |
| 4 | 5 | 5.29 | 86.71 | 5.33 |
| 5+ | 81 | 83.11 | 86.89 | 82.54 |

**By number of layers**

| group | markers | fabric share % | weighted eff % | share of lost fabric % |
|---|---|---|---|---|
| 1 | 39 | 0.94 | 86.46 | 0.96 |
| 2-4 | 8 | 0.86 | 87.03 | 0.84 |
| 5-9 | 5 | 1.63 | 86.25 | 1.70 |
| 10-29 | 31 | 26.48 | 87.48 | 25.12 |
| 30+ | 46 | 70.09 | 86.56 | 71.38 |

**By dataset**

| group | markers | fabric share % | weighted eff % | share of lost fabric % |
|---|---|---|---|---|
| 228 | 21 | 18.57 | 84.79 | 21.39 |
| 232161 | 25 | 18.40 | 85.49 | 20.22 |
| 282626 | 7 | 4.38 | 90.20 | 3.25 |
| 44720 | 26 | 17.88 | 88.53 | 15.54 |
| 54304 | 6 | 4.54 | 86.37 | 4.69 |
| 9968 | 5 | 4.79 | 82.95 | 6.19 |
| IN51 | 5 | 4.46 | 88.99 | 3.72 |
| PPJ-QJM-002-100CT | 7 | 4.55 | 86.36 | 4.70 |
| V3207-BLUE | 4 | 4.71 | 83.78 | 5.78 |
| Z80252 | 23 | 17.72 | 89.19 | 14.51 |

Correlation of per-marker efficiency with number of sets: 0.24, with log(layers): 0.12, with length: 0.30 (129 markers)

### Same seed (1), same dev datasets, before vs after merging origin/main (code check, not noise)

| dataset | before (867d819) | after (3f78f17) |
|---|---|---|
| 228 | 83.88 | 84.67 |
| 232161 | 85.34 | 85.37 |
| 44720 | 87.08 | 88.39 |
| Z80252 | 89.51 | 89.18 |
