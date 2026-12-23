//! V3-D15: final per-piece compaction of an assembled sheet.
//!
//! `assemble` moves whole blocks as rigid bodies, so individual pieces of a later block can often still slide
//! into voids of the earlier ones.  `compact` treats every piece as movable (original polygons, exact distance
//! to all others >= `gap`) and
//!   * x-push: sweeps pieces in increasing x and slides each left to contact; repeated to convergence;
//!   * full:   additionally tries small y shifts (fixed amounts and slide-to-contact up / down) and small
//!             rotations about the piece centroid, each accepted only if the piece's right edge ends up further
//!             left after the follow-up x-push, then repeats the x-push.
//! Every accepted state satisfies: pairwise distance >= `gap` (given a feasible input), piece inside
//! `[0, W]` in y and `x >= 0`.  The right edge of the sheet never moves right.  No randomness: the result is
//! a pure function of the input and of the (optional) time budget.

use kas_core::geom::{bbox, bbox_dist, exact_polygon_distance};
use kas_core::model::{materialise_proxy as materialise, Instance, Layout, Placement, P2};
use std::time::Instant;

/// Same as `crate::TARGET` (distance at which blocks are slid against each other).
pub const GAP: f64 = crate::TARGET;
/// pieces keep this clearance to the sheet edges in y (matches the block search `YS`)
const Y_MARGIN: f64 = 0.003;
/// tolerance below `gap` accepted for the *current* state (inputs are at 1.00300x)
const TOL: f64 = 1e-7;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    /// x translations only
    XPush,
    /// x-push + y shifts + small rotations
    Full,
}

#[derive(Clone, Debug)]
pub struct CompactParams {
    pub mode: Mode,
    pub gap: f64,
    /// maximum number of x-push sweeps per phase
    pub max_sweeps: usize,
    /// maximum number of (move sweep + x-push) rounds in `Full` mode
    pub max_rounds: usize,
    /// a sweep that moves less than this in total (mm) counts as converged
    pub tol: f64,
    /// minimum gain of the right edge of a piece for a y / rotation move to be accepted (mm)
    pub min_gain: f64,
    /// largest single left slide of one piece per call (mm)
    pub max_push: f64,
    /// fixed y shifts tried (both signs), in mm
    pub dy: Vec<f64>,
    /// slide-to-contact distance cap for y moves (mm)
    pub dy_slide: f64,
    /// rotations tried (both signs), degrees; empty = none
    pub rot_deg: Vec<f64>,
    /// stop as soon as the extent (max x) is <= this
    pub stop_at: Option<f64>,
    pub deadline: Option<Instant>,
}

impl CompactParams {
    pub fn xpush() -> CompactParams {
        CompactParams { mode: Mode::XPush, ..CompactParams::full() }
    }
    pub fn full() -> CompactParams {
        CompactParams {
            mode: Mode::Full,
            gap: GAP,
            max_sweeps: 12,
            max_rounds: 4,
            tol: 0.01,
            min_gain: 0.02,
            max_push: 150.0,
            dy: vec![0.5, 1.0, 2.0, 4.0, 8.0],
            dy_slide: 25.0,
            rot_deg: vec![0.5, 1.0, 2.0],
            stop_at: None,
            deadline: None,
        }
    }
}

#[derive(Clone, Debug, Default)]
pub struct CompactStats {
    pub extent_before: f64,
    pub extent_after: f64,
    pub sweeps: usize,
    pub rounds: usize,
    pub dy_moves: usize,
    pub rot_moves: usize,
    pub secs: f64,
    pub timed_out: bool,
    /// the final self-check found a pair closer than `gap` (should never happen): the input was returned unchanged
    pub rejected: bool,
    /// V3-D25: LP + SLP steps rejected by the exact check (diagnostic)
    pub lp_rejected: usize,
}

struct State<'a> {
    inst: &'a Instance,
    pls: Vec<Placement>,
    polys: Vec<Vec<P2>>,
    bbs: Vec<[f64; 4]>,
    gap: f64,
    w: f64,
}

fn shifted(v: &[P2], dx: f64, dy: f64) -> Vec<P2> {
    v.iter().map(|q| P2 { x: q.x + dx, y: q.y + dy }).collect()
}

impl<'a> State<'a> {
    fn new(inst: &'a Instance, lay: &Layout, gap: f64) -> State<'a> {
        let polys: Vec<Vec<P2>> = lay.placements.iter().map(|p| materialise(inst, p)).collect();
        let bbs = polys.iter().map(|v| bbox(v)).collect();
        State { inst, pls: lay.placements.clone(), polys, bbs, gap, w: inst.w }
    }

    fn extent(&self) -> f64 {
        self.bbs.iter().map(|b| b[2]).fold(f64::NEG_INFINITY, f64::max)
    }

    /// pieces (other than `skip`) whose bbox lies within `gap` of `region`
    fn neighbours(&self, skip: usize, region: &[f64; 4]) -> Vec<usize> {
        (0..self.polys.len()).filter(|&j| j != skip && bbox_dist(region, &self.bbs[j]) < self.gap).collect()
    }

    /// smallest distance from `poly` to the pieces `nb`, exact up to `cap` (anything > cap may be reported as > cap)
    fn clearance(&self, poly: &[P2], bb: &[f64; 4], nb: &[usize], cap: f64) -> f64 {
        let mut m = f64::INFINITY;
        for &j in nb {
            if bbox_dist(bb, &self.bbs[j]) >= cap.min(m) {
                continue;
            }
            let d = exact_polygon_distance(&self.polys[j], poly, cap.min(m));
            if d < m {
                m = d;
            }
        }
        m
    }

    fn feasible(&self, poly: &[P2], bb: &[f64; 4], nb: &[usize]) -> bool {
        if bb[1] < Y_MARGIN - 1e-9 || bb[3] > self.w - Y_MARGIN + 1e-9 || bb[0] < -1e-9 {
            return false;
        }
        for &j in nb {
            if bbox_dist(bb, &self.bbs[j]) >= self.gap {
                continue;
            }
            if exact_polygon_distance(&self.polys[j], poly, self.gap) < self.gap - TOL {
                return false;
            }
        }
        true
    }

    /// Largest t in [0, limit] such that `poly` shifted by t * dir stays feasible (first contact: sphere tracing with
    /// a minimum step, then bisection).  `poly` itself must be feasible w.r.t. `nb` (otherwise 0).
    fn max_shift(&self, poly: &[P2], bb: &[f64; 4], nb: &[usize], dir: (f64, f64), limit: f64) -> f64 {
        const FLOOR: f64 = 0.1;
        let at = |t: f64| (shifted(poly, dir.0 * t, dir.1 * t), [bb[0] + dir.0 * t, bb[1] + dir.1 * t, bb[2] + dir.0 * t, bb[3] + dir.1 * t]);
        // room before the sheet boundary in this direction
        let room = if dir.0 < 0.0 {
            bb[0]
        } else if dir.1 > 0.0 {
            self.w - Y_MARGIN - bb[3]
        } else {
            bb[1] - Y_MARGIN
        };
        let limit = limit.min(room.max(0.0));
        let mut ok = 0.0;
        let mut bad = None;
        let mut guard = 0;
        while ok < limit && guard < 100_000 {
            guard += 1;
            let (p, b) = at(ok);
            let d = self.clearance(&p, &b, nb, self.gap + (limit - ok));
            if d < self.gap - TOL {
                // only reachable for ok = 0 (infeasible start); later positions are checked before accepting
                break;
            }
            let step = (d - self.gap).max(FLOOR);
            let t = (ok + step).min(limit);
            let (p2, b2) = at(t);
            if self.clearance(&p2, &b2, nb, self.gap) < self.gap - TOL {
                bad = Some(t);
                break;
            }
            ok = t;
        }
        let Some(mut hi) = bad else { return ok };
        let mut lo = ok;
        for _ in 0..10 {
            let mid = 0.5 * (lo + hi);
            let (p, b) = at(mid);
            if self.clearance(&p, &b, nb, self.gap) < self.gap - TOL {
                hi = mid;
            } else {
                lo = mid;
            }
        }
        lo
    }

    fn push_limit(&self, bb: &[f64; 4], max_push: f64) -> f64 {
        bb[0].min(max_push).max(0.0)
    }

    /// x-push of piece `i` as far as it goes; returns the distance moved.
    fn xpush(&mut self, i: usize, max_push: f64) -> f64 {
        let bb = self.bbs[i];
        let lim = self.push_limit(&bb, max_push);
        if lim <= 0.0 {
            return 0.0;
        }
        let region = [bb[0] - lim, bb[1], bb[2], bb[3]];
        let nb = self.neighbours(i, &region);
        let t = self.max_shift(&self.polys[i], &bb, &nb, (-1.0, 0.0), lim);
        if t > 0.0 {
            self.apply_translate(i, -t, 0.0);
        }
        t
    }

    fn apply_translate(&mut self, i: usize, dx: f64, dy: f64) {
        self.pls[i].tx += dx;
        self.pls[i].ty += dy;
        self.polys[i] = shifted(&self.polys[i], dx, dy);
        let b = self.bbs[i];
        self.bbs[i] = [b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy];
    }

    fn order(&self) -> Vec<usize> {
        let mut o: Vec<usize> = (0..self.polys.len()).collect();
        o.sort_by(|&a, &b| self.bbs[a][0].total_cmp(&self.bbs[b][0]).then(a.cmp(&b)));
        o
    }

    /// Try y shifts and rotations of piece `i` followed by an x-push; apply the best one whose right edge
    /// (after the push) is at least `min_gain` left of the current right edge.  Returns 0 none, 1 dy, 2 rot.
    fn improve(&mut self, i: usize, p: &CompactParams, allow_rot: bool) -> u8 {
        let base = self.bbs[i][2];
        let pl0 = self.pls[i];
        let poly0 = self.polys[i].clone();
        let bb0 = self.bbs[i];
        // (new right edge, kind, dy, new theta)
        let mut best: Option<(f64, u8, f64, f64)> = None;
        let lim = self.push_limit(&bb0, p.max_push) + 0.0;
        let wide = p.dy.iter().cloned().fold(p.dy_slide, f64::max);
        // rotated candidates reach up to ~sin(2 deg) * radius beyond the current bbox in every direction
        let pad = 1.0 + 0.05 * self.inst.pieces[pl0.type_index as usize].rmax;
        let region = [bb0[0] - lim - pad, bb0[1] - wide.max(pad), bb0[2] + pad, bb0[3] + wide.max(pad)];
        let nb = self.neighbours(i, &region);
        let consider = |this: &State, poly: Vec<P2>, kind: u8, dy: f64, theta: f64, best: &mut Option<(f64, u8, f64, f64)>| {
            let bb = bbox(&poly);
            if !this.feasible(&poly, &bb, &nb) {
                return;
            }
            let l = this.push_limit(&bb, p.max_push);
            let s = if l > 0.0 { this.max_shift(&poly, &bb, &nb, (-1.0, 0.0), l) } else { 0.0 };
            let right = bb[2] - s;
            if right < base - p.min_gain && best.is_none_or(|b| right < b.0 - 1e-9) {
                *best = Some((right, kind, dy, theta));
            }
        };
        // fixed y shifts
        for &d in &p.dy {
            for sg in [1.0, -1.0] {
                consider(self, shifted(&poly0, 0.0, sg * d), 1, sg * d, pl0.theta, &mut best);
            }
        }
        // y slide to contact
        for sg in [1.0, -1.0] {
            let t = self.max_shift(&poly0, &bb0, &nb, (0.0, sg), p.dy_slide);
            if t > 1e-6 {
                consider(self, shifted(&poly0, 0.0, sg * t), 1, sg * t, pl0.theta, &mut best);
            }
        }
        // rotations about the centroid (= change of theta, T unchanged)
        if allow_rot && !self.inst.pieces[pl0.type_index as usize].is_circle() {
            for &deg in &p.rot_deg {
                for sg in [1.0, -1.0] {
                    let th = pl0.theta + sg * deg.to_radians();
                    let poly = materialise(self.inst, &Placement { theta: th, ..pl0 });
                    consider(self, poly, 2, 0.0, th, &mut best);
                }
            }
        }
        let Some((_, kind, dy, th)) = best else { return 0 };
        if kind == 2 {
            self.pls[i].theta = th;
            self.polys[i] = materialise(self.inst, &self.pls[i]);
            self.bbs[i] = bbox(&self.polys[i]);
        } else {
            self.apply_translate(i, 0.0, dy);
        }
        self.xpush(i, p.max_push);
        kind
    }

    /// full pairwise self-check of the current state (bbox-pruned exact distances)
    fn verify(&self) -> bool {
        for i in 0..self.polys.len() {
            let b = self.bbs[i];
            if b[1] < Y_MARGIN - 1e-6 || b[3] > self.w - Y_MARGIN + 1e-6 || b[0] < -1e-6 {
                return false;
            }
            for j in i + 1..self.polys.len() {
                if bbox_dist(&b, &self.bbs[j]) >= self.gap {
                    continue;
                }
                if exact_polygon_distance(&self.polys[i], &self.polys[j], self.gap) < self.gap - 1e-6 {
                    return false;
                }
            }
        }
        true
    }

    fn timed_out(p: &CompactParams) -> bool {
        p.deadline.is_some_and(|d| Instant::now() >= d)
    }

    fn done(&self, p: &CompactParams) -> bool {
        p.stop_at.is_some_and(|t| self.extent() <= t)
    }

    /// x-push sweeps until a sweep moves < tol; returns number of sweeps done.
    fn xpush_converge(&mut self, p: &CompactParams, st: &mut CompactStats) {
        for _ in 0..p.max_sweeps {
            let mut moved = 0.0;
            for (k, i) in self.order().into_iter().enumerate() {
                if k % 16 == 0 && Self::timed_out(p) {
                    st.timed_out = true;
                    return;
                }
                moved += self.xpush(i, p.max_push);
            }
            st.sweeps += 1;
            if moved < p.tol || self.done(p) {
                return;
            }
        }
    }
}

/// Compact `lay` (all pieces movable).  Returns the new layout (same pieces, same set ids) and statistics.
/// The input layout is returned unchanged if it contains no pieces.
pub fn compact(inst: &Instance, lay: &Layout, p: &CompactParams, allow_rot: bool) -> (Layout, CompactStats) {
    let t0 = Instant::now();
    let mut st = State::new(inst, lay, p.gap);
    let mut stats = CompactStats { extent_before: if lay.placements.is_empty() { 0.0 } else { st.extent() }, ..Default::default() };
    if lay.placements.is_empty() {
        return (lay.clone(), stats);
    }
    st.xpush_converge(p, &mut stats);
    if p.mode == Mode::Full {
        'rounds: for _ in 0..p.max_rounds {
            if st.done(p) || stats.timed_out {
                break;
            }
            let (d0, r0) = (stats.dy_moves, stats.rot_moves);
            for (k, i) in st.order().into_iter().enumerate() {
                if k % 4 == 0 && State::timed_out(p) {
                    stats.timed_out = true;
                    break 'rounds;
                }
                match st.improve(i, p, allow_rot) {
                    1 => stats.dy_moves += 1,
                    2 => stats.rot_moves += 1,
                    _ => {}
                }
            }
            stats.rounds += 1;
            let accepted = (stats.dy_moves - d0) + (stats.rot_moves - r0);
            st.xpush_converge(p, &mut stats);
            if accepted == 0 {
                break;
            }
        }
    }
    stats.extent_after = st.extent();
    stats.secs = t0.elapsed().as_secs_f64();
    if !st.verify() {
        // The input may itself violate `gap` slightly (then verification of the output is not meaningful either):
        // only reject if the input was clean.
        if State::new(inst, lay, p.gap).verify() {
            stats.rejected = true;
            stats.extent_after = stats.extent_before;
            return (lay.clone(), stats);
        }
    }
    (Layout { placements: st.pls }, stats)
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use kas_core::io::parse_instance;
    use kas_core::model::Layout;
    use kas_core::validate::validate_layout;

    pub(crate) fn inst() -> Instance {
        let j = br#"{"L":400,"W":120,"pieces":[
            {"id":"rect","quantity":6,"vertices":[[0,0],[30,0],[30,20],[0,20]]},
            {"id":"tri","quantity":6,"vertices":[[0,0],[25,0],[0,40]]},
            {"id":"ell","quantity":6,"vertices":[[0,0],[40,0],[40,10],[10,10],[10,30],[0,30]]}]}"#;
        parse_instance(j, "t").unwrap()
    }

    /// Loose, valid layout: three rows of pieces with gaps of several mm between neighbours, plus a stagger.
    pub(crate) fn loose(inst: &Instance) -> Layout {
        let mut pls = vec![];
        let mut set = 0;
        for (row, ty) in [0usize, 1, 2].iter().enumerate() {
            for c in 0..6 {
                let t = &inst.pieces[*ty];
                let (bx, by) = (c as f64 * (45.0 + 3.0 * c as f64) + 2.0 * row as f64, [10.0, 40.0, 85.0][row]);
                // theta = 0: bbox min = T + (bbox.min - G)
                pls.push(Placement {
                    set_id: set,
                    type_index: *ty as u32,
                    theta: 0.0,
                    tx: bx - (t.bbox[0] - t.centroid.x),
                    ty: by - (t.bbox[1] - t.centroid.y),
                });
                set += 1;
            }
        }
        Layout { placements: pls }
    }

    pub(crate) fn min_gap(inst: &Instance, lay: &Layout) -> f64 {
        let polys: Vec<Vec<P2>> = lay.placements.iter().map(|p| materialise(inst, p)).collect();
        let mut m = f64::INFINITY;
        for a in 0..polys.len() {
            for b in a + 1..polys.len() {
                m = m.min(exact_polygon_distance(&polys[a], &polys[b], f64::INFINITY));
            }
        }
        m
    }

    pub(crate) fn extent(inst: &Instance, lay: &Layout) -> f64 {
        lay.placements.iter().flat_map(|p| materialise(inst, p)).map(|q| q.x).fold(0.0, f64::max)
    }

    #[test]
    fn xpush_is_valid_and_shortens() {
        let inst = inst();
        let lay = loose(&inst);
        assert!(min_gap(&inst, &lay) > 1.5);
        let (out, st) = compact(&inst, &lay, &CompactParams::xpush(), true);
        let g = min_gap(&inst, &out);
        assert!(g >= GAP - 1e-6, "gap {g}");
        assert!(st.extent_after < st.extent_before - 10.0, "{st:?}");
        assert!((extent(&inst, &out) - st.extent_after).abs() < 1e-6);
        assert_eq!(out.placements.len(), lay.placements.len());
        let r = validate_layout(&inst, &out);
        assert!(r.n_errors == 0 || r.n == 0, "{:?}", r.errors);
    }

    #[test]
    fn full_never_worse_than_xpush_and_valid() {
        let inst = inst();
        let lay = loose(&inst);
        let (a, sa) = compact(&inst, &lay, &CompactParams::xpush(), true);
        let (b, sb) = compact(&inst, &lay, &CompactParams::full(), true);
        assert!(min_gap(&inst, &b) >= GAP - 1e-6);
        assert!(sb.extent_after <= sa.extent_after + 1e-6, "{sa:?} {sb:?}");
        for p in &b.placements {
            let bb = bbox(&materialise(&inst, p));
            assert!(bb[0] >= -1e-9 && bb[1] >= 0.0 && bb[3] <= inst.w);
        }
        let _ = a;
    }

    #[test]
    fn monotone_and_idempotent() {
        let inst = inst();
        let lay = loose(&inst);
        let e0 = extent(&inst, &lay);
        let (once, s1) = compact(&inst, &lay, &CompactParams::full(), true);
        assert!(s1.extent_after <= e0 + 1e-9);
        let (twice, s2) = compact(&inst, &once, &CompactParams::full(), true);
        assert!(s2.extent_after <= s1.extent_after + 1e-9);
        assert!(min_gap(&inst, &twice) >= GAP - 1e-6);
    }

    #[test]
    fn deterministic() {
        let inst = inst();
        let lay = loose(&inst);
        let (a, _) = compact(&inst, &lay, &CompactParams::full(), true);
        let (b, _) = compact(&inst, &lay, &CompactParams::full(), true);
        assert_eq!(a.placements, b.placements);
    }

    #[test]
    fn stop_at_and_deadline_keep_validity() {
        let inst = inst();
        let lay = loose(&inst);
        let mut p = CompactParams::full();
        p.stop_at = Some(extent(&inst, &lay) - 5.0);
        let (o, s) = compact(&inst, &lay, &p, true);
        assert!(s.extent_after <= p.stop_at.unwrap() + 1e-9);
        assert!(min_gap(&inst, &o) >= GAP - 1e-6);
        let mut p = CompactParams::full();
        p.deadline = Some(Instant::now());
        let (o, s) = compact(&inst, &lay, &p, true);
        assert!(s.timed_out);
        assert!(min_gap(&inst, &o) >= GAP - 1e-6);
    }

    #[test]
    fn empty_layout() {
        let inst = inst();
        let (o, _) = compact(&inst, &Layout::default(), &CompactParams::full(), true);
        assert!(o.placements.is_empty());
    }
}
