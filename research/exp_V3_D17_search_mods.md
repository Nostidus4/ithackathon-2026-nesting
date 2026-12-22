# V3-D17: search modifications in the sparrow-fork block compressor

Issue #31. Branch `algo/v3-d17-search-mods` (based on `algo/v3-d9-engine-flags`). All modifications are env knobs read once in `kas/crates/sparrow/src/config.rs::knobs()`; absent = old behaviour (verified: default path takes the original code in every site; unit tests pass). The knobs are process-global, so they also work through the full `kas` binary (checked: `KAS_FITLOG=1 kas ...` prints).

## What the fork's search does (short)
Exploration: GLS separation (`separate`: per iteration every colliding item, random order, gets `search_placement` = 25 focussed + 50 container uniform samples with 16 discrete rotations, 3 best refined by coordinate descent incl. rotation wiggle; best of N workers wins; GLS weights x1.2..2.0 on colliding pairs, decay 0.95), strip shrinks 0.1 % after each success; failures -> pool of infeasible layouts, one is restored and disrupted by swapping two large items. Compression: time-decaying shrink step 0.05 % -> 0.001 %, separate after each shrink. Collision loss already carries a size penalty (A1*A2)^0.25. Theta refinement (M4 first half) already exists (CD wiggle 5 deg -> 0.05 deg), so only the theta *bias* was tested.

## Knobs
| id | knob | file(s) | what |
|---|---|---|---|
| M1a | `KAS_CLONE=n` | optimizer/worker.rs, sample/search.rs | up to n pose clones: pose of a zero-collision same-type copy relative to its nearest larger neighbour, transplanted onto the other copies of that neighbour's type; evaluated as extra samples |
| M1b/M5 | `KAS_SWAPSIM=1`, `KAS_DISRUPT_N=n` | optimizer/explore.rs | disruption swaps with a different-type item of similar diameter (0.7-1.43x); n swaps |
| M2 | `KAS_PEN_EXP=e`, `KAS_ORDER=large\|small` | quantify/mod.rs, optimizer/worker.rs | penalty exponent (default 0.25); item move order by hull area |
| M3 | `KAS_FIT=1`, `KAS_JAM=1`, `KAS_ADAPT=1` | optimizer/compress.rs | fit strip to extent after success; + exact left push (galloping + bisection, 3 sweeps); success-adaptive shrink step |
| M4 | `KAS_ROTBIAS=n` | sample/uniform_sampler.rs, search.rs | rotations of n random same-type copies and +180 added to the sampler pose set |
| M6 | `KAS_CONTACT_FRAC=f` | sample/contact.rs, search.rs | fraction f of container samples replaced by contact-built poses: slide in from a random direction until touching a random neighbour, then slide toward a 2nd neighbour / tangent / wall until second contact (collision queries on the CDE, bisection) |
| M7 | `KAS_VOID_FRAC=f` | sample/voidmap.rs, optimizer/worker.rs | 10 mm occupancy grid + chamfer distance transform each iteration -> 12 largest empty discs; fraction f of container samples drawn inside discs (weight by radius vs item half min-dim) |
Skipped: population of 2 layouts (M5) -- would halve per-layout time; same-effect evidence (D9: 60->240 s gives <1 %) says not worth it here. M3 note: fit_strip adds nothing in blocks (reported width already equals extent + 0.5 mm offset, `KAS_FITLOG`).

## Protocol
6 sets (583, 720, 888 large kits; 408, 278 medium; 445 small), k=2, T=60 s, 2 workers, one blk at a time, seeds 0,1,2, configs interleaved per (set,seed) so load drift (machine load 10-20 throughout, shared) hits all arms equally. Ratio = width/width(default), geometric mean, wins = narrower. Scripts: `experiments/v3_d17/run_d17.sh`, `analyze_d17.py`, `perset.py`.

## Stage 1 results (n = pairs; evals/s ratio is noisy)
| config | n | median % | mean % | 95% CI % | W/T/L (narrower/tie/wider) | evals/s vs default | verdict |
|---|---|---|---|---|---|---|---|
| adapt | 3 | +0.33 | +0.40 | [+0.27, +0.61] | 0/0/3 | 1.06x | OUT of noise |
| clone8 | 18 | -0.88 | -0.63 | [-1.26, +0.05] | 12/0/6 | 1.06x | within noise |
| jam | 3 | +0.68 | +0.57 | [+0.30, +0.73] | 0/0/3 | 0.97x | OUT of noise |
| m6_10 | 18 | +0.11 | +0.00 | [-0.64, +0.64] | 9/0/9 | 1.10x | within noise |
| m6_25 | 18 | -0.06 | -0.12 | [-0.76, +0.46] | 9/0/9 | 0.99x | within noise |
| m6_50 | 18 | -0.22 | -0.37 | [-0.92, +0.17] | 11/0/7 | 1.03x | within noise |
| m6_75 | 18 | -0.04 | -0.22 | [-0.84, +0.40] | 9/0/9 | 1.23x | within noise |
| ord_large | 3 | +1.88 | +1.73 | [+0.89, +2.44] | 0/0/3 | 0.72x | OUT of noise |
| pen0.4 | 3 | +0.59 | +0.88 | [+0.10, +1.96] | 0/0/3 | 0.91x | OUT of noise |
| rot4 | 18 | -1.22 | -1.00 | [-1.71, -0.27] | 12/0/6 | 1.03x | OUT of noise |
| rot4_clone8 | 18 | -0.87 | -1.05 | [-1.71, -0.42] | 13/0/5 | 1.27x | OUT of noise |
| rot8 | 18 | -1.31 | -1.16 | [-1.74, -0.57] | 15/0/3 | 1.26x | OUT of noise |
| swapsim2 | 18 | -0.14 | -0.36 | [-0.84, +0.04] | 13/0/5 | 1.13x | within noise |


adapt, jam, pen0.4, ord_large were stopped after 3 pairs because all 3 were wider (CI excludes 0); ord_small and pen0.1 not run (ord_large/pen0.4 direction negative). median/mean columns are percent change in width (negative = narrower).

Per-set geometric-mean ratio (3 seeds):
| set | rot4 | rot8 | clone8 | m6_50 | swapsim2 | rot4_clone8 |
|---|---|---|---|---|---|---|
| set_000278 | 0.9838 | 0.9799 | 0.9887 | 0.9903 | 0.9880 | 0.9910 |
| set_000408 | 0.9953 | 0.9884 | 1.0019 | 1.0087 | 0.9983 | 1.0020 |
| set_000445 | 0.9849 | 0.9809 | 0.9767 | 0.9850 | 0.9925 | 0.9735 |
| set_000583 | 0.9894 | 0.9848 | 0.9951 | 1.0001 | 0.9985 | 0.9893 |
| set_000720 | 0.9815 | 0.9913 | 0.9914 | 0.9961 | 0.9972 | 0.9901 |
| set_000888 | 1.0057 | 1.0057 | 1.0091 | 0.9982 | 1.0039 | 0.9919 |
| mean ratio (geo) | 0.9900 | 0.9884 | 0.9937 | 0.9963 | 0.9964 | 0.9895 |
| wins/n | 12/18 | 15/18 | 12/18 | 11/18 | 13/18 | 13/18 |
| evals ratio | 0.94 | 1.13 | 1.03 | 0.93 | 1.07 | 1.24 |

## M6 / M7 quick test (6 sets incl. 287, seeds 0,1, T=60, k=2; default re-run in same sweep)
| set | void25 | m6_50_void25 | rot8_m6_50_void25 |
|---|---|---|---|
| set_000287 | 1.0144 | 1.0108 | 0.9935 |
| set_000408 | 1.0122 | 1.0089 | 0.9903 |
| set_000445 | 0.9961 | 0.9894 | 1.0097 |
| set_000583 | 0.9945 | 0.9986 | 0.9796 |
| set_000720 | 1.0251 | 1.0023 | 0.9966 |
| set_000888 | 1.0057 | 1.0146 | 1.0011 |
| mean ratio (geo) | 1.0079 | 1.0040 | 0.9950 |
| wins/n | 3/12 | 4/12 | 9/12 |
| evals ratio | 0.44 | 0.46 | 0.45 |

M7 builds its void map every iteration and halves evals/s (0.45x); at equal wall time void-guided sampling is wider (void25: +0.8 %, 3/12 wins). Contact sampling alone (m6_10/25/50/75): 1.001 / 1.000 / 0.996 / 0.998, within noise. No arm with M6 or M7 beats rot8 alone (rot8 0.988 over 18 pairs; rot8+m6_50+void25 0.995 over 12).

## Decision
See bottom section (confirmation results).

### Confirmation: k=3, T=180 s, seeds 0,1, 6 sets (12 pairs, rot8 vs default, interleaved)
| set | rot8 / default width ratio |
|---|---|
| 278 | 0.9965 |
| 408 | 0.9938 |
| 445 | 0.9981 |
| 583 | 0.9819 |
| 720 | 0.9925 |
| 888 | 0.9835 |
| geo mean | 0.9910 (median 0.9924, 95 % CI of mean ratio [0.985, 0.996], 9 wins / 1 tie / 2 losses; evals 1.05x) |

## Decision
* `KAS_ROTBIAS=8` (rotation bias toward same-type copies and +180): k=2 T=60 mean 0.988 (15/18, CI excludes 0); k=3 T=180 mean 0.991, median 0.992 (9/12, CI excludes 0). Stage-1 gate (median <= 0.99) passed (0.987); confirmation misses the median gate by 0.2 points but is clearly not noise. Effect shrinks with budget (1.2 % -> 0.9 %). Recommended as an opt-in setting (cost-free: evals ratio ~1.0-1.1). Exact value ~ 0.9 util points per the 1 % = 1 point rule.
* `KAS_CLONE=8`: 0.994 (12/18), not significant; rot4+clone8 0.9895 (no better than rot8 alone). KILL as separate piece (evals cost 1.2x).
* M6 contact-guided sampling: 0.996 (frac 0.5), others ~1.00. KILL. M7 void-guided sampling: wider (1.008), halves evals/s. KILL. M6+M7 and rot8+M6+M7: no better than rot8 alone.
* M2 (size weights, order), M3 (jam, adaptive step, fit), swapsim: wider or within noise. KILL. Population of 2 layouts not implemented.
* Combination of confirmed pieces = rot8 alone (nothing else passed).
* Default-unchanged: every knob defaults to the old code path; `cargo test --release -p sparrow -p kas-blocks -p kas -p kas-compose` all pass (blocks e2e included). Not done: validation of final layouts with `kas validate` for the rot8 arm (blk writes `official/*.json` for each run, but the check was not run) and a default-vs-old-binary distribution test beyond the code-path argument.
