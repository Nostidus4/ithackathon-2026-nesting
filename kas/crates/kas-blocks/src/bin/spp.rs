//! E0 harness driver (experiments/esicup): run the KAS block-compressor engine (the sparrow fork, `optimizer::run_block`)
//! on an arbitrary sparrow/ESICUP strip-packing instance JSON (`ExtSPInstance`, optionally with `min_item_separation`).
//!   spp --instance X.json --out R.json --t 80 --seed 0 --workers 2 [--explore-frac 0.5]
//! Does not touch kas defaults; only a new bin. Output R.json: strip_width, items [[id,rot_deg,tx,ty]], evals/moves/iters, trace.
use anyhow::{Context, Result};
use jagua_rs::io::import::Importer;
use jagua_rs::probs::spp::io::ext_repr::ExtSPInstance;
use jagua_rs::probs::spp::io::import_instance;
use sparrow::config::BlockSpec;
use sparrow::optimizer::{self, BlockLayout};
use sparrow::util::listener::{ReportType, SolutionListener};
use sparrow::util::terminator::Terminator;
use std::time::{Duration, Instant};

struct Term { timeout: Option<jagua_rs::Instant> }
impl Terminator for Term {
    fn kill(&self) -> bool { self.timeout.is_some_and(|t| jagua_rs::Instant::now() > t) }
    fn new_timeout(&mut self, d: Duration) { self.timeout = Some(jagua_rs::Instant::now() + d); }
    fn timeout_at(&self) -> Option<jagua_rs::Instant> { self.timeout }
}

struct Rec { t0: Instant, best_w: f32, best: Option<BlockLayout>, trace: Vec<(f32, f32)> }
impl SolutionListener for Rec {
    fn report(&mut self, report: ReportType, sol: &jagua_rs::probs::spp::entities::SPSolution) {
        if matches!(report, ReportType::ExplFeas | ReportType::CmprFeas | ReportType::Final) && sol.strip_width() < self.best_w {
            self.best_w = sol.strip_width();
            self.best = Some(BlockLayout::from_solution(sol));
            self.trace.push((self.t0.elapsed().as_secs_f32(), self.best_w));
        }
    }
}

fn arg(a: &[String], name: &str) -> Option<String> {
    a.iter().position(|x| x == name).and_then(|i| a.get(i + 1).cloned())
}

fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    let inst_path = arg(&a, "--instance").context("--instance")?;
    let out = arg(&a, "--out").context("--out")?;
    let t: f64 = arg(&a, "--t").context("--t")?.parse()?;
    let seed: u64 = arg(&a, "--seed").map(|x| x.parse().unwrap()).unwrap_or(0);
    let workers: usize = arg(&a, "--workers").map(|x| x.parse().unwrap()).unwrap_or(2);
    let frac: f64 = arg(&a, "--explore-frac").map(|x| x.parse().unwrap()).unwrap_or(0.5); // blk/kas split = 50:50
    let ext: ExtSPInstance = serde_json::from_str(&std::fs::read_to_string(&inst_path)?)?;
    let spec = BlockSpec::new(seed, workers, Duration::from_secs_f64(t * frac), Duration::from_secs_f64(t * (1.0 - frac)));
    let cfg = spec.sparrow_config();
    let importer = Importer::new(cfg.cde_config, cfg.poly_simpl_tolerance, cfg.narrow_concavity_cutoff_ratio);
    let sp_inst = import_instance(&importer, &ext)?;
    let mut rec = Rec { t0: Instant::now(), best_w: f32::INFINITY, best: None, trace: vec![] };
    let mut term = Term { timeout: None };
    let t0 = Instant::now();
    let r = optimizer::run_block(sp_inst, spec, &mut term, &mut rec)?;
    let wall = t0.elapsed().as_secs_f64();
    let items: Vec<_> = r.best.items.iter().map(|i| serde_json::json!([i.item_id, i.rot_deg, i.tx, i.ty])).collect();
    let j = serde_json::json!({"engine": "kas_spp", "strip_width": r.best.strip_width, "items": items, "wall": wall,
        "evals": r.stats.prof.evals, "moves": r.stats.prof.moves, "iters": r.stats.prof.n_iter, "n_feas": r.stats.n_feasible,
        "trace": rec.trace});
    std::fs::write(&out, serde_json::to_string(&j)?)?;
    Ok(())
}
