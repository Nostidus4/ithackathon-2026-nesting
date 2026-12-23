//! V3-D15 variant B: LP compaction of an assembled sheet (Li & Milenkovic style, translation only).
//!
//! Every piece is split once into convex parts (ear clipping + greedy merge of neighbouring parts while the union
//! stays convex).  For each pair of parts of different pieces that are closer than `R` the line through their closest
//! points is a separating line; requiring the pieces to stay on their sides, offset by `tg`, is a constraint that is
//! LINEAR in the two pieces' translations and valid for any translation (the plane stays separating):
//!     n . (tB - tA) >= tg - d0 .
//! One LP over all translations minimises the right extent `E` (plus a tiny left-push term) with a trust region
//! `|t| <= trust` (so pairs farther than `R = tg + 2*sqrt(2)*trust` cannot collide), y inside the sheet, x >= 0.
//! The step is applied, verified with the exact distance (halved up to twice if a pair is closer than `verify_gap`)
//! and the LP is linearised again until the gain of an iteration is below `min_gain`.  Interior point solver:
//! `clarabel`.  The result is never accepted without the exact check; on failure the last verified state is kept.

use clarabel::algebra::CscMatrix;
use clarabel::solver::{DefaultSettings, DefaultSolver, IPSolver, SolverStatus, SupportedConeT};
use kas_core::geom::{bbox, bbox_dist, exact_polygon_distance};
use kas_core::model::{materialise_proxy as materialise, Instance, Layout, P2};
use std::time::Instant;

const Y_MARGIN: f64 = 0.003;

#[derive(Clone, Debug)]
pub struct LpParams {
    /// trust region (mm) per coordinate and iteration
    pub trust: f64,
    /// separation required by the LP constraints (mm)
    pub tg: f64,
    /// the exact check after each step requires every pair >= this
    pub verify_gap: f64,
    pub min_gain: f64,
    pub max_iters: usize,
    pub stop_at: Option<f64>,
    pub deadline: Option<Instant>,
    /// V3-D25: inward margin (mm) of the left-wall bound (clarabel returns x=-2e-9 which the exact check rejects); env KAS_LP_WALL, default 0 = old
    pub wall_margin: f64,
    /// V3-D25: set by another thread to stop the iteration early (the best verified layout so far is returned)
    pub cancel: Option<std::sync::Arc<std::sync::atomic::AtomicBool>>,
    /// V3-D28 diagnostic: keep the row duals of every solved LP in `LpStats::dumps` (default off)
    pub want_duals: bool,
}

impl Default for LpParams {
    fn default() -> LpParams {
        LpParams { trust: 5.0, tg: 1.002, verify_gap: 1.0015, min_gain: 0.05, max_iters: 60, stop_at: None, deadline: None, want_duals: false, wall_margin: std::env::var("KAS_LP_WALL").ok().and_then(|v| v.parse().ok()).unwrap_or(0.0), cancel: None }
    }
}

#[derive(Clone, Debug, Default)]
pub struct LpStats {
    pub extent_before: f64,
    pub extent_after: f64,
    pub iters: usize,
    pub max_rows: usize,
    pub secs: f64,
    pub timed_out: bool,
    pub rejected_steps: usize,
    pub gains: Vec<f64>,
    pub dumps: Vec<DualDump>,
}

/// V3-D28: duals (row prices) of one solved LP.  Pair rows are `nx*(txA-txB) + ny*(tyA-tyB) <= rhs` (n points A -> B).
#[derive(Clone, Debug, Default)]
pub struct DualDump {
    pub extent_before: f64,
    pub gain: f64,
    pub n_pair_rows: usize,
    /// (piece a, piece b, nx, ny, dual z, slack s, d0 = current distance of the two convex parts)
    pub pairs: Vec<(u32, u32, f64, f64, f64, f64, f64)>,
    /// per piece: dual of the extent row (0 if no row), x upper bound, x lower bound, y upper, y lower
    pub piece: Vec<[f64; 5]>,
    /// per piece: true if the x lower bound is the left wall (not the trust region)
    pub xlo_wall: Vec<bool>,
    /// sum of the duals of the extent rows
    pub z_ext_sum: f64,
}

fn cross(o: P2, a: P2, b: P2) -> f64 {
    (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)
}

fn area2(v: &[P2]) -> f64 {
    let n = v.len();
    (0..n).map(|i| v[i].x * v[(i + 1) % n].y - v[(i + 1) % n].x * v[i].y).sum()
}

fn in_tri(p: P2, a: P2, b: P2, c: P2) -> bool {
    let e = -1e-9;
    cross(a, b, p) >= e && cross(b, c, p) >= e && cross(c, a, p) >= e
}

/// Ear clipping of a simple polygon given CCW; returns index triples (into `v`).
fn triangulate(v: &[P2]) -> Vec<[usize; 3]> {
    let mut idx: Vec<usize> = (0..v.len()).collect();
    let mut tris = vec![];
    let mut guard = 0;
    while idx.len() > 3 && guard < 10 * v.len() * v.len() + 10 {
        guard += 1;
        let m = idx.len();
        let mut clipped = false;
        for k in 0..m {
            let (ia, ib, ic) = (idx[(k + m - 1) % m], idx[k], idx[(k + 1) % m]);
            let (a, b, c) = (v[ia], v[ib], v[ic]);
            let cr = cross(a, b, c);
            if cr.abs() < 1e-12 {
                // collinear: drop the middle vertex (covered by the neighbours)
                idx.remove(k);
                clipped = true;
                break;
            }
            if cr < 0.0 {
                continue;
            }
            let blocked = idx.iter().any(|&j| j != ia && j != ib && j != ic && in_tri(v[j], a, b, c) && v[j] != a && v[j] != b && v[j] != c);
            if !blocked {
                tris.push([ia, ib, ic]);
                idx.remove(k);
                clipped = true;
                break;
            }
        }
        if !clipped {
            // numerical degeneracy: drop the flattest vertex
            let m = idx.len();
            let k = (0..m)
                .min_by(|&x, &y| {
                    let f = |k: usize| cross(v[idx[(k + m - 1) % m]], v[idx[k]], v[idx[(k + 1) % m]]).abs();
                    f(x).total_cmp(&f(y))
                })
                .unwrap();
            idx.remove(k);
        }
    }
    if idx.len() == 3 && cross(v[idx[0]], v[idx[1]], v[idx[2]]) > 1e-12 {
        tris.push([idx[0], idx[1], idx[2]]);
    }
    tris
}

fn is_convex(v: &[P2], idx: &[usize]) -> bool {
    let m = idx.len();
    (0..m).all(|k| cross(v[idx[k]], v[idx[(k + 1) % m]], v[idx[(k + 2) % m]]) >= -1e-9)
}

/// Convex parts (vertex lists, CCW) whose union is the polygon.  Falls back to the convex hull-free single part
/// (the polygon itself) only if triangulation produced nothing (cannot happen for simple polygons).
pub fn convex_parts(poly: &[P2]) -> Vec<Vec<P2>> {
    let mut v: Vec<P2> = poly.to_vec();
    if area2(&v) < 0.0 {
        v.reverse();
    }
    let mut parts: Vec<Vec<usize>> = triangulate(&v).into_iter().map(|t| t.to_vec()).collect();
    if parts.is_empty() {
        return vec![v];
    }
    loop {
        let mut merged = false;
        'outer: for a in 0..parts.len() {
            for b in a + 1..parts.len() {
                let (pa, pb) = (&parts[a], &parts[b]);
                let (na, nb) = (pa.len(), pb.len());
                for i in 0..na {
                    let (u, w) = (pa[i], pa[(i + 1) % na]);
                    // shared edge: b contains (w, u) consecutively
                    if let Some(j) = (0..nb).find(|&j| pb[j] == w && pb[(j + 1) % nb] == u) {
                        // a rotated to start at w, ending at u
                        let a_rot: Vec<usize> = (0..na).map(|k| pa[(i + 1 + k) % na]).collect();
                        // b rotated to start at u (index j+1), ending at w
                        let b_rot: Vec<usize> = (0..nb).map(|k| pb[(j + 1 + k) % nb]).collect();
                        let mut m = a_rot.clone();
                        m.extend_from_slice(&b_rot[1..nb - 1]);
                        if is_convex(&v, &m) {
                            parts[a] = m;
                            parts.remove(b);
                            merged = true;
                            break 'outer;
                        }
                    }
                }
            }
        }
        if !merged {
            break;
        }
    }
    parts.into_iter().map(|p| p.into_iter().map(|i| v[i]).collect()).collect()
}

pub(crate) fn closest_on_seg(p: P2, a: P2, b: P2) -> P2 {
    let (dx, dy) = (b.x - a.x, b.y - a.y);
    let dd = dx * dx + dy * dy;
    let t = if dd == 0.0 { 0.0 } else { (((p.x - a.x) * dx + (p.y - a.y) * dy) / dd).clamp(0.0, 1.0) };
    P2::new(a.x + t * dx, a.y + t * dy)
}

/// (squared distance, point on a, point on b) between two disjoint convex polygons (vertex-edge candidates).
fn closest_convex(a: &[P2], b: &[P2]) -> (f64, P2, P2) {
    let mut best = (f64::INFINITY, P2::default(), P2::default());
    for &p in a {
        for j in 0..b.len() {
            let q = closest_on_seg(p, b[j], b[(j + 1) % b.len()]);
            let d = (p.x - q.x).powi(2) + (p.y - q.y).powi(2);
            if d < best.0 {
                best = (d, p, q);
            }
        }
    }
    for &p in b {
        for j in 0..a.len() {
            let q = closest_on_seg(p, a[j], a[(j + 1) % a.len()]);
            let d = (p.x - q.x).powi(2) + (p.y - q.y).powi(2);
            if d < best.0 {
                best = (d, q, p);
            }
        }
    }
    best
}

pub(crate) fn shifted(v: &[P2], dx: f64, dy: f64) -> Vec<P2> {
    v.iter().map(|q| P2 { x: q.x + dx, y: q.y + dy }).collect()
}

struct Piece {
    poly: Vec<P2>,
    bb: [f64; 4],
    parts: Vec<Vec<P2>>,
    part_bb: Vec<[f64; 4]>,
}

/// Compact `lay` by iterated LP.  Returns the layout (translations only changed) and statistics.
pub fn lp_compact(inst: &Instance, lay: &Layout, p: &LpParams) -> (Layout, LpStats) {
    let t0 = Instant::now();
    let n = lay.placements.len();
    let pieces: Vec<Piece> = lay
        .placements
        .iter()
        .map(|pl| {
            let poly = materialise(inst, pl);
            let parts = convex_parts(&poly);
            let part_bb = parts.iter().map(|q| bbox(q)).collect();
            Piece { bb: bbox(&poly), poly, parts, part_bb }
        })
        .collect();
    let mut st = LpStats::default();
    if n == 0 {
        return (lay.clone(), st);
    }
    let mut off = vec![(0.0f64, 0.0f64); n];
    let cur_bb = |off: &Vec<(f64, f64)>, i: usize| [pieces[i].bb[0] + off[i].0, pieces[i].bb[1] + off[i].1, pieces[i].bb[2] + off[i].0, pieces[i].bb[3] + off[i].1];
    let extent = |off: &Vec<(f64, f64)>| (0..n).map(|i| pieces[i].bb[2] + off[i].0).fold(f64::NEG_INFINITY, f64::max);
    let mut ext = extent(&off);
    st.extent_before = ext;
    let r_near = p.tg + 2.0 * std::f64::consts::SQRT_2 * p.trust + 0.01;

    'iter: for _ in 0..p.max_iters {
        if p.stop_at.is_some_and(|s| ext <= s) || p.cancel.as_ref().is_some_and(|c| c.load(std::sync::atomic::Ordering::Relaxed)) {
            break;
        }
        let remaining = p.deadline.map(|d| d.saturating_duration_since(Instant::now()).as_secs_f64());
        if remaining.is_some_and(|r| r < 0.05) {
            st.timed_out = true;
            break;
        }
        // ---- constraints
        let bbs: Vec<[f64; 4]> = (0..n).map(|i| cur_bb(&off, i)).collect();
        let (mut rows, mut cols, mut vals, mut rhs) = (vec![], vec![], vec![], vec![]);
        let mut nrow = 0usize;
        let mut pair_meta: Vec<(u32, u32, f64, f64, f64)> = vec![];
        let mut order: Vec<usize> = (0..n).collect();
        order.sort_by(|&a, &b| bbs[a][0].total_cmp(&bbs[b][0]));
        for (ka, &i) in order.iter().enumerate() {
            for &j in &order[ka + 1..] {
                if bbs[j][0] > bbs[i][2] + r_near {
                    break;
                }
                if bbox_dist(&bbs[i], &bbs[j]) >= r_near {
                    continue;
                }
                let (a, b) = if i < j { (i, j) } else { (j, i) };
                let (dxr, dyr) = (off[b].0 - off[a].0, off[b].1 - off[a].1);
                for (pa, ba) in pieces[a].parts.iter().zip(&pieces[a].part_bb) {
                    for (pb, bb_) in pieces[b].parts.iter().zip(&pieces[b].part_bb) {
                        let bs = [bb_[0] + dxr, bb_[1] + dyr, bb_[2] + dxr, bb_[3] + dyr];
                        if bbox_dist(ba, &bs) >= r_near {
                            continue;
                        }
                        let pbs = shifted(pb, dxr, dyr);
                        let (d2, qa, qb) = closest_convex(pa, &pbs);
                        let d0 = d2.sqrt();
                        if d0 >= r_near || d0 < 1e-9 {
                            continue;
                        }
                        let (nx, ny) = ((qb.x - qa.x) / d0, (qb.y - qa.y) / d0);
                        // n.tA - n.tB <= d0 - min(tg, d0)
                        rows.extend_from_slice(&[nrow; 4]);
                        cols.extend_from_slice(&[2 * a, 2 * a + 1, 2 * b, 2 * b + 1]);
                        vals.extend_from_slice(&[nx, ny, -nx, -ny]);
                        rhs.push(d0 - p.tg.min(d0));
                        if p.want_duals {
                            pair_meta.push((a as u32, b as u32, nx, ny, d0));
                        }
                        nrow += 1;
                    }
                }
            }
        }
        // extent rows: tx_i - E <= -xmax_i for pieces that can still define the extent
        let ev = 2 * n;
        let n_pair_rows = nrow;
        let mut ext_rows: Vec<usize> = vec![];
        for i in 0..n {
            if bbs[i][2] >= ext - 2.0 * p.trust - 1e-6 {
                ext_rows.push(i);
                rows.extend_from_slice(&[nrow; 2]);
                cols.extend_from_slice(&[2 * i, ev]);
                vals.extend_from_slice(&[1.0, -1.0]);
                rhs.push(-bbs[i][2]);
                nrow += 1;
            }
        }
        // bounds as rows: x <= hi, -x <= -lo
        let mut bound = |k: usize, lo: f64, hi: f64, rows: &mut Vec<usize>, cols: &mut Vec<usize>, vals: &mut Vec<f64>, rhs: &mut Vec<f64>| {
            rows.push(nrow);
            cols.push(k);
            vals.push(1.0);
            rhs.push(hi);
            nrow += 1;
            rows.push(nrow);
            cols.push(k);
            vals.push(-1.0);
            rhs.push(-lo);
            nrow += 1;
        };
        for i in 0..n {
            let b = bbs[i];
            let lox = (-p.trust).max(-b[0]);
            let loy = (-p.trust).max(Y_MARGIN - b[1]).min(0.0);
            let hiy = p.trust.min(self_w(inst) - Y_MARGIN - b[3]).max(0.0);
            bound(2 * i, if p.wall_margin > 0.0 { lox + p.wall_margin } else { lox.min(0.0) }, p.trust, &mut rows, &mut cols, &mut vals, &mut rhs);
            bound(2 * i + 1, loy, hiy, &mut rows, &mut cols, &mut vals, &mut rhs);
        }
        st.max_rows = st.max_rows.max(nrow);
        let a = CscMatrix::new_from_triplets(nrow, 2 * n + 1, rows, cols, vals);
        let mut q = vec![0.0; 2 * n + 1];
        q[ev] = 1.0;
        for i in 0..n {
            q[2 * i] = 1e-4 / n as f64;
        }
        let pm = CscMatrix::zeros((2 * n + 1, 2 * n + 1));
        let mut set = DefaultSettings::default();
        set.verbose = false;
        set.max_iter = 200;
        if let Some(r) = remaining {
            set.time_limit = (r * 0.9).max(0.05);
        }
        let cones = [SupportedConeT::NonnegativeConeT(nrow)];
        let Ok(mut solver) = DefaultSolver::new(&pm, &q, &a, &rhs, &cones, set) else { break };
        solver.solve();
        if !matches!(solver.solution.status, SolverStatus::Solved | SolverStatus::AlmostSolved) {
            st.timed_out = matches!(solver.solution.status, SolverStatus::MaxTime);
            break;
        }
        let x = solver.solution.x.clone();
        let mut pending_dump = if p.want_duals {
            let (z, sl) = (&solver.solution.z, &solver.solution.s);
            let bstart = n_pair_rows + ext_rows.len();
            let mut piece = vec![[0.0f64; 5]; n];
            let mut xlo_wall = vec![false; n];
            for (k, &i) in ext_rows.iter().enumerate() {
                piece[i][0] = z[n_pair_rows + k];
            }
            for i in 0..n {
                for t in 0..4 {
                    piece[i][1 + t] = z[bstart + 4 * i + t];
                }
                xlo_wall[i] = -bbs[i][0] > -p.trust + 1e-9;
            }
            Some(DualDump {
                extent_before: ext,
                gain: 0.0,
                n_pair_rows,
                pairs: pair_meta.iter().enumerate().map(|(r, m)| (m.0, m.1, m.2, m.3, z[r], sl[r], m.4)).collect(),
                piece,
                xlo_wall,
                z_ext_sum: ext_rows.iter().enumerate().map(|(k, _)| z[n_pair_rows + k]).sum(),
            })
        } else {
            None
        };
        // ---- apply with exact verification (halve the step if needed)
        if let Some(mut d) = pending_dump.take() {
            d.gain = f64::NAN; // set after a successful (verified) step; NaN = step rejected
            st.dumps.push(d);
        }
        let mut alpha = 1.0;
        for _try in 0..3 {
            let new_off: Vec<(f64, f64)> = (0..n).map(|i| (off[i].0 + alpha * x[2 * i], off[i].1 + alpha * x[2 * i + 1])).collect();
            if verify(&pieces, &new_off, p.verify_gap, inst) {
                let ne = extent(&new_off);
                let gain = ext - ne;
                st.gains.push(gain);
                if let Some(d) = st.dumps.last_mut() {
                    d.gain = gain;
                }
                st.iters += 1;
                if gain > 0.0 {
                    off = new_off;
                    ext = ne;
                }
                if gain < p.min_gain {
                    break 'iter;
                }
                continue 'iter;
            }
            st.rejected_steps += 1;
            alpha *= 0.5;
        }
        break;
    }
    st.extent_after = ext;
    st.secs = t0.elapsed().as_secs_f64();
    let mut out = lay.clone();
    for (pl, o) in out.placements.iter_mut().zip(&off) {
        pl.tx += o.0;
        pl.ty += o.1;
    }
    (out, st)
}

fn self_w(inst: &Instance) -> f64 {
    inst.w
}

/// Exact check of all piece pairs whose bboxes are within `gap`, plus the sheet limits.
fn verify(pieces: &[Piece], off: &[(f64, f64)], gap: f64, inst: &Instance) -> bool {
    let n = pieces.len();
    let polys: Vec<Vec<P2>> = (0..n).map(|i| shifted(&pieces[i].poly, off[i].0, off[i].1)).collect();
    let bbs: Vec<[f64; 4]> = polys.iter().map(|v| bbox(v)).collect();
    let mut order: Vec<usize> = (0..n).collect();
    order.sort_by(|&a, &b| bbs[a][0].total_cmp(&bbs[b][0]));
    for (ka, &i) in order.iter().enumerate() {
        let b = bbs[i];
        if b[0] < -1e-9 || b[1] < Y_MARGIN - 1e-6 || b[3] > inst.w - Y_MARGIN + 1e-6 {
            if std::env::var("KAS_LPX_DEBUG").is_ok() {
                eprintln!("verify: piece {i} outside sheet bb={b:?}");
            }
            return false;
        }
        for &j in &order[ka + 1..] {
            if bbs[j][0] > b[2] + gap {
                break;
            }
            if bbox_dist(&b, &bbs[j]) >= gap {
                continue;
            }
            let dd = exact_polygon_distance(&polys[i], &polys[j], gap);
            if dd < gap {
                if std::env::var("KAS_LPX_DEBUG").is_ok() {
                    eprintln!("verify: pair {i},{j} dist {dd}");
                }
                return false;
            }
        }
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn convex_parts_cover_area_and_are_convex() {
        // L shape and a comb
        let shapes: Vec<Vec<P2>> = vec![
            vec![P2::new(0.0, 0.0), P2::new(40.0, 0.0), P2::new(40.0, 10.0), P2::new(10.0, 10.0), P2::new(10.0, 30.0), P2::new(0.0, 30.0)],
            vec![
                P2::new(0.0, 0.0), P2::new(30.0, 0.0), P2::new(30.0, 20.0), P2::new(25.0, 20.0), P2::new(25.0, 5.0), P2::new(20.0, 5.0),
                P2::new(20.0, 20.0), P2::new(10.0, 20.0), P2::new(10.0, 5.0), P2::new(5.0, 5.0), P2::new(5.0, 20.0), P2::new(0.0, 20.0),
            ],
        ];
        for s in shapes {
            let want = area2(&s).abs() / 2.0;
            let parts = convex_parts(&s);
            let got: f64 = parts.iter().map(|q| area2(q) / 2.0).sum();
            assert!((got - want).abs() < 1e-6, "{got} vs {want}");
            for q in &parts {
                let idx: Vec<usize> = (0..q.len()).collect();
                assert!(is_convex(q, &idx));
            }
        }
    }

    #[test]
    fn lp_and_slp_are_valid_and_shorten() {
        use crate::compact::tests::{extent, inst, loose, min_gap};
        let inst = inst();
        let lay = loose(&inst);
        let e0 = extent(&inst, &lay);
        let (a, sa) = lp_compact(&inst, &lay, &LpParams::default());
        assert!(min_gap(&inst, &a) >= 1.0015 - 1e-6, "{}", min_gap(&inst, &a));
        assert!(sa.extent_after < e0 - 10.0 && (extent(&inst, &a) - sa.extent_after).abs() < 1e-6, "{sa:?}");
        let (a2, _) = lp_compact(&inst, &lay, &LpParams::default());
        assert_eq!(a.placements, a2.placements, "deterministic");
        for rot in [false, true] {
            let (b, sb) = crate::slp::slp_compact(&inst, &lay, &crate::slp::SlpParams::new(rot));
            assert!(min_gap(&inst, &b) >= 1.0015 - 1e-6, "rot={rot} gap {}", min_gap(&inst, &b));
            assert!(sb.extent_after <= e0 + 1e-9 && sb.extent_after < e0 - 5.0, "rot={rot} {sb:?}");
        }
    }
}
