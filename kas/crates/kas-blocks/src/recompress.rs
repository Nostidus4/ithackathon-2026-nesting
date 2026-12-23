//! V3-D19: recompress an assembled multi-block layout with sparrow's separator (warm start, shrinking strip).

use anyhow::Result;
use jagua_rs::io::import::Importer;
use jagua_rs::probs::spp::io::{import_instance, import_solution};
use jagua_rs::Instant;
use kas_core::model::{Instance, Layout, Placement};
use rayon::ThreadPool;
use sparrow::config::BlockSpec as SpBlockSpec;
use sparrow::optimizer::recompress::{recompress, RecompressSpec, RecompressStats};
use sparrow::optimizer::BlockLayout;
use sparrow::util::terminator::Terminator;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::time::Duration;

use crate::convert::{from_sparrow, to_sparrow_layout, x_range};
use crate::run::to_sparrow_instance_rot;
use crate::{strip_width_from_block_width, SEP};

#[derive(Clone)]
pub struct RecompressOpts {
    pub seed: u64,
    pub workers: usize,
    /// target block extent in the kas frame (e.g. L)
    pub target_extent: f64,
    /// free zone = the rightmost `window` mm of the plan (`None` = the whole sheet is free)
    pub window: Option<f64>,
    /// moving windows: (width mm, pitch mm), left to right; overrides `window`
    pub moving: Option<(f64, f64)>,
    pub attempt_secs: f64,
    pub total_secs: f64,
    pub widen: f32,
    /// min item separation used inside sparrow (default `SEP` = 1.005; plans with exact-contact seams need < 1.003)
    pub sep: f32,
    pub min_step: f32,
    pub step0: f32,
    /// cap (s) of the initial feasibility separation per window (`None` = 6 x attempt)
    pub init_secs: Option<f64>,
    /// moving windows: give up at once when the first window cannot be loaded
    pub abort_on_init_fail: bool,
    pub pool: Option<Arc<ThreadPool>>,
    /// V3-D21: x offset (mm) of the first moving window (0 = as before); windows start at `offset + i * pitch`
    pub offset: f64,
    /// V3-D21: polygon simplification tolerance for the import (`None` = sparrow default 0.001).  The default makes some
    /// assembled seams infeasible for sparrow (conservative hulls swallow the 0.003 mm slack); 1e-4 / 1e-5 load them.
    pub simpl_tol: Option<f32>,
}

struct Term<'a> {
    stop: &'a AtomicBool,
    deadline: Instant,
}
impl Terminator for Term<'_> {
    fn kill(&self) -> bool {
        self.stop.load(Ordering::Relaxed) || Instant::now() > self.deadline
    }
    fn new_timeout(&mut self, _t: Duration) {}
    fn timeout_at(&self) -> Option<Instant> {
        Some(self.deadline)
    }
}

pub struct RecompressOut {
    pub layout: Option<Layout>,
    pub extent_before: f64,
    pub extent_after: Option<f64>,
    pub stats: RecompressStats,
}

/// `lay` must contain `k` kits (any set ids).
fn recompress_once(inst: &Instance, lay: &Layout, k: u8, o: &RecompressOpts, stop: &AtomicBool, win: Option<(f64, f64)>, total_secs: f64) -> Result<RecompressOut> {
    let (x0, x1) = x_range(inst, lay);
    let shifted = Layout { placements: lay.placements.iter().map(|p| Placement { tx: p.tx - x0, ..*p }).collect() };
    let extent = x1 - x0;
    let mut ext = to_sparrow_instance_rot(inst, k, None)?;
    ext.min_item_separation = o.sep;
    let cfg = SpBlockSpec::new(o.seed, o.workers, Duration::ZERO, Duration::ZERO).sparrow_config();
    let importer = Importer::new(cfg.cde_config, o.simpl_tol.or(cfg.poly_simpl_tolerance), cfg.narrow_concavity_cutoff_ratio);
    let sp_inst = import_instance(&importer, &ext)?;
    let warm_layout = to_sparrow_layout(inst, &shifted, strip_width_from_block_width(extent));
    let warm = import_solution(&sp_inst, &warm_layout.to_ext())?;
    let spec = RecompressSpec {
        seed: o.seed,
        n_workers: o.workers,
        target_width: strip_width_from_block_width(o.target_extent),
        window: win.map(|(a, b)| (a as f32 + SEP, if b >= extent { f32::MAX } else { b as f32 + SEP })),
        attempt: Duration::from_secs_f64(o.attempt_secs),
        widen: o.widen,
        min_step: o.min_step,
        step0: o.step0,
        init_cap: o.init_secs.map(Duration::from_secs_f64),
        pool: o.pool.clone(),
    };
    let term = Term { stop, deadline: Instant::now() + Duration::from_secs_f64(total_secs) };
    let (best, stats) = recompress(sp_inst, &warm, &spec, &term)?;
    let layout = best.map(|b| from_sparrow(inst, k, &BlockLayout::from_solution(&b)));
    let extent_after = layout.as_ref().map(|l| {
        x_range(inst, l).1
    });
    Ok(RecompressOut { layout, extent_before: extent, extent_after, stats })
}

/// `lay` must contain `k` kits (any set ids).  Whole sheet, one right-hand window, or moving windows.
pub fn recompress_layout(inst: &Instance, lay: &Layout, k: u8, o: &RecompressOpts, stop: &AtomicBool) -> Result<RecompressOut> {
    let Some((w, pitch)) = o.moving else {
        let (x0, x1) = x_range(inst, lay);
        let win = o.window.map(|m| ((x1 - x0 - m).max(0.0), f64::INFINITY));
        return recompress_once(inst, lay, k, o, stop, win, o.total_secs);
    };
    let (x0, x1) = x_range(inst, lay);
    let before = x1 - x0;
    // V3-D25: pitch >= 1e6 = ONE window [offset, offset + w] (arbitrary centre, e.g. on a void)
    if pitch >= 1.0e6 {
        let a = o.offset.min((before - w).max(0.0));
        let r = recompress_once(inst, lay, k, o, stop, Some((a, a + w)), o.total_secs)?;
        return Ok(r);
    }
    let n_win = (((before - w - o.offset).max(0.0) / pitch).ceil() as usize + 1).max(1);
    let per = o.total_secs / n_win as f64;
    let mut cur = lay.clone();
    let mut cur_ext = before;
    let mut stats = RecompressStats::default();
    stats.init_ok = true;
    let t0 = std::time::Instant::now();
    for i in 0..n_win {
        if stop.load(Ordering::Relaxed) || t0.elapsed().as_secs_f64() > o.total_secs {
            break;
        }
        let a = (o.offset + i as f64 * pitch).min((cur_ext - w).max(0.0));
        let r = recompress_once(inst, &cur, k, o, stop, Some((a, a + w)), per)?;
        stats.attempts += r.stats.attempts;
        stats.successes += r.stats.successes;
        stats.init_ok &= r.stats.init_ok;
        if i == 0 && o.abort_on_init_fail && !r.stats.init_ok {
            return Ok(RecompressOut { layout: None, extent_before: before, extent_after: None, stats });
        }
        if let (Some(l), Some(e)) = (r.layout, r.extent_after) {
            if e < cur_ext {
                stats.trace.push((t0.elapsed().as_secs_f32(), (cur_ext - e) as f32));
                cur = l;
                cur_ext = e;
            }
        }
    }
    let (y0, y1) = x_range(inst, &cur);
    let shifted = Layout { placements: cur.placements.iter().map(|p| Placement { tx: p.tx - y0, ..*p }).collect() };
    Ok(RecompressOut { layout: Some(shifted), extent_before: before, extent_after: Some(y1 - y0), stats })
}
