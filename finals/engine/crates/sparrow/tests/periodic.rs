//! F62: periodic mode on convex pieces, checked with a separate f64 overlap measure (separating axes) against copies at kP.
use jagua_rs::io::import::Importer;
use jagua_rs::probs::spp::entities::SPInstance;
use jagua_rs::probs::spp::io::{import_instance, import_solution};
use sparrow::config::BlockSpec;
use sparrow::optimizer::{run_block, BlockItem, BlockLayout};
use sparrow::util::listener::{ReportType, SolutionListener};
use sparrow::util::terminator::Terminator;
use std::sync::Arc;
use std::time::{Duration, Instant};

type P = (f64, f64);

struct Term(Option<Instant>);
impl Terminator for Term {
    fn kill(&self) -> bool { self.0.is_some_and(|t| Instant::now() > t) }
    fn new_timeout(&mut self, d: Duration) { self.0 = Some(Instant::now() + d); }
    fn timeout_at(&self) -> Option<Instant> { self.0 }
}

/// Keeps every improving layout, as `marker` prints them.
#[derive(Default)]
struct All { wrap: Option<Arc<sparrow::wrap::Wrap>>, seen: Vec<BlockLayout> }
impl SolutionListener for All {
    fn report_wrap(&mut self, w: &Arc<sparrow::wrap::Wrap>) { self.wrap = Some(w.clone()); }
    fn report(&mut self, r: ReportType, s: &jagua_rs::probs::spp::entities::SPSolution) {
        if matches!(r, ReportType::ExplFeas | ReportType::CmprFeas | ReportType::Final) { self.seen.push(BlockLayout::from_solution(s).unwrapped(self.wrap.as_deref())); }
    }
}

fn instance(h: f64, pieces: &[(Vec<P>, usize)]) -> SPInstance {
    let items: Vec<_> = pieces.iter().enumerate().map(|(i, (v, q))| serde_json::json!({"id": i, "demand": q, "min_quality": null,
        "orientation": {"rotation": {"mode": "discrete", "angles": [0.0, 180.0]}}, "shape": {"type": "simple_polygon", "data": v}})).collect();
    let ext = serde_json::from_value(serde_json::json!({"name": "t", "strip_height": h, "items": items})).unwrap();
    let c = BlockSpec::new(0, 1, Duration::ZERO, Duration::ZERO).sparrow_config();
    import_instance(&Importer::new(c.cde_config, c.poly_simpl_tolerance, c.narrow_concavity_cutoff_ratio), &ext).unwrap()
}

fn placed(v: &[P], i: &BlockItem) -> Vec<P> {
    let r = i.rot_deg.rem_euclid(360.0);
    assert!((r - 180.0).abs() < 1e-3 || r < 1e-3 || r > 360.0 - 1e-3, "angle {r}");
    let s = if (r - 180.0).abs() < 1.0 { -1.0 } else { 1.0 };
    v.iter().map(|p| (s * p.0 + f64::from(i.tx), s * p.1 + f64::from(i.ty))).collect()
}

/// Depth by which two convex polygons overlap (<= 0: none).
fn depth(a: &[P], b: &[P]) -> f64 {
    let mut d = f64::INFINITY;
    for q in [a, b] {
        for i in 0..q.len() {
            let (s, e) = (q[i], q[(i + 1) % q.len()]);
            let (nx, ny) = (e.1 - s.1, s.0 - e.0);
            let l = nx.hypot(ny);
            let span = |v: &[P]| v.iter().map(|p| (p.0 * nx + p.1 * ny) / l).fold((f64::INFINITY, f64::NEG_INFINITY), |m, x| (m.0.min(x), m.1.max(x)));
            let ((a0, a1), (b0, b1)) = (span(a), span(b));
            d = d.min(a1.min(b1) - a0.max(b0));
        }
    }
    d
}

fn assert_valid(h: f64, pieces: &[(Vec<P>, usize)], l: &BlockLayout) {
    let p = f64::from(l.strip_width);
    for (i, (_, q)) in pieces.iter().enumerate() { assert_eq!(l.items.iter().filter(|x| x.item_id as usize == i).count(), *q); }
    let all: Vec<_> = l.items.iter().map(|i| placed(&pieces[i.item_id as usize].0, i)).collect();
    for (i, a) in all.iter().enumerate() {
        assert!(a.iter().all(|v| v.1 > -0.01 && v.1 < h + 0.01), "out of the cloth");
        for (j, b) in all.iter().enumerate() {
            for k in -12i32..=12 {
                if k == 0 && i == j { continue; }
                let c: Vec<P> = b.iter().map(|v| (v.0 + f64::from(k) * p, v.1)).collect();
                let d = depth(a, &c);
                assert!(d < 0.01, "pieces {i} and {j} overlap by {d} at shift {k}, P = {p}");
            }
        }
    }
}

fn solve(h: f64, pieces: &[(Vec<P>, usize)], workers: usize, warm: Option<BlockLayout>) -> f64 {
    let inst = instance(h, pieces);
    let mut spec = BlockSpec::new(7, workers, Duration::from_millis(1500), Duration::from_millis(700));
    spec.periodic = true;
    spec.warm = warm.map(|w| import_solution(&inst, &w.to_ext()).unwrap());
    spec.presep = spec.warm.is_some();
    let mut all = All::default();
    let best = run_block(inst, spec, &mut Term(None), &mut all).unwrap().best;
    assert!(!all.seen.is_empty());
    for l in all.seen.iter().chain([&best]) { assert_valid(h, pieces, l); }
    assert!(all.seen.iter().all(|l| l.strip_width >= best.strip_width));
    f64::from(best.strip_width)
}

fn slanted(base: f64, slant: f64, h: f64) -> Vec<P> { vec![(0.0, 0.0), (base, 0.0), (base + slant, h), (slant, h)] }

/// One slanted piece, 1.8 times as wide as its period.
#[test]
fn piece_wider_than_the_period() {
    let p = solve(100.5, &[(slanted(100.0, 80.0, 100.0), 1)], 1, None);
    assert!((100.0..101.0).contains(&p), "{p}");
}

/// Copies up to four periods away touch the piece.
#[test]
fn piece_over_many_periods() {
    let p = solve(100.5, &[(slanted(100.0, 330.0, 100.0), 1)], 1, None);
    assert!((100.0..101.5).contains(&p), "{p}");
}

#[test]
fn several_pieces_and_workers() {
    let pieces = [(slanted(100.0, 80.0, 100.0), 2), (slanted(60.0, 80.0, 100.0), 1), (vec![(0.0, 0.0), (40.0, 0.0), (20.0, 45.0)], 3)];
    for workers in [1, 3] {
        let p = solve(150.0, &pieces, workers, None);
        assert!(p < 330.0, "{p}");
    }
}

/// A warm start whose pieces overlap across the seam, lie periods away, and whose period is far too short.
#[test]
fn repairs_a_warm_start() {
    let pieces = [(slanted(100.0, 80.0, 100.0), 2)];
    let at = |rot_deg, tx, ty| BlockItem { item_id: 0, rot_deg, tx, ty };
    for (strip_width, items) in [(190.0, vec![at(0.0, 0.0, 0.2), at(0.0, 95.0, 0.2)]), (210.0, vec![at(0.0, -2000.0, 0.2), at(180.0, 3000.0, 100.2)]), (20.0, vec![at(0.0, 0.0, 0.2); 2])] {
        let p = solve(100.5, &pieces, 1, Some(BlockLayout { strip_width, items }));
        assert!((200.0..215.0).contains(&p), "{p}");
    }
}
