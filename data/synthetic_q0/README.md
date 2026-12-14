# Synthetic Q0 robustness set (18 instances)

Purpose: detect crashes / invalid output / timeouts of the final solver (Track 2) on inputs unlike train
(circles, up to 30 types, up to 256 vertices, odd value ranges, degenerate edges, tiny/huge pieces, mirror pairs).
**Not for tuning** and not the BTC distribution. Generator (deterministic, seed 20261214): `generate.py`
(`.venv/bin/python data/synthetic_q0/generate.py`; uses train shapes read-only). `descriptions.json` mirrors this table.

Format: official input (`L`=6000, `W`=1500, `pieces[{id, quantity, vertices}]`); circles are
`{"id","quantity","radius":r}` (r integer >= 1, `radius` replaces `vertices`, no other key): this is the official
spelling, confirmed in docs/competition/de_thi.md ("radius: bán kính hình tròn ... thay cho vertices", example
`{"id":"C1","quantity":1,"radius":50}`). An earlier version of this set also carried a guessed `"shape":"circle"` key; it was
removed (M9) so the files match the official format exactly; the solver parser keys on `radius` only.
Validation done by the generator: every polygon is simple (shapely is_valid/is_simple), CCW, area>0, no
consecutive duplicate vertices, 6-decimal coordinates; <=30 types, <=40 pieces/kit, <=256 vertices; every piece
has a bounding-rectangle short side <1500 so a kit fits the strip. Not checked: sparrow/jagua circle import.

| file | types | pieces/kit | max verts | area UB (L*W/kit area) | what and why |
|---|---|---|---|---|---|
| q0_01.json | 9 | 17 | 75 | 17.4 | 10% circles: 8 polygons + 1 circle r=120 (qty 2). minimum circle share; checks circle import mixed with polygons |
| q0_02.json | 11 | 23 | 89 | 9.2 | 30% circles: 7 polygons + 4 circles r in {60,90,150,210}. circle-heavy mix, varied radius |
| q0_03.json | 4 | 22 | 0 | 9.8 | only circles: r=100(qty 6), r=150(qty 4), r=250(qty 2), r=40(qty 10). no polygon at all; no rotation meaning; circle packing density (~0.78 hex max) |
| q0_04.json | 6 | 20 | 89 | 4.9 | extreme radii: r=1 (qty 5), r=2 (qty 5), r=749 (qty 1), r=3 + 1 polygon. tiny circles (smaller than gap-scale features) and a circle that almost spans the full 1500 width (749*2=1498) |
| q0_05.json | 30 | 30 | 89 | 15.1 | 30 types, qty 1 each (30 pieces), mixed from sets 33,37,41. max types (30); every type unique |
| q0_06.json | 28 | 35 | 89 | 18.6 | 28 types, qty pattern 1/2 capped at 40 pieces. 28 types with some duplicates; total pieces <=40 |
| q0_07.json | 25 | 34 | 89 | 45.7 | 25 small types (<=150 mm), qty 1-2, 40 pieces. many small types -> many pieces per tiny area, high UB |
| q0_08.json | 20 | 20 | 81 | 19.2 | 20 types = 10 mirror pairs (A, mirror(A)), qty 1 each. mirror-pair types: never flip, but mirror twins are distinct types; rot-congruent/mirror-only pair handling (cf. checker false-positive for 180-deg duplicates) |
| q0_09.json | 6 | 13 | 256 | 50.9 | 6 types, each smoothed (Chaikin x4) and resampled to exactly 256 vertices (src set_000041). max vertex count; true curve content (sparrow simplify tol 0.001 must not collapse it); load/time test |
| q0_10.json | 8 | 17 | 256 | 44.2 | 8 types, each smoothed (Chaikin x4) and resampled to exactly 256 vertices (src set_000070). max vertex count; true curve content (sparrow simplify tol 0.001 must not collapse it); load/time test |
| q0_11.json | 8 | 18 | 256 | 37.7 | 8 types, each smoothed (Chaikin x4) and resampled to exactly 256 vertices (src set_000400). max vertex count; true curve content (sparrow simplify tol 0.001 must not collapse it); load/time test |
| q0_12.json | 6 | 18 | 256 | 41.9 | 6 types, each smoothed (Chaikin x4) and resampled to exactly 256 vertices (src set_000853). max vertex count; true curve content (sparrow simplify tol 0.001 must not collapse it); load/time test |
| q0_13.json | 11 | 22 | 89 | 65.4 | set_000459 scaled x0.5 (UB ~4x larger). very small pieces, large UB (>60 kits possible); checks 40-piece kits x many repetitions and 6000-kit-count scaling |
| q0_14.json | 12 | 25 | 89 | 16.2 | set_000070 scaled x1.6 (UB ~16 vs 41 original). very large pieces, UB tiny; width limit 1500 must still fit (check max dim) |
| q0_15.json | 1 | 40 | 23 | 29.0 | single type, quantity 40 (set_000249 piece 0 scaled to ~180 mm). one type with the max quantity; trivial kit but huge repetition |
| q0_16.json | 7 | 13 | 8 | 14.3 | near-degenerate: 0.001 mm edge, 0.5 mm sliver, collinear and 1e-4 nearly-collinear vertices, 0.19 deg spike, 1 mm slit. numerical robustness of import/simplify/collision/validator; checks Chaikin-free degeneracy |
| q0_17.json | 5 | 22 | 6 | 5.6 | tiny (5-12 mm squares/triangles, qty 8,8,4) + huge pieces (1400 mm long, 700 mm wide). 3 orders of magnitude of size in one kit; gap 1 mm comparable to tiny pieces |
| q0_18.json | 16 | 34 | 89 | 9.6 | set_000033 with all vertex coordinates offset by (+100000, +37000), 6 decimals; also 3 pieces rotated 90 deg. value range far from origin (hidden tests 'differ in value range'); relative-precision / f32 loss in solver; output tolerance 1e-7 |

Pass criteria for Track 2 (09a Q0): 18/18 valid under `nesting.validate(method="exact")` + oracle (after repair),
wall <=110 s, n >= 0.75x plain sparrow at equal time, no crash. Any invalid/timeout is a blocker.
Note q0_04 (r=749 circle: diameter 1498 of 1500,; only 2 mm slack in the strip) and q0_16 (0.001 mm edges,
0.5 mm sliver) are intentionally near the limit of what the solver should accept; if the solver rejects them
gracefully with a fallback layout that is also acceptable behaviour to document.
