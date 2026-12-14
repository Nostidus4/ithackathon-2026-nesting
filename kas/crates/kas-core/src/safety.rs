//! Safety post-processing: bounds clamp and the demo-checker workaround (port of
//! `oracle_repair.preventive_jitter`).  The demo checker's `ft` treats parallel edges with
//! overlapping bboxes as intersecting (research/03_checker_analysis.md section 11); a distinct
//! tiny rotation (1e-8 .. 5e-8 rad) about each piece centroid breaks exact parallelism.

use crate::geom::{bbox, bbox_dist, parallel_false_positive};
use crate::model::*;

pub const JIT_LO: f64 = 1e-8;
pub const JIT_HI: f64 = 5e-8;
pub const JIT_MARGIN: f64 = 2.0;

#[derive(Clone, Debug, Default)]
pub struct ClampReport {
    pub n_fixed: usize,
    pub n_unfixable: usize,
    pub max_shift: f64,
}

/// Rigidly shift pieces that protrude from [0,L]x[0,W] by at most `max_protrusion` (1e-3).
/// Pieces protruding more are left untouched (and counted in `n_unfixable`).
pub fn clamp_into_sheet(inst: &Instance, lay: &mut Layout) -> ClampReport {
    clamp_into_sheet_tol(inst, lay, 1e-3)
}

pub fn clamp_into_sheet_tol(inst: &Instance, lay: &mut Layout, max_protrusion: f64) -> ClampReport {
    let mut rep = ClampReport::default();
    for p in lay.placements.iter_mut() {
        let t = &inst.pieces[p.type_index as usize];
        let b = match t.radius() {
            Some(r) => [p.tx - r, p.ty - r, p.tx + r, p.ty + r],
            None => bbox(&materialise(inst, p)),
        };
        let sx = if b[0] < 0.0 {
            -b[0]
        } else if b[2] > inst.l {
            inst.l - b[2]
        } else {
            0.0
        };
        let sy = if b[1] < 0.0 {
            -b[1]
        } else if b[3] > inst.w {
            inst.w - b[3]
        } else {
            0.0
        };
        if sx == 0.0 && sy == 0.0 {
            continue;
        }
        if sx.abs() > max_protrusion || sy.abs() > max_protrusion {
            rep.n_unfixable += 1;
            continue;
        }
        p.tx += sx;
        p.ty += sy;
        rep.n_fixed += 1;
        rep.max_shift = rep.max_shift.max(sx.abs().max(sy.abs()));
    }
    rep
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn f64(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
}

/// Greedy colouring: pieces whose bboxes are within `margin` get different levels.
fn levels(boxes: &[[f64; 4]], margin: f64, nlev: usize, seed: u64) -> Vec<usize> {
    let n = boxes.len();
    let mut rng = Rng(seed ^ 0xA5A5_5A5A_1234_5678);
    let mut order: Vec<usize> = (0..n).collect();
    for i in (1..n).rev() {
        order.swap(i, rng.below(i + 1));
    }
    let mut lev = vec![usize::MAX; n];
    // x-sorted index for neighbour search
    let mut by_x: Vec<usize> = (0..n).collect();
    by_x.sort_by(|&a, &b| boxes[a][0].total_cmp(&boxes[b][0]));
    let xs: Vec<f64> = by_x.iter().map(|&i| boxes[i][0]).collect();
    let maxw = boxes.iter().map(|b| b[2] - b[0]).fold(0.0, f64::max);
    for &i in &order {
        let b = boxes[i];
        let mut used = vec![0u32; nlev];
        let start = xs.partition_point(|&x| x < b[0] - margin - maxw);
        for &j in &by_x[start..] {
            if boxes[j][0] > b[2] + margin {
                break;
            }
            if lev[j] != usize::MAX
                && boxes[j][0] <= b[2] + margin
                && boxes[j][2] >= b[0] - margin
                && boxes[j][1] <= b[3] + margin
                && boxes[j][3] >= b[1] - margin
            {
                used[lev[j]] += 1;
            }
        }
        let mut best = (f64::INFINITY, 0usize);
        for (k, &u) in used.iter().enumerate() {
            let s = u as f64 + rng.f64() * 0.5;
            if s < best.0 {
                best = (s, k);
            }
        }
        lev[i] = best.1;
    }
    lev
}

#[derive(Clone, Debug, Default)]
pub struct JitterReport {
    pub n_rotated: usize,
    pub max_disp: f64,
}

/// Give every polygon a distinct tiny extra rotation (levels spaced 1e-9 rad apart; nearby pieces
/// never share a level).  If the rotated bbox leaves the (original) bbox-limit it is shifted back.
pub fn preventive_jitter(inst: &Instance, lay: &mut Layout, seed: u64) -> JitterReport {
    let n = lay.placements.len();
    let orig: Vec<Vec<P2>> = lay.placements.iter().map(|p| materialise(inst, p)).collect();
    let boxes: Vec<[f64; 4]> = lay
        .placements
        .iter()
        .zip(&orig)
        .map(|(p, v)| match inst.pieces[p.type_index as usize].radius() {
            Some(r) => [p.tx - r, p.ty - r, p.tx + r, p.ty + r],
            None => bbox(v),
        })
        .collect();
    let nlev = ((JIT_HI - JIT_LO) / 1e-9).round() as usize + 1;
    let lev = levels(&boxes, JIT_MARGIN, nlev, seed);
    let mut rep = JitterReport::default();
    for k in 0..n {
        let p = &mut lay.placements[k];
        if inst.pieces[p.type_index as usize].is_circle() {
            continue;
        }
        let delta = JIT_LO + lev[k] as f64 * (JIT_HI - JIT_LO) / (nlev - 1) as f64;
        let mut q = *p;
        q.theta += delta;
        let v = materialise(inst, &q);
        let b0 = bbox(&orig[k]);
        let b = bbox(&v);
        let lim = [b0[0].min(0.0), b0[1].min(0.0), b0[2].max(inst.l), b0[3].max(inst.w)];
        let (mut sx, mut sy) = (0.0, 0.0);
        if b[0] < lim[0] {
            sx = lim[0] - b[0];
        } else if b[2] > lim[2] {
            sx = lim[2] - b[2];
        }
        if b[1] < lim[1] {
            sy = lim[1] - b[1];
        } else if b[3] > lim[3] {
            sy = lim[3] - b[3];
        }
        q.tx += sx;
        q.ty += sy;
        let v = materialise(inst, &q);
        let disp = v.iter().zip(&orig[k]).map(|(a, o)| (a.x - o.x).abs().max((a.y - o.y).abs())).fold(0.0, f64::max);
        rep.max_disp = rep.max_disp.max(disp);
        rep.n_rotated += 1;
        *p = q;
    }
    rep
}

/// Pairs (indices into `lay.placements`) that would trigger the demo checker's parallel-edge
/// false positive (approximation: uses our materialised vertices, the checker rebuilds them from
/// x,y,rot).  Candidate pairs are bbox-near (margin 2.0).
pub fn parallel_risk_pairs(inst: &Instance, lay: &Layout) -> Vec<(u32, u32)> {
    let verts: Vec<Vec<P2>> = lay.placements.iter().map(|p| materialise(inst, p)).collect();
    let boxes: Vec<[f64; 4]> = verts.iter().map(|v| bbox(v)).collect();
    let n = verts.len();
    let mut order: Vec<usize> = (0..n).collect();
    order.sort_by(|&a, &b| boxes[a][0].total_cmp(&boxes[b][0]));
    let maxw = boxes.iter().map(|b| b[2] - b[0]).fold(0.0, f64::max);
    let xs: Vec<f64> = order.iter().map(|&i| boxes[i][0]).collect();
    let mut out = vec![];
    for i in 0..n {
        if inst.pieces[lay.placements[i].type_index as usize].is_circle() {
            continue;
        }
        let start = xs.partition_point(|&x| x < boxes[i][0] - 1e-5 - maxw);
        for &j in &order[start..] {
            if boxes[j][0] > boxes[i][2] + 1e-5 {
                break;
            }
            if j <= i || inst.pieces[lay.placements[j].type_index as usize].is_circle() {
                continue;
            }
            if bbox_dist(&boxes[i], &boxes[j]) > 1e-5 {
                continue;
            }
            if parallel_false_positive(&verts[i], &verts[j]) {
                out.push((i as u32, j as u32));
            }
        }
    }
    out
}

#[derive(Clone, Debug)]
pub struct Finalized {
    /// Official output text (10 decimals) for the chosen layout.
    pub text: String,
    pub layout: Layout,
    pub report: crate::validate::Report,
    pub jittered: bool,
}

/// clamp -> jitter -> render -> re-parse the rendered text -> validate (the file we would write).
/// Falls back to the un-jittered layout, then to the empty layout, so the returned text is always
/// valid for the exact validator.  Only complete kits are kept.
pub fn finalize_layout(inst: &Instance, lay: &Layout, seed: u64) -> Finalized {
    let base = lay.complete_sets(inst);
    let try_one = |l: &Layout| -> Option<(String, crate::validate::Report)> {
        let text = crate::io::output_to_string(inst, l, 10);
        let doc: serde_json::Value = serde_json::from_str(&text).ok()?;
        let rep = crate::validate::validate(inst, &doc);
        rep.valid.then_some((text, rep))
    };
    let mut clamped = base.clone();
    clamp_into_sheet(inst, &mut clamped);
    let mut jit = clamped.clone();
    preventive_jitter(inst, &mut jit, seed);
    if let Some((text, report)) = try_one(&jit) {
        return Finalized { text, layout: jit, report, jittered: true };
    }
    if let Some((text, report)) = try_one(&clamped) {
        return Finalized { text, layout: clamped, report, jittered: false };
    }
    let empty = Layout::default();
    let (text, report) = try_one(&empty).expect("empty layout is valid");
    Finalized { text, layout: empty, report, jittered: false }
}
