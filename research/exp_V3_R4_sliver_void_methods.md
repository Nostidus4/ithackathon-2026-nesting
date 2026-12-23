# V3-R4: Methods against sliver void / poor contour interlocking in irregular strip packing

Scope: literature and web research only. No solver runs, no code changes. Generic technical queries only.

## 0. Reliability legend (read this first)

The web tooling available here was weak. Search returned snippets, and the PDF fetches of arXiv 2503.21009 and 1707.07177 came back as unreadable compressed streams. Evidence is therefore tagged as follows.

- **[P]** Primary source read in this session: the sparrow paper, full HTML (arXiv 2509.13329v3), characters 0-100000 of 112563. Only tables and text I actually saw are quoted.
- **[A]** Abstract or snippet seen only: arXiv 2503.21009 (abstract page), arXiv 2606.10611 (abstract page), the Elkeran 2013 listing, the Umetani/Imamichi METR08-22 snippet, the Sato 2019 description as reported in a later paper, the vendor marketing pages.
- **[M]** From my memory of the literature, not re-verified now. Treat the numbers as approximate and check them before citing.
- **[E]** My own estimate or opinion. These are not literature facts.

Not verified at all: Burke best-fit gains, the Bennell-Song beam search numbers, the Egeblad, Leao, Cherri, Rodrigues-Toledo and Mundim numbers, the Stoyan/Romanova phi-function gains, the Gomes-Oliveira numbers, any Gerber/Lectra/Optitex/Nester/Deepnest/ProNest/SigmaNEST efficiency numbers, and the hull-ratio vs density relation. The searches did not surface them.

## 1. Calibration: best-known benchmark densities [P]

Source: sparrow paper, Tables 2 and 3. https://arxiv.org/html/2509.13329v3

Sparrow settings: Ryzen 9 7950X, 3 worker threads, 20 minutes per run, 100 runs per instance. The columns are expected density E(rho) in % with the 95 % CI, plus the best run ever and the best previously published value. ROMA is Sato et al. 2019, GCS is Elkeran 2013, FLD is Wang et al. 2017, ELS is Leung et al. 2012, PS is PackingSolver (Fontan 2023).

| Instance | sparrow E(rho) | sparrow best ever | previous best | ROMA | GCS | FLD | ELS | PS |
|---|---|---|---|---|---|---|---|---|
| TROUSERS | 91.73 | 92.62 | 91.06 (Sato 2019) | 90.48 | 89.02 | 89.17 | 88.29 | 89.30 |
| MARQUES | 90.93 | 92.02 | 91.02 (Sato) | 89.97 | 89.40 | 88.38 | 88.32 | 85.48 |
| ALBANO | 89.47 | 89.82 | 89.58 (Elkeran) | 87.55 | 87.47 | 88.01 | 87.38 | 84.95 |
| SHIRTS | 89.66 | 90.92 | 88.96 (Elkeran/Wang) | 87.62 | 87.59 | 88.21 | 87.20 | 85.99 |
| DAGLI | 89.26 | 90.17 | 89.51 (Elkeran) | 87.50 | 87.06 | 87.14 | 86.27 | 84.17 |
| MAO | 86.14 | 86.87 | 86.05 (Sato) | 83.76 | 82.93 | 82.28 | 82.57 | 75.94 |
| SWIM | 78.26 | 79.83 | 75.94 (Elkeran) | 74.29 | 74.49 | 74.66 | 74.10 | 71.44 |
| FU | 92.24 | 92.41 | 92.41 | 91.95 | 90.68 | 91.17 | 90.00 | 90.39 |
| JAKOBS1 / JAKOBS2 | 89.09 / 84.77 | 89.26 / 87.73 | | 89.09 / 83.56 | 88.90 / 81.14 | | | |
| SHAPES0 / 1 / 2 | 68.60 / 75.69 / 84.68 | 69.98 / 76.73 / 86.23 | | | | | | |

Facts from [P]:
- The default run is 20 min on 3 threads. Quality is "within a couple of percentage points" of the 20-min result after shorter runs, and gains after 20 min diminish. There is no per-minute table in the text I read.
- The gap between E(rho) and best-ever is 0.2-1.6 pp (SHIRTS +1.26, MARQUES +1.09, SWIM +1.57, TROUSERS +0.89). This is the seed-diversity dividend.
- Sparrow's improvement over the previous literature in expected value: TROUSERS +1.25 pp over ROMA, SHIRTS +1.5 to +2 pp (E(rho) is up to 2.1 pp above ROMA, the best of the others), MARQUES +0.96, MAO +2.4, SWIM +3.6 to +4.0.
- Sparrow never produces exact fits (touching), so benchmark densities are measured with zero gap. Our mandatory 1 mm gap costs 1.3 pp by our own measurement. Benchmark numbers should be discounted by that amount before they are compared with ours.
- Authors state explicitly that "highly homogeneous instances (GARDEYN4, 5, 7)" show sparrow cannot exploit repeated compact patterns, and call that a promising direction. This is consistent with our single-type and lattice experiments, which did not help either.
- No ablation numbers are given in the paper. Components "without significant contribution were removed".
- The pole-based collision proxy and the penalty scale lambda = sqrt(area of convex hull) are fixed across instances.

Implications for the realism of 0.90+ [E]:
- The best garment-like academic instances (TROUSERS, SHIRTS, MARQUES, ALBANO) reach 0.89-0.92 expected density with zero gap, 20 min and 3 threads. Those instances have 1 to a few dozen pieces, mostly few distinct shapes, and typically 0/180 or 4 orientations. SWIM, whose pieces are very non-convex, sits at 0.78. Our instances sit between those two groups.
- Our 0.83 average (0.86 on good, 0.79 on weak) is about 3-6 pp below the equivalent academic result. Subtracting the 1.3 pp gap and 0.3-0.8 pp for sheet walls (benchmark strips also have walls, but they are very long), the realistic remaining headroom is about 2-4 pp. [E]
- 0.90 average over all instances is not realistic [E]. 0.90 on the 10 best instances is plausible but optimistic. A realistic target is 0.85-0.87 average.
- Commercial: the only numbers found are vendor marketing (an AI-nesting vendor blog: manual 78-85 %, standard CAD nesting 80-86 % in 30-60 min, "AI" 88-94 %; Optitex "up to 4 %" savings; Tukatech testimonials of 1-3 % savings over the customer's best). Treat all of it as unverified [A]. Your reference of 87-88 % on comparable garment data matches the top of the vendor range.

## 2. Candidate mechanisms

Estimated transfer is my own [E], expressed as % narrower blocks (equal to roughly the same % density gain) with a rough probability that it yields at least that.

### 2.1 Best-of-N seed diversification feeding the block DP
- Description: Sparrow's run-to-run spread is large. Run many independent seeds per block type (kit count 1-4) and let the composition DP choose among them, rather than taking one block per type. This is "free" best-of-N.
- Evidence [P]: best-ever minus expected is 0.9-1.6 pp on SHIRTS, MARQUES, SWIM, TROUSERS. Inter-quartile range is 0.2-0.5 pp.
- Transfer [E]: our block count per solution is larger than one, so the effect on the sheet is a mean of per-block maxima, not a max of a whole-sheet sample. Expect 0.5-1 % narrower blocks at 4x-8x compute, probability 60 %.
- Cost: hours (a scheduler change). Overlap with refuted: only partly overlaps "longer runtime"; this is the same budget split differently.

### 2.2 Multiset block composition: blocks that carry surplus pieces to fill holes
- Description: Today a block is k whole kits, so a wide hole cannot be filled by a piece of a type that the kit does not need there. Allow blocks of the form (k kits + a small multiset of extra small pieces), or equivalently blocks of arbitrary count vectors. Compose with a covering DP: choose blocks so that the summed count vector contains at least `kits_wanted` of every type, minimizing total length. Surplus pieces made in one block are spent by another block that lacks them.
- Evidence: none in the literature found; this is my idea [E]. It is related to the idea of relaxing the structure that defines a bin (Dowsland's jostle and hole-filling in constructive methods [M]). It targets the measured "wide holes on weak instances" component (6.7 pp >= 40 mm on the 10 weakest vs 0.9 pp on the 10 best).
- Transfer [E]: up to 1-2 % narrower on the weak instances, nothing on good ones. Probability 30 %. Risk: small pieces in surplus are only useful if the holes exist for them, and sparrow is already free to choose the arrangement.
- Cost: 1-2 days (sparrow instance construction, DP over vectors). Does not overlap anything refuted (larger k is different: it is more of the same kits).

### 2.3 Seam interlock: global re-compression of the DP-composed sheet
- Description: When blocks are stitched along the length, each block has a ragged right edge, and the interface between two blocks wastes area. Take the DP's final layout (already feasible, nearly optimal) and run a short sparrow compression pass over the whole 6000 mm (or per 2-block window) with all pieces free. This is different from the refuted "warm starts dissolve" (those were double-lattice seeds far from a local optimum; here the seed is already a tight feasible packing and the pass only needs to close seams).
- Evidence: related to LP compaction, which already gave 20-60 mm of 6000 (0.3-1 %). Sparrow's own compression phase starts from the best feasible solution and shrinks by a linearly decaying ratio from 0.05 % to 0.001 % [P].
- Transfer [E]: 0.5-1.5 % additional (beyond LP compaction), probability 40 %.
- Cost: hours to 1 day. Overlap with refuted: the warm-start experiment (the difference is the seed quality).

### 2.4 Critical-angle set plus continuous rotation polish
- Description: Instead of a blind 4 or 8 orientation grid, choose angles per type that align long hull/contour edges with the strip axes and with the edges of neighbours (angle differences of paired edges). Then finish with a joint translation+rotation local search with exact collision (small rotations of +/- 1-2 degrees) to remove slivers that are caused by edges that are almost but not quite parallel. The sliver anatomy (< 20 mm wide, 8 pp) is what almost-parallel edges produce.
- Evidence: the 4 or 8 orientation restriction already gives +1 % in our data. The literature on rotation refinement (Stoyan/Romanova phi-functions, Imamichi ILSQN, Peralta-Andretta-Oliveira, Wang et al.) reports gains in specific papers [M], but I could not confirm numbers. In [P], sparrow already does continuous rotation for sampling and coordinate descent, so a polish step would only help on the final compaction.
- Transfer [E]: 0.5-1 % narrower, probability 35 %. Exact rotation in the LP compactor is non-convex (translation-only is what Li-Milenkovic does), so the polish must be a nonlinear local search.
- Cost: 1-2 days. Partial overlap with refuted "restricting rotations to 4 or 8", which this extends rather than repeats.

### 2.5 Secondary "void" objective for the compression and exploration acceptance
- Description: The strip-shrink loop has a plateau objective (only width). Add a secondary objective for feasible solutions at equal width: minimize raster area of unusable void (void components whose inscribed circle is smaller than the smallest piece pole, or whose width is < 20 mm), or the total hull concavity left unfilled. Use it as the tie-breaker when accepting an exploration or compression move, not as a penalty in the GLS overlap cost (changing the GLS weights would be closer to the refuted "adaptive penalties").
- Evidence: none in the literature found that applies it inside an overlap-minimization solver [E]. Burke's best-fit heuristic uses a waste-based choice of the next placement in a constructive method [A/M], and the later 2025 snippets note that pairwise clustering by NFP waste (Elkeran, Takahara et al.) is the common ingredient of the GCS family [A]. Those are constructive and clustering methods, and our constructive and rigid-cluster tests were negative.
- Transfer [E]: 0.3-1 %, probability 20 %. This is the weakest of the five.
- Cost: 1-2 days. Overlap with refuted: contact-guided sampling (ratio 0.996-1.000) and jamming-style perturbations.

### 2.6 Methods in the literature (assessed, not proposed)

| Method | Mechanism | Reported evidence | Transfers to a GLS-overlap solver? |
|---|---|---|---|
| Elkeran 2013 GCS (cuckoo + GLS + pairwise clustering) | Pairs pieces by NFP-waste (hull) criterion into rigid clusters, then optimizes ordering and placement with GLS | Still a baseline in 2025; sparrow beats it by 2-4 pp on E(rho) [P]. A 2025 preprint says later works could not outperform GCS for many years [A] | Rigid pairs and clusters are already refuted in our data. Low. |
| Sato et al. 2019 ROMA (raster overlap minimization) | Overlap minimization on a discrete no-fit raster | Sparrow beats it by 1-3.6 pp E(rho) [P]; ROMA is best on SHAPES0/1 [P] | Raster-based, so slivers are limited by grid resolution; low value for us. |
| Imamichi-Yagiura-Nagamochi ILSQN (2009), Umetani GLS (2008) | Overlap minimization with exact penetration depth; nonlinear local search | "updates many best-known results" [A] | Sparrow is the descendant. Nothing new. |
| Burke best-fit; Bennell-Song beam search; Egeblad; Leao; Cherri; Rodrigues-Toledo; Mundim | Constructive/fast-translation/MIP/other | I could not verify numbers [M] | Constructive and exact: our constructive builders were 7-35 % worse. Low. |
| Lastra-Diaz & Ortuno 2025, parallel B&B for the DB model with discrete rotations | Exact | 17 open instances solved to optimality; small instances only [A] | Exact, small; not a density source for 6000x1500 with 100+ pieces. |
| Wang et al. 2017 FLD | Separation-lines / free rotation overlap minimization | 88.2 % SHIRTS, 91.2 % FU [P-table] | Sparrow supersedes it by 1.5-3.6 pp. |
| Fontan PackingSolver | Different solver family | Already at parity with ours | Refuted. |
| Lehuger & Henon-Just 2026 (2606.10611), Polygons Transformer + RL | Learned placement | Only 4-polygon instances, "slightly exceeds Sparrow"; clear gap at 8 polygons [A] | No: irrelevant at 100+ pieces. |

No 2025-2026 paper beating sparrow on standard strip-packing benchmarks was found [A]; I may have missed some.

### 2.7 Items from the question list for which I found nothing usable
- Continuous-rotation NLP with phi-functions, and a hole-filling heuristic (TOPOS, Dowsland jostle, Gomes-Oliveira GLSHA/SAHA, "inaccessible void"): I have no verified numbers. Recalled from memory, jostle gains were a few percent over single-pass bottom-left in older constructive pipelines [M], which is not a meaningful comparison for an overlap-minimization solver.
- Cut-order planning and size-mix markers: I found no technical publication with block composition rules from commercial markers. The Fraunhofer AutoNester-T page is a toolkit page and gives no benchmark numbers [A].
- Theory/bounds: no empirical law relating hull ratio to best density was found. My recollection is that benchmarks with low hull ratio (SWIM, SHAPES0) have low best densities [M]. Verification would be needed before using it.

## 3. Ranked top 5 experiments

Use the same 6 instances for all five: 2 weak, 2 medium, 2 good. Baseline: the default pipeline at the same total compute. Report the sum of block widths (or sheet length) per instance and the mean ratio.

1. **Seed diversification into the DP (2.1)**
   - Run: 6 seeds per block type at the same wall time (split the budget 6 ways, then also at 6x budget).
   - GO: mean ratio of composed length <= 0.995 at equal total compute on at least 4/6, and no instance worse than 1.003.
   - KILL: mean ratio >= 0.999 at equal compute.
2. **Multiset covering composition (2.2)**
   - Run: on the 2 weak and 1 medium instance, generate blocks with k = 2, 3 kits plus up to 3 surplus small pieces; solve the covering DP.
   - GO: >= 1 % shorter on the 2 weak instances and no loss on the others.
   - KILL: < 0.3 % on the weak instances.
3. **Whole-sheet seam re-compression (2.3)**
   - Run: after LP compaction, 60-120 s sparrow compression of each 2-block window with all pieces free, seed = DP result.
   - GO: >= 0.7 % extra on at least 4/6 beyond LP compaction.
   - KILL: < 0.2 % or the pass loses feasibility on more than one instance.
4. **Critical-angle set plus rotation polish (2.4)**
   - Run: per-type angles from hull-edge alignment (up to 8 angles), compare with the plain 8-orientation grid, then add a +/- 2 degree joint polish on the final layout.
   - GO: >= 0.5 % narrower than the 8-grid on at least 4/6.
   - KILL: within +/- 0.2 %.
5. **Secondary void objective (2.5)**
   - Run: tie-break on equal-width feasible solutions by raster unusable-void area in the exploration phase.
   - GO: >= 0.5 % at equal time on at least 4/6.
   - KILL: ratio >= 0.998.

Expected combined value if 1, 3, 4 each work: roughly 1.5-2.5 % narrower blocks [E], i.e. about 0.83 to 0.845-0.85 average. This does not reach 0.90 on the average.

## 4. What I could not verify
- All numbers attributed to [M] and [A] above. In particular I could not read arXiv 2503.21009, arXiv 1707.07177 or any other PDF.
- Any commercial-software efficiency by run time (1 min vs 10 min vs 1 h). No source found.
- The remaining 12.5k characters of the sparrow paper, which may contain the time-sensitivity figure.
- Whether sparrow's repository contains per-minute data for GARDEYN instances (the paper says these results are in the repository only).

## Sources
- https://arxiv.org/html/2509.13329v3 (sparrow, read [P])
- https://arxiv.org/abs/2503.21009 (parallel branch-and-bound-and-prune, abstract [A])
- https://arxiv.org/abs/2606.10611 (geometry-aware RL for nesting, abstract [A])
- https://ideas.repec.org/a/eee/ejores/v231y2013i3p757-769.html (Elkeran 2013 listing [A])
- https://www.keisu.t.u-tokyo.ac.jp/data/2008/METR08-22.pdf (Umetani et al. 2008 [A])
- https://arxiv.org/pdf/2104.04525.pdf (coordinate descent on rasterized shapes [A], not read)
- https://ifactoryapp.com/industries/textile-manufacturing/ai-nesting-software-pattern-layout-fabric-savings (vendor marketing, unreliable)
