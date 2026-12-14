//! M6: sparrow layouts <-> kas-core model, block normalisation and rot180.
//! Mirrors `experiments/sparrow_ref/convert.py::from_sparrow` + `experiments/h3/h3lib.py` (`YS`) +
//! `experiments/h3f/lib.py::rot180`.

use kas_core::model::{materialise_proxy as materialise, Instance, Layout, Placement};
use sparrow::optimizer::BlockLayout;
use std::f64::consts::PI;

use crate::{SEP, YS};

/// f32 -> f64 through its shortest decimal representation.  Python reads sparrow's JSON (shortest-decimal
/// text) into f64; going through the same text makes this port bit-identical to `convert.py`.
#[inline]
fn dec(x: f32) -> f64 {
    format!("{x}").parse::<f64>().unwrap_or(x as f64)
}

/// sparrow `BlockLayout` -> kas placements (kit assignment: i-th placed copy of a type goes to kit `i / quantity`).
/// `T = t + Rot(theta) G - (SEP, SEP - YS)`.
pub fn from_sparrow(inst: &Instance, _k: u8, b: &BlockLayout) -> Layout {
    let sep = SEP as f64;
    let ys = YS as f64;
    let mut counters = vec![0u32; inst.pieces.len()];
    let mut out = Layout::default();
    for it in &b.items {
        let ti = it.item_id as usize;
        let t = &inst.pieces[ti];
        let th = dec(it.rot_deg).to_radians();
        let (s, c) = th.sin_cos();
        let g = t.centroid;
        let tx = dec(it.tx) + c * g.x - s * g.y - sep;
        let ty = dec(it.ty) + s * g.x + c * g.y - sep + ys;
        let k = counters[ti];
        counters[ti] += 1;
        out.placements.push(Placement { set_id: k / t.quantity, type_index: ti as u32, theta: th, tx, ty });
    }
    out
}

/// Inverse of `from_sparrow` for a *normalised-or-not* layout (used to warm-start sparrow from a kas block).
pub fn to_sparrow_layout(inst: &Instance, lay: &Layout, strip_width: f32) -> BlockLayout {
    let sep = SEP as f64;
    let ys = YS as f64;
    let items = lay.placements.iter().map(|p| {
        let g = inst.pieces[p.type_index as usize].centroid;
        let (s, c) = p.theta.sin_cos();
        let rot = p.theta.to_degrees().rem_euclid(360.0);
        sparrow::optimizer::BlockItem {
            item_id: p.type_index,
            rot_deg: rot as f32,
            tx: (p.tx + sep - (c * g.x - s * g.y)) as f32,
            ty: (p.ty + sep - ys - (s * g.x + c * g.y)) as f32,
        }
    }).collect();
    BlockLayout { strip_width, items }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BlockTag {
    pub seed: u64,
    pub rot180: bool,
    pub t_found: f32,
}

#[derive(Clone, Debug)]
pub struct Block {
    pub k: u8,
    pub lay: Layout,
    /// xmax - xmin of the placed polygons (f64); xmin == 0 after `normalise_block`
    pub width: f64,
    pub tag: BlockTag,
}

/// x-extent (min, max) of all placed polygon vertices.
pub fn x_range(inst: &Instance, lay: &Layout) -> (f64, f64) {
    let mut lo = f64::INFINITY;
    let mut hi = f64::NEG_INFINITY;
    for p in &lay.placements {
        for v in materialise(inst, p) {
            lo = lo.min(v.x);
            hi = hi.max(v.x);
        }
    }
    (lo, hi)
}

fn shift_x(lay: &Layout, dx: f64) -> Layout {
    Layout { placements: lay.placements.iter().map(|p| Placement { tx: p.tx + dx, ..*p }).collect() }
}

/// Translate so that xmin = 0; `width = xmax - xmin`.
pub fn normalise_block(inst: &Instance, k: u8, lay: &Layout, tag: BlockTag) -> Block {
    let (x0, x1) = x_range(inst, lay);
    Block { k, lay: shift_x(lay, -x0), width: x1 - x0, tag }
}

/// Rigid rotation of the whole block by pi about (cx, W/2), re-normalised to xmin = 0.
/// theta -> (theta + pi) mod 2pi, (tx, ty) -> (2cx - tx, W - ty).
pub fn rot180(inst: &Instance, b: &Block) -> Block {
    let (x0, x1) = x_range(inst, &b.lay);
    let cx = 0.5 * (x0 + x1);
    let cy = 0.5 * inst.w;
    let rot = Layout {
        placements: b.lay.placements.iter().map(|p| Placement {
            theta: (p.theta + PI).rem_euclid(2.0 * PI),
            tx: 2.0 * cx - p.tx,
            ty: 2.0 * cy - p.ty,
            ..*p
        }).collect(),
    };
    let mut nb = normalise_block(inst, b.k, &rot, b.tag);
    nb.tag.rot180 = !b.tag.rot180;
    nb
}
