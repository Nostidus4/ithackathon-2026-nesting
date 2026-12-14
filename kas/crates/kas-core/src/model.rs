//! Core data model shared by all KAS crates.  STABLE CONTRACT: see /kas/MODEL_CONTRACT.md.
//!
//! Convention (identical to `src/nesting/solution.py`):
//!     Q = T + Rot(theta) . (P - G)
//! P = input vertices of the piece type, G = AREA CENTROID of the input polygon
//! (`PieceType::centroid`), Rot = CCW rotation by `theta` radians, T = (tx, ty) = where the
//! centroid ends up.  Circles: T is the circle centre, theta ignored.  No mirroring.

#[derive(Clone, Copy, Debug, PartialEq, Default)]
pub struct P2 {
    pub x: f64,
    pub y: f64,
}

impl P2 {
    pub const fn new(x: f64, y: f64) -> Self {
        P2 { x, y }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum Shape {
    /// Simple polygon, vertices exactly as in the input file (no closing duplicate).
    Poly(Vec<P2>),
    Circle { r: f64 },
}

#[derive(Clone, Debug)]
pub struct PieceType {
    /// Position in `Instance::pieces` (input order).
    pub index: usize,
    /// Input id (`piece_id` in the output).
    pub id: String,
    pub quantity: u32,
    pub shape: Shape,
    pub area: f64,
    /// Area centroid G in the input frame (circle: (0,0)).
    pub centroid: P2,
    /// Circumscribed radius around G (max |v-G|; circle: r).
    pub rmax: f64,
    /// Input-frame bbox [minx, miny, maxx, maxy] (circle: [-r,-r,r,r]).
    pub bbox: [f64; 4],
}

impl PieceType {
    pub fn is_circle(&self) -> bool {
        matches!(self.shape, Shape::Circle { .. })
    }
    pub fn radius(&self) -> Option<f64> {
        match self.shape {
            Shape::Circle { r } => Some(r),
            _ => None,
        }
    }
    pub fn polygon(&self) -> Option<&[P2]> {
        match &self.shape {
            Shape::Poly(v) => Some(v),
            _ => None,
        }
    }
}

#[derive(Clone, Debug)]
pub struct Instance {
    pub name: String,
    /// Sheet [0,l] x [0,w].
    pub l: f64,
    pub w: f64,
    pub pieces: Vec<PieceType>,
    /// Area of one kit = sum(quantity * area).
    pub a_set: f64,
    /// floor(L*W/a_set + 1e-9)
    pub ub: u32,
}

impl Instance {
    pub fn pieces_per_set(&self) -> u32 {
        self.pieces.iter().map(|p| p.quantity).sum()
    }
    pub fn type_by_id(&self, id: &str) -> Option<&PieceType> {
        self.pieces.iter().find(|p| p.id == id)
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Placement {
    /// Any integer chosen by the solver; the writer renumbers 1..n in order of first appearance.
    pub set_id: u32,
    pub type_index: u32,
    pub theta: f64,
    pub tx: f64,
    pub ty: f64,
}

/// = Python `Solution`.
#[derive(Clone, Debug, Default)]
pub struct Layout {
    pub placements: Vec<Placement>,
}

impl Layout {
    pub fn n_sets(&self) -> usize {
        let mut s: Vec<u32> = self.placements.iter().map(|p| p.set_id).collect();
        s.sort_unstable();
        s.dedup();
        s.len()
    }

    /// Copy keeping only set_ids holding exactly `quantity` of every type (and nothing else).
    pub fn complete_sets(&self, inst: &Instance) -> Layout {
        use std::collections::HashMap;
        let nt = inst.pieces.len();
        let mut cnt: HashMap<u32, Vec<u32>> = HashMap::new();
        for p in &self.placements {
            let c = cnt.entry(p.set_id).or_insert_with(|| vec![0; nt]);
            if let Some(slot) = c.get_mut(p.type_index as usize) {
                *slot += 1;
            } else {
                // unknown type: poison the set
                c[0] = u32::MAX / 2;
            }
        }
        let ok = |c: &Vec<u32>| inst.pieces.iter().all(|t| c[t.index] == t.quantity);
        Layout {
            placements: self
                .placements
                .iter()
                .filter(|p| cnt.get(&p.set_id).map(ok).unwrap_or(false))
                .copied()
                .collect(),
        }
    }
}

/// Placed vertices (polygon) or `[centre]` (circle):  Q = T + Rot(theta)(P - G).
pub fn materialise(inst: &Instance, pl: &Placement) -> Vec<P2> {
    let t = &inst.pieces[pl.type_index as usize];
    match &t.shape {
        Shape::Circle { .. } => vec![P2::new(pl.tx, pl.ty)],
        Shape::Poly(p) => {
            let (s, c) = pl.theta.sin_cos();
            p.iter()
                .map(|v| {
                    let dx = v.x - t.centroid.x;
                    let dy = v.y - t.centroid.y;
                    P2::new(c * dx - s * dy + pl.tx, s * dx + c * dy + pl.ty)
                })
                .collect()
        }
    }
}

/// Number of sides of the circumscribed polygon that stands in for a circle of radius `r` on a sheet of
/// width `sheet_w` (sparrow / block compose only; output and validation always use the exact circle).
/// Base 48 sides (area overhead 1/cos^2(pi/48) - 1 = 0.43 %); more sides if the circumscribed polygon would
/// otherwise be wider than the sheet although the true circle fits (e.g. r = 749 on W = 1500).
pub fn circle_sides(r: f64, sheet_w: f64) -> usize {
    let mut m = 48usize;
    while m < 720 && 2.0 * r / (std::f64::consts::PI / m as f64).cos() > sheet_w - 0.5 {
        m += 8;
    }
    m
}

/// Circumscribed m-gon of a circle at `centre`, vertex 0 at angle `theta` (sparrow rotates the polygon about the
/// centre by `theta`; the same polygon is used by compose so both agree exactly).
pub fn circle_proxy(centre: P2, r: f64, m: usize, theta: f64) -> Vec<P2> {
    let rr = r / (std::f64::consts::PI / m as f64).cos();
    (0..m)
        .map(|k| {
            let a = theta + 2.0 * std::f64::consts::PI * k as f64 / m as f64;
            P2::new(centre.x + rr * a.cos(), centre.y + rr * a.sin())
        })
        .collect()
}

/// Like `materialise`, but a circle becomes its circumscribed polygon (the shape the block search and the
/// composer reason about).  Everything inside that polygon is inside the real circle's convex hull, so a
/// gap >= 1 between proxies implies a gap >= 1 between the real shapes.
pub fn materialise_proxy(inst: &Instance, pl: &Placement) -> Vec<P2> {
    let t = &inst.pieces[pl.type_index as usize];
    match &t.shape {
        Shape::Circle { r } => circle_proxy(P2::new(pl.tx, pl.ty), *r, circle_sides(*r, inst.w), pl.theta),
        Shape::Poly(_) => materialise(inst, pl),
    }
}
