//! V3-D15 variant C: sequential LP compaction with rotation (Milenkovic style small-motion model).
//!
//! Per piece variables (dx, dy, dtheta) about the piece centroid (= the placement anchor, so applying a step is
//! `tx += dx, ty += dy, theta += dtheta` and exact).  A point p of piece i moves to first order by
//! `v_i(p) = dt_i + dtheta_i * J (p - c_i)`, `J(x, y) = (-y, x)`.  For two convex parts a (piece A) and b (piece B)
//! closer than the reach radius, every vertex p of a gets the nearest point q on b and the direction `e = (p-q)/|p-q|`
//! (and vice versa): `d + e . (v_A(p) - v_B(q)) >= tg + drift`, with `drift = theta_max^2/2 (r_A + r_B)` covering the
//! second-order arc error.  Sheet edges and the extent are vertex constraints of the same kind.  Minimise the extent
//! `E` with trust region `|dt| <= trust`, `|dtheta| <= rot_trust`; apply, verify exactly (halve the step up to twice),
//! re-linearise until the gain per iteration is < `min_gain`.  Circles (proxy polygons) are not rotated.
//! With `rotate = false` the same model gives a translation-only SLP (vertex-to-feature constraints).

use crate::lp::{closest_on_seg, convex_parts};
use clarabel::algebra::CscMatrix;
use clarabel::solver::{DefaultSettings, DefaultSolver, IPSolver, SolverStatus, SupportedConeT};
use kas_core::geom::{bbox, bbox_dist, exact_polygon_distance};
use kas_core::model::{materialise_proxy as materialise, Instance, Layout, Placement, P2};
use std::time::Instant;

const Y_MARGIN: f64 = 0.003;
/// the LP variable for rotation is `dtheta * RS` (mm-like scale for the interior point solver)
const RS: f64 = 100.0;

#[derive(Clone, Debug)]
pub struct SlpParams {
    pub trust: f64,
    /// radians
    pub rot_trust: f64,
    pub tg: f64,
    pub verify_gap: f64,
    pub min_gain: f64,
    pub max_iters: usize,
    pub rotate: bool,
    pub stop_at: Option<f64>,
    pub deadline: Option<Instant>,
    pub cancel: Option<std::sync::Arc<std::sync::atomic::AtomicBool>>,
}

impl SlpParams {
    pub fn new(rotate: bool) -> SlpParams {
        let env = |k: &str, d: f64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d);
        SlpParams { trust: env("KAS_SLP_TRUST", 3.0), rot_trust: env("KAS_SLP_ROT_DEG", 0.15).to_radians(), tg: 1.002, verify_gap: 1.0015, min_gain: 0.05, max_iters: 80, rotate, stop_at: None, deadline: None, cancel: None }
    }
}

#[derive(Clone, Debug, Default)]
pub struct SlpStats {
    pub extent_before: f64,
    pub extent_after: f64,
    pub iters: usize,
    pub max_rows: usize,
    pub secs: f64,
    pub timed_out: bool,
    pub rejected_steps: usize,
}

struct Body {
    /// convex parts in the body frame (P - G, unrotated)
    parts: Vec<Vec<P2>>,
    /// max distance of any vertex from the centroid
    r: f64,
    circle: bool,
}

fn to_world(v: &[P2], pl: &Placement) -> Vec<P2> {
    let (s, c) = pl.theta.sin_cos();
    v.iter().map(|p| P2::new(c * p.x - s * p.y + pl.tx, s * p.x + c * p.y + pl.ty)).collect()
}

fn to_body(v: &[P2], pl: &Placement) -> Vec<P2> {
    let (s, c) = pl.theta.sin_cos();
    v.iter()
        .map(|p| {
            let (dx, dy) = (p.x - pl.tx, p.y - pl.ty);
            P2::new(c * dx + s * dy, -s * dx + c * dy)
        })
        .collect()
}

/// nearest point of convex polygon `b` to `p` (on its boundary; p assumed outside)
fn nearest(p: P2, b: &[P2]) -> (f64, P2) {
    let mut best = (f64::INFINITY, P2::default());
    for j in 0..b.len() {
        let q = closest_on_seg(p, b[j], b[(j + 1) % b.len()]);
        let d2 = (p.x - q.x).powi(2) + (p.y - q.y).powi(2);
        if d2 < best.0 {
            best = (d2, q);
        }
    }
    (best.0.sqrt(), best.1)
}

/// triplet builder of the constraint matrix `A x <= b`
#[derive(Default)]
struct Rows {
    r: Vec<usize>,
    c: Vec<usize>,
    v: Vec<f64>,
    b: Vec<f64>,
}

impl Rows {
    fn push(&mut self, entries: &[(usize, f64)], rhs: f64) {
        let row = self.b.len();
        for &(c, v) in entries {
            self.r.push(row);
            self.c.push(c);
            self.v.push(v);
        }
        self.b.push(rhs);
    }
}

pub fn slp_compact(inst: &Instance, lay: &Layout, p: &SlpParams) -> (Layout, SlpStats) {
    let t0 = Instant::now();
    let n = lay.placements.len();
    let mut st = SlpStats::default();
    if n == 0 {
        return (lay.clone(), st);
    }
    let bodies: Vec<Body> = lay
        .placements
        .iter()
        .map(|pl| {
            let w = materialise(inst, pl);
            let parts: Vec<Vec<P2>> = convex_parts(&w).iter().map(|q| to_body(q, pl)).collect();
            let r = parts.iter().flatten().map(|q| q.x.hypot(q.y)).fold(0.0, f64::max);
            Body { parts, r, circle: inst.pieces[pl.type_index as usize].is_circle() }
        })
        .collect();
    let sc = std::cell::Cell::new(1.0f64);
    let rot_of = |i: usize| if p.rotate && !bodies[i].circle { p.rot_trust * sc.get() } else { 0.0 };
    let trust = || p.trust * sc.get();
    let mut pls = lay.placements.clone();
    let extent_of = |pls: &Vec<Placement>| -> f64 {
        (0..n).map(|i| bodies[i].parts.iter().flat_map(|q| to_world(q, &pls[i])).map(|v| v.x).fold(f64::NEG_INFINITY, f64::max)).fold(f64::NEG_INFINITY, f64::max)
    };
    let mut ext = extent_of(&pls);
    st.extent_before = ext;
    let sqrt2 = std::f64::consts::SQRT_2;
    let reach = |i: usize| sqrt2 * trust() + rot_of(i) * bodies[i].r + 0.02;
    let drift = |i: usize| 0.5 * rot_of(i).powi(2) * bodies[i].r;
    let nv = if p.rotate { 3 } else { 2 };
    let ev = nv * n;
    let col = |i: usize, k: usize| nv * i + k;

    'iter: for _ in 0..p.max_iters {
        if p.stop_at.is_some_and(|s| ext <= s) || p.cancel.as_ref().is_some_and(|c| c.load(std::sync::atomic::Ordering::Relaxed)) {
            break;
        }
        let remaining = p.deadline.map(|d| d.saturating_duration_since(Instant::now()).as_secs_f64());
        if remaining.is_some_and(|r| r < 0.05) {
            st.timed_out = true;
            break;
        }
        // current world geometry
        let worlds: Vec<Vec<Vec<P2>>> = (0..n).map(|i| bodies[i].parts.iter().map(|q| to_world(q, &pls[i])).collect()).collect();
        let part_bb: Vec<Vec<[f64; 4]>> = worlds.iter().map(|ps| ps.iter().map(|q| bbox(q)).collect()).collect();
        let bbs: Vec<[f64; 4]> = part_bb
            .iter()
            .map(|v| v.iter().fold([f64::INFINITY, f64::INFINITY, f64::NEG_INFINITY, f64::NEG_INFINITY], |a, b| [a[0].min(b[0]), a[1].min(b[1]), a[2].max(b[2]), a[3].max(b[3])]))
            .collect();
        let mut rw = Rows::default();
        // vertex `pt` of piece `ia` against the nearest point `q` of piece `ib`:
        //   d + e.(vA(pt) - vB(q)) >= tg + drift   with e = (pt - q)/d
        let add = |rw: &mut Rows, ia: usize, ib: usize, pt: P2, q: P2, d: f64| {
            let (ex, ey) = ((pt.x - q.x) / d, (pt.y - q.y) / d);
            let mut e: Vec<(usize, f64)> = vec![(col(ia, 0), -ex), (col(ia, 1), -ey), (col(ib, 0), ex), (col(ib, 1), ey)];
            if p.rotate {
                // e . J(x - c) = -ex (y - cy) + ey (x - cx)
                let ja = -ex * (pt.y - pls[ia].ty) + ey * (pt.x - pls[ia].tx);
                let jb = -ex * (q.y - pls[ib].ty) + ey * (q.x - pls[ib].tx);
                if rot_of(ia) > 0.0 {
                    e.push((col(ia, 2), -ja / RS));
                }
                if rot_of(ib) > 0.0 {
                    e.push((col(ib, 2), jb / RS));
                }
            }
            // cross term: the foot point slides along the other piece's edge by up to 2 sqrt2 trust while it tilts
            let cross = (rot_of(ia) + rot_of(ib)) * (reach(ia) + reach(ib));
            // V3-D21: the margins must TIGHTEN the row (the old code added them, loosening it, which is why the exact
            // check rejected rotated steps).  A pair already at the gap (d <= tg + margin) keeps the zero step feasible
            // (rhs >= 0), the residual second-order error is left to the verify gap / step halving.
            let margin = drift(ia) + drift(ib) + cross;
            rw.push(&e, (d - p.tg - margin).max((d - p.tg).min(0.0).max(0.0)));
        };
        let mut order: Vec<usize> = (0..n).collect();
        order.sort_by(|&a, &b| bbs[a][0].total_cmp(&bbs[b][0]));
        for (ka, &i) in order.iter().enumerate() {
            for &j in &order[ka + 1..] {
                let rij = p.tg + reach(i) + reach(j);
                if bbs[j][0] > bbs[i][2] + rij {
                    break;
                }
                if bbox_dist(&bbs[i], &bbs[j]) >= rij {
                    continue;
                }
                for (pa, ba) in worlds[i].iter().zip(&part_bb[i]) {
                    for (pb, bb_) in worlds[j].iter().zip(&part_bb[j]) {
                        if bbox_dist(ba, bb_) >= rij {
                            continue;
                        }
                        for &v in pa {
                            let (d, q) = nearest(v, pb);
                            if d < rij && d > 1e-9 {
                                add(&mut rw, i, j, v, q, d);
                            }
                        }
                        for &v in pb {
                            let (d, q) = nearest(v, pa);
                            if d < rij && d > 1e-9 {
                                add(&mut rw, j, i, v, q, d);
                            }
                        }
                    }
                }
            }
        }
        // extent / sheet rows from vertices (first order, with drift) and trust region
        for i in 0..n {
            let (cx, cy) = (pls[i].tx, pls[i].ty);
            let ri = rot_of(i);
            let rc = reach(i);
            let dr = drift(i);
            let mut seen: Vec<P2> = vec![];
            for v in worlds[i].iter().flatten() {
                if seen.contains(v) {
                    continue;
                }
                seen.push(*v);
                let (jx, jy) = (-(v.y - cy), v.x - cx);
                if v.x >= ext - 2.0 * rc {
                    let mut e = vec![(col(i, 0), 1.0), (ev, -1.0)];
                    if ri > 0.0 {
                        e.push((col(i, 2), jx / RS));
                    }
                    rw.push(&e, -v.x - dr);
                }
                if v.x <= 2.0 * rc {
                    let mut e = vec![(col(i, 0), -1.0)];
                    if ri > 0.0 {
                        e.push((col(i, 2), -jx / RS));
                    }
                    rw.push(&e, v.x - dr);
                }
                if v.y <= Y_MARGIN + 2.0 * rc {
                    let mut e = vec![(col(i, 1), -1.0)];
                    if ri > 0.0 {
                        e.push((col(i, 2), -jy / RS));
                    }
                    rw.push(&e, v.y - Y_MARGIN - dr);
                }
                if v.y >= inst.w - Y_MARGIN - 2.0 * rc {
                    let mut e = vec![(col(i, 1), 1.0)];
                    if ri > 0.0 {
                        e.push((col(i, 2), jy / RS));
                    }
                    rw.push(&e, inst.w - Y_MARGIN - v.y - dr);
                }
            }
            for k in 0..2 {
                rw.push(&[(col(i, k), 1.0)], trust());
                rw.push(&[(col(i, k), -1.0)], trust());
            }
            if p.rotate {
                rw.push(&[(col(i, 2), 1.0)], ri * RS);
                rw.push(&[(col(i, 2), -1.0)], ri * RS);
            }
        }
        let nrow = rw.b.len();
        st.max_rows = st.max_rows.max(nrow);
        let a = CscMatrix::new_from_triplets(nrow, ev + 1, rw.r, rw.c, rw.v);
        let mut q = vec![0.0; ev + 1];
        q[ev] = 1.0;
        for i in 0..n {
            q[col(i, 0)] = 1e-4 / n as f64;
        }
        let pm = CscMatrix::zeros((ev + 1, ev + 1));
        let mut set = DefaultSettings::default();
        set.verbose = false;
        set.max_iter = 200;
        if let Some(r) = remaining {
            set.time_limit = (r * 0.9).max(0.05);
        }
        let cones = [SupportedConeT::NonnegativeConeT(nrow)];
        let Ok(mut solver) = DefaultSolver::new(&pm, &q, &a, &rw.b, &cones, set) else { break };
        solver.solve();
        if !matches!(solver.solution.status, SolverStatus::Solved | SolverStatus::AlmostSolved) {
            st.timed_out = matches!(solver.solution.status, SolverStatus::MaxTime);
            break;
        }
        let x = solver.solution.x.clone();
        let mut alpha = 1.0;
        for _try in 0..3 {
            let cand: Vec<Placement> = (0..n)
                .map(|i| Placement {
                    tx: pls[i].tx + alpha * x[col(i, 0)],
                    ty: pls[i].ty + alpha * x[col(i, 1)],
                    theta: if p.rotate { pls[i].theta + alpha * x[col(i, 2)] / RS } else { pls[i].theta },
                    ..pls[i]
                })
                .collect();
            if verify(inst, &cand, p.verify_gap) {
                let ne = extent_of(&cand);
                let gain = ext - ne;
                st.iters += 1;
                if gain > 0.0 {
                    pls = cand;
                    ext = ne;
                }
                if gain < p.min_gain {
                    break 'iter;
                }
                sc.set((sc.get() * 1.5).min(1.0));
                continue 'iter;
            }
            st.rejected_steps += 1;
            alpha *= 0.5;
        }
        // three halvings did not help: shrink the trust region (smaller steps are better linearised) and retry
        sc.set(sc.get() * 0.5);
        if sc.get() < 0.1 {
            break;
        }
    }
    st.extent_after = ext;
    st.secs = t0.elapsed().as_secs_f64();
    (Layout { placements: pls }, st)
}

fn verify(inst: &Instance, pls: &[Placement], gap: f64) -> bool {
    let polys: Vec<Vec<P2>> = pls.iter().map(|p| materialise(inst, p)).collect();
    let bbs: Vec<[f64; 4]> = polys.iter().map(|v| bbox(v)).collect();
    let n = polys.len();
    let mut order: Vec<usize> = (0..n).collect();
    order.sort_by(|&a, &b| bbs[a][0].total_cmp(&bbs[b][0]));
    for (ka, &i) in order.iter().enumerate() {
        let b = bbs[i];
        if b[0] < -1e-9 || b[1] < Y_MARGIN - 1e-6 || b[3] > inst.w - Y_MARGIN + 1e-6 {
            if std::env::var("KAS_DEBUG").is_ok() {
                eprintln!("slp verify: piece {i} outside sheet bb={b:?}");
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
                if std::env::var("KAS_DEBUG").is_ok() {
                    eprintln!("slp verify: pieces {i},{j} dist {dd} rot {} {}", pls[i].theta, pls[j].theta);
                }
                return false;
            }
        }
    }
    true
}
