//! kas-blocks: in-process sparrow block runs (M5) and conversion sparrow <-> kas-core model (M6).
//!
//! Frames: sparrow strip `[0, strip_width] x [0, strip_height]`, `strip_height = W + 2*SEP - 2*YS`,
//! `min_item_separation = SEP`.  `convert::from_sparrow` maps back into the kas frame
//! (x shifted by -SEP, y by -SEP+YS) exactly like `experiments/sparrow_ref/convert.py` + `h3lib.sp_run`.

pub mod convert;
pub mod orient;
pub mod recompress;
pub mod run;

pub use run::{run_block, split_budget, BlockResult, BlockSpec};
pub use sparrow::optimizer::{BlockItem, BlockLayout, RunStats};

/// Minimum item separation handed to sparrow: 1.0 mm required + 0.005 mm f32 margin (convert.py `SEP`).
pub const SEP: f32 = 1.005;
/// Container height is shrunk by 2*YS (h3lib `YS`): f32 round-off can push pieces ~1e-3 outside the edge.
pub const YS: f32 = 0.003;

/// sparrow strip width <-> width in the kas frame (block extent `xmax - xmin` of a tight block):
/// the strip carries `SEP` of slack on both sides.
pub fn strip_width_from_block_width(w: f64) -> f32 {
    (w + 2.0 * SEP as f64) as f32
}
pub fn block_width_from_strip_width(sw: f32) -> f64 {
    sw as f64 - 2.0 * SEP as f64
}
