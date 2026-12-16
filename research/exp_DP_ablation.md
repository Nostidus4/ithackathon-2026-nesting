# Exp DP-ablation - how much of KAS's gain is the DP composition vs step-and-repeat? (16/12, offline, single-threaded)

Code: `experiments/dp_ablation/{ablate.py,summ.py}` (reuses `experiments/q4/q4eval.py` library loader, `h3.pair_offset`, `h3f.lib.min_extent`). Raw per-set rows: `results/bench/dp_ablation/ablation.jsonl`; pair-offset cache `off_<set>.pkl` in the same dir. No sparrow/kas run, no new compression: pure re-composition of **stored** blocks, `nice -n 19`, 1 thread (about 3 s per set).

## What is measured vs reconstructed
- **Measured (stored)**: block geometries from earlier sparrow runs - H3e k=1,2 at T80, seeds 0 and 1 (4 blocks); Q4 fresh k=3, fresh k=4 and hierarchical k=2 at T80 seed 0 (3 blocks). Widths come from the stored placements.
- **Reconstructed**: (a) the rot180 copy of every block (rigid rotation about the block centre, `h3f.lib.rot180`, same as the `+all_rot` library of Q4); (b) every pair offset (rigid slide to GAP 1.003 mm, shapely, recomputed here, cached; **not** read from the Rust solver); (c) all four composition rules below, including the DP, are Python re-implementations on this library. Library per set = 7 blocks x 2 orientations = 14 entries (`+all_rot` of Q4).
- **Check**: the full DP here gives n = 606 over mini_30 and equals the stored `results/bench/q4/dp.json` `+all_rot` value on 30/30 sets (reproduction exact). It is *not* the same as the Rust kas result on mini_30 (602 at T100, kas_m9), because this library has more compute (k3, k4, hier jobs plus 2 seeds at k=1,2) than one kas run; read it as "DP given a rich library".
- **Data limits**: block libraries exist only for mini_30 (30 sets). dev-200 / fresh150 / eval-200 store only final layouts (blocks used), not the unused blocks or their widths, so the ablation cannot be run there. n = 30 instances, 1 seed per block, T80 under load (Q4 note), so widths are pessimistic; +-1 kit is noise-level.

## Variants (all use the same stored library; n = kits within 6000 mm)
1. `naive_k1`: best single **1-kit** block repeated (pure per-kit step-and-repeat, no rotation), spacing = rigid slide of block against its own copy.
2. `naive`: best single block of any k in {1,2,3,4,hier2} repeated, no rotation. Strong: it keeps the compressed multi-kit blocks and picks the best block per instance with hindsight (oracle choice).
3. `alt`: best single block alternating b, rot180(b), b, ... (offsets are the real b->bR and bR->b slides), either start orientation.
4. `greedy`: largest k first (4,3,2,1), appending the narrowest block of that size while it still fits (`greedy_rot` allows either orientation at each step; identical result here).
5. `dp_norot`: exact DP over the 7 blocks without rot180 copies.
6. `dp`: exact DP over the full 14-entry library (the KAS composition).

## Results (mini_30, 30 instances, sum UB = 708)
| variant | sum n | mean n/UB | DP vs variant: W/T/L (instances) | d sum n | d mean n/UB [bootstrap 95% CI, instances, 10000 resamples] |
|---|---|---|---|---|---|
| naive_k1 (1-kit block repeated) | 581 | 0.8303 | 11/19/0 | +25 | +0.0242 [+0.0117, +0.0392] |
| naive (best single block, any k) | 597 | 0.8454 | 8/22/0 | +9 | +0.0091 [+0.0038, +0.0151] |
| alt (best single block + rot180 alternation) | 599 | 0.8470 | 7/23/0 | +7 | +0.0074 [+0.0027, +0.0129] |
| greedy (largest k first) | 595 | 0.8403 | 11/19/0 | +11 | +0.0142 [+0.0072, +0.0220] |
| greedy with rot | 595 | 0.8403 | 11/19/0 | +11 | +0.0142 [+0.0073, +0.0222] |
| DP without rot180 | 605 | 0.8536 | 1/29/0 | +1 | +0.0008 [0.0000, +0.0024] |
| **full DP** | **606** | **0.8545** | - | - | - |

Other facts: best naive block is a k=1 block on 23/30 instances, k=2 on 5, hier/k3-4 on 2; alternation beats plain repetition on only 1/30 instance (+1 kit); DP is never worse than any simpler variant (0 losses by construction and in data). The 8 instances where DP > naive: set_000070 (+2), 000136, 000412, 000688, 000693, 000824, 000853, 000925 (+1 each).

## Reading
- Against naive step-and-repeat of one block, the DP adds +9 kits of 597 (+1.5%, +0.9 n/UB points; CI excludes 0), concentrated in 8/30 instances; 22/30 are exact ties. Against the cutting-room-style 1-kit repetition it adds +25 kits (+4.3%, +2.4 points).
- So **most of KAS's advantage over a one-kit step-and-repeat comes from the compressed multi-kit block (naive vs naive_k1: +16 kits) and from picking the best block, not from the DP itself**; the DP's own increment over the best single repeated block is about +0.7 to +0.9 n/UB points. Honest framing: the DP is a tail-granularity tool (mixing k=3/4/1/2 sizes to fill the last 0-1 kit slots), worth +1 kit on about 1 of 4 instances.
- rot180 contributes +1 kit in total on top of the DP (0.8536 -> 0.8545, CI touches 0) and +2 kits for single-block alternation; it is not a main driver on this library.
- Greedy is **worse** than plain naive (595 vs 597): taking large blocks first wastes the tail, which is exactly what the exact DP fixes. Not a monotone hierarchy of heuristics.
- The above is DP vs rules on the **same library**. It does not isolate the value of the whole KAS pipeline against sparrow (see B3.2: +0.066 n/UB at 100 s on mini_30); the pipeline includes block compression (the larger part per this ablation), scheduling and the n+1 targeting phase.

## Caveats
- Naive variants are given hindsight (best block chosen per instance after seeing all widths) and the multi-kit compressed blocks, i.e. a strong baseline; a hand step-and-repeat with an uncompressed 1-kit marker would be weaker than `naive_k1`.
- A tiling pattern must be a full-width (strip-height) block; this holds for all library blocks. No validator pass was run on these re-composed layouts here (n values are DP extents; Q4 validated assembled DP layouts 30/30 exact and 30/30 oracle after repair for `+all_rot`'s siblings, not re-run now).
- Not tested: sparrow-compressed periodic block with pinned neighbours (P1, status "kill test not run"), different T, more seeds, dev-200.
