# V3-R6: Simultaneous multi-piece placement from boundary geometry (literature, reasoning, small offline analysis)

Scope: literature plus reasoning plus one offline geometry analysis (`experiments/analysis/boundary_match.py`, 1 CPU thread, 20 official train sets, aggregate output only, ~60 s). No solver runs, no builds. Privacy: web queries used generic technical terms only.
Labels: [V] verified by reading page/paper text; [A] abstract or search snippet only; [M] measured here or in earlier team write-ups; [K] from my background knowledge, not re-fetched this session (treat as unverified); [H] hypothesis.

## 0. Bottom line

1. I found no paper that shows boundary matching, complementary-edge scoring, or NFP shared-boundary maximisation beating an overlap-minimisation engine. Sparrow (the engine we derive from) reports garment densities of 91.73 % (TROUSERS), 89.66 % (SHIRTS), 78.26 % (SWIM) [V, https://arxiv.org/html/2509.13329v3] with no matching component; its authors name only "cannot repeat compact clusters across the strip on homogeneous instances" as a limitation. The evidence for a large gain from boundary matching is therefore indirect and weak.
2. Our own data say the loss is not in pair geometry. [M] D6 gives double-lattice density 0.92 on the infinite plane, but D8-E1 shows the same cluster cut into the 1500 mm strip falls to 0.48-0.61, and D8 shows only 3 % of pieces stay at the seeded pair pose after compression. D20 shows void density is flat from 75 mm inward (not a wall effect) and 14.7 pp of the 17.4 pp void is in channels < 40 mm.
3. New measurement (this report, section 6): best pair of large types has a convex-hull efficiency (median 0.862) that is LOWER than a single large piece's own hull efficiency (median 0.886). The hull of a pair is therefore the wrong yardstick for interlocking, and a "best pair" in isolation brings no density at all by this measure. Interlocking value only appears with several neighbours at once (non-convex envelopes nesting), which is exactly what an engine that sees the whole layout can do and an isolated pair search cannot.
4. Straight edges are plentiful: 65 % (median) of large-piece perimeter lies on straight runs >= 100 mm, 85 % on runs >= 50 mm. Edge-parallel alignment is therefore a real resource, and part of it is already harvested: rot4/rot8 orientation restriction gave -1.2 %/-1.3 % width (D17, 18 pairs, outside noise), and D22/S3 builds on it.
5. Honest expectation: the whole family is worth at most about +0.2 to +0.6 pp util in the best case, far from the +6 pp needed. The shortlist in section 8 is the best of a weak set.

## 1. What is new relative to earlier work, and why pairing may have failed

Already done and not repeated: rigid pairs/clusters and hierarchical packing (doc 23, D8 E3-E5), double-lattice and lattice tilings (D6, D7, D7c), type columns/rows (D7, D18), seam recompress (D19), contact-guided and void-guided sampling (D17 M6/M7: contact sampling 1.001/1.000/0.996/0.998 width ratio, void-guided 1.008 at 0.45x evals/s [M]), pose clone (D17 M1a, `KAS_CLONE=8`: -0.88 % median width, CI [-1.26, +0.05], within noise; rot4+clone8 no better than rot8 [M]), LNS gap-targeted, orientation restriction (rot4/rot8, D22 S3), void-width spectrum (D20), literature on jigsaw/hole co-design (D11), sliver methods (R4).

Why rigid pairing probably failed (reasoning from the team's numbers):
- Pair quality was scored in isolation (bounding-rectangle fill 0.72 -> 0.86, D8/doc 23; here hull efficiency). Both criteria reward compactness of the pair's envelope, but what matters is how the pair's non-convex envelope mates with the next pair, the wall and the small pieces. Section 6 shows hull score does not even prefer pairs over singles.
- Infinite-plane lattice density (0.92) does not survive a 1500 mm strip: 2-3 rows only, 15-25 % lost on the two edges (D7 iter0) [M].
- Rigid pairs delete the degrees of freedom that sparrow uses to dissolve slivers (D8: sparrow breaks the pair structure; locking it made the cluster item a bigger, lumpier object for sparrow; cluster outline cost 2-6 % area, doc 23 P1) [M].
- Small pieces (10.5 % of area) ride in the holes of the big-piece structure (D2: they cost about 0.65 x their area share in width); a pairing that changes the hole structure changes where small pieces fit [M].
- Pair gain measured ~1 % width at best and inside noise (doc 23 section 1) [M].

What this report adds: (i) a data ceiling on boundary matchability (section 6); (ii) moves that keep geometry soft: group relocation sampled from the CURRENT contact graph and released immediately, rather than a precomputed rigid compound; (iii) a parallelism-defect diagnostic that decides whether near-parallel edge slivers (the likely content of the < 20 mm channels) are recoverable by a rotation-aware compactor; (iv) a mating-window score from turning functions used for SAMPLING, not for pre-clustering.

## 2. (a) Boundary / partial-curve matching

Mechanism. Represent each contour by its tangent-angle function theta(s) over arc length (turning function). Two contours mate along a window of length L when theta_A(s) and theta_B(c - s) + pi differ by a near-constant (the constant is the relative rotation, closed-form as the mean difference) with small L2 residual. Straight edges give the trivial case (constant theta, any L); curved sections (armhole vs sleeve cap) need residual ~ 0 over a curved window.

Evidence.
- Turning function with L2 measure to find the best match of fixed-length portions of two polygon perimeters under translation and rotation: McCreath, ANU repository [A, https://openresearch-repository.anu.edu.au/entities/publication/64441e59-c1b9-4af3-a521-9c11e509ebe0]. Matching several polylines against one polygon, invariant to translation and rotation, in O(mn log mn): Tanase, Veltkamp, Haverkort, Utrecht TR 2005-017 [A, https://ics-archive.science.uu.nl/research/techreps/repo/CS-2005/2005-017.pdf].
- Jigsaw edge compatibility through integral invariants with cycle consistency (assembling many pieces needs consistent pairwise fits): Illig, Thompson, Yu [A, https://arxiv.org/pdf/2109.06922.pdf]. These are puzzle reconstruction, where pieces fit perfectly by construction; garment pieces do not, so the numbers do not transfer.
- In packing: Lamousin & Waggenspack 1997 shape-reasoning/feature matching with parallel GA [title only seen; page returned HTTP 403, https://www.academia.edu/73200180/]; Nee et al. 1986 pairwise rectangular clusters, mentioned in the EJOR 2008 nesting tutorial snippet [A, https://cs-gent.cs.kuleuven.be/vakgroepcw/sites/cs-gent.cs.kuleuven.be/files/nesting_problems_tutorialEJOR-184-2008.pdf]. No density numbers found. The 1990s feature-matching placement was overtaken by GLS/overlap minimisation (D11 reached the same conclusion).
- My own offline numbers (section 6) bound how much matchable boundary exists: best pair contact fraction ~0.31.

As a MOVE/SEED in the engine. "Mating-window sampler": for the mover and one neighbour (or a wall/void boundary taken from the current layout), compute top-K mating windows (relative rotation phi, window offset) by FFT-style correlation of the two theta signatures (per pair ~100 x 100 windows, microseconds), convert each to a pose that places the mover's window at 1 mm from the neighbour's, and feed these poses as extra samples into the existing `search_placement` (scored by the unchanged GLS evaluator). This differs from M6 (contact sampling) in that the ROTATION is chosen by boundary compatibility instead of drawn from 16 discrete angles; M6 slides random rotations into contact, so near-parallel contact is rare.
Effort: 2-3 days in Rust (signature per piece once; windows per neighbour on demand; cache per type pair).
Cheapest experiment (<= 1 day, no solver): offline, on stored final layouts, for every piece compute the best mating window against its actual neighbours and compare residual angle error to the actual layout's local angle difference. If real layouts already contain near-matching windows (error < 1.5 deg over >= 100 mm) wherever they are available, the sampler has nothing to add; if they contain frequently available but unused windows, then run it. Prior: M6 within noise, rot8 helps (-1.3 %) => most of the available alignment gain is taken by orientation restriction. Probability the sampler beats rot8 by >= 0.5 % width: 10 %.

## 3. (b) NFP-based fit measures

Mechanism. For a pair at relative rotation phi, slide B along the NFP boundary of A and score each position by shared boundary length (B's boundary within delta of A's), or by waste of the pair's convex hull / bounding strip, or by the Minkowski-sum degree of fit (area of NFP-offset region versus pair area) [K].

Evidence.
- Bennell, Scheithauer, Stoyan, Romanova, Pankratov, "Optimal clustering of a pair of irregular objects", J. Global Optim. 61:497-524, 2015: minimal-container pair via phi-functions, a solution tree with six basic realisations, multi-extremal NLP [A, https://link.springer.com/doi/10.1007/s10898-014-0192-0 and https://portal.mardi4nfdi.de/wiki/Publication:2018508; full text not accessible, no density figures seen].
- Elkeran 2013 pairs by NFP waste then runs cuckoo search + GLS; claims best results on TROUSERS at the time (244.67 length vs 246.7, 0.8 % difference, as quoted by Cherri via D11; clustering contribution not separable) [A, via D11]. Sparrow later beats this family by 2-4 pp (R4, [P] from the sparrow paper).
- NFP/Minkowski generation: Bennell & Oliveira tutorial [A, link above]; Bennell & Song Minkowski procedure with lock-and-key positions [A, https://eprints.soton.ac.uk/36850].
- Own measurement (section 6): maximising raster contact between the large types gives a contact fraction of 0.31 (median over instances) of the smaller piece's perimeter within 15 mm, and the hull-efficiency of the best-contact pair is 0.862 median (< single-piece 0.886).

Interpretation. NFP-contact-maximal pairs are not hull-efficient, and hull-efficient pairs are not contact-maximal; a single scalar fit on a pair is a poor proxy for the layout objective. In a continuous overlap-minimisation engine the NFP is implicit (collision detection), so nothing is gained by recomputing it, except to ENUMERATE the discrete critical poses (vertex-edge contact pairs) that a sampler would almost never hit.

As a MOVE/SEED. "Critical-pose enumeration at insertion": when relocating mover m next to neighbour n, enumerate poses where a mover vertex touches a neighbour edge and a mover edge is parallel to a neighbour edge (2-contact poses), at relative rotations from the edge-parallel set, then evaluate with the GLS score. This is the exact version of M6; D17 shows the random version is flat, so I expect the exact version to be flat too unless the rotation set is the driver. Effort 3 days; probability 8 %.
Cheapest experiment: none worth a solver slot before the section-2 offline check.

## 4. (c) Clusters/compounds in the literature and in marker practice; how to keep them flexible

Evidence.
- Pairwise rectangular clusters since Nee 1986 [A]; Elkeran 2013 cluster-then-GLS [A]; Jostle "join and release" merges two pieces only if the union is convex and splits on kick (Abeysooriya, Bennell, Martinez-Sykora, IJPE 195:12-26, 2018) [V per D11]. The latter is the only flexible-compound idea I found: compounds exist only while they simplify the geometry and are released on perturbation.
- "Quasi-periodic motifs of 2-4 pieces", "nesting of nests": only statements in the sparrow paper (cannot repeat clusters on homogeneous instances) [V]; our D3/D3b result is that periodic block repetition saturates (period/width ~ 1.00, k=8,12 no better than k=4) [M].
- Commercial marker making: Fraunhofer AutoNester-T lists automatic marker making with half-piece sharing and nap/flip controls [A, https://scai.fraunhofer.de/en/products/software-autonester-t.html]; a patent search result confirms pieces as polygons rotatable by 180 degrees [A, https://patents.google.com/patent/US5703781]. I could not find a public description of how commercial systems pair or interlock pieces; R2 had the same finding.
- Li & Milenkovic, EJOR 84(3):539-561, 1995: LP compaction improved human-made pants markers; markers by their method "approach human performance" [A, abstract only, no numbers].

How to keep compounds flexible (as soft constraints, not pre-clustering):
1. Group relocation move ("soft compound"): choose a piece i that collides, find its contact group G (pieces within 2 mm in the current layout, size 2-3, same or different type), sample ONE rigid transform (translation, rotation) for the whole group using the present relative poses, evaluate the sum of GLS collision costs of all members, accept like any other candidate, then let ordinary single-piece moves dissolve it next iteration. The compound exists for one move only. Differences to rejected approaches: pairs come from the layout (so are already compatible with neighbours, not scored in isolation) and are not preserved; differences to M1a clone: clone copies one relative pose to another copy of the neighbour (single piece moves), the group move relocates a mating pair to a new place and can rotate it.
2. Pair-swap: exchange two contact groups of similar footprint (extension of swapsim2, which was -0.14 %, within noise [M]).
3. Release-and-repair: after a group move with residual collisions, run `separate` for a few iterations with the group's internal pair weights frozen low (internal collisions cost 0 until the group is resolved).
Effort: sampler evaluates a list of items; jagua-rs/CDE supports per-item collision queries, so a group evaluation is a loop with temporary registration of moved members (the group's own members must be excluded from each other). 3-5 days incl. tests. Probability of >= 0.5 % width gain: 10-12 %.
Cheapest experiment (<= 1 day): measure on stored layouts how often the group relocation to a randomly sampled spot has lower weighted collision than relocating the pieces independently (counterfactual, no GLS run) -- reduces to checking whether the group is typically a "good" basin. If the group score is not systematically below independent relocation, kill.

## 5. (d) Simultaneous multi-piece optimisation

Mechanism and evidence.
- Small-group NLP with phi-functions: Stoyan, Romanova et al. place groups of objects by nonlinear local optimisation after a feasible start; sources are chapters/abstracts only [A, https://link.springer.com/10.1007/978-3-319-68640-0_25; https://people.cas.uab.edu/~mosya/papers/Paper1v4.pdf]. I could not retrieve density figures, and they report mostly small instances (tens of pieces).
- Sequential LP with rotation: Li & Milenkovic LP compaction is translation-only [A]. A rotation-aware version linearises the separation constraint around contact vertex/edge pairs with trust-region on angle [H; mechanism is standard SLP, not verified in a nesting paper by me].
- Sparrow moves: relocation of single colliding items, swaps only in exploration for large items, multi-move parallel selection; no group moves [V, https://arxiv.org/html/2509.13329v3].
- Constraint-based "edge-to-edge contact" and "sliding-contact" moves (keep A and B touching while optimising C) have no benchmark in what I could find.

As MOVE/SEED.
- Rotation-aware group compaction polish (R4 2.4 extended): take the final feasible layout and, for each window of 3-6 touching pieces, solve SLP over (dx, dy, dtheta) for each piece to minimise the window's extent in x (or maximise the minimal slack), with constraints from contacting edge pairs, trust region |dtheta| <= 2 degrees, exact verification after each step. The target is the near-parallel edge wedge: two long edges meeting at angle alpha, wedge area ~ L^2 tan(alpha) / 2 per pair (for L = 200 mm, alpha = 3 degrees: 1050 mm^2, which is a channel < 20 mm wide). One degree rotation of a 300 mm piece moves its end by 5 mm, the exact scale of the < 20 mm channels (8.0 pp). Effort: 4-6 days (SLP in Rust with the existing LP code; rotation linearisation; verification).
- Cheapest experiment (<= 1 day, offline, uses stored layouts only): "parallelism defect" histogram. For each pair of contact-adjacent edges with both length >= 80 mm and separation < 20 mm, record the angle between them and the wedge area. If > 40 % of the sub-20 mm void area is wedge area with angle in 0.3-4 degrees (recoverable by tiny rotations), proceed; if the < 20 mm void is mostly parallel strips of constant width (angle < 0.3 degrees, i.e. exactly the gap of neighbouring edges) or curve-vs-curve mismatch, KILL. Note the mandatory-gap area is only 1.3 pp (D20), and 95 % of void is wider than 4 mm, so constant-width strips are not just the gap.

## 6. Offline analysis: how much matchable boundary exists (this report) [M]

Method (script `experiments/analysis/boundary_match.py`): 20 sets (every 50th official train set), up to 3 largest types with area share >= 8 % of the kit (median 3 types, covering median 0.69 of kit area). (1) Straight-run fraction of perimeter: consecutive edges with per-vertex turn < 3 degrees and total drift < 8 degrees; runs counted when length >= 100 mm or >= 50 mm. (2) Pairs of large types incl. self pairs (so a self pair at ~180 degrees is covered), B rotated in 3-degree steps, all translations via FFT on a 5 mm raster; feasibility = B outside A dilated by one pixel (>= 5 mm separation, conservative against the real 1 mm gap); contact = B-boundary pixels within 15 mm of A divided by the smaller boundary-pixel count; hull efficiency = (areaA + areaB)/area(convex hull of A u B), evaluated at the top-3 contact positions per angle. Only aggregates below (median over 20 instances; p10-p90).

| quantity | median | p10-p90 |
|---|---|---|
| perimeter on straight runs >= 100 mm | 0.65 | 0.56-0.71 |
| perimeter on straight runs >= 50 mm | 0.85 | 0.80-0.91 |
| single-piece hull efficiency (area/hull), large types | 0.886 | 0.864-0.899 |
| best pair contact fraction (max over pairs, angles, positions) | 0.31 | 0.26-0.36 |
| best self-pair contact fraction (mean over types) | 0.26 | 0.23-0.29 |
| best pair hull efficiency (max over pairs) | 0.862 | 0.808-0.879 |
| best pair hull efficiency (mean over pairs) | 0.823 | 0.789-0.836 |
| best self-pair hull efficiency | 0.827 | 0.793-0.842 |

Reading.
- Long straight edges are abundant (0.65 of perimeter >= 100 mm). So a rotation that makes two long edges exactly parallel is available for most of the boundary; matchable by edge-parallel poses, rather than by curve matching.
- Only about a third of the smaller piece's boundary can be brought within 15 mm of a single partner. Interlocking therefore has to come from several neighbours sharing the boundary, not from pairs. A piece in a real layout has 4-8 neighbours.
- The hull yardstick fails (best pair 0.862 < single 0.886). Caveats: the top-3-contact selection is not the hull-maximising pose; 5 mm separation inflates hulls by a small fraction of a percent; pair hulls ignore that the envelope can be nested into by a third piece. The point stands as a warning against hull/rectangle scores for pair selection, which is also the likely reason isolated pair scoring did not transfer.
- Not measured: contact fraction in actual layouts (this would show how far real layouts are below the pair ceiling of 0.31 per neighbour, and is a ~1-hour add-on using stored layouts); sets sampled uniformly (20 of 1000), top-3 types only, 5 mm raster, no unit-test of the raster against the exact NFP.

## 7. (e) Garment marker practice

Everything here is [K] (general industry knowledge) and I did not find citable open sources with numbers.
- Grain-line: in real markers pieces are restricted to the grain direction (0/180 degrees, or with a tolerance of a few degrees). Our dataset allows free rotation; rot4/rot8 restrictions beat free rotation by 1.2-1.3 % width (D17) which is the same structural regularity that grain-line markers use.
- Long straight edges against the selvedge and the cutting table edge: matches our measured straight-run fraction (0.65). Wall contact and 0/180 orientation of long edges are the first-order effect; the second-order effect is contour interlocking at curves.
- Curved complementarity (armhole vs sleeve cap, neckline vs shoulder): sleeve cap is longer than the armhole by ease allowance, so curves match only partially and with a different radius; at 1 mm gap partial matches leave wedge slivers. This suggests matching windows are short (< 100 mm) and imperfect, so exact turning-function equality will be rare. [H]
- Size grading ("nested sizes"): different sizes of the same style are near-scaled copies and interlock well. Whether our types within an instance contain such near-scaled copies is not checked here; cheap check by Hu moments / turning-function distance across types (1-2 hours) [H].
- Commercial automarkers rely on overlap/compaction engines and human-guided "semi-automatic" pairing; no published numbers found [A, R2 same].

## 8. Ranked shortlist (max 3)

| rank | idea | what | probability of a measurable gain | expected gain if it works | cheapest decisive test |
|---|---|---|---|---|---|
| 1 | Parallelism-defect diagnostic, then rotation-aware (SLP) group compaction polish (section 5) | recover wedge slivers between near-parallel long edges by 0.3-4 degree rotations of small touching groups after convergence | about 25 % that the diagnostic shows > 40 % of sub-20 mm void is rotation-recoverable; about 12 % that a working polish gives >= 0.3 pp util | +0.2 to +0.6 pp util (about 0.3-0.8 % width) | offline histogram on stored layouts (< 1 day, no solver); decide before writing any SLP |
| 2 | Soft group relocation move (section 4, items 1 and 3) | jointly move a 2-3 piece contact group sampled from the current layout, released at once | about 10 % for >= 0.5 % width | +0.1 to +0.4 pp util | counterfactual: group-relocation collision score vs independent relocation on stored layouts, then one paired run of 6 sets x 3 seeds at 60 s |
| 3 | Mating-window rotation sampler (section 2) using turning-function signatures against actual neighbours | choose rotations by boundary compatibility instead of 16 discrete angles | about 8-10 % over rot8 | +0.1 to +0.3 pp util | offline: compare best available window to realised neighbour angle error in stored layouts |

Not recommended: more rigid pair/cluster generation, NFP-based pair scoring with hull or bounding-rectangle fit, contact-guided random sampling (M6), pose clone (M1a) as a separate piece, lattice or column builders.

Overall verdict: little is to be gained from boundary matching itself. Evidence for it is thin in the literature and negative in our own runs; the strongest effect found (rotation restriction toward edge-parallel poses, -1.3 % width) is already harvested by rot8/S3. The only unexplored lever of this family with a mechanism that matches the measured loss profile (thin wedge slivers of < 20 mm, 8 pp) is rotation-aware fine compaction (idea 1), and it is bounded by the share of sliver area that really is near-parallel wedge. Reaching 0.90 from 0.8385 needs +6 pp; none of these three can supply more than about 1 pp together.

## 9. What could not be verified

- Full texts of Bennell et al. 2015, Elkeran 2013, Lamousin & Waggenspack 1997 (HTTP 403), McCreath, Tanase et al. (only abstracts or search snippets): no numerical results from them were seen, only descriptions.
- Any open-source description of how commercial automarkers pair or interlock garment pieces; any numbers for sleeve/armhole complementarity.
- That a rotation-aware SLP or a group move would not be absorbed by what the current engine already does (no solver was run).
- Section 6 limitations: 20 of 1000 sets, only large types, 5 mm raster, 3-degree steps, top-3-contact positions only for hulls; the hull and contact scores are proxies, not layout objectives; contact in real layouts not measured.
- The statement that sparrow cannot repeat clusters on homogeneous instances is from the paper's discussion; our instances are not homogeneous, so its relevance to us is indirect.
- Claims marked [K] in section 7 and the NFP degree-of-fit description in section 3 come from background knowledge, not from fetched sources.
