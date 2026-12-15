//! Stage-0 fallback: bbox shelf packing.  Pieces are rotated to their minimum-area bbox and
//! placed in shelves with a 1.01 mm gap between bboxes, so pieces are bbox-disjoint and the layout
//! is valid by construction.  Only complete kits are emitted.

use crate::geom::bbox;
use crate::model::*;

pub const SHELF_GAP: f64 = 1.01;

struct Cand {
    theta: f64,
    /// bbox of Rot(theta)(P-G)
    b: [f64; 4],
}

fn best_rotation(t: &PieceType, allowed: Option<&[f64]>) -> Cand {
    match &t.shape {
        Shape::Circle { r } => Cand { theta: 0.0, b: [-r, -r, *r, *r] },
        Shape::Poly(p) => {
            let mut best: Option<(f64, Cand)> = None;
            let thetas: Vec<f64> = match allowed {
                Some(a) => a.to_vec(),
                None => (0..120).map(|k| k as f64 * std::f64::consts::PI / 120.0).collect(),
            };
            for theta in thetas {
                let (s, c) = theta.sin_cos();
                let v: Vec<P2> = p
                    .iter()
                    .map(|q| {
                        let (dx, dy) = (q.x - t.centroid.x, q.y - t.centroid.y);
                        P2::new(c * dx - s * dy, s * dx + c * dy)
                    })
                    .collect();
                let b = bbox(&v);
                let a = (b[2] - b[0]) * (b[3] - b[1]);
                if best.as_ref().map_or(true, |(ba, _)| a < *ba - 1e-9) {
                    best = Some((a, Cand { theta, b }));
                }
            }
            best.unwrap().1
        }
    }
}

/// Shelf layout; always a valid (possibly empty) layout.
pub fn shelf_layout(inst: &Instance) -> Layout {
    shelf_layout_rot(inst, None)
}

/// Shelf layout with an optional set of allowed piece angles in radians (grain constraint; `None` = free).
pub fn shelf_layout_rot(inst: &Instance, allowed: Option<&[f64]>) -> Layout {
    let cands: Vec<Cand> = inst.pieces.iter().map(|t| best_rotation(t, allowed)).collect();
    // within a kit: tall pieces first
    let mut seq: Vec<usize> = vec![];
    for t in &inst.pieces {
        for _ in 0..t.quantity {
            seq.push(t.index);
        }
    }
    seq.sort_by(|&a, &b| {
        let ha = cands[a].b[3] - cands[a].b[1];
        let hb = cands[b].b[3] - cands[b].b[1];
        hb.total_cmp(&ha)
    });
    let mut lay = Layout::default();
    let (mut x, mut y, mut row_h) = (0.0f64, 0.0f64, 0.0f64);
    let max_kits = inst.ub.max(1) as usize + 1;
    'kits: for kit in 0..max_kits {
        let save = lay.placements.len();
        let mut placed = vec![];
        for &ti in &seq {
            let c = &cands[ti];
            let (bw, bh) = (c.b[2] - c.b[0], c.b[3] - c.b[1]);
            if bw > inst.l || bh > inst.w {
                lay.placements.truncate(save);
                break 'kits;
            }
            if x + bw > inst.l {
                y += row_h + SHELF_GAP;
                x = 0.0;
                row_h = 0.0;
            }
            if y + bh > inst.w {
                lay.placements.truncate(save);
                break 'kits;
            }
            placed.push(Placement { set_id: kit as u32, type_index: ti as u32, theta: c.theta, tx: x - c.b[0], ty: y - c.b[1] });
            x += bw + SHELF_GAP;
            row_h = row_h.max(bh);
        }
        lay.placements.extend(placed);
    }
    lay
}
