# exp_V4 - Literature review: methods that reduce interior void beyond a GLS strip packer (2026-12-23)

Scope: web reading and local notes only. No solver run, no git. Generic search terms only.
Labels: VERIFIED = page or PDF opened and the number read this session. SNIPPET = search-result summary only (unverified). [OWN] = my arithmetic or inference, not a published fact. The web tooling was weak (many PDFs came back as compressed streams or 403/timeouts); every such gap is stated. The honest headline is a negative one, see section 0.

## 0. What the earlier notes already concluded (10 lines)

I read the headers and conclusion sections of D4, D11, R1, R2, R3, R4, R5, R7, 29, 28 (not every body paragraph).
1. D4/D11: no source gives density > 0.88-0.90 for concave garment shapes with free rotation and 1 mm gap; best published TROUSERS is sparrow 91.73 % but with 0/180 only, no gap, 48-99 pieces and (internal figure) piece/hull 0.943 vs our 0.885; hull-normalised that maps to about 0.86 [D11, own arithmetic].
2. D4/D11: the sparrow authors say sparrow lacks a mechanism to repeat clustered groups on homogeneous instances and expect "vastly superior" solutions; no numbers.
3. R1: no published method beats sparrow in compression; no open code for GCS/ROMA/FITS etc.
4. R2: nothing public on AccuNest/Optitex/Assyst internals; patents describe template copy, tier clusters, large-first-then-trim (Milenkovic tilt <= 3 deg).
5. R3: flat-minima/jamming analogies do not transfer; our true optimum in a 1500 strip may be about 0.85-0.86.
6. R4: sliver-void methods have no quantified gain in sources read; sparrow Table 2 calibration.
7. R5: no non-GLS architecture beats GLS; only recombination or window re-optimisation on top; about 8 % chance for the best.
8. R7: marker efficiency saturates at 2-3 garments per marker (80.4 % at 1, 87.1 % at 2, 87.1-87.9 % at 3-5); integer rounding costs about U/(2k).
9. 29/M2: failure-learning, unblocking, discrete neighbourhoods: no gain; D29 double lattice wins 360 mm of body but pays 372 mm seam.
10. 28: loss ledger (gap band 1.35 floor, tail 0.4, medium voids 9.8 pp biggest).

NEW in this note: (a) published evidence on learned/RL nesting at scale (negative); (b) what is and is not known about double-lattice/periodic packing for concave shapes; (c) periodic-boundary (wrap-around) cell as a way to remove seams; (d) what the literature says about kit-wise vs pooled; (e) a no-solver check using the public fashion instances.

## 0.1 Bottom line

- I found NO published, quantified evidence of any generic method that reduces interior void beyond sparrow-class GLS on garment-like free-rotation instances. Two-phase/hole-filling, pair clustering, lattice nesting, and RL all have either qualitative claims only, or numbers that are worse than sparrow.
- Mean 0.89-0.90 for kits with free rotation and 1 mm gap is above anything published for garment instances once the easier conditions of the benchmarks are accounted for. See section 1. A competitor reaching 0.89 therefore most likely differs in metric/definition or instance structure (section 6).
- Realistic remaining gains I can defend: about 1-2 pp each for the top two directions in section 5, additive at best to about 2-3 pp. That does not close 5 pp.

## 1. Q1 - Published densities, free rotation, industry

| Fact | Number | Source / status |
|---|---|---|
| sparrow ESICUP, 20 min, 3 threads, 100 runs, E(rho) | TROUSERS 91.73 (best 92.62), MARQUES 90.93, SHIRTS 89.66 (best 90.92), DAGLI 89.26, ALBANO 89.47, MAO 86.14, SWIM 78.26 | R4 table from arXiv 2509.13329v3 (R4 read it; I re-confirmed the paper exists at https://arxiv.org/html/2509.13329v3). Those instances are 0/180 (or 90-degree) only, per R1 reading of Umetani-Murakami. No gap enforced (my reading of R4/D4; sparrow notes min separation is supported natively). |
| sparrow's own new set GARDEYN0-3 | Fashion-industry shapes from a CAD vendor's clients, "two variants for each instance, one with 90-degree rotations and one with continuous rotation" | VERIFIED text, https://arxiv.org/html/2509.13329v3 . The paper text gives NO density numbers for these and no rotation-effect numbers. The per-instance results live in the repo: https://github.com/JeroenGar/sparrow/tree/main/data/experiments (folder `gardeyn_results`, contents not read). |
| Effect of free rotation vs 0/180 on garments | No number found | Searched twice. One paper-level statement: sparrow says continuous rotation and reflection "are seldom considered in academic publications" (VERIFIED, same URL). Southampton/other papers say garment industry restricts rotation to 0/180 (SNIPPET). I could not find any controlled free-vs-0/180 density number. |
| Tilt in commercial CAD | CLO exposes a "rotation tolerance" of a few degrees off grain; default none | SNIPPET, https://support.clo3d.com/hc/en-us/articles/115000565568 |
| Vendor claim "up to 2.5 % better than the previous nester" | one vendor | SNIPPET, vendor marketing, unverified; not isolated to rotation. |
| Vendor efficiency ranges | CAD 81-85 %, "AI" 89-94 % for trousers; industry average 78-85 % | VENDOR marketing, https://ifactoryapp.com/industries/textile-manufacturing/ai-pattern-cutting-fabric-waste-reduction (SNIPPET) and D4. Not a primary source. |
| Efficiency vs garments per marker | 80.39 % (1), 87.14 % (2), 87.1-87.9 % (3-5), 1.5 m width | R7 (2026 journal study; not re-opened here, unverified by me). |
| Size-mix effect | Variable width + variable size ratio beat the factory's standard plan on one style (no numbers seen) | SNIPPET, Tekstilna industrija 2024, https://doaj.org/article/22999af82e0045ffae58c104490b1c55 |

Is 0.89-0.90 consistent with published density for kits with many small parts? The argument "small parts raise density" is true for the loss they fill, and the ESICUP garment sets (TROUSERS 48 pieces, SHIRTS 99 pieces) already contain small parts. Reasons ours may still be lower [OWN, partly from the ledger]: (i) the 1 mm gap band alone is 1.35 pp, and the ESICUP benchmarks have none; (ii) integer kits: 0.4 pp average, up to 1.3 pp on weak sets; (iii) piece/hull ratio of our shapes (0.885 reported internally) is lower than TROUSERS (0.943 internal figure) so concave interlocking is harder; (iv) the 1500 mm height gives only about 3-5 large pieces across, so walls (two long edges that cannot interlock) are a larger share than in a long benchmark strip; (v) free rotation search space is larger and GLS has less time per piece for 150-1000 pieces. Taking (i)+(ii) as roughly 1.8 pp, a benchmark-comparable density for our instances is about 0.86 here after adding back, i.e. "ESICUP-equivalent" about 0.86-0.87 mean, which matches D11's 0.86. So 0.89 is about 2-3 pp above even the benchmark-equivalent number. This is an inference, not a measurement.

## 2. Q2 - Interior-void methods

| Method | Mechanism | Published gain over a strong baseline | Code | Verdict for us |
|---|---|---|---|---|
| Two-phase: large pieces first, then small into holes (Rocha et al. 2015, nesting with continuous rotations) | compact large pieces, then assign small ones to the holes, compact all | "better results than the normal compaction approach but a significant increase in computational cost" - qualitative only. SNIPPET from https://repositorio.inesctec.pt/handle/123456789/6810 (page timed out when fetched; abstract-level only). The baseline is plain compaction, not GLS. | not found | No quantified gain vs GLS. D11 already measured large-first + insert as negative. Skip. |
| Hole filling in multi-bin irregular packing with free rotation (Southampton, IJPE) | fills voids of earlier bins | no numbers seen. SNIPPET https://eprints.soton.ac.uk/414392/1/Accepted_article_IJPE.pdf | no | Not comparable (constructive, bins). |
| Pair clustering into near-rectangles (EJOR Southampton; Elkeran 2013 GCS clusters pairs; ship-part pairing 2024) | enclose pairs by rectangle, pack rectangles | The Southampton authors say the rectangle enclosure "adds a restriction... likely to create patterns with more waste than necessary" (SNIPPET, https://eprints.soton.ac.uk/352253/1/Irreg_guillotine_EJOR_revision2.pdf). GCS TROUSERS 89.02 vs sparrow 91.73 (R4/VERIFIED table), so cluster-then-NFP is -2.7 pp behind sparrow. | none open | Negative for us; consistent with our measured "pairing gives nothing". |
| Lattice / periodic packing of identical shapes (Costa-Gomes-Oliveira, EJOR 192, 2009) | three heuristics place congruent copies as a lattice on a sheet | Abstract only: "compared with published results"; no densities read (full text restricted). https://repositorio-aberto.up.pt/handle/10216/91984 | not found | Single-shape, many copies; it is the right literature for our block-tiling, but gives no gain vs GLS and nothing for 10-60 piece kits. |
| Double lattice | Kuperberg-Kuperberg 1990: the densest double-lattice packing of a convex polygon is computable in linear time and is locally optimal (Kallus-Kusner) | Convex only: regular pentagon 0.9213, heptagon 0.8926. VERIFIED from the arXiv text, https://arxiv.org/pdf/1509.02241 . | no | Theory for convex. Not a garment density. |
| Dense packing of concave particles (Atkinson-Jiao-Torquato 2014) | numerical search | "All densest packings found for fat crosses are lattice packings"; concave curved triangles all double-lattice (VERIFIED, https://arxiv.org/html/1405.0245 ); for crescents the best is a non-double-lattice, non-inversion-symmetric structure. No simple-lattice baseline numbers are given for the concave shapes. | n/a | Supports the idea that concave single shapes pack well in periodic structures (our double-lattice observation 0.85-0.88 is the same phenomenon) but gives no gain number vs a search packer and says nothing about finite strip walls. |
| Exact MIP / matheuristic compaction with exchange | window re-optimisation | R5: Cherri et al. 2016 is behind GLS; no other numbers. | no | Only a local repair tool. |
| Reinforcement learning (PoT, 2026, arXiv 2606.10611) | transformer policy places polygon + rotation | VERIFIED from the PDF text: mean occupancy 81.18 % vs sparrow 81.07 % on 4-polygon instances (+0.11 pp), and 81.79 % vs sparrow 85.19 % on 8-polygon instances (-3.40 pp). The sparrow baseline ran 1 hour on 364 CPUs. Free continuous rotation. | stated as open-source dataset | Negative at any scale beyond 4-8 pieces. Do not run. |
| Quantum/other 2024-2025 strip heuristics | hybrid | R5 and R4 conclude none beats sparrow; I found no 2025-26 paper reporting a density above sparrow on the standard benchmarks (search results returned only sparrow itself and the RL paper). | | |

Result: the only 2023-2026 solver paper I could verify that uses sparrow as a baseline loses to it at scale.

## 3. Q3 - Structure for many copies of the same kit

Theory (certain, elementary [OWN]): any periodic packing with fundamental cell C is also a packing with cell 2C, so a larger fundamental cell can never have lower optimal density in the infinite-plane limit. In practice our measurement that 3-4 kit blocks are not denser tells us the search, not the structure, saturates at the 1-2 kit scale (the supercell optimum is not found). It does not show the optimum is reached.

Type-pooled vs kit-wise: I found no published comparison for marker making. What exists is (a) practitioner statements that mixing sizes lifts efficiency because there are more shapes to interlock (SNIPPET, https://textilelearner.net/?p=860 and others), (b) the one 2024 study on variable ratio (no numbers read), and (c) the R7 saturation curve. None isolates "same piece type grouped" vs "kit grouped". The closest theory is the lattice packing literature above, which handles a single shape type; the standard treatment of boundaries between regions of different lattices is NOT discussed in any source I could read, so I cannot say how the literature handles seams. The sparrow authors' own remark is that exploiting repetition is promising on homogeneous instances (VERIFIED, https://arxiv.org/html/2509.13329v3), with no mechanism or number.

What to infer [OWN]: the seam cost scales with the number of interfaces between regions, while the interior gain scales with area. Our measured negative results (type columns, single-type strips) mean the interface cost per region exceeds the density gain at 1500 mm height. The way to avoid interfaces altogether is wrap-around periodicity (section 5, #1) or to design regions whose borders are straight lines parallel to the strip (so the neighbour region can interlock with a straight wall only), which is the situation we already measure as lossy. Hence I regard "pooled type regions" as low-prior unless the seam cost can be measured to be < the interior gain on the existing double-lattice data.

## 4. Is 0.89-0.90 reachable?

Not by any published generic method I could find, on these instance conditions (free rotation, 1 mm gap, 150-1000 pieces, 300 s). Best published garment densities are 89-92 % under easier conditions (0/180, zero gap, 50-100 pieces, 20 min x 3 threads x 100 runs), and the hull-normalised equivalent for our shapes is about 0.86 (D11). Consequences:
1. The competitor's 0.89 is plausibly on a different definition: gap handled differently (the 1.35 pp band is a pure definition item; if their gap is 0 or the area is computed on pieces inflated by half-gap, +1.35 pp is free), utilisation computed on the used strip length instead of the full sheet, a different instance set (e.g. their strong sets: our 5 strong sets already average 0.879), or the mean taken over a favourable subset. [OWN hypotheses, untested.]
2. Or instance-specific structure that a human/CAD template exploits (R2: template copy from a human-made marker).
3. Or per-instance best-of-many-runs rather than mean (sparrow's best-ever exceeds its mean by 0.9-1.2 pp on garment sets, R4).
These are checks that cost no solver time: recompute our utilisation under their likely definitions on saved layouts.

## 5. Ranking of candidate directions (max five)

Ranked by (published gain x applicability x implementability in about 2 days). Honest ceilings are mine.

1. Periodic (wrap-around) block cell: let items in the block builder cross the block's x ends with torus images in the overlap/collision model, so copies tile with no seam. Evidence: periodic-cell packing is the standard setting in lattice-packing literature (Costa 2009 for irregular on sheet, abstract-level; Atkinson 2014 and Kallus-Kusner for theory); no published gain figure vs GLS. Attacks: the share of medium+wide void NOT inside the block, 30 % of 11.6 pp [OWN arithmetic] which is about 3.5 pp including sheet edges, plus seam loss. Ceiling: 1-1.5 pp (only the block-end part; the 70 % interior void is not touched). Cheap falsifier without solver: on saved layouts, plot void area vs distance from the block's x-ends against block interior; if the end bands (say 0-60 mm) are not at least 2x the interior void density, the ceiling is under 0.5 pp. First experiment: the same statistic on the 10 weak sets, then a tiny prototype with wrap-around collision for a 1-kit block.
2. Periodic lattice of the large types plus a periodic interstitial fill: pack the small pieces into the identical lattice voids as a small separate periodic subproblem (a few pieces, solved to optimality or with repeated search), instead of re-inserting into the whole block. Evidence: our own double-lattice 0.85-0.88 vs 0.79-0.83 (large pieces only); Atkinson 2014 says concave single shapes pack best in (double) lattices. D29 shows re-insertion lost the gain, so the evidence for this direction is mixed. Attacks: medium/wide voids between large pieces (LL: 4.4 + 0.8 pp). Ceiling: 1-2 pp if the interstitial area is enough to hold the small-piece area. Falsifier: with shapely on the saved lattice, sum void area with inscribed-circle radius greater than the small pieces' typical min width vs total small-piece area; if hole area is under about 1.2x small-piece area, interstitial fill is infeasible. First experiment: that area test for the 3 sets where double lattice won on body length.
3. Calibration against public fashion instances (zero solver time): read `gardeyn_results` for GARDEYN0-3 (fashion, continuous vs 90-degree variants) in the sparrow repo, and compute density, piece count, hull ratio. This gives the only primary, published free-rotation vs 90-degree comparison I could find that is a garment dataset. It attacks nothing directly but tells whether 0.89-0.90 appears anywhere and what free rotation adds. Ceiling: 0 pp, but it tells whether to stop. Falsifier: if GARDEYN0-3 densities with continuous rotation are below 0.88, 0.89-0.90 mean is out of reach for generic methods.
4. Definition audit (section 4): 1.35 pp gap-band convention, used-length vs sheet, best-of-runs vs mean. Zero solver time. Ceiling: up to about 1.35 pp if the competitor's gap handling differs, that is a definition, not an improvement. First experiment: re-score the saved layouts under 3 definitions.
5. Two-phase large-first with small-piece exchange in void windows (Rocha 2015 style, MIP/CP-SAT window). Evidence qualitative only; our D11/D28/D30 results are negative. Ceiling: 0.5 pp. Falsifier: D30 already; low priority. I include it only because the literature offers no better quantified idea; do not run it before 1-3.

Not recommended: RL/learned placement (published -3.4 pp at 8 pieces vs sparrow), pair clustering/rectangle enclosure (published GCS 2.7 pp behind sparrow), larger blocks (already measured no gain), restart/kick schemes (measured).

Could 1+2 add to about 2-3 pp? Only if both ceilings are reached and are independent; I put the probability of reaching +2 pp total at roughly 15-20 % [OWN, subjective], of +5 pp near zero.

## 6. Unverified or not read

- Costa-Gomes-Oliveira 2009 results (paywalled), Rocha 2015 body (timeouts), Southampton hole-filling numbers, de Graaf-van Roij-Dijkstra 2011, Jones 2014 lattice-vs-human claim (snippet only, conflicting reading, not verified).
- The R7 shirt-efficiency saturation numbers and R4 sparrow table were taken from the earlier notes; I re-confirmed only that the sparrow paper and its GARDEYN statements exist.
- `gardeyn_results` folder contents.
- Vendor efficiency numbers are marketing; do not cite as evidence.

## Source list
- https://arxiv.org/html/2509.13329v3 (sparrow; VERIFIED parts: GARDEYN rotation variants, regularity remark)
- https://github.com/JeroenGar/sparrow/tree/main/data/experiments (VERIFIED existence of gardeyn_results)
- https://arxiv.org/pdf/2606.10611 (RL nesting; VERIFIED numbers from local PDF text)
- https://arxiv.org/html/1405.0245 (concave particle packings; VERIFIED)
- https://arxiv.org/pdf/1509.02241 (local optimality of double lattice; VERIFIED abstract/intro)
- https://repositorio-aberto.up.pt/handle/10216/91984 (Costa 2009 abstract; VERIFIED abstract only)
- https://repositorio.inesctec.pt/handle/123456789/6810 (Rocha 2015; SNIPPET)
- https://eprints.soton.ac.uk/352253/1/Irreg_guillotine_EJOR_revision2.pdf (pair clustering; SNIPPET)
- https://eprints.soton.ac.uk/414392/1/Accepted_article_IJPE.pdf (hole filling; SNIPPET)
- https://doaj.org/article/22999af82e0045ffae58c104490b1c55 (marker size ratio study; SNIPPET)
- https://support.clo3d.com/hc/en-us/articles/115000565568 (tilt tolerance; SNIPPET)
- https://ifactoryapp.com/industries/textile-manufacturing/ai-pattern-cutting-fabric-waste-reduction (vendor; unverified)
