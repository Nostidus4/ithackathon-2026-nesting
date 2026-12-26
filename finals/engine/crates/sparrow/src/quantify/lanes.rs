//! KAS F10: stable-Rust replacement for the pole-overlap proxy (same formula as `overlap_proxy::overlap_area_proxy`).
//! The poles of the moving shape are copied once per sample into a struct-of-arrays padded to a multiple of 4 with
//! zero circles (contribute exactly 0), then processed 4 lanes at a time in plain `[f32; 4]` code that LLVM turns
//! into NEON / SSE / AVX. Early exit once the partial sum exceeds the bound (all terms are positive, so the
//! decision is the same as comparing the full sum). Only the float summation order differs from the scalar loop.
use crate::consts::OVERLAP_PROXY_EPSILON_DIAM_RATIO;
use crate::quantify::calc_shape_penalty;
use jagua_rs::geometry::fail_fast::SPSurrogate;
use jagua_rs::geometry::primitives::{Circle, SPolygon};
use std::f32::consts::PI;

const L: usize = 4;

#[derive(Debug, Clone, Default)]
pub struct PolesSoA { x: Vec<f32>, y: Vec<f32>, r: Vec<f32> }

impl PolesSoA {
    pub fn new() -> Self { Self::default() }
    pub fn load(&mut self, circles: &[Circle]) {
        let n = circles.len().div_ceil(L) * L;
        self.x.clear(); self.y.clear(); self.r.clear();
        self.x.resize(n, 0.0); self.y.resize(n, 0.0); self.r.resize(n, 0.0);
        for (i, c) in circles.iter().enumerate() { self.x[i] = c.center.0; self.y[i] = c.center.1; self.r[i] = c.radius; }
    }
}

#[inline(always)]
fn overlap_bounded(sp1: &SPSurrogate, eps: f32, p2: &PolesSoA, max_unscaled: f32) -> Option<f32> {
    let eps2 = eps * eps;
    let two_e = 2.0 * eps;
    let mut acc = [0.0f32; L];
    for p1 in &sp1.poles {
        let (x1, y1, r1) = (p1.center.0, p1.center.1, p1.radius);
        for ((x2, y2), r2) in p2.x.chunks_exact(L).zip(p2.y.chunks_exact(L)).zip(p2.r.chunks_exact(L)) {
            for i in 0..L {
                let dx = x1 - x2[i];
                let dy = y1 - y2[i];
                let pd = r1 + r2[i] - (dx * dx + dy * dy).sqrt();
                let dec = if pd >= eps { pd } else { eps2 / (two_e - pd) };
                acc[i] += dec * r1.min(r2[i]);
            }
        }
        if acc[0] + acc[1] + acc[2] + acc[3] > max_unscaled { return None; }
    }
    Some((acc[0] + acc[1]) + (acc[2] + acc[3]))
}

/// Same result as `quantify_collision_poly_poly` (up to float summation order); `None` if it would exceed `max_loss`.
#[inline(always)]
pub fn quantify_collision_poly_poly_lanes_bounded(s1: &SPolygon, s2: &SPolygon, poles2: &PolesSoA, max_loss: f32) -> Option<f32> {
    let epsilon = f32::max(s1.diameter(), s2.diameter()) * OVERLAP_PROXY_EPSILON_DIAM_RATIO;
    let eps2 = epsilon * epsilon;
    let penalty = calc_shape_penalty(s1, s2);
    let max_unscaled = if max_loss.is_finite() {
        let m = max_loss / penalty;
        let o = (m * m - eps2) / PI;
        if o < 0.0 { return None; }
        o
    } else { f32::INFINITY };
    let ov = overlap_bounded(s1.surrogate(), epsilon, poles2, max_unscaled)? * PI + eps2;
    let out = ov.sqrt() * penalty;
    debug_assert!({
        let full = crate::quantify::quantify_collision_poly_poly(s1, s2);
        (full - out).abs() <= 1e-3 * full.abs()
    }, "lanes result differs from scalar");
    Some(out)
}
