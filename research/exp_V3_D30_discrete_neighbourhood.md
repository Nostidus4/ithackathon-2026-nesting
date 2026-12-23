# V3-D30 - Discrete neighbourhood optimisation (CP-SAT over candidate poses)

Status: stopped at this version; incomplete evaluation (see "Not done"). Numbers only; layouts live in results/bench/v3_d30/ (gitignored).
Code: experiments/v3_d30/ (chainlib.py control chain, d30lib.py candidates+CP-SAT, d30run.py group step, reins.py small-group re-insertion, diag.py relax diagnostic, rank.py single-piece LP gain). OR-Tools 10.0.0 installed in .venv. CP-SAT 2 workers, no timed solver runs.

## Control chain (offline, lp+slp-rot, margins 1e-4,5e-4,1e-3,7e-4,5e-5 sequential, one pass each)
| plan | start extent | after chain |
|---|---|---|
| 227 dump_a2 n14 ex68.1 | 6068.08 | 6001.001 (1.0 mm over) |
| 227 dumps2t n14 ex97.5 | 6097.5 | 6046.64 |
| 021 n19 ex37.3 | 6037.3 | 5800.30 (closed) |
| 021 n20 ex106.6 | 6106.6 | 5961.96 (closed) |
| 621 n17 ex78.1 (offline cur) | 6058.8 | 5997.93 (closed) |
| 847 n19 ex3.5 | 6003.5 | 5860.00 (closed) |
Chain wall time 27-152 s per plan, single thread. No dump of the 621 plan with 5.7 mm residual was found by me (the 621 plan I used closes under my chain).

## Group step (remove 6-16 pieces of a high-void slice, shift right part by delta, CP-SAT over poses)
Candidates per type: raster no-fit map (1.5 mm, conservative), exact slide-to-contact, local lattice and random repair around original poses, extra angles (type angles in layout, +180, optional 6-10 deg grid for large types). Conflicts by exact dwithin 1.001 mm. Max-cover + one column-generation round on failure.
- Sanity: delta = 0 returns OPTIMAL (identity), layout validates.
- 227 (compacted 6001.001), A (top-void slices) and B (random centres), delta in {0.25, 5, 20} (earlier runs also 0.5, 2, 6, 15, 40 in a slimmer ladder): every solve INFEASIBLE (A 6/6, B 6/6 in the final ladder; ~8 more at other deltas/group shapes in development). 021 n20 (compacted 5962), A: 3/3 INFEASIBLE, run killed before B. 621, 847, 227b: not run.
- Max-cover typically places all but 1-3 pieces (e.g. 7/9, 12/13, 14/16), always the large types (piece2/piece3 on 227 have 0-40 feasible poses even with the whole slice removed).
- Even delta = 0.25 mm is infeasible; consistent with the user's check (feasible only up to ~0.001 mm).
- Group-size/type statistics: slab groups had 9-16 pieces, 6-9 of them "small" by the OLD definition (area < 8% kit). Small definition fixed in d30lib.py (qty x area < 8% kit; 227: 5 types instead of 8: piece4,5,7,8,9). Only the ls_share/nsmall_grp statistics change; the infeasibility counts do not depend on it (it is not used in the model).

## Relax-then-restructure diagnostic (227, slice xc=3700, k=8): INVALID, do not use
Shifting the right part right collides with interlocked concave pieces (old controls had overlaps; the coordinator verified 1-2 violations). Chain on those controls returned start+relax exactly (no recovery). With the "force >=2 pieces moved >20 mm/15 deg" constraint every arm was INFEASIBLE while max-cover placed 9/9 at relax 5 and 10 mm; a later probe at relax 20 showed even the unforced model INFEASIBLE because the original pose of one border piece collides with the shifted neighbours. The force constraint is too strong and the moving set was not collision-free; the diagnostic needs redoing (moving set closure + kas validate before any step). Not redone.

## Small-group removal on the 227 plan that is 1.001 mm over (6001.001, 14 kits)
Single-piece LP gain (remove piece, lp compact, 5e-4): best 230 piece3 4.37 mm, 276 piece3 3.44, 282 piece2 3.01, 277 piece3 3.01, 294 piece1 2.83, 279 piece3 1.90, 278 piece3 1.74, 296 piece1 1.50, 233 piece3 1.15, small types ~0 (piece5 302, piece7 319: 0.0). 17 pieces measured (right end and large pieces near it), not all 322.
Interaction G(S) vs sum of singles (remove S, LP compact): {230,277} 14.74 vs 7.38 (2.0x); {276,277,279} 27.99 vs 8.35 (3.4x); {230,233} 12.03 vs 5.52; {282,281} 4.46 vs 5.12 (none); {294,295,296,298} 4.05; {294,296} 3.42 vs 4.32.
Re-insertion (mode a: compact remainder then place S anywhere in [0,6000]; mode b: place S into voids of the uncompacted remainder, away from own holes, then chain), raster+cell-seeded candidates on the whole sheet, 10 angles, up to 250 per type:
- Every single piece3/piece2/piece1 removal: 0 feasible poses anywhere (NO_CANDIDATES) in both modes.
- All groups containing piece3 or piece2 (pairs, triple): 0 candidates in both modes.
- piece1 groups ({294,295}, {295,296}, {294,295,296,298}, {294,295,296,301}, {298,301}): 11-167 candidates, CP-SAT INFEASIBLE (cannot place all removed pieces without overlap).
- Therefore no re-inserted layout was produced, G_real not measurable; G_real = 0 / not achieved in all 20 attempts (10 groups x 2 modes). The 1.001 mm closure was NOT reached by D30 (the plain margin sweep also does not close it: 6001.001).
- Interpretation: remove+compact gain is real (up to 28 mm for 3 large pieces) but the sheet has no void that can take a removed large piece; reinsertion cost equals the gain. Candidate-generation caveat: raster is conservative (obstacles dilated 1.0 mm, 2 mm cells), so poses with sub-mm slack are only found near original poses; failure to find a solution does not prove none exists.

## Pre-registered criteria
Median extra reduction of A over chain >= 0.5% or closing an n+1 plan that C cannot: NOT met (no feasible discrete step with delta > 0 on any run; no layout differing from the control was produced, so A = C by construction). This D30 version stops. The 3-arm (A chain, B random group, C high-interaction group) comparison with G_algorithm/G_selection could not be computed because no re-insertion succeeded.

## Not done
4-set evaluation for 621, 847, 232 (only 227a A+B and 021b A partial); 227 ex94.4/110.1/120.0 plans; raw-plan arm (only a development probe on the raw 227 ex68 plan: delta 2 and 6, 2 slices, all INFEASIBLE); relax diagnostic redo; neighbour-relation constraint; multi-seed. Failure modes hit: tolerance of 2 um at the sheet border in the first generator (fixed; pieces touch y=1500 within 3 um); empty-candidate crash in CP-SAT (fixed); first driver run stale due to a script restart; long CP-SAT/generation time on large groups (up to 130 s per solve under load).
