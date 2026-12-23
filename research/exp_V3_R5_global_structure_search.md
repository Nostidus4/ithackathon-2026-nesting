# exp_V3_R5: Global structure-search architectures independent of sparrow/GLS (2026-12-23)

Scope: literature and reasoning only. No solver runs, no builds. Web queries used generic technical terms only.
Labels: **VERIFIED** = I opened the page and read the relevant part. **SNIPPET** = search-result text or abstract only. **[H]** = my inference, not a published number. **NOT FOUND** = searched, nothing usable (this does not prove absence).
The earlier reports are written in Vietnamese. I use their conclusions and cite them as R1, R3, R4, D4, D11, 25, 27.

## 0. Bottom line

1. **No published method that is independent of GLS beats GLS-class solvers on irregular strip packing.** The best published non-GLS or hybrid methods I could verify are 1 to 6 % worse than GLS-class results, with the same or larger time budgets. I found no 2024-2026 paper reporting a density above sparrow on the standard strip benchmarks. This repeats R1 and R4, and I confirm it with some new evidence (section 2f, Cherri et al.).
2. The only credible route to different structures is **recombination or large-neighbourhood moves on top of GLS**, not a replacement for GLS. The same holds for exact methods: they only work as a window re-optimiser.
3. Physics-style methods (growth, shape continuation, adaptive shrinking cell) are proven on **periodic cells with 1 to a few particles**, or small finite containers. I found no evidence they work for a heterogeneous 10-30-shape kit on a finite strip.
4. Honest probability that any one of these beats the current engine by at least 2 % in block width, with equal CPU, is low: **about 8 % for the best candidate, about 3-4 % for the others** (section 4).

### What is new relative to the earlier reports

* R1 covered solver implementations and benchmark tables. R4 covered sliver-void methods. D4 and D11 covered the 0.90 evidence and big-piece/hole matching. R3 covered flat-minima and jamming physics. 25 and 27 covered seed structure and the portfolio. **New here:**
  * A per-architecture assessment of (a) population crossover, (b) contact-graph search, (c) growth/LS/shape-continuation physics, (d) NLP/differentiable, (e) learned, (f) MIP/matheuristic, (g) raster/beam/skyline.
  * Cherri et al. 2016 numbers for a matheuristic against GLS (section 2f).
  * The 2026 "Soft-to-Rigid" shape-continuation result (section 2c).
  * Concrete one-day experiments for each, using assets that already exist in the repo (block libraries, seeds, LP compaction, separator).
* The portfolio finding in 27 (two seeds of one strategy beat mixing strategies) is the key prior for (a): crossover is the only way to **combine** what two runs found, instead of picking one. No earlier report proposed it.

## 1. Why GLS may be stuck, and what a replacement would have to show

The diagnosis in the brief is that every variant converges to the same quality, with about 17 % void in channels under 40 mm. That fits two readings:

* **A. The optimum for these shapes in a 1500 mm strip is near 0.85-0.86 and disordered, and GLS is within 1-3 %.** R3 and D11 [H] argue this: D11 estimates the hull-efficiency-equivalent of the best published density as about 0.86 for these shapes. If A is true, no architecture reaches 0.90.
* **B. There are structures (neighbour relations or piece groupings) that single-piece moves cannot reach.** This is the only reading under which a new architecture helps, and it is what the sparrow authors claim for homogeneous instances (section 12 of their paper, quoted in R1 and D11: they say sparrow lacks a mechanism to repeat groups, and they are "confident vastly superior solutions are attainable"). No numbers came with that claim.

Each candidate below should be judged on whether it can reach a B-type structure that GLS with another seed cannot.

## 2. Architectures

### (a) Population / memetic / evolutionary structure search with sub-layout crossover

* **Mechanism.** Keep a population of converged layouts of the same block (for example 8 to 16 sparrow runs at different seeds). A crossover takes the left part of layout A cut at a sweep line x, and the pieces of layout B to the right of the cut. It reconciles piece counts (each part must appear exactly once) and repairs the overlap seam with a separator or a short compression. Mutation can be the group moves already available. Selection keeps the narrower layout. This is the recombination of "building blocks", which neither restarts nor best-of-N seeds do.
* **Published evidence.**
  * Rectangles: Salto reports that a problem-specific recombination (best inherited levels) beat generic crossovers on all instances (SNIPPET, https://sedici.unlp.edu.ar/bitstream/handle/10915/22622/Documento_completo.pdf?sequence=1). That is rectangles only.
  * Irregular: GA/tabu hybrids (Ekkachai and Nilagupta) and GA over piece order exist (SNIPPET, https://li01.tci-thaijo.org/index.php/anres/article/download/242899/165741). They operate on the **order** of a constructive decoder, and I found no density numbers.
  * Order-based GA with NFP placement is the SVGnest family. R1 records SVGnest at 72.75 % against 77.04 % for GFPack++ on a garment set.
  * I found **NOT FOUND** for any paper that crosses over **geometric sub-layouts** of overlap-minimisation solutions for irregular strip packing. That means no evidence for or against it.
* **Densities, free vs restricted rotation, scale.** Not available for geometric crossover. For decoder-GA see R1. All benchmark GA numbers are 0/180 or 90-degree steps and 25 to 99 pieces.
* **Code.** None for geometric crossover. SVGnest (JS) is order-GA only.
* **Why it may reach different structures.** Two seeds of the same block often differ in the arrangement of the large pieces. A crossover can keep the best left half and the best right half. Best-of-N already gives about 0.28 to 0.35 points of util (P0 numbers, 100 s runs), so recombination has to beat that by a wide margin. Reasons for doubt: the "same quality region" finding suggests halves are equally tight, and splicing makes a seam whose repair may cost more than it saves. The earlier D19 seam-recompress work on the DP seams is related (I did not re-read it).
* **Prototype effort in Rust.** Low to medium, 1.5 to 3 days. All parts exist: warm start from a layout, separator, compression. New code: sweep-line cut, piece-set reconciliation (exact multiset by type), a population loop.
* **Cheapest experiment (at most 1 day, 8 threads, 300 s).** Take 8 weak files (as in D16). For k=3 blocks, use the 8 existing seed layouts per file (or run 8 seeds x 40 s). Splice layouts pairwise at 3 cut positions. Repair with a 20 s compression each. Compare the best offspring width against (i) the best parent, and (ii) the same CPU spent continuing the best parent. **Kill if** the median ratio of best child to best parent is above 0.995, or if the 8-thread budget for children does not beat best-of-N with the same CPU.

### (b) Contact-graph / neighbour-relation optimisation

* **Mechanism.** Treat the packing as a discrete structure: for each piece, who it touches and with which edge/vertex pairs. Search or mutate this graph (for example flip one contact, swap two neighbours), then realise the geometry with an LP or NLP that satisfies the contact constraints and minimises length. Rigidity theory supplies the compression step: given a contact graph, LP tells whether a packing is jammed and finds unjamming motions.
* **Published evidence.**
  * LP jamming test for hard spheres with hard walls (Donev, Torquato, Stillinger, Connelly), https://arxiv.org/pdf/cond-mat/0208502 (SNIPPET). The abstract notes that it assumes the contact graph is known.
  * Nonsmooth program for jamming of disks/spheres: examples have **5 to 8 disks** (VERIFIED abstract, https://arxiv.org/abs/1209.4053).
  * I found **NOT FOUND** for polygon packing with a contact-graph search followed by continuous realisation.
  * Li and Milenkovic 1995 LP compaction of pants markers: abstract only, "improved cloth utilization of human generated pants markers" (from R1/D11; no number). The repo already has LP compaction, so the realisation half exists.
* **Why it could differ from GLS.** GLS changes the graph only implicitly. An explicit graph move (for example "put piece p between q and r") changes a neighbour relation globally and is not reachable by small moves. But the number of possible graphs is enormous for 100+ pieces, and every move is a combinatorial change with a nonconvex feasibility check.
* **Effort.** High (5+ days) for a real search. Medium (2 days) for the cheap version below.
* **Cheapest experiment.** Do not search graphs. Extract the contact graph from the best layouts (pairs with gap under 1.5 mm), and measure the **degrees of freedom**: how many pieces are rattlers or are not in the rigid backbone. Then, for the weak files, run the existing LP compaction on a **perturbed** version: remove one contact (shift one piece and its neighbour by under 10 mm into the void) and re-compact. 200 trials per layout on 8 threads. **Kill if** no trial gives a width reduction above 0.3 %. This tests whether local contact flips are productive; it does not test a full search.

### (c) Physics: event-driven growth (Lubachevsky-Stillinger), simulated compression, shape growth

* **Mechanism.** Particles move (event-driven MD or MC) while they grow, or the container is compressed, until jamming. Variants: the adaptive shrinking cell (ASC) of Torquato-Jiao used for periodic cells; floppy-box MC; growth from an inscribed disk to the final shape ("hardening", see below). These generate packings by pressure and thermal moves, a different dynamic from penalty-driven GLS.
* **Published evidence.**
  * Atkinson, Jiao, Torquato (PRE 2012) use a stochastic ASC search to find dense **periodic** packings of convex and concave polygons. The overlap test supports concave polygons. For centrally symmetric particles the densest are Bravais lattices; for particles without central symmetry the densest are double-lattice or periodic with a basis of 2 or more (VERIFIED, read from the PDF, https://arxiv.org/pdf/1405.0245). The scale is a unit cell with a few particles, in an infinite plane, not a finite strip. This supports the D4 idea of 180-degree-rotated pairs (already tested in the repo).
  * de Graaf, van Roij, Dijkstra (PRL 2011): floppy-box MC finds close-packed structures for 17 irregular shapes (SNIPPET, https://web.science.uu.nl/scm/Articles/2011/deGraaf_PhysRevLett_2011.pdf). Periodic again.
  * Nakajima, "Soft-to-Rigid" (arXiv 2610.14463, Oct 2026, VERIFIED abstract): hardening (growth from inscribed disk) against rigid starts, 188 instances of congruent **convex** shapes in finite containers, 32 runs per method. Result: rigid starts most often reach the lowest size, so hardening is not a better default. It does find different packings (it reached best-known n=17 and 26 squares-in-square with ten times the budget). Not tested on non-convex shapes. The author says it is worth running alongside rigid starts and has **not** shown that splitting a fixed budget helps. This matches our portfolio result.
  * LS algorithm for non-convex polygons: **NOT FOUND**. Event-driven MD exists for spheres, ellipsoids, superellipsoids (Donev thesis, SNIPPET, https://math.nyu.edu/inmemoriam/donev/Thesis.pdf). Non-convex polygon compaction as motion planning is PSPACE-hard (Li, Harvard dissertation 1994, SNIPPET).
  * R3 already concluded that jamming physics shows the best 2D states for a polydisperse mix are not obviously ordered, and that landscape ideas give about 1 to 1.5 %.
* **Scale and code.** Congruent shapes, up to a few dozen particles in finite containers. A heterogeneous kit with 10-30 shape types, hundreds of pieces and a 1 mm gap has no published precedent that I found. No open-source code for non-convex polygons found (hard-particle MC packages exist for convex shapes; not verified here).
* **Why it could differ.** Different move sets: collective compression pressure and thermal swaps move many pieces at once, which single-piece GLS does not. But polygons with narrow concavities jam very fast in MC, so mixing is poor [H].
* **Effort.** Medium for a hacky version (2 to 4 days): hard-polygon MC with the existing collision engine, a pressure move on the strip length, then hand to the separator. The hard part is mixing, not code.
* **Cheapest experiment.** NPT-style hard-polygon Monte Carlo on a k=2 block with the existing exact collision checks: random translation/rotation moves of single pieces, plus a compression move on strip length only when valid, 300 s on one thread per seed, 8 seeds. Compare final width against the 300 s sparrow block on the same files. **Kill if** the median width ratio is above 1.03 (it will probably be much worse as a standalone). Then a second stage is needed to judge whether the MC layouts are **different**: feed them to sparrow compression for 60 s and compare with sparrow seeds. If the final ratio is below 0.99 on at least 3 of 8 files, keep it.

### (d) Continuous formulations: phi-functions, NLP, differentiable, GPU

* **Mechanism.** Express non-overlap as smooth constraints (phi- or quasi-phi-functions, or separation lines with free rotation) and solve with an NLP solver (IPOPT and the like), or minimise a penalty with gradients on GPU.
* **Published evidence.**
  * Separation lines with free rotation, IPOPT (arXiv 1707.07177). The abstract gives no numbers and no instance sizes (VERIFIED abstract).
  * Quasi-phi-functions (Stoyan, Romanova et al.): demonstrated for ellipses, 3D objects, concave polyhedra (SNIPPET: https://econpapers.repec.org/RePEc:spr:spochp:978-3-319-18899-7_13, https://eprints.whiterose.ac.uk/139289/1/EJOR-concave%20polytopes%20final.pdf). I found no strip-benchmark density at hundreds of pieces.
  * R1 records Leung et al. 2012 (a NLP-class method) at TROUSERS 88.29 against sparrow 91.73.
  * Differentiable/GPU: closest hits are 3D (arXiv 2606.16333, SNIPPET) and learned gradient fields (GFPack, GFPack++). **NOT FOUND**: a GPU differentiable 2D irregular strip method with benchmark densities.
* **Why it could differ.** Gradient methods optimise all pieces jointly with exact rotation derivatives. But the penalty landscape is the same family as GLS (overlap measure + weights). It is the same paradigm with a different optimiser, so I expect the same basins [H].
* **Effort.** High. Not worth it: the repo already has an exact separator with analytical depth.
* **Cheapest experiment.** None that is cheap and informative. Skip.

### (e) Learned methods (RL, diffusion, GNN)

* **Evidence (all verified from R1, plus new snippets).**
  * GFPack++ (arXiv 2406.07579, ICCV 2025): garment set density 77.04 % vs SVGnest 72.75, NFP 65.49, XAtlas 69.53 (R1, VERIFIED v1); 5-200 pieces; 10-65 s per run on 4 x RTX 4090; code not released in v1. The ICCV page returned 403 now, so I could not re-check the final version.
  * PoT/CORL (arXiv 2606.10611): 4 to 8 pieces; slightly above sparrow at 4 pieces, large gap at 8 (R1, abstract). Alphaxiv snippet confirms it treats free continuous rotation and uses a vector-geometry transformer (SNIPPET).
  * "Nest Smarter, Not Harder" (J. Intell. Manuf. 2025, SNIPPET, https://link.springer.com/article/10.1007/s10845-025-02620-6): vision-based RL with rotation selection. I found no ESICUP density numbers.
  * GeoNest (arXiv 2609.38863): learned neighbourhood selection, but for knapsack in a **circular** container. I could not extract the text (PDF binary), so no numbers.
* **Verdict.** No learned method reaches the density of the current engine at any scale; none is evaluated at hundreds of pieces with 1 mm gaps. Probability of use: about 0. Learning is only plausible as a neighbourhood selector inside LNS, as GeoNest suggests, but nothing verified at our scale.
* **Cheapest experiment.** None. Not recommended.

### (f) Exact, MIP, and matheuristic decompositions

* **Mechanism.** Dotted-board model (Toledo et al. 2013): binary variable per (grid point, piece type); solved by MIP. Sub-regions can be re-optimised by relax-and-fix or by freeing a window while the rest is fixed. Compaction LP (Gomes-Oliveira 2006) removes grid slack afterwards.
* **Published evidence (VERIFIED, the one new number set in this report).** Cherri, Carravilla, Toledo (Pesquisa Operacional 36(3), 2016; https://scielo.br/j/pope/a/DXgtyMFKv4KHqcQVw93W8LD/?lang=en): three-phase matheuristic (relax-and-fix with DBM, VND with DBM, LP compaction). Rotations 0/180 or 90-degree steps, instances with 12 to 64 pieces, run times 517 to 2622 s. The paper states it is about **6.3 % worse on average** (board length) than Leung 2012 and Elkeran 2013, which are in turn worse than sparrow. Examples: TROUSERS 286.0 vs 244.67 (Elkeran), MAO 1927.2 vs 1796.86, ALBANO 10608.0 vs 9959.24. Against the GLS of Umetani et al., TROUSERS 245.3 vs 286.0. Compaction added 9.7 % on average over the improvement phase, so the grid solution is loose before compaction.
  * DBM alone: 34 of 45 instances solved to optimality with 16 to 56 pieces (SNIPPET, https://econpapers.repec.org/RePEc:eee:proeco:v:145:y:2013:i:2:p:478-487). Binary variables grow with the square of grid resolution and with board size.
  * Parallel branch-and-bound-and-prune with discrete rotations: solved 17 open instances (abstract only, arXiv 2503.21009; small instances).
* **Why it could differ.** An exact window solver sees all placements of a small cluster of 4 to 8 pieces at once, including swaps and rotations on a fine grid. GLS reaches the same cluster through single moves. But slivers under 40 mm need a grid of about 1 to 2 mm in a 6000 x 1500 mm strip, which means millions of dots; a window of 150 x 150 mm has about 10^4 dots per piece type at 1.5 mm, so a window with 3 to 5 piece types is feasible. Discrete rotations only [H].
* **Effort.** High (4+ days) because it needs a MIP/CP solver and polygon-to-grid discretisation. Not in Rust natively; HiGHS or CBC bindings would be needed.
* **Cheapest experiment.** Cut the MIP idea down to a **window exact repack by LNS inside the existing engine**: pick a window with 4 to 6 neighbouring pieces, free them, and run sparrow separator with 200 random restarts of just those pieces (this is a heuristic proxy for an exact solver). Measure how often the window gets a smaller bounding envelope or frees a channel. If random restarts of windows never improve (0 of 200 per layout on 8 files), an exact solver on the same window is unlikely to either, because the restarts sample the same space. **Kill on 0 improvements.**

### (g) Other credible families

1. **Raster penetration map (Sato et al. 2019, ROMA).** Full search over a grid of translations for one piece. R1 gives: ROMA below sparrow on all verified rows. D17 in the repo already tried void/contact-guided sampling and 25 plans a raster-sweep variant (experiment B in file 25, raster 5 mm, not yet run as far as I know). Estimated probability of at least 2 %: about 3 %.
2. **Beam / tree search over placement order.** Bennell-Song beam search over order with an NFP decoder (J. Heuristics 2010, SNIPPET, no numbers); PackingSolver tree search was tried by the team and lost (R1, 25). Ordering-based decoders cannot make a different structure than the decoder (BLF, which is much worse than GLS: 77.2 % vs sparrow, R1).
3. **Skyline / monotone chain for polygons.** NOT FOUND for non-convex polygons with free rotation. Skyline is for rectangles; for polygons the equivalent is BLF with NFP. Skip.
4. **ALNS destroy/repair for nesting.** The u-nesting-d2 Rust crate has ALNS with random, worst-placed, related, Shaw removal and greedy/regret repair (SNIPPET, https://docs.rs/u-nesting-d2/0.3.2/src/u_nesting_d2/alns_nesting.rs.html). It is a code library with no benchmark numbers that I verified. The destroy/repair idea is the same as the group-replacement in 25 and is the natural LNS wrapper for (a) and (f).
5. **Per-instance geometric upper bound (the brief's fourth item).** I did not find a published bound for this problem that is tighter than area/hull arguments. D11 gives the only usable calibration: hull-efficiency of the best published runs applied to your shapes gives about 0.86 [H]. Atkinson et al. say for non-centrally symmetric shapes the densest **infinite** packings are double-lattice or higher basis, meaning an infinite-plane periodic bound could be computed per shape by ASC-style search. For a finite strip 1500 mm high, boundary loss makes it only an optimistic bound. A per-shape periodic upper bound would not be a bound on the multi-shape kit. I propose it only as an optional calibration, not an architecture.

## 3. Summary table

| Family | Best verified result vs GLS | Scale verified | Open code | Reaches new structures? | Effort (Rust) | P(at least 2 % width) |
|---|---|---|---|---|---|---|
| (a) crossover of sub-layouts | no published geometric version | none | none | yes, the only mechanism that combines two runs | 1.5-3 d | about 8 % |
| (b) contact-graph | none for polygons; disks 5-8 only | 5-8 disks | none | in principle yes | 2 d (cheap) to 5+ d | about 3 % |
| (c) physics / growth / MC | congruent convex shapes, not better than rigid starts | up to dozens, convex | none for non-convex | yes but mixing poor | 2-4 d | about 3 % |
| (d) phi-function / NLP / GPU | Leung NLP 88.29 vs 91.73 TROUSERS | few to tens | none usable | same basins as GLS [H] | high | about 1 % |
| (e) learned | 77.04 % (GFPack++), PoT 4-8 pieces | up to 200 (GFPack++) | none released | no | high | below 1 % |
| (f) MIP matheuristic | 6.3 % worse than GLS-class (Cherri 2016) | 12-64 pieces | none | on windows only | 4+ d | about 3 % as a window repack |
| (g) raster map / beam / skyline | below sparrow | 8-99 pieces | none | partly | 3+ d | about 3 % |

## 4. Ranked shortlist (probabilities are my estimates [H], not published numbers)

1. **Cut-and-splice crossover of converged block layouts with sparrow repair (a). P(at least 2 % narrower blocks at equal CPU) about 8 %.**
   Reason: it is the only architecture whose mechanism is not available to GLS with another seed. It builds on 27's finding that mixing strategies loses and best-of-N gains about 0.3 points; recombination is the missing third option. Caveat: it still uses GLS as repair, so it is "independent" only at the global level.
   Cheapest test: section 2a (8 weak files, k=3, 8 parents, 3 cuts, 20 s repair each; kill if best-child/best-parent median is above 0.995 or if it loses to equal-CPU best-of-N).
2. **Hard-polygon Monte Carlo compression as a basin generator followed by sparrow compression (c). P about 4 %.**
   Reason: a truly different dynamic (pressure, collective compression). The 2026 shape-continuation paper shows such methods find packings other methods miss but do not win on average, and the author has no evidence that sharing a budget helps. Test: section 2c, two stages. Kill if fewer than 3 of 8 files improve after sparrow finishing.
3. **Window repack / contact flip LNS as a gate for exact methods (b+f proxy). P about 3 %.**
   Reason: a cheap proxy decides whether any exact window solver is worth building. The Cherri result shows standalone matheuristics lose 6 %, so only the window role is plausible. Test: contact-flip plus LP re-compaction (2b) and 200 random window restarts (2f). Kill on zero improvements.

Plainly: the literature suggests none of these will deliver the missing 6 points. A 2 % gain in block width is roughly +1.5 to 2 points of util at best (block width to util is close to 1 : 1 on the strip), which still leaves a gap of about 4 points to 0.90. Reading A in section 1 (a near-0.86 ceiling for these shapes at 1500 mm) is consistent with all of R1, R3, D4, D11 and this report, and I found nothing that rules it out.

## 5. What I could not verify

* ICCV 2025 final GFPack++ numbers (403); I rely on v1 numbers from R1.
* The Springer paper on hard-particle MC (redirect) and the GeoNest PDF text (binary only), so no numbers for GeoNest.
* Any density number for quasi-phi-function nesting at 100+ pieces, any geometric-crossover GA result, any non-convex polygon event-driven MD, any GPU differentiable 2D strip packer. All are NOT FOUND (limited search; absence is not proof).
* Cherri et al. instance sizes are 12 to 64 pieces with 0/180 or 90-degree rotation; nothing at 300-900 pieces with free rotation exists in the sources I could read.
* The proposed probabilities are judgement, not measurements.

## 6. Sources

* Cherri, Carravilla, Toledo 2016 (VERIFIED, page read): https://scielo.br/j/pope/a/DXgtyMFKv4KHqcQVw93W8LD/?lang=en
* Toledo et al. 2013, dotted-board model (SNIPPET): https://econpapers.repec.org/RePEc:eee:proeco:v:145:y:2013:i:2:p:478-487 ; https://repositorio.inesctec.pt/items/75f4ad7f-a16b-4398-9669-e4fef4230ccc/full (fetch timed out)
* Atkinson, Jiao, Torquato 2012 (VERIFIED, PDF read): https://arxiv.org/pdf/1405.0245
* de Graaf et al. 2011 (SNIPPET): https://web.science.uu.nl/scm/Articles/2011/deGraaf_PhysRevLett_2011.pdf
* Nakajima, Soft-to-Rigid, 2026 (VERIFIED abstract): https://arxiv.org/abs/2610.14463
* Donev thesis (SNIPPET): https://math.nyu.edu/inmemoriam/donev/Thesis.pdf
* Donev et al., LP jamming test (SNIPPET): https://arxiv.org/pdf/cond-mat/0208502 ; nonsmooth jamming program (VERIFIED abstract): https://arxiv.org/abs/1209.4053
* Separation lines, free rotation, IPOPT (VERIFIED abstract): https://arxiv.org/abs/1707.07177
* Quasi-phi-functions (SNIPPET): https://econpapers.repec.org/RePEc:spr:spochp:978-3-319-18899-7_13 ; https://eprints.whiterose.ac.uk/139289/1/EJOR-concave%20polytopes%20final.pdf
* GFPack++ (v1, from R1): https://arxiv.org/html/2406.07579v1 ; PoT: https://arxiv.org/abs/2606.10611 ; GeoNest: https://arxiv.org/pdf/2609.38863 (title and metadata only)
* Branch-and-bound-and-prune, discrete rotations (abstract): https://arxiv.org/abs/2503.21009v2
* Sparrow: https://arxiv.org/abs/2509.13329 (v3 html: https://arxiv.org/html/2509.13329v3)
* Salto BIL recombination (SNIPPET): https://sedici.unlp.edu.ar/bitstream/handle/10915/22622/Documento_completo.pdf?sequence=1
* u-nesting-d2 ALNS crate (SNIPPET, code library): https://docs.rs/u-nesting-d2/0.3.2/src/u_nesting_d2/alns_nesting.rs.html
