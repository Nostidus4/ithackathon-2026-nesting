# kas-core model contract (v1, stable)  --  owner: T2a

Crate `kas-core`, module `kas_core::model` (re-exported at crate root). Do not change without announcing here.

```rust
pub struct P2 { pub x: f64, pub y: f64 }                      // Copy, Debug, PartialEq, Default
pub enum Shape { Poly(Vec<P2>), Circle { r: f64 } }
pub struct PieceType { pub index: usize, pub id: String, pub quantity: u32, pub shape: Shape,
                       pub area: f64, pub centroid: P2 /*area centroid G, input frame; circle (0,0)*/,
                       pub rmax: f64 /*max|v-G|; circle r*/, pub bbox: [f64;4] /*input frame minx,miny,maxx,maxy*/ }
pub struct Instance { pub name: String, pub l: f64, pub w: f64, pub pieces: Vec<PieceType>,
                      pub a_set: f64 /*sum qty*area*/, pub ub: u32 /*floor(L*W/a_set+1e-9)*/ }
pub struct Placement { pub set_id: u32, pub type_index: u32, pub theta: f64, pub tx: f64, pub ty: f64 }  // Copy
pub struct Layout { pub placements: Vec<Placement> }          // Default; n_sets(), complete_sets(&Instance)
pub fn materialise(&Instance, &Placement) -> Vec<P2>           // Q = T + Rot(theta)(P - G); circle -> [centre]
```
Semantics (identical to `src/nesting/solution.py`): `Q = T + Rot(theta)(P - G)`, G = **area centroid** of the input
polygon, CCW radians, T = where the centroid lands. No mirroring. `set_id` is arbitrary (writer renumbers 1..n by first
appearance). `PieceType.index` == position in `Instance.pieces`; `Placement.type_index` indexes it.

Other public API (also stable):
- `io::parse_instance(&[u8], name) -> anyhow::Result<Instance>`, `io::load_instance(&Path)`
- `io::write_output(&Instance,&Layout,&mut impl Write, decimals)`, `io::output_to_string(..)`, `io::write_atomic(path, bytes)`
- `io::circle_to_polygon(centre: P2, r, m) -> Vec<P2>` (circumscribed m-gon)
- `geom::{bbox, poly_area_centroid, place, rotate_about, translate, exact_polygon_distance(a,b,cutoff), bbox_dist, ...}`
- `validate::{validate(&Instance,&serde_json::Value)->Report, validate_layout(&Instance,&Layout)->Report, recover_placements}`
  `Report { valid, n, min_gap: Option<f64>, n_errors, codes: BTreeMap<String,usize>, errors, n_pairs_checked, n_placements }`
- `safety::{clamp_into_sheet, preventive_jitter(inst,&mut Layout,seed), parallel_risk_pairs, finalize_layout(inst,&Layout,seed)->Finalized{text,layout,report,jittered}}`
- `fallback::shelf_layout(&Instance) -> Layout`

Notes for users of the model:
- `piece_id` is written as a JSON *string* (`PieceType.id`); numeric input ids are stringified like the Python code.
- Circles: `Shape::Circle`, output as `"center"`. Circle-to-polygon for sparrow is the caller's job (`io::circle_to_polygon`).
- Dependencies of kas-core: serde_json, anyhow only. Workspace uses edition 2024, toolchain `stable`.
- `finalize_layout` is the single exit path: clamp -> jitter -> render -> re-parse -> exact-validate; guarantees valid text.

Changelog: v1 (initial). v1.1 (M9, additive): `model::{circle_sides(r, sheet_w), circle_proxy(centre, r, m, theta), materialise_proxy(inst, pl)}`:
circles are represented by the circumscribed m-gon (m = 48, more if 2R would exceed the sheet width, e.g. r = 749) in sparrow and in
kas-blocks/kas-compose; `materialise` (exact, circle -> [centre]) is unchanged and is what output/validator/safety use.

## `kas --snapshots DIR` (demo replay of the real trajectory)
Optional flag; absent = no behaviour change. On every commit of a new best layout (and the initial fallback as seq 0) the
exact committed text (same bytes as `--output`) is written to `DIR/snap_<seq:04>.json`, then `DIR/index.json` is rewritten
atomically. Snapshot I/O errors are ignored (never affect the main output).
```
{"instance": "<input stem>", "time_budget": <--time>,
 "snapshots": [{"seq":0,"t":<s since start>,"n":<kits>,"source":"fallback|dp|dp+rot180|tail+dp|tail+dp+rot180","file":"snap_0000.json",
                "blocks":[{"name":"k2s0R","k":2,"rot180":true,"width":<mm>,"first_kit":0}, ...]}]}
```
`blocks` (absent for the fallback) lists the composed blocks left to right; `first_kit` is the 0-based index of its first
kit in the written `set_id` order. Block x-offsets are not exposed (computed inside `Lib::assemble_until`).

## `kas --rotations LIST` (grain constraint)
Optional flag, e.g. `--rotations 0,180` (degrees, normalised mod 360, de-duplicated). Absent = continuous rotation, no behaviour change.
With a list: (a) sparrow block search gets `rotation: {mode: discrete, angles: LIST}` for every piece (`BlockSpec.rotations`,
`kas_blocks::run::to_sparrow_instance_rot`; circles are unaffected, their proxy polygon is rotation-agnostic but output theta stays 0 in
the fallback and the block angle otherwise), warm-start jobs inherit it; (b) the stage-0 shelf fallback only tries the listed angles
(`fallback::shelf_layout_rot`); (c) the DP rot180 block flip (a -> a+180 for every piece) is enabled only if LIST is closed under +180
(`{0,180}` yes, `{0}` / `{0,90}` no, then the `*R` library entries are not added). The final jitter (`safety`) adds at most ~5e-8 rad.
Tested by `crates/kas/tests/e2e.rs::rotations_0_180` (valid, all output angles within 1e-6 rad of the set).
