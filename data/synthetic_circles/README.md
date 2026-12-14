# synthetic_circles — circle QUALITY benchmark (measurement only, NOT for tuning)

20 instances in the official input format (L=6000, W=1500; polygons `{"id","quantity","vertices"}`,
circles `{"id","quantity","radius"}` with integer radius). Regenerate: `.venv/bin/python data/synthetic_circles/generate.py`
(fixed seed 20261214, deterministic). `manifest.json` lists per instance: source train set, circle types
(radius, quantity), pieces per kit, actual circle area share, area UB.

* Polygons are copied read-only from `data/official_repo/train/set_XXXXXX.json` (source set cited in the manifest,
  chosen by closest area-UB to a target; all pieces have min bbox side <= 1400 < 1500, so each piece fits the height).
* Circles: radii regimes small 20-60, medium 60-200, large 200-700, mixed 20-700 (log-uniform draw, then scaled
  and clipped to the regime so the circle share of kit area hits the target; the *actual* share is in the manifest —
  it deviates when clipping at the regime minimum bites, e.g. c10_large 0.129, c60_small 0.41, c60_medium 0.55).
* Circle area share targets: 0% (2 controls), 10%, 30%, 60%, 100% (100% = circles only, 6-36 pieces/kit).
* Kits have 6-40 pieces. Max radius 740 -> every circle fits in 1500 height.

This set is for measuring circle handling quality only. Do not tune solver parameters on it.
Bounds: `results/bench/circles/bounds.jsonl` (see `experiments/circles/bounds.py`); harness: `experiments/circles/run.py`.
