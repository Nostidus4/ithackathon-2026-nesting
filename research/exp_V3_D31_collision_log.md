# V3-D31 exploration collision-cluster log (numbers only)

Branch algo/v3-d31-collision-log (code in kas/crates/sparrow/src/optimizer/explore.rs, env KAS_COLLOG=<path>).
Runs: 8 sets (227 596 441 232 021 847 295 101) x seeds 0,1,2, k=2, 60 s, 2 workers, one process at a time, rot8 + poles.
Config P = `--orient "0.7:0,0.3:free"` (as D32); config Q = no orientation schedule. 24 runs each, 48 logs in results/bench/v3_d31/main/.
Raw summary: results/bench/v3_d31/summary.json. Analysis: experiments/v3_d31/collog.py (Jaccard >= 0.7, repeat vs ANY earlier failure at the same width, null = random same-size item set from the x-range of the dominant component, 200 draws per failure).

## Attempts and failures
| | P (orient) | Q (plain) |
|---|---:|---:|
| exploration phases with attempts | 24 (a second start line per P run has no attempts) | 24 |
| attempts (separate() calls) | 5097 | 5752 |
| failed attempts | 117 | 118 |
| fraction of attempts failing | 2.3 % | 2.1 % |
| failures per run (median; range) | 4.0 ; 2-12 | 4.0 ; 2-12 |
| failures eligible (>=1 earlier failure at same width) | 68 | 72 |
| consecutive-failure runs at one width (len: count) | 1:25 2:9 3:4 4:5 5:2 7:3 11:1 | 1:16 2:12 3:10 4:5 6:1 10:1 12:1 |
| median evals between failures | 3.48 M | 4.60 M |

## Pre-registered repeat rate (dominant max-loss component, Jaccard >= 0.7)
| | P | Q |
|---|---:|---:|
| repeat vs any earlier failure, item indices | 7.4 % | 4.2 % |
| null, item indices | 4.9 % | 0.5 % |
| repeat vs any earlier failure, item TYPE multisets | 20.6 % | 13.9 % |
| null, item types | 13.8 % | 5.4 % |
| repeat vs immediately preceding, indices / types | 4.4 % / 11.8 % | 1.4 % / 6.9 % |
| verdict (rule: drop if < 30 % or not above null) | DROP MAP-Elites | DROP MAP-Elites |

Enough data to decide (68 and 72 eligible failures, threshold 30). Rates are far below 30 % in both configs, indices and types. Observed is above the null (types: 20.6 vs 13.8, 13.9 vs 5.4), but the rule is already met by the < 30 % clause. Caveat: item index is the collision-tracker index, which can be renumbered after the pool rollback, so the index-based rate is a lower bound; the type-based rate does not depend on it.

## Time spent in failed vs successful attempts
| | P | Q |
|---|---:|---:|
| share of explore time in failed attempts | 56.3 % (284 s of 504 s) | 58.3 % (420 s of 720 s) |
| share of explore evals in failed attempts | 59.1 % | 61.1 % |
| runs ending with >= 2 trailing failures (stuck) | 20 of 24 | 19 of 24 |
| phase ends cut during a single failed attempt | 4 | 5 |
| phase ends in a success (timeout while succeeding) | 0 | 0 |
| trailing failure run length (len: count) | 1:4 2:7 3:4 4:4 5:1 7:3 11:1 | 1:5 2:5 3:8 4:3 6:1 10:1 12:1 |

(P: the 24 start lines without attempts are excluded.) Every run ends while failing at its final width: about 58 % of explore time is spent in failed attempts although they are only ~2 % of attempts.

Smoke (not a result, earlier): set_000227, 1 worker, 30 s explore: 3 failures out of 212 attempts.
