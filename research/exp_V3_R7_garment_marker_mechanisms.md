# exp_V3_R7 — Mechanisms behind high density on garment-industry data (literature/web only, 2026-12-23)

Scope: web and document reading only. No solver runs, no builds. Web queries used generic technical terms only.
Labels: [PR] peer-reviewed measurement (read in this session unless stated); [PAT] patent text; [VEN] vendor marketing/claim; [SEC] secondary source or search snippet only; [OWN] my inference, not in any source.
Read first and not repeated: R2 (commercial automarkers, Gerber/Assyst patents, Milenkovic), R4 (sliver/void, sparrow Table 2), D4 (literature for 0.90), R1 (alternative solvers). Sections marked NEW add something those four do not contain.

## 0. Bottom line

1. **Nothing public describes the search architecture of AccuNest, Diamino, Optitex, Tukatech or Assyst in more depth than R2 already found.** The only extra fact found this round is the Fraunhofer AutoNester-T engine page (a component sold to CAD vendors). It states "new variants of Simulated Annealing" plus "multiply iterated greedy strategies", Minkowski-sum calculators, and "tilt support". That is a sequence-plus-constructive-placement family, not an overlap-minimisation family [VEN, page read]. https://scai.fraunhofer.de/en/products/software-autonester-t.html
2. **Published and vendor garment numbers cluster at 87-90 % for woven/knit garments, with 0/180 (grain) orientation and mostly zero or unstated gap.** The single best controlled number is sparrow on ESICUP at 20 min x 3 threads: TROUSERS 91.73, MARQUES 90.93, ALBANO 89.47, SHIRTS 89.66, DAGLI 89.26, MAO 86.14, SWIM 78.26 (R4/D4, arXiv 2509.13329v3, rechecked this session) [PR/preprint]. These use 0/180 (or 0/90/180/270) rotations, not free rotation (Section 2).
3. **NEW: efficiency vs number of garments per marker saturates almost immediately.** A 2026 journal study on one men's shirt pattern (five sizes, 1.5 m width): 80.39 % at 1 garment, 87.14 % at 2, then 87.1-87.9 % for 3 to 5 garments; the number of sizes mixed adds nothing visible (87.7-87.9 %). Our 8-35 kits are far past that knee, so "mix more to fill gaps" is not a lever for us (Section 3).
4. **NEW: our objective is lumpy.** Utilisation = k*a/S with integer k. Even a perfect continuous density loses on average about U/(2k) to rounding: roughly 5 pp at k=8, 2.3 pp at k=18, 1.2 pp at k=35 (U = 0.84) [OWN, arithmetic]. A mean of 0.89 needs on the order of +5 pp, which means one extra kit on a large share of instances, not a uniform +5 pp of density. This matters for judging the competitor's number.
5. My judgement: 0.87 mean is plausible with a better engine, 0.89 is a stretch needing something structurally different or a different measurement, 0.90 mean is unlikely (Section 6).

## 1. Commercial marker making: what is publicly known

| Claim | Source | Type | Status |
|---|---|---|---|
| Gerber: reuse a similar existing marker from a database (positions and rotations copied), fix overlaps with Minkowski sum, then compaction as a chain of LPs on partitioned regions, hard-to-place pieces prioritised; stops at a time limit and reports the best | US 5,703,781, https://patents.google.com/patent/US5703781 | PAT | read in R2; search this session confirmed the same summary |
| Assyst: marker as nested "clusters" (waistband cluster plus two panel tiers for jeans), goal/interactor network | EP 0 880 910, https://patents.google.com/patent/EP0880910A1/en | PAT | read in R2 |
| Cluster templates with "placement fields" and "clearance areas" so small pieces do not block big ones; retry with re-ordered pieces until a utilisation threshold or time budget | EP 1 069 521, https://patents.google.com/patent/EP1069521A1/en | PAT | read in R2 |
| Optitex: nesting runs until a user time cap, several jobs in parallel (since v15.3), advanced Nest++ variants | https://help.optitex.com/... (redirects to a login portal, not readable) | search snippet | SEC, not verified |
| Fraunhofer AutoNester-T: Simulated Annealing variants, multiply iterated greedy, tilt support, "dynamic half piece sharing", time limit and goal efficiency parameters; claimed examples: skirts 64 pieces 94.3 % in 1 min, trousers 64 parts 89.1 % in 1 min, T-shirts 102 parts 89.0 % in 1 min, shorts 48 pieces 88.4 % in 0.5 min, standard PC | https://scai.fraunhofer.de/en/products/software-autonester-t.html | VEN (page read; no baseline, gap, rotation set or data given) | NEW |
| Lectra US 12,377,566 B2 is about margins for patterned (printed) fabric matching, not density | https://patents.google.com/patent/US12377566 | PAT (abstract level only) | NEW, not relevant to density |
| Gerber AccuNest Multi-Core "up to 1-2 % better", "8x strategies" | R2 refs 14 | VEN | snippet only |

What was searched and not found: any patent or paper describing "bump"/slide compaction beyond Gerber's LP compaction; any published efficiency-vs-time curve of a commercial nester; any Lectra Diamino, Tukatech SmartMark, Morgan/Assyst or Gemini algorithm text. Google Patents queries returned only the Gerber/Assyst family already in R2, print-matching patents (US 6,173,211, EP 0 950 752, US 6,580,962 alignment of pieces to a pattern) and the Lectra margin patent. I could not run an assignee-restricted Google Patents query (the tool is a general search engine), so absence is not proof.

Mechanism summary, copied-idea level, all confirmed only by patents (no efficiency numbers inside):
- Hierarchy: big, hard panels first in "tiers" about one panel long; waistband/small parts placed afterwards under clearance rules (EP 1 069 521, EP 0 880 910).
- Human marker reuse as the initial solution, then LP compaction (US 5,703,781).
- Re-ordering plus retry under a time budget; more compute = more strategies (Gerber MC, Optitex time cap, AutoNester-T).
- Tilt is a small allowance: Milenkovic 1998 states makers allow only small tilts (about 3 degrees) (R2, [PR], read).

## 2. Academic results on garment sets

Instance facts (Umetani benchmark page, compiled from Umetani 2009/2021; secondary compilation, https://sites.google.com/view/umepon/benchmark): ALBANO 8 shapes/24 pieces 0,180; DAGLI 10/30 0,180; MARQUES 8/24 0,90,180,270; MAO 9/20 0,90,180,270; SHIRTS 8/99 0,180; SWIM 10/48 0,180 (avg 21.9 vertices); TROUSERS 17/64 0,180. [SEC]

Records and holders (sparrow Table 2, expected density E(rho) in %, 20 min, 3 threads, 100 runs; previous best in brackets): TROUSERS 91.73 [91.06 Sato ROMA]; MARQUES 90.93 [91.02 ROMA]; ALBANO 89.47 [89.58 GCS]; SHIRTS 89.66 [88.96 GCS/FLD]; DAGLI 89.26 [89.51 GCS]; MAO 86.14 [86.05 ROMA]; SWIM 78.26 [75.94 GCS]. Best-ever sparrow runs add 0.3-1.6 pp. [PR/preprint, https://arxiv.org/html/2509.13329v3]. GLS/sparrow now holds most records; ROMA (raster penetration map, Sato et al., EJOR 2019, https://ideas.repec.org/a/eee/ejores/v279y2019i2p657-671.html, abstract only) and GCS (Elkeran, guided cuckoo search + pairwise clustering, EJOR 2013, abstract only) hold the rest. I could not read ROMA/GCS full texts; the pairwise clustering step (merge two pieces into a compact pair) is only known from title/abstract level. [SEC]

Free rotation, what is actually known:
- **No published head-to-head of free vs 0/180 on these garment sets was found.** Sparrow's own text says continuous rotation "is seldom considered in academic publications", and its Section 12 contains no free-vs-discrete experiment on ESICUP (page read) [PR].
- The one free-rotation experiment found: Abeysooriya, Bennell, Martinez-Sykora, IJPE 195 (2018), bin-packing Jostle: in 16 of 18 pairwise comparisons free rotation beat 4 angles, but it is a constructive/bin-packing setting without density-in-strip numbers for garments [PR, read; https://eprints.whiterose.ac.uk/134688/1/Accepted_article_IJPE.pdf].
- A "free rotation" strip paper on garment sets (separation lines + NLP, arXiv 1707.07177) in fact uses four allowed angles in all its instances and 1 h limits; it is a small-instance method [PR/preprint, read].
- A 2026 sewing-pattern nesting paper states only 7 of the 19 ESICUP instances are garments and uses grain-line-restricted rotations (search snippet + metadata, arXiv 2611.28022; body read only partially) [SEC].
- Implication [OWN]: the 0.89-0.92 records are all obtained with 2-4 orientations. Free rotation enlarges the search space and mainly helps odd shapes (SWIM-like). For garments the density gain comes from near-grain orientations with small perturbation, which fits D22 (orientation-restricted S3 schedule) and Milenkovic's 3-degree tilt.

## 3. NEW: size/kit mixing and efficiency scaling

- HaUI Journal of Science and Technology 62(5), May 2026, https://jst-haui.vn/media/32/uffile-upload-no-title32482.pdf [PR; PDF read via pdftotext]. Men's shirt, Lectra Modaris V6R2 markers, 1.5 m width, 5 sizes (S-XXL), 258 markers, 15 marker types. Efficiency: 80.392 % (1 garment, 1 size), 87.142 % (2 garments), 87.09-87.43 % (3 garments), 87.64-87.90 % (4 garments), 87.71-87.89 % (5 garments); sizes per marker 1 to 5 change it by under 0.3 pp. Variance decomposition of fabric per garment: marker efficiency 73 %, garments per marker 21.5 %, sizes 3 %. Limits: one garment style, one width, marker length range is about 1-5 garments, unclear whether markers were automatic or manual, no gap definition.
- Nilanto et al., Tekstilna industrija 72(3), 2024 (R2): splitting 5 sizes into 2-3 size markers with chosen fabric width raised efficiency from 86.72 % to up to 92.73 %, best of 120 combinations (selection bias; width also varied) [PR, read in R2].
- Textbook claims that more sizes help (search snippets, slides) are [SEC] and the HaUI curve contradicts a large effect beyond 2 garments.
- Not found: any published curve of efficiency vs marker length/width ratio at fixed garment mix, or any curve beyond 5 garments. Cut-planning sources quote about 2 cm end allowance per ply and 4-5 cm extra end loss per added ply (search snippet, [SEC]); these are cost terms irrelevant to a single-layer sheet objective.
- Implication [OWN]: gap filling by small pieces of other sizes is a real mechanism in commercial markers, but its benefit saturates at about 2-3 garments. With 8-35 complete kits on a fixed 6000x1500 sheet there is nothing left to gain from "more garments"; the difference between instances comes from kit shape complexity and from rounding to integer kits, not from mixing.

## 4. Is 90 % typical for irregular garment pieces?

- Not typical in industry reports: the sourced controlled numbers are 87-88 % (Lectra Modaris shirt markers above, 5 garments plateau), 86.7 % factory vs 92.7 % optimised combination (Nilanto), and AutoNester-T vendor examples of 88.4-89.1 % for trousers/T-shirts/shorts in 1 minute and 94.3 % for skirts (vendor, no conditions). A "AI" vendor blog claiming 89-93 % for trousers (D4) is unverified [VEN].
- Academic: 89-92 % is reached on TROUSERS, MARQUES, ALBANO, SHIRTS, DAGLI with zero gap, 20 min, 0/180 or 4 orientations, 24-99 pieces, and long strips whose far end is free. So 90 % is "exceptional but achievable on the best-behaved sets", and dependent on set (SWIM 78 %, MAO 86 %).
- Conditions that appear to matter in sources: few shape types with strong interlocking pairs (trousers, skirts), many pieces per marker with a long strip (end waste negligible), and zero gap. All three work against our sheet (hard walls, 1 mm gap, finite 6 m).
- Gap calibration from our own measurement (R4): 1 mm gap costs about 1.3 pp, so a 91 % benchmark is about 89.7 % on our terms before wall effects.

## 5. Practitioner tricks (how much evidence each has)

| Trick | Evidence found | Applicability to us |
|---|---|---|
| Long pieces along selvedge/grain | Industry teaching material and grain-line restriction in 2611.28022; it is a constraint, not a density trick | We are unconstrained; no help |
| 180-degree interlock of trouser legs/sleeves (alternate rotation, nest the crotch/armhole curves) | No source states it algorithmically; it is the visible structure in ESICUP solutions and a consequence of 0/180 sets, and R2 notes the "0/180 alternating rows with small tilt" structure is inferred | Already inside S3/DP; the angle set {0,180}+small tilt is the mechanism |
| Tubular/mirrored pairs | Needs flipping | Unavailable |
| End-of-marker stepping, ragged ends shared between sections | Only cut-planning sources about ply/end loss; no marker-geometry paper | Not applicable: hard sheet boundary |
| Splitting a marker into sections | Cut-planning: shorter markers pack tighter but cost more cutting [SEC]; Nilanto above [PR] | Our sheet is fixed; closest analogue is the block-DP already used |
| Pairwise clustering of pieces before nesting | Elkeran GCS (abstract level), Assyst/EP 1 069 521 clusters | Partly tried (H3d pinned interlocking blocks negative: interface cost was about 0, bottleneck is sparrow search quality) |

## 6. Judgement: is 0.89-0.90 plausible, and what is the 0.89 team likely doing?

Arithmetic [OWN]: academic best practice is 0.89-0.92 at zero gap on the best garment sets and 0.86 / 0.78 on harder ones. After the 1.3 pp gap penalty and wall effects a good engine should expect 0.86-0.89 on easy instances and 0.78-0.84 on hard ones; our 0.8385 sits below that. A 0.90 mean would require beating the best published sparrow densities on average after paying for the gap: I put it under 10 %. 0.87 mean: plausible (about 45 %). 0.89 mean: about 15-20 %, and only if the competitor's measurement differs (zero or smaller gap, different kit sizes, different instance subset, or a metric that counts partial kits).

Most likely differences, in order of my belief (none is confirmed by any source):
1. Different evaluation conditions (gap, kit definition, instance subset). This cannot be checked from the web.
2. Same family of engine but much more compute per instance or many more restarts (our own P0 showed +0.28 to +0.55 pp from compute scaling, so this alone cannot explain +5 pp).
3. Integer-kit targeting: spending all time on a k+1 feasibility attempt when density needed is within about 1-2 pp, which yields lumps of +a/S per instance. This explains large mean differences cheaply [OWN].
4. A structurally different construction for the high-regularity instances (lattice or row/tier pattern with tilt), the thing sparrow's authors say it lacks ("it lacks a mechanism to repeat them", sparrow Section 12) [PR].

## 7. Ranked ideas (max 5; cheapest <= 1 day, no solver build required unless stated)

| # | Idea | Source basis | Cheapest experiment | P(useful) | Expected gain on mean |
|---|---|---|---|---|---|
| 1 | **Integer-kit headroom table.** For each instance compute density needed for k+1 kits and the gap to current density at gap = 1 mm; put total time on the subset where the gap is under about 1.5 pp and start k+1 from the best k layout minus one kit | Arithmetic in Section 0 point 4 [OWN]; fits D21 near-miss | Pure post-processing of existing logs (no solver): table of (k, a/S, needed density) vs achieved; count instances with needed density <= achieved + 1.5 pp | 60 % that it identifies a usable subset | +0.2 to +0.8 pp (one extra kit on 1 in 6-10 instances) |
| 2 | **Orientation-structured search: {0,180} plus tilt window of 3 degrees in the last phase.** | Milenkovic 1998 (tilt about 3 degrees, [PR]); all ESICUP records use 2-4 angles; D22 S3 | On the 4 weak files used in D22: take D22 S3 final layout, run the last 20 % of time with continuous rotation limited to +-3 degrees around current angle; compare width ratio to S3 alone | 20 % | +0.1 to +0.4 pp |
| 3 | **Pair-interlock screening statistic.** For the 2-3 largest piece types per instance, compute the best two-piece pair (free relative rotation, 1 mm gap, hull-area ratio) and correlate with achieved density | Elkeran pairwise clustering (title/abstract), EP 1 069 521 clusters; H3d shows interface cost is about 0, so use it as an upper-bound proxy and for seeding, not as another block library | Script on the dataset only (raster NFP at 1 degree steps, a few hours); correlation across 30 instances; if pair density minus achieved density is large only for a subset, seed those with pair composites | 15 % | +0.1 to +0.5 pp on the subset; also gives a per-instance geometric ceiling proxy |
| 4 | **Cross-instance pose library (Gerber database idea).** Cache relative poses of piece groups from best solutions and reuse for any instance containing the same shape pair | US 5,703,781 mechanism, [PAT] | First check whether identical or near-identical piece shapes recur across instances (shape hash of normalised polygon, area, hull); if recurrence below 20 % stop | 10 % | +0.1 to +0.3 pp if recurrence is high |
| 5 | **Structurally different seed family: order-based constructive + SA (AutoNester-T style) to produce seed layouts, then sparrow compression** | AutoNester-T page [VEN]; R1 already listed constructive solvers | Take an existing open NFP-based nester (R1 list) for 60 s on 10 weak instances, feed its best layout as warm start to compression for 240 s, compare with a pure 300 s sparrow run | 8 % | 0 to +0.3 pp; previous portfolio work (P0) says chooser/mixing of similar engines gives 0-0.2 pp |

Not recommended (evidence against): size/garment mixing (Section 3), end-of-marker stepping and splitting (not applicable to a fixed sheet), mirrored pairs (no flipping), pinned interlocking blocks (H3d negative).

## 8. What could not be verified

- No algorithmic description for AccuNest/AccuMark, Diamino, Flex Offer, Optitex Nest++, SmartMark, Morgan/Assyst automarker or any "overnight" cloud nester beyond the patents and the AutoNester-T page above. Optitex help redirected to a login portal. Vendor efficiency numbers lack gap, rotation and data details.
- ROMA and GCS full texts (only abstracts/metadata); Domovic et al. hyper-heuristic (AUTEX 2018) numbers (snippet only); AUTEX 2019/2020 garment-type comparisons (403, snippets only). I found no peer-reviewed table of marker efficiency by garment type under stated rotation/buffer/width. A LinkedIn range (knits 85-92, wovens 80-88, denim 75-85) is unsourced and ignored.
- No source gives free-vs-0/180 density on garment strip benchmarks; no efficiency-vs-marker-length/width curve; no published density curve beyond 5 garments per marker.
- Whether the 0.89 figure uses the same gap, kit definition and instance set.
- The 2026 FittedGenes and HaUI papers are very recent and little cited; read partly (FittedGenes) or fully (HaUI tables). I could not render the PDF figures.
