//! M5 wrapper: one in-process sparrow block run on `k` kits.

use anyhow::Result;
use jagua_rs::io::ext_repr::{ExtItem, ExtOrientation, ExtRotation, ExtShape, ExtSPolygon};
use jagua_rs::io::import::Importer;
use jagua_rs::probs::spp::io::ext_repr::{ExtSPInstance, ExtItem as ExtSPItem};
use jagua_rs::probs::spp::io::{import_instance, import_solution};
use jagua_rs::Instant;
use kas_core::model::{Instance, Shape};
use rayon::ThreadPool;
use sparrow::config::BlockSpec as SpBlockSpec;
use sparrow::optimizer::{self, BlockLayout, RunStats};
use sparrow::util::listener::{ReportType, SolutionListener};
use sparrow::util::terminator::Terminator;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::Arc;
use std::time::Duration;

use crate::{SEP, YS};

#[derive(Clone)]
pub struct BlockSpec {
    /// kits in the block
    pub k: u8,
    pub seed: u64,
    /// separator workers per job (1 = sequential, no rayon)
    pub workers: usize,
    pub explore: Duration,
    pub compress: Duration,
    /// warm start in sparrow frame (e.g. an earlier block, rot180-ed back into the sparrow frame by the caller)
    pub warm: Option<Arc<BlockLayout>>,
    /// stop when the best feasible *sparrow strip width* is <= this (f32 bits; may be lowered live by other jobs).
    /// See `strip_width_from_block_width`.
    pub target: Option<Arc<AtomicU32>>,
    /// optional shared rayon pool for `workers > 1`
    pub pool: Option<Arc<ThreadPool>>,
    /// allowed piece orientations in degrees (grain constraint, `--rotations`); `None` = continuous rotation
    pub rotations: Option<Vec<f32>>,
    /// V3-D22: per-type orientation override, indexed like `inst.pieces`: `Some(angles)` = discrete set (degrees),
    /// `None` = keep `rotations` (free by default). See `orient::s3_map`.
    pub rot_map: Option<Arc<Vec<Option<Vec<f32>>>>>,
    /// D8: warm start may be infeasible; separate it first (see sparrow `BlockSpec::presep`)
    pub presep: bool,
    /// D8/E4: pieces whose id starts with this prefix get the fixed orientation set {0} (rigid column meta-items)
    pub fixed_prefix: Option<String>,
    /// D16 (`blk --rot-map`): per-type orientation override keyed by piece id: `Some(angles)` = discrete set (degrees), `None` = free.
    /// Types not in the map keep `rotations` (the global set).
    pub id_rot_map: Option<Arc<std::collections::HashMap<String, Option<Vec<f32>>>>>,
    /// V5 (`KAS_SYM`, `blk --sym`): centrally symmetric block (kit pairs are point reflections about the strip centre).
    /// Only honoured for even `k` and orientation sets closed under +180 degrees; otherwise the run is a normal one.
    pub sym: bool,
}

impl BlockSpec {
    pub fn new(k: u8, seed: u64, workers: usize, explore: Duration, compress: Duration) -> Self {
        BlockSpec { k, seed, workers, explore, compress, warm: None, target: None, pool: None, rotations: None, rot_map: None, presep: false, fixed_prefix: None, id_rot_map: None, sym: false }
    }
}

#[derive(Clone, Debug)]
pub struct BlockResult {
    /// best feasible layout (sparrow frame, plain data). `None` only if a panic happened before any feasible solution.
    pub best: Option<BlockLayout>,
    /// (seconds since start, sparrow strip width) of each improvement
    pub trace: Vec<(f32, f32)>,
    pub stats: RunStats,
    /// a panic inside sparrow was caught; `best` is the last feasible layout seen before it
    pub panicked: Option<String>,
}

/// Build the sparrow instance for `k` kits (same formulas as `convert.py::to_sparrow` + h3 `YS`).
pub fn to_sparrow_instance(inst: &Instance, k: u8) -> Result<ExtSPInstance> {
    to_sparrow_instance_rot(inst, k, None)
}

/// Same, with an optional discrete orientation set (degrees) for every piece (`None` = continuous).
pub fn to_sparrow_instance_rot(inst: &Instance, k: u8, rotations: Option<&[f32]>) -> Result<ExtSPInstance> {
    let rotation = match rotations {
        Some(a) => ExtRotation::Discrete { angles: a.to_vec() },
        None => ExtRotation::Continuous {},
    };
    let mut items = Vec::new();
    for t in &inst.pieces {
        let v: Vec<kas_core::model::P2> = match &t.shape {
            Shape::Poly(v) => v.clone(),
            // circumscribed polygon, centred on the origin (= the circle centre = area centroid)
            Shape::Circle { r } => kas_core::model::circle_proxy(kas_core::model::P2::new(0.0, 0.0), *r, kas_core::model::circle_sides(*r, inst.w), 0.0),
        };
        items.push(ExtSPItem {
            base: ExtItem {
                id: t.index as u64,
                orientation: ExtOrientation { rotation: rotation.clone(), reflection_axes: vec![] },
                shape: ExtShape::SimplePolygon(ExtSPolygon(v.iter().map(|p| (p.x as f32, p.y as f32)).collect())),
                min_quality: None,
            },
            demand: t.quantity as u64 * k as u64,
        });
    }
    Ok(ExtSPInstance {
        name: format!("{}_n{}", inst.name, k),
        min_item_separation: SEP,
        items,
        strip_height: (inst.w + 2.0 * SEP as f64 - 2.0 * YS as f64) as f32,
    })
}

/// External-flag + deadline terminator.
struct StopTerm<'a> {
    stop: &'a AtomicBool,
    deadline: Option<Instant>,
    timeout: Option<Instant>,
}
impl Terminator for StopTerm<'_> {
    fn kill(&self) -> bool {
        if self.stop.load(Ordering::Relaxed) {
            return true;
        }
        let now = Instant::now();
        self.timeout.is_some_and(|t| now > t) || self.deadline.is_some_and(|d| now > d)
    }
    fn new_timeout(&mut self, timeout: Duration) {
        self.timeout = Some(Instant::now() + timeout);
    }
    fn timeout_at(&self) -> Option<Instant> {
        self.timeout
    }
}

/// Records best layout / trace outside the panic boundary and forwards improvements.
struct Recorder<'a> {
    t0: Instant,
    best_w: f32,
    best: Option<BlockLayout>,
    trace: Vec<(f32, f32)>,
    on_improve: Option<&'a mut dyn FnMut(&BlockLayout)>,
}
impl SolutionListener for Recorder<'_> {
    fn report(&mut self, report: ReportType, sol: &jagua_rs::probs::spp::entities::SPSolution) {
        if matches!(report, ReportType::ExplFeas | ReportType::CmprFeas | ReportType::Final) && sol.strip_width() < self.best_w {
            self.best_w = sol.strip_width();
            let lay = BlockLayout::from_solution(sol);
            self.trace.push((self.t0.elapsed().as_secs_f32(), self.best_w));
            if let Some(cb) = self.on_improve.as_mut() {
                cb(&lay);
            }
            self.best = Some(lay);
        }
    }
}

/// Split a block-job budget (seconds) into (explore, compress). `explore_frac` = 0.5 reproduces the historical
/// `budget/2` / `budget - budget/2` split bit-for-bit; clamped to [0, 1].
pub fn split_budget(budget: f64, explore_frac: f64) -> (Duration, Duration) {
    let f = explore_frac.clamp(0.0, 1.0);
    let e = budget * f;
    (Duration::from_secs_f64(e), Duration::from_secs_f64((budget - e).max(0.0)))
}

/// Run one block. `stop` aborts (checked inside sparrow's inner loop, P3a); `deadline` is a global hard stop.
/// Panics inside sparrow are caught: the result then carries the last feasible layout and `panicked`.
pub fn run_block(
    inst: &Instance,
    spec: &BlockSpec,
    stop: &AtomicBool,
    deadline: Option<Instant>,
    on_improve: Option<&mut dyn FnMut(&BlockLayout)>,
) -> Result<BlockResult> {
    let mut ext = to_sparrow_instance_rot(inst, spec.k, spec.rotations.as_deref())?;
    if let Some(m) = &spec.rot_map {
        for (it, r) in ext.items.iter_mut().zip(m.iter()) {
            if let Some(a) = r {
                it.base.orientation.rotation = ExtRotation::Discrete { angles: a.clone() };
            }
        }
    }
    if let Some(pre) = &spec.fixed_prefix {
        for (it, t) in ext.items.iter_mut().zip(&inst.pieces) {
            if t.id.starts_with(pre.as_str()) {
                it.base.orientation.rotation = ExtRotation::Discrete { angles: vec![0.0] };
            }
        }
    }
    if let Some(m) = &spec.id_rot_map {
        for (it, t) in ext.items.iter_mut().zip(&inst.pieces) {
            if let Some(r) = m.get(&t.id) {
                it.base.orientation.rotation = match r {
                    Some(a) => ExtRotation::Discrete { angles: a.clone() },
                    None => ExtRotation::Continuous {},
                };
            }
        }
    }
    let cfg = SpBlockSpec::new(spec.seed, spec.workers, spec.explore, spec.compress).sparrow_config();
    let importer = Importer::new(cfg.cde_config, cfg.poly_simpl_tolerance, cfg.narrow_concavity_cutoff_ratio);
    let sp_inst = import_instance(&importer, &ext)?;
    let warm = match &spec.warm {
        Some(w) => Some(import_solution(&sp_inst, &w.to_ext())?),
        None => None,
    };
    let mut sp_spec = SpBlockSpec::new(spec.seed, spec.workers, spec.explore, spec.compress);
    sp_spec.warm = warm;
    sp_spec.presep = spec.presep;
    // V5: the mirror pose (theta + 180) must be an allowed orientation of every type
    sp_spec.sym = spec.sym && spec.k % 2 == 0 && ext.items.iter().all(|it| match &it.base.orientation.rotation {
        ExtRotation::Continuous {} => true,
        ExtRotation::Discrete { angles } => angles.iter().all(|a| angles.iter().any(|b| { let d = (a + 180.0 - b).rem_euclid(360.0); d.min(360.0 - d) < 1e-3 })),
        _ => false,
    });
    sp_spec.target_width = spec.target.clone();
    sp_spec.pool = spec.pool.clone();

    let mut rec = Recorder { t0: Instant::now(), best_w: f32::INFINITY, best: None, trace: vec![], on_improve };
    let mut term = StopTerm { stop, deadline, timeout: None };
    let r = catch_unwind(AssertUnwindSafe(|| optimizer::run_block(sp_inst, sp_spec, &mut term, &mut rec)));
    match r {
        Ok(Ok(res)) => Ok(BlockResult { best: Some(res.best), trace: rec.trace, stats: res.stats, panicked: None }),
        Ok(Err(e)) => Err(e),
        Err(p) => {
            let msg = p.downcast_ref::<String>().cloned()
                .or_else(|| p.downcast_ref::<&str>().map(|s| s.to_string()))
                .unwrap_or_else(|| "panic".into());
            Ok(BlockResult { best: rec.best, trace: rec.trace, stats: RunStats::default(), panicked: Some(msg) })
        }
    }
}

#[cfg(test)]
mod split_tests {
    use super::split_budget;
    use std::time::Duration;

    #[test]
    fn half_is_bit_identical_to_legacy_split() {
        for b in [1.0f64, 7.3, 24.0, 79.99, 80.0, 123.456789] {
            let (e, c) = split_budget(b, 0.5);
            assert_eq!(e, Duration::from_secs_f64(b / 2.0));
            assert_eq!(c, Duration::from_secs_f64(b - b / 2.0));
        }
    }
}
