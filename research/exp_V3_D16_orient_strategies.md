# V3-D16: per-type orientation strategies for large pieces (small pieces free)

Issue #39. Branch `algo/v3-d16-orient-strategies` (based on D8). Code: `BlockSpec::rot_map` (kas-blocks/run.rs) and `blk batch --rot-map FILE`
with FILE = `{"<set>": {"<piece id>": [angles deg] | "free"}}`; unlisted types stay free. Maps: `results/bench/v3_d16/maps/`, generator `experiments/v3_d16/strat.py`.
Large = type area share (qty*area / kit area) >= 5% (`_t3` variants: >= 3%); all other types free. Angle = rotation about the centroid, CCW, in the input frame;
a = long axis of the min-rotated rectangle, v = 90 - a puts it along y (1500 direction). Checked on S1 output: block thetas equal the allowed angles.

## Strategies
S1 {v, v+180}; S2 {v+90, v+270}; S3 {v + 0/90/180/270}; S4 tilt t in -30..30 minimising 1500 mod h(t) (h = projected bbox height), {v+t, v+t+180}; S4m adds -t;
S5 {v + d + 0/180, d in -10,-5,0,5,10}; S6 (own idea, after looking at renders) types with long side >= 400 upright with +-5 deg tilt (3 rows), shorter large types lying {v+90, v+270};
S7 upright, tilt <= 8 deg chosen by the S4 height-fit criterion, both signs.

## Screen (4 sets 583/720/888/287, k=2, T=60, seed 0; width ratio vs all-free default, mean of 4)
S3 0.986, S1 0.995, S6 0.992, S5 0.998, S7 1.012, S2 1.016, S4m 1.046, S4 1.064. Per-set values: `results/bench/v3_d16/summary_screen.txt`.
Carried to full grid: S3, S1, S6.

## Full grid (8 sets; k=2 T60 seeds 0,1 and k=3 T120 seeds 0,1; 32 pairs; k=2 seed 0 of sets 583/720/888/287 reused from the screen)
| arm | pairs | median | 95% CI (bootstrap) | mean | W/T/L (0.5% band) | large | medium | small | k=2 med | k=3 med |
|---|---|---|---|---|---|---|---|---|---|---|
| S3 axis-aligned | 32 | 0.9871 | 0.9828..0.9912 | 0.9870 | 26/5/1 | 0.9856 | 0.9937 | 0.9905 | 0.9910 | 0.9860 |
| S1 upright | 32 | 0.9926 | 0.9893..0.9989 | 0.9919 | 19/8/5 | 0.9897 | 0.9976 | 0.9926 | 0.9906 | 0.9945 |
| S6 3 upright + lying | 32 | 0.9953 | 0.9894..0.9993 | 0.9945 | 16/10/6 | 0.9868 | 1.0025 | 0.9994 | 0.9995 | 0.9918 |
| S3_t3 (3% threshold), k=2 only | 16 | 0.9871 | 0.9772..0.9967 | 0.9857 | 10/5/1 | 0.9871 | 0.9973 | 0.9670 | 0.9871 | - |
Groups: large = 583,720,888,287; medium = 408,278; small = 445,101. Raw: `results/bench/v3_d16/grid/*/*/results.jsonl`, `summary_grid.txt`.

## Two-stage on S3 (constrained 42 s, then all-free `blk warm --explore-frac 0` 18 s, k=2, 16 pairs)
vs default T60: median 0.9821 (CI 0.9755..0.9958, mean 0.9851, W/T/L 12/2/2; large 0.987, medium 1.000, small 0.970).
vs S3 constant T60: median 0.9960 (CI 0.9899..1.0046, 5/7/4) -> the free polish adds ~0.4%, not significant. Stage 1 alone (S3, 42 s) is already 0.9899 vs default 60 s
(10/2/4), i.e. the constrained run converges faster, and the structure survives the release.

## Decisions (GO <= 0.985, KILL >= 0.995)
* S3: median 0.987, 26 wins of 32, small and large groups consistent. Not GO by the strict threshold (CI upper 0.991, lower 0.983), not KILL. "Weak positive, replicates".
  Two-stage S3 reaches 0.982 on 16 k=2 pairs (CI upper 0.996), formally GO but with an uncertain CI.
* S1: 0.9926 -> inconclusive, leaning KILL (5 losses, 1.0 on medium sets). Upright alone is worse than axis-aligned: allowing lying pieces (0/180 and 90/270) helps.
* S6: 0.9953 -> KILL overall (helps only large-kit sets: 0.987; medium 1.0025, small 0.9994). k=2 0.9995, k=3 0.992.
* S5 (screen 0.998) KILL; S2 (1.016) KILL: lying pieces only leave ~3.3 widths wasted at the wall (large sets +3 to +4.5% on 2 of 4 sets).
* S7 (1.012) and S4/S4m (1.046/1.064) KILL. Measured reason for S4: the height-fit picks tilts of 13-29 degrees (e.g. set_000583 piece3 tilt 29 -> h 375, m=4,
  waste 0.0005), but projected bbox height barely changes with tilt (414 -> 425 etc. when m stays 3, waste 0.13-0.15 on the biggest types), while oblique long pieces
  interlock worse with their neighbours; the criterion is too crude (bbox height != stack height of interlocked S-curves).
Mechanism seen in renders (set_000287 seed 1: default 1025 mm vs S3 1003 mm): S3 forms clean columns of 3 upright large pieces plus a band of lying ones; default leaves
oblique pieces with slivers. Not measured: why exactly (no per-move counters compared; throughput evals/s differs 462..834k between arms but the machine was shared, so not interpretable).
`t_last_improve` ~58 s of 60 in all arms: runs are not converged at T=60/120 (budget-limited).

## Validation
All 28 S3 layouts of the k=2 and k=3 grid (official-format outputs) checked with shapely (counts per kit exact, every pairwise distance >= 1.0: min 1.005, inside the strip) and
one with `kas validate` (valid, min_gap 1.0048). Other arms: only block widths, no validation run.

## Caveats
* Default and arms ran sequentially on a shared machine (2 other blk processes on 8 cores), not interleaved: load drift can bias ~1%. The consistent sign across 26/32 pairs makes a pure load artefact unlikely but not excluded.
* T=60/120 only; the production budget is 300 s. The gain may shrink with more time (the default converges further). Not tested.
* 8 sets only, large-piece threshold 5% (3% tested on k=2 only: same median).
