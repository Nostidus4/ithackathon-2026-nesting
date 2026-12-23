//! M8 scheduler: fallback first, then J block jobs (sparrow, w workers each), a coordinator that
//! re-composes (DP + assemble) whenever blocks improve, and commits only `finalize_layout`-valid
//! layouts with strictly more kits via atomic writes.
use crate::clock::Clock;
use anyhow::Result;
use kas_blocks::convert::{from_sparrow, normalise_block, to_sparrow_layout, Block, BlockTag};
use kas_blocks::strip_width_from_block_width;
use kas_blocks::{run_block, BlockSpec};
use kas_compose::{compose_best_until, compose_squeeze_until, Lib, SqueezeMemo, SqueezeParams};
use kas_core::model::Instance;
use kas_core::{fallback, io, safety};
use std::collections::BTreeMap;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicUsize, Ordering};
use std::sync::mpsc::{channel, RecvTimeoutError, Sender};
use std::sync::Arc;
use std::time::{Duration, Instant};

/// V3-D22 `KAS_ORIENT=s3`: orientation restriction (strategy S3) for the block runs of selected jobs, released by a
/// generic schedule of (time fraction, angular tolerance) stages. Env knobs (nothing changes without `KAS_ORIENT`):
/// `KAS_ORIENT_SCHED="0.5:0,0.2:2,0.15:5,0.15:free"` stages of each restricted phase-A job; tolerance `t` = large types
/// may take S3 angle + {-t,-t/2,0,t/2,t} (cumulative over stages), `free` = release; stage 1 = explore+compress, later
/// stages compress from the previous best (default `1:0` = plain S3),
/// `KAS_ORIENT_STAGE2=f` sugar for `(1-f):0,f:free` (two-stage),
/// `KAS_ORIENT_K=2,1` only jobs of these k restrict (default all), `KAS_ORIENT_SEEDS=0,1` only these seed indices,
/// `KAS_ORIENT_TAIL=free` phase-B warm jobs run free (default: stage-1 restriction if the schedule is a single stage, else free).
#[derive(Clone, Debug)]
pub struct Orient {
    /// (fraction of the job budget, rot_map of the stage; `None` = free)
    pub stages: Vec<(f64, Option<Arc<Vec<Option<Vec<f32>>>>>)>,
    pub ks: Option<Vec<u8>>,
    pub seeds: Option<Vec<u64>>,
    pub tail_free: bool,
}

impl Orient {
    pub fn from_env(inst: &Instance) -> Option<Orient> {
        match std::env::var("KAS_ORIENT").ok()?.as_str() {
            "s3" => {}
            other => {
                eprintln!("kas: KAS_ORIENT={other} unknown, ignored");
                return None;
            }
        }
        let list = |n: &str| std::env::var(n).ok().map(|v| v.split(',').filter_map(|x| x.trim().parse::<u64>().ok()).collect::<Vec<u64>>());
        let map = kas_blocks::orient::s3_map(inst);
        let n_res = map.iter().filter(|m| m.is_some()).count();
        eprintln!("kas: orient s3: {}/{} types restricted", n_res, map.len());
        if std::env::var("KAS_DEBUG").is_ok() {
            for (t, m) in inst.pieces.iter().zip(&map) {
                if let Some(a) = m {
                    eprintln!("kas: orient s3 {} -> {:?}", t.id, a);
                }
            }
        }
        if n_res == 0 {
            return None;
        }
        let spec = std::env::var("KAS_ORIENT_SCHED").ok().or_else(|| {
            std::env::var("KAS_ORIENT_STAGE2").ok().and_then(|v| v.parse::<f64>().ok()).map(|f2| { let f2 = f2.clamp(0.0, 0.9); format!("{}:0,{}:free", 1.0 - f2, f2) })
        });
        let stages = spec.and_then(|sp| kas_blocks::orient::build_stages(&map, &sp)).unwrap_or_else(|| vec![(1.0, Some(Arc::new(map.clone())))]);
        eprintln!("kas: orient schedule: {:?}", stages.iter().map(|(f, m)| (*f, m.is_some())).collect::<Vec<_>>());
        Some(Orient {
            stages,
            ks: list("KAS_ORIENT_K").map(|v| v.into_iter().map(|x| x as u8).collect()),
            seeds: list("KAS_ORIENT_SEEDS"),
            tail_free: std::env::var("KAS_ORIENT_TAIL").map(|v| v == "free").unwrap_or(false),
        })
    }
    pub fn applies(&self, k: u8, seed_ix: u64) -> bool {
        self.ks.as_ref().is_none_or(|v| v.contains(&k)) && self.seeds.as_ref().is_none_or(|v| v.contains(&(seed_ix % ROUND_SEED_STRIDE)))
    }
}

pub static TERM: AtomicBool = AtomicBool::new(false);

#[derive(Clone, Debug)]
pub struct Config {
    pub output: PathBuf,
    pub time: f64,
    pub threads: usize,
    pub seed: u64,
    pub rot180: bool,
    /// fraction of `--time` given to each block job (explore + compress, 50/50 as H3e)
    pub job_frac: f64,
    /// WP3 `--explore-frac`: explore share of each phase-A block job (default 0.5)
    pub explore_frac: f64,
    pub workers: Option<usize>,
    pub verbose: bool,
    /// phase A also runs fresh k=3 / k=4 blocks (replacing the second-seed k=1/k=2 jobs)
    pub k34: bool,
    /// `--rounds R` (default 1): phase A runs R times in sequence (budget split evenly), round r uses seed index
    /// `seed_ix + 10 r`; all rounds feed the same block library
    pub rounds: usize,
    /// `--kmax K` (default 4): largest block size of the default job order (only with `k34`). NOTE: kmax > 4 without
    /// `--jobs` raises the slot count to kmax, i.e. kmax x workers threads (12 at T=8 for kmax 6 = oversubscribed);
    /// for equal compute use an explicit `--jobs k2s0,k1s0,k5s0,k6s0` (any k up to 8)
    pub kmax: u8,
    /// phase B: after phase A the remaining time warm-compresses the blocks that limit the next kit
    pub tail: bool,
    /// explicit phase-A job list (ablations), e.g. "k2s0,k1s0,k3s0,k4s0"
    pub jobs: Option<Vec<(u8, u64)>>,
    /// `--snapshots DIR`: record every committed layout (demo replay); `None` = off
    pub snapshots: Option<PathBuf>,
    /// input file stem, written into snapshots/index.json
    pub instance_stem: String,
    /// C2 V2: phase B targets the next kit when the cheapest n+1 plan exceeds L by at most this fraction of L
    /// (default `TAIL_FRAC` = 0.5 %)
    pub tail_window: f64,
    /// C2 V3: in the targeted case run independent seeded attempts (all slots) instead of one warm compression per
    /// block; the first attempt that reaches its target stops the others
    pub tail_seeds: bool,
    /// C2 V3: number of distinct plan blocks the attempts are spread over (round robin, default 1 = dominant block only)
    pub tail_blocks: usize,
    /// C2 V4: when every phase-B job has ended and the incumbent improved meanwhile, plan phase B again (next n+1)
    pub tail_chain: bool,
    /// `--rotations`: allowed piece orientations in degrees (grain constraint); `None` = free rotation
    pub rotations: Option<Vec<f32>>,
    /// V3-D22 `KAS_ORIENT` (None = off, default)
    pub orient: Option<Orient>,
    /// V3-D15 `--final-compact`: also assemble plans for more kits that are up to `compact_slack` mm too long and
    /// squeeze them under L with a per-piece compaction (the existing path stays as the fallback)
    pub final_compact: bool,
    pub compact_slack: f64,
    /// time cap (s) of one compaction
    pub compact_time: f64,
    pub compact_method: kas_compose::SqueezeMethod,
    /// cap on the total compaction time as a fraction of `time` (the final attempt is exempt)
    pub compact_frac: f64,
    /// `--final-recompress`: near the end stop the block workers and shrink the best n+1 plan with sparrow's separator
    /// (moving windows, all threads), then LP
    pub final_recompress: bool,
    /// seconds before the end at which the stage starts
    pub recompress_time: f64,
    /// only plans whose DP excess is at most this (mm) are used
    pub recompress_slack: f64,
}

/// One block job: (k kits, seed index).
#[derive(Clone, Copy, Debug)]
pub struct JobPlan {
    pub k: u8,
    pub seed_ix: u64,
    /// share of the per-slot job budget (1.0 unless run sequentially)
    pub share: f64,
}

/// Phase-A job order (first `J` entries are used, `J` = number of slots).  Baseline = ACC-2 order.
pub const ORDER_BASE: [(u8, u64); 8] = [(2, 0), (1, 0), (2, 1), (1, 1), (2, 2), (1, 2), (2, 3), (1, 3)];
/// With k3/k4: equal compute as the baseline, the second-seed jobs are replaced by fresh k=3 / k=4 blocks.
pub const ORDER_K34: [(u8, u64); 8] = [(2, 0), (1, 0), (3, 0), (4, 0), (2, 1), (1, 1), (3, 1), (4, 1)];

pub fn parse_jobs(s: &str) -> Result<Vec<(u8, u64)>> {
    let mut v = vec![];
    for t in s.split(',').map(str::trim).filter(|t| !t.is_empty()) {
        let t = t.strip_prefix('k').ok_or_else(|| anyhow::anyhow!("bad job {t}"))?;
        let (k, sd) = t.split_once('s').ok_or_else(|| anyhow::anyhow!("bad job {t}"))?;
        v.push((k.parse()?, sd.parse()?));
    }
    anyhow::ensure!(!v.is_empty(), "empty --jobs");
    Ok(v)
}

/// Slots run in parallel; the jobs of one slot run one after another.  Returns (workers per job, slots).
/// Default order for `--kmax != 4`: seeds 0..4, within a seed k = 2, 1, 3, 4, 5, .. kmax (kmax = 4 gives `ORDER_K34`).
pub fn order_kmax(kmax: u8) -> Vec<(u8, u64)> {
    let mut v = vec![];
    for s in 0..4u64 {
        for k in [2u8, 1, 3, 4].into_iter().chain(5..=kmax) {
            if k <= kmax.max(1) {
                v.push((k, s));
            }
        }
    }
    v
}

/// Seed-index offset between phase-A rounds (`--rounds`).
pub const ROUND_SEED_STRIDE: u64 = 10;

pub fn plan_jobs(threads: usize, workers_override: Option<usize>, k34: bool, jobs: Option<&[(u8, u64)]>, rounds: usize, kmax: u8) -> (usize, Vec<Vec<JobPlan>>) {
    let t = threads.max(1);
    let order: Vec<(u8, u64)> = match jobs {
        Some(j) => j.to_vec(),
        None if !k34 => ORDER_BASE.to_vec(),
        None if kmax == 4 => ORDER_K34.to_vec(),
        None => order_kmax(kmax),
    };
    let mk = |&(k, s): &(u8, u64)| vec![JobPlan { k, seed_ix: s, share: 1.0 }];
    let single = t == 1 && jobs.is_none();
    let (w, mut slots): (usize, Vec<Vec<JobPlan>>) = if single {
        (1, vec![vec![JobPlan { k: 1, seed_ix: 0, share: 0.4 }, JobPlan { k: 2, seed_ix: 0, share: 0.6 }]])
    } else {
        let (mut w, mut j) = if t >= 4 { (2, (t / 2).min(8)) } else { (1, 2) };
        if t >= 4 && t < 8 {
            j = (t / 2).max(2);
        }
        if let Some(wo) = workers_override {
            w = wo.max(1);
            j = (t / w).clamp(1, 8);
        }
        if jobs.is_none() && k34 && kmax > 4 && t >= 4 {
            // one slot per k of the first seed (2,1,3,4,5,..): otherwise k5/k6 would never run at T = 8
            j = j.max(kmax as usize).min(8);
        }
        if jobs.is_some() {
            j = order.len();
        }
        (w, order.iter().take(j).map(mk).collect())
    };
    if rounds > 1 {
        let r = rounds as f64;
        for slot in slots.iter_mut() {
            let base = slot.clone();
            for jp in slot.iter_mut() {
                jp.share /= r;
            }
            for round in 1..rounds as u64 {
                slot.extend(base.iter().map(|jp| JobPlan { k: jp.k, seed_ix: jp.seed_ix + ROUND_SEED_STRIDE * round, share: jp.share / r }));
            }
        }
    }
    (w, slots)
}

struct Event {
    k: u8,
    seed_ix: u64,
    block: Block,
}

fn inject_panic_target(k: u8, seed_ix: u64) -> bool {
    std::env::var("KAS_INJECT_PANIC").map(|v| v == format!("k{k}s{seed_ix}")).unwrap_or(false)
}

fn run_slot(inst: Arc<Instance>, slot: Vec<JobPlan>, workers: usize, clock: Clock, job_total: f64, base_seed: u64,
            stop: Arc<AtomicBool>, tx: Sender<Event>, alive: Arc<AtomicUsize>, verbose: bool, rotations: Option<Vec<f32>>, explore_frac: f64, orient: Option<Orient>) {
    let mut first = true;
    for jp in slot {
        let mut seed_try = 0u64;
        loop {
            if stop.load(Ordering::Relaxed) {
                break;
            }
            let rem = clock.remaining_to_jobs();
            let mut budget = if first && seed_try == 0 { job_total * jp.share } else { job_total * jp.share };
            if seed_try > 0 {
                budget = budget.min(rem);
            }
            budget = budget.min(rem).max(0.0);
            if budget < 1.0 {
                break;
            }
            let ori = orient.as_ref().filter(|o| o.applies(jp.k, jp.seed_ix));
            let f1 = ori.map_or(1.0, |o| o.stages[0].0);
            let (expl, cmpr) = kas_blocks::split_budget(budget * f1, explore_frac);
            let seed = base_seed * 1000 + jp.seed_ix + 100 * seed_try;
            let mut spec = BlockSpec::new(jp.k, seed, workers, expl, cmpr);
            spec.rotations = rotations.clone();
            spec.rot_map = ori.and_then(|o| o.stages[0].1.clone());
            let t0 = Instant::now();
            let inj = inject_panic_target(jp.k, jp.seed_ix) && seed_try == 0;
            let (k, six) = (jp.k, jp.seed_ix);
            let txc = tx.clone();
            let inst2 = inst.clone();
            let mut cb = |bl: &kas_blocks::BlockLayout| {
                let lay = from_sparrow(&inst2, k, bl);
                let blk = normalise_block(&inst2, k, &lay, BlockTag { seed, rot180: false, t_found: t0.elapsed().as_secs_f32() });
                let _ = txc.send(Event { k, seed_ix: six, block: blk });
                if inj && t0.elapsed().as_secs_f64() > 5.0 {
                    panic!("injected panic (k{k}s{six})");
                }
            };
            let r = catch_unwind(AssertUnwindSafe(|| {
                let r1 = run_block(&inst, &spec, &stop, Some(clock.job_deadline()), Some(&mut cb));
                // V3-D22 schedule: later stages relax the restriction and compress from the best so far
                let mut best_res = r1;
                if let Some(o) = ori {
                    for (f, m) in o.stages.iter().skip(1) {
                        let prev = match &best_res {
                            Ok(res) => res.best.clone(),
                            Err(_) => None,
                        };
                        let Some(b1) = prev else { break };
                        let b2 = (budget * f).min(clock.remaining_to_jobs());
                        if b2 < 1.0 || stop.load(Ordering::Relaxed) {
                            break;
                        }
                        let mut sp2 = BlockSpec::new(jp.k, seed, workers, Duration::ZERO, Duration::from_secs_f64(b2));
                        sp2.rotations = rotations.clone();
                        sp2.rot_map = m.clone();
                        sp2.warm = Some(Arc::new(b1.clone()));
                        if let Ok(res2) = run_block(&inst, &sp2, &stop, Some(clock.job_deadline()), Some(&mut cb)) {
                            if let Some(b) = &res2.best {
                                if b.strip_width <= b1.strip_width {
                                    best_res = Ok(res2);
                                }
                            }
                        }
                    }
                }
                best_res
            }));
            let mut panicked = false;
            match r {
                Ok(Ok(res)) => {
                    if let Some(b) = &res.best {
                        let lay = from_sparrow(&inst, k, b);
                        let blk = normalise_block(&inst, k, &lay, BlockTag { seed, rot180: false, t_found: t0.elapsed().as_secs_f32() });
                        let _ = tx.send(Event { k, seed_ix: six, block: blk });
                    }
                    if let Some(m) = &res.panicked {
                        eprintln!("kas: job k{k}s{six} panicked inside sparrow: {m}");
                        panicked = true;
                    }
                }
                Ok(Err(e)) => {
                    eprintln!("kas: job k{k}s{six} failed: {e:#}");
                }
                Err(_) => {
                    eprintln!("kas: job k{k}s{six} panicked");
                    panicked = true;
                }
            }
            if verbose {
                eprintln!("kas: job k{k}s{six} try{seed_try} done at {:.1}s", clock.elapsed());
            }
            if panicked && clock.remaining_to_jobs() >= 0.25 * clock.hard.as_secs_f64() && seed_try < 2 {
                seed_try += 1;
                continue;
            }
            break;
        }
        first = false;
    }
    alive.fetch_sub(1, Ordering::SeqCst);
}

struct Incumbent {
    n: u32,
    source: String,
    /// phase B (tail) has started; only used to label snapshots
    tail: bool,
    snaps: Option<Snapshots>,
    /// V3-D15: fingerprints of the block libraries already squeezed (no repeated work on unchanged blocks)
    squeezed: std::collections::HashSet<u64>,
    /// `--final-compact` policy state (memo, gains per n, time cap), shared with the background compaction thread
    memo: Arc<std::sync::Mutex<SqueezeMemo>>,
    /// background compaction in flight: delivers (layout, n, rot180 used, snapshot info)
    pending: Option<std::sync::mpsc::Receiver<Option<SqueezeResult>>>,
    /// the forced end-of-tail attempt has been launched
    final_started: bool,
}

type SqueezeResult = (kas_core::model::Layout, u32, bool, Option<serde_json::Value>);

/// `--snapshots` recorder.  All errors are swallowed (never affect the main output).
struct Snapshots {
    dir: PathBuf,
    instance: String,
    time_budget: f64,
    entries: Vec<serde_json::Value>,
}

impl Snapshots {
    fn new(cfg: &Config) -> Option<Snapshots> {
        let dir = cfg.snapshots.clone()?;
        if let Err(e) = std::fs::create_dir_all(&dir) {
            eprintln!("kas: snapshots disabled ({e})");
            return None;
        }
        Some(Snapshots { dir, instance: cfg.instance_stem.clone(), time_budget: cfg.time, entries: vec![] })
    }

    fn record(&mut self, t: f64, n: u32, source: &str, text: &str, blocks: Option<serde_json::Value>) {
        let seq = self.entries.len();
        let file = format!("snap_{seq:04}.json");
        if io::write_atomic(&self.dir.join(&file), text.as_bytes()).is_err() {
            return;
        }
        let mut e = serde_json::json!({"seq": seq, "t": t, "n": n, "source": source, "file": file});
        if let Some(b) = blocks {
            e["blocks"] = b;
        }
        self.entries.push(e);
        let idx = serde_json::json!({"instance": self.instance, "time_budget": self.time_budget, "snapshots": self.entries});
        if let Ok(bytes) = serde_json::to_vec_pretty(&idx) {
            let _ = io::write_atomic(&self.dir.join("index.json"), &bytes);
        }
    }
}

/// Block composition of an assembled layout: left to right, one entry per block.  `first_kit` is the 0-based
/// position (by first appearance, the order of the written `set_id`s) of the block's first kit.
fn blocks_info(lib: &Lib, seq: &[usize]) -> serde_json::Value {
    let mut kit = 0u32;
    let v: Vec<serde_json::Value> = seq
        .iter()
        .map(|&i| {
            let e = &lib.entries[i];
            let k = e.block.k as u32;
            let j = serde_json::json!({"name": e.name, "k": k, "rot180": e.name.ends_with('R'), "width": e.block.width, "first_kit": kit});
            kit += k;
            j
        })
        .collect();
    serde_json::Value::Array(v)
}

fn commit(inst: &Instance, cfg: &Config, inc: &mut Incumbent, lay: &kas_core::model::Layout, source: &str, clock: &Clock, blocks: Option<serde_json::Value>) -> bool {
    let fin = safety::finalize_layout(inst, lay, cfg.seed);
    if fin.report.valid && fin.report.n > inc.n {
        if io::write_atomic(&cfg.output, fin.text.as_bytes()).is_ok() {
            eprintln!("kas: [{:6.2}s] commit n={}/{} ({source}) min_gap={:?} jitter={}", clock.elapsed(), fin.report.n, inst.ub, fin.report.min_gap, fin.jittered);
            inc.n = fin.report.n;
            inc.source = source.to_string();
            let label = if inc.tail { format!("tail+{source}") } else { source.to_string() };
            if let Some(sn) = inc.snaps.as_mut() {
                sn.record(clock.elapsed(), fin.report.n, &label, &fin.text, blocks);
            }
            return true;
        }
    }
    false
}

/// Compose from the current block slots; commit if better; then (V3-D15, behind `--final-compact`) try to squeeze a
/// plan for more kits under L by per-piece compaction.
fn compose_and_commit(inst: &Arc<Instance>, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) {
    compose_and_commit_base(inst, cfg, inc, slots, clock);
    if cfg.final_compact {
        poll_squeeze(inst, cfg, inc, clock);
        if inc.n < inst.ub && !slots.is_empty() {
            squeeze_and_commit(inst, cfg, inc, slots, clock, false);
        }
    }
}

/// Commit the result of the background compaction if it has finished.
fn poll_squeeze(inst: &Instance, cfg: &Config, inc: &mut Incumbent, clock: &Clock) {
    let Some(rx) = inc.pending.as_ref() else { return };
    match rx.try_recv() {
        Ok(res) => {
            inc.pending = None;
            commit_squeeze(inst, cfg, inc, res, clock);
        }
        Err(std::sync::mpsc::TryRecvError::Empty) => {}
        Err(_) => inc.pending = None,
    }
}

fn commit_squeeze(inst: &Instance, cfg: &Config, inc: &mut Incumbent, res: Option<SqueezeResult>, clock: &Clock) {
    if let Some((lay, n, rot, bi)) = res {
        if n > inc.n && commit(inst, cfg, inc, &lay, if rot { "squeeze+rot180" } else { "squeeze" }, clock, bi) {
            eprintln!("kas: squeeze committed n={n}");
        }
    }
}

fn slots_fingerprint(slots: &BTreeMap<(u8, u64), Block>, n: u32) -> u64 {
    use std::hash::{Hash, Hasher};
    let mut h = std::collections::hash_map::DefaultHasher::new();
    n.hash(&mut h);
    for (k, b) in slots {
        k.hash(&mut h);
        b.width.to_bits().hash(&mut h);
    }
    h.finish()
}

fn squeeze_and_commit(inst: &Arc<Instance>, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock, force: bool) {
    let dl = clock.start + clock.hard.saturating_sub(Duration::from_millis(900));
    let mut sp = SqueezeParams::new(cfg.compact_slack, cfg.compact_time, cfg.rotations.is_none(), cfg.compact_method);
    let (rot180, want_bi, n_now) = (cfg.rot180, cfg.snapshots.is_some(), inc.n);
    let fp = slots_fingerprint(slots, inc.n);
    let slots = slots.clone();
    let memo = inc.memo.clone();
    let inst2 = inst.clone();
    let mut job = move |force: bool| -> Option<SqueezeResult> {
        let mut m = memo.lock().unwrap_or_else(|e| e.into_inner());
        m.force = force;
        if force {
            sp.tries = 1;
        }
        let t0 = Instant::now();
        for rot in if rot180 { vec![true, false] } else { vec![false] } {
            if Instant::now() >= dl {
                return None;
            }
            let r = catch_unwind(AssertUnwindSafe(|| {
                let mut lib = Lib::new();
                for (&(k, s), b) in &slots {
                    lib.add_with_rot(&inst2, &format!("k{k}s{s}"), b.clone(), rot);
                }
                let mut info = vec![];
                let res = compose_squeeze_until(&mut lib, &inst2, inst2.l, n_now, &sp, Some(dl), &mut info, Some(&mut *m));
                let bi = res.as_ref().filter(|_| want_bi).map(|(_, _, seq)| blocks_info(&lib, seq));
                (res, info, bi)
            }));
            match r {
                Ok((res, info, bi)) => {
                    for i in &info {
                        eprintln!(
                            "kas: compact n={} excess {:.2} -> {:.2} mm (sweeps={} rounds={} dy={} rot={} {:.2}s{})",
                            i.n, i.excess_before, i.excess_after, i.stats.sweeps, i.stats.rounds, i.stats.dy_moves, i.stats.rot_moves, i.stats.secs,
                            if i.stats.timed_out { " TIMEOUT" } else { "" }
                        );
                    }
                    if let Some((lay, n, _)) = res {
                        eprintln!("kas: squeeze plan found n={n} ({:.2}s{})", t0.elapsed().as_secs_f64(), if force { ", final attempt" } else { "" });
                        return Some((lay, n, rot, bi));
                    }
                }
                Err(_) => eprintln!("kas: squeeze panicked (ignored)"),
            }
        }
        None
    };
    if inc.pending.is_some() || Instant::now() >= dl {
        return;
    }
    if !force && !inc.squeezed.insert(fp) {
        return;
    }
    if force {
        inc.final_started = true;
        eprintln!("kas: [{:6.2}s] final compaction attempt (cap-exempt) on the best n+1 plan", clock.elapsed());
    }
    let (tx, rx) = channel();
    inc.pending = Some(rx);
    std::thread::spawn(move || {
        let _ = tx.send(job(force));
    });
}

/// `--final-recompress` (V3-INT): the final stage.  Workers are already stopped (all threads go to the separator).
/// Takes the n+1 plan with the smallest DP excess (<= `recompress_slack`; within 10 mm prefer more blocks), assembles
/// the raw plan, shrinks it with sparrow's separator in moving 800 mm windows, then LP once, and commits the result if
/// it fits in L (exact checks in `commit`).  Panic-safe; returns false when the plan could not be loaded / nothing
/// was attempted (the caller then falls back to the LP-only forced attempt).
fn final_recompress(inst: &Arc<Instance>, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) -> bool {
    let end = clock.start + clock.hard.saturating_sub(Duration::from_millis(1500));
    let avail = end.saturating_duration_since(Instant::now()).as_secs_f64();
    if avail < 8.0 || slots.is_empty() {
        return false;
    }
    let want = inc.n + 1;
    let r = catch_unwind(AssertUnwindSafe(|| -> Option<(kas_core::model::Layout, f64, f64, f64)> {
        // choose the plan: smallest excess, ties within 10 mm -> more blocks
        let mut cands: Vec<(f64, usize, bool, Vec<usize>)> = vec![];
        let mut libs = vec![];
        for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            let r = lib.min_extent(inst.ub + 2);
            if let Some(p) = r.get(want as usize).and_then(|p| p.as_ref()) {
                if p.length - inst.l <= cfg.recompress_slack {
                    cands.push((p.length - inst.l, p.seq.len(), rot, p.seq.clone()));
                }
            }
            libs.push((rot, lib));
        }
        let best_ex = cands.iter().map(|c| c.0).fold(f64::INFINITY, f64::min);
        let pick = cands.iter().filter(|c| c.0 <= best_ex + 10.0).max_by_key(|c| (c.1, std::cmp::Reverse((c.0 * 100.0) as i64)))?;
        let lib = &libs.iter().find(|(r, _)| *r == pick.2)?.1;
        let lay = lib.assemble_until(&pick.3, Some(end))?;
        let (lo, hi) = kas_compose::layout_xrange(inst, &lay);
        eprintln!("kas: [{:6.2}s] recompress: n={want} plan excess~{:.1} mm (assembled {:.1}), {} blocks, rot180={}", clock.elapsed(), pick.0, hi - inst.l, pick.1, pick.2);
        if lo < -1e-6 {
            return None;
        }
        if hi <= inst.l {
            return Some((lay, hi - inst.l, hi - inst.l, hi - inst.l));
        }
        let avail = end.saturating_duration_since(Instant::now()).as_secs_f64();
        let lp_secs = (0.15 * avail).clamp(5.0, 25.0);
        let rc_secs = (avail - lp_secs - 5.0).max(1.0);
        let k = lay.n_sets() as u8;
        let o = kas_blocks::recompress::RecompressOpts {
            seed: cfg.seed,
            workers: cfg.threads.max(1),
            target_extent: inst.l,
            window: None,
            moving: Some((800.0, 800.0)),
            attempt_secs: 4.0,
            total_secs: rc_secs,
            widen: 3.0,
            sep: 1.005,
            min_step: 0.05,
            step0: 4.0,
            init_secs: Some(5.0),
            abort_on_init_fail: true,
            pool: None,
        };
        let stop = std::sync::atomic::AtomicBool::new(false);
        let t0 = Instant::now();
        let rc = kas_blocks::recompress::recompress_layout(inst, &lay, k, &o, &stop).ok()?;
        let lay1 = rc.layout?;
        let (lo1, hi1) = kas_compose::layout_xrange(inst, &lay1);
        eprintln!("kas: recompress: sparrow excess {:.1} -> {:.1} mm in {:.1}s (attempts={} successes={})", hi - inst.l, hi1 - inst.l, t0.elapsed().as_secs_f64(), rc.stats.attempts, rc.stats.successes);
        let mut best = (lay1.clone(), hi1);
        if hi1 > inst.l && lo1 >= -1e-6 {
            let lpp = kas_compose::lp::LpParams { stop_at: Some(inst.l - 0.01), deadline: Some(end), ..Default::default() };
            let (l2, _) = kas_compose::lp::lp_compact(inst, &lay1, &lpp);
            let (lo2, hi2) = kas_compose::layout_xrange(inst, &l2);
            eprintln!("kas: recompress: LP excess {:.1} -> {:.1} mm", hi1 - inst.l, hi2 - inst.l);
            if lo2 >= -1e-6 && hi2 < hi1 {
                best = (l2, hi2);
            }
        }
        Some((best.0, hi - inst.l, hi1 - inst.l, best.1 - inst.l))
    }));
    match r {
        Ok(Some((lay, _b, _s, after))) => {
            if after <= 0.0 && commit(inst, cfg, inc, &lay, "recompress", clock, None) {
                eprintln!("kas: recompress committed n={}", inc.n);
            } else {
                eprintln!("kas: recompress: result does not fit / was rejected (excess {:.1} mm)", after);
            }
            true
        }
        Ok(None) => {
            eprintln!("kas: recompress: plan unavailable or could not be loaded; falling back");
            false
        }
        Err(_) => {
            eprintln!("kas: recompress panicked (ignored)");
            false
        }
    }
}

fn recompress_plan_exists(inst: &Instance, cfg: &Config, slots: &BTreeMap<(u8, u64), Block>, want: u32) -> bool {
    catch_unwind(AssertUnwindSafe(|| {
        for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            let r = lib.min_extent(inst.ub + 2);
            if r.get(want as usize).and_then(|p| p.as_ref()).is_some_and(|p| p.length - inst.l <= cfg.recompress_slack) {
                return true;
            }
        }
        false
    }))
    .unwrap_or(false)
}

/// End of the run: wait (until the compaction deadline) for a running background compaction and commit its result.
fn finish_squeeze(inst: &Instance, cfg: &Config, inc: &mut Incumbent, clock: &Clock) {
    if let Some(rx) = inc.pending.take() {
        let dl = clock.start + clock.hard.saturating_sub(Duration::from_millis(900));
        if let Ok(res) = rx.recv_timeout(dl.saturating_duration_since(Instant::now())) {
            commit_squeeze(inst, cfg, inc, res, clock);
        }
    }
    let m = inc.memo.lock().unwrap_or_else(|e| e.into_inner());
    eprintln!(
        "kas: compaction summary: calls={} secs={:.2} cap={:.1}s skipped(memo/hopeless/cap)={}/{}/{}",
        m.calls, m.secs_used, m.cap_secs, m.skipped_memo, m.skipped_hopeless, m.skipped_cap
    );
}

fn compose_and_commit_base(inst: &Instance, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) {
    let dl = clock.start + clock.hard.saturating_sub(Duration::from_millis(600));
    if slots.is_empty() {
        return;
    }
    for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
        let r = catch_unwind(AssertUnwindSafe(|| {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            let want = cfg.snapshots.is_some();
            compose_best_until(&mut lib, inst, inst.l, 3, Some(dl)).map(|(lay, n, seq)| (lay, n, if want { Some(blocks_info(&lib, &seq)) } else { None }))
        }));
        match r {
            Ok(Some((lay, n, bi))) => {
                if n <= inc.n {
                    return;
                }
                let before = inc.n;
                if commit(inst, cfg, inc, &lay, if rot { "dp+rot180" } else { "dp" }, clock, bi) && inc.n >= n {
                    return;
                }
                if inc.n > before {
                    return;
                }
            }
            Ok(None) => {}
            Err(_) => eprintln!("kas: compose panicked (ignored)"),
        }
    }
}

/// One phase-B job: warm-compress an existing block (same `(k, seed_ix)` key; only a narrower result replaces it).
#[derive(Clone, Debug)]
pub struct WarmJob {
    pub key: (u8, u64),
    pub base: Block,
    /// stop early once the block is this wide (kas frame, `xmax - xmin`)
    pub target_w: Option<f64>,
    /// seed offset of this attempt (`--tail-seeds`: attempts on the same block differ only here)
    pub attempt: u64,
    /// this job's own target cell (also in `peers`); `None` = no target
    pub cell: Option<Arc<AtomicU32>>,
    /// all target cells of the attempt group: the first attempt to reach its target raises them to +inf, which stops
    /// every sibling at its next check
    pub peers: Option<Arc<Vec<Arc<AtomicU32>>>>,
}

/// H4 rule (research/07): the tail step applies when the cheapest plan for `n + 1` kits is at most this
/// fraction of the sheet length too long.
pub const TAIL_FRAC: f64 = 0.005;

/// Choose the phase-B jobs from the current block library.  The plan for `n + 1` kits with the smallest excess
/// `e` is looked up in the DP; the blocks that appear most often in it are the ones to shrink: if the dominant
/// block occurs `c` times, narrowing it by `e / c` makes the plan fit.  If `e` is larger than `TAIL_FRAC * L` the
/// jobs are plain warm compressions (no target) of the same blocks.
pub fn plan_tail(inst: &Instance, cfg: &Config, slots: &BTreeMap<(u8, u64), Block>, n_now: u32, n_slots: usize) -> Vec<WarmJob> {
    let mut lib = Lib::new();
    let mut keys: Vec<(u8, u64)> = vec![];
    for (&(k, s), b) in slots {
        lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), cfg.rot180);
        keys.push((k, s));
        if cfg.rot180 {
            keys.push((k, s));
        }
    }
    let r = lib.min_extent(inst.ub + 2);
    let plan = r.get(n_now as usize + 1).and_then(|p| p.as_ref());
    let (excess, counts) = match plan {
        Some(p) => {
            let mut c: BTreeMap<(u8, u64), u32> = BTreeMap::new();
            for &i in &p.seq {
                *c.entry(keys[i]).or_default() += 1;
            }
            (p.length - inst.l, c)
        }
        None => (f64::INFINITY, BTreeMap::new()),
    };
    let applicable = excess > 0.0 && excess <= cfg.tail_window * inst.l;
    // keys by (kits covered in the plan) desc, then by block width desc; unused blocks last
    let mut order: Vec<(u8, u64)> = slots.keys().copied().collect();
    order.sort_by(|a, b| {
        let ca = counts.get(a).copied().unwrap_or(0) as f64 * slots[a].width;
        let cb = counts.get(b).copied().unwrap_or(0) as f64 * slots[b].width;
        cb.partial_cmp(&ca).unwrap()
    });
    eprintln!("kas: phase B: n={} next plan excess={:.2} mm ({}), dominant {:?}", n_now, excess, if applicable { "targeted" } else { "plain compress" }, order.first());
    if cfg.tail_seeds && applicable {
        // C2 V3: n_slots independent attempts, spread round robin over the first `tail_blocks` plan blocks
        let cand: Vec<(u8, u64)> = order.iter().copied().filter(|k| counts.contains_key(k)).take(cfg.tail_blocks.max(1)).collect();
        if !cand.is_empty() {
            let n = n_slots.max(1);
            let cells: Vec<Arc<AtomicU32>> = (0..n).map(|_| Arc::new(AtomicU32::new(0))).collect();
            let peers = Arc::new(cells.clone());
            return (0..n)
                .map(|i| {
                    let key = cand[i % cand.len()];
                    let base = slots[&key].clone();
                    let c = counts[&key].max(1) as f64;
                    let tw = base.width - (excess / c + 0.3);
                    cells[i].store(strip_width_from_block_width(tw).to_bits(), Ordering::SeqCst);
                    WarmJob { key, base, target_w: Some(tw), attempt: i as u64, cell: Some(cells[i].clone()), peers: Some(peers.clone()) }
                })
                .collect();
        }
    }
    order
        .into_iter()
        .take(n_slots.max(1))
        .enumerate()
        .map(|(i, key)| {
            let base = slots[&key].clone();
            let c = counts.get(&key).copied().unwrap_or(0).max(1) as f64;
            let target_w = if applicable && counts.contains_key(&key) { Some(base.width - (excess / c + 0.3)) } else { None };
            let cell = target_w.map(|tw| Arc::new(AtomicU32::new(strip_width_from_block_width(tw).to_bits())));
            WarmJob { key, base, target_w, attempt: i as u64, cell, peers: None }
        })
        .collect()
}

fn run_warm(inst: Arc<Instance>, job: WarmJob, workers: usize, clock: Clock, base_seed: u64, jix: u64,
            stop: Arc<AtomicBool>, tx: Sender<Event>, alive: Arc<AtomicUsize>, verbose: bool, rotations: Option<Vec<f32>>, orient: Option<Orient>) {
    let (k, six) = job.key;
    let budget = clock.remaining_to_jobs();
    if budget >= 1.0 {
        let seed = base_seed * 1000 + 500 + jix.max(job.attempt);
        let mut spec = BlockSpec::new(k, seed, workers, Duration::ZERO, Duration::from_secs_f64(budget));
        spec.rotations = rotations;
        spec.rot_map = orient.filter(|o| !o.tail_free && o.stages.len() == 1 && o.applies(k, six)).and_then(|o| o.stages[0].1.clone());
        spec.warm = Some(Arc::new(to_sparrow_layout(&inst, &job.base.lay, strip_width_from_block_width(job.base.width) + 0.01)));
        spec.target = job.cell.clone();
        let t0 = Instant::now();
        let txc = tx.clone();
        let inst2 = inst.clone();
        let (tw_hit, peers) = (job.target_w, job.peers.clone());
        let mut cb = |bl: &kas_blocks::BlockLayout| {
            let lay = from_sparrow(&inst2, k, bl);
            let blk = normalise_block(&inst2, k, &lay, BlockTag { seed, rot180: false, t_found: t0.elapsed().as_secs_f32() });
            if let (Some(tw), Some(ps)) = (tw_hit, peers.as_ref()) {
                if blk.width <= tw + 1e-6 {
                    // first success: the library now holds a block narrow enough for the n+1 plan, stop the siblings
                    for p in ps.iter() {
                        p.store(f32::INFINITY.to_bits(), Ordering::SeqCst);
                    }
                }
            }
            let _ = txc.send(Event { k, seed_ix: six, block: blk });
        };
        let r = catch_unwind(AssertUnwindSafe(|| run_block(&inst, &spec, &stop, Some(clock.job_deadline()), Some(&mut cb))));
        match r {
            Ok(Ok(res)) => {
                if verbose {
                    eprintln!("kas: warm job k{k}s{six} done at {:.1}s (target hit: {}, n_feasible {})", clock.elapsed(), res.stats.hit_target, res.stats.n_feasible);
                }
            }
            Ok(Err(e)) => eprintln!("kas: warm job k{k}s{six} failed: {e:#}"),
            Err(_) => eprintln!("kas: warm job k{k}s{six} panicked"),
        }
    }
    alive.fetch_sub(1, Ordering::SeqCst);
}

pub fn run(inst: Instance, cfg: Config, t0: Instant) -> Result<()> {
    let clock = Clock::new(t0, cfg.time);
    let inst = Arc::new(inst);
    let finished = Arc::new(AtomicBool::new(false));

    // Stage 0: fallback, written immediately.
    let allowed_rad: Option<Vec<f64>> = cfg.rotations.as_ref().map(|v| v.iter().map(|a| (*a as f64).to_radians()).collect());
    let fb = fallback::shelf_layout_rot(&inst, allowed_rad.as_deref());
    let fin = safety::finalize_layout(&inst, &fb, cfg.seed);
    io::write_atomic(&cfg.output, fin.text.as_bytes())?;
    let mut inc = Incumbent { n: fin.report.n, source: "fallback".into(), tail: false, snaps: Snapshots::new(&cfg), squeezed: Default::default(), memo: Arc::new(std::sync::Mutex::new(SqueezeMemo::new(cfg.compact_frac * cfg.time))), pending: None, final_started: false };
    if let Some(sn) = inc.snaps.as_mut() {
        sn.record(clock.elapsed(), fin.report.n, "fallback", &fin.text, None);
    }
    eprintln!("kas: {} fallback n={}/{} threads={} budget={}s t={:.3}s", inst.name, inc.n, inst.ub, cfg.threads, cfg.time, clock.elapsed());

    // watchdog: the file on disk is always valid, so exiting is safe.
    {
        let fin_flag = finished.clone();
        let at = clock.watchdog_at();
        // `Instant` (mach_absolute_time) does not advance while the machine sleeps, so also watch the wall clock:
        // a system sleep mid-run must not push the process past `--time` (seen: 80 s of Instant = 102 s real).
        let wall_end = std::time::SystemTime::now() + (at - Instant::now());
        std::thread::spawn(move || {
            loop {
                if std::time::SystemTime::now() >= wall_end && !fin_flag.load(Ordering::Relaxed) {
                    eprintln!("kas: watchdog (wall clock) fired, exiting with the committed file");
                    std::process::exit(0);
                }
                if fin_flag.load(Ordering::Relaxed) {
                    return;
                }
                let now = Instant::now();
                if now >= at {
                    eprintln!("kas: watchdog fired, exiting with the committed file");
                    std::process::exit(0);
                }
                std::thread::sleep((at - now).min(Duration::from_millis(100)));
            }
        });
    }
    install_signals();

    // Only truly huge instances skip the search (the output alone would be tens of thousands of polygons);
    // everything else is protected by deadlines (jobs, compose/assemble, watchdog), not by a size cut.
    let total_pieces = inst.ub as u64 * inst.pieces_per_set() as u64;
    if inst.ub == 0 || total_pieces > 40_000 || inst.pieces_per_set() > 1500 {
        eprintln!("kas: out of the block-search scope (ub=0 / {total_pieces} pieces in the optimum / {} pieces per kit); keeping fallback", inst.pieces_per_set());
        finished.store(true, Ordering::SeqCst);
        return Ok(());
    }

    let (w, slots_plan) = plan_jobs(cfg.threads, cfg.workers, cfg.k34, cfg.jobs.as_deref(), cfg.rounds.max(1), cfg.kmax);
    let n_slots = slots_plan.len();
    let job_total = (cfg.job_frac * clock.hard.as_secs_f64()).min(clock.hard.as_secs_f64() - clock.reserve.as_secs_f64() - 1.5).max(1.0);
    eprintln!("kas: plan w={} slots={} job_budget={:.1}s", w, slots_plan.len(), job_total);
    let stop = Arc::new(AtomicBool::new(false));
    let (tx, rx) = channel::<Event>();
    let alive = Arc::new(AtomicUsize::new(slots_plan.len()));
    let mut handles = vec![];
    for slot in slots_plan {
        let (i2, st, tx2, al) = (inst.clone(), stop.clone(), tx.clone(), alive.clone());
        let (seed, verbose, rots) = (cfg.seed, cfg.verbose, cfg.rotations.clone());
        let ef = cfg.explore_frac;
        let ori = cfg.orient.clone();
        handles.push(std::thread::spawn(move || run_slot(i2, slot, w, clock, job_total, seed, st, tx2, al, verbose, rots, ef, ori)));
    }
    let tx_b = tx.clone();
    drop(tx);

    let mut slots: BTreeMap<(u8, u64), Block> = BTreeMap::new();
    let mut dirty = false;
    let mut b_started = false;
    let mut b_n = 0u32;
    let mut last_compose = Instant::now() - Duration::from_secs(10);
    let mut rc_done = false;
    let mut rc_next = Instant::now();
    let mut rc_logged = false;
    loop {
        match rx.recv_timeout(Duration::from_millis(100)) {
            Ok(ev) => {
                let mut put = |ev: Event| {
                    let e = slots.get(&(ev.k, ev.seed_ix));
                    if e.is_none_or(|o| ev.block.width < o.width - 1e-9) {
                        slots.insert((ev.k, ev.seed_ix), ev.block);
                        dirty = true;
                    }
                };
                put(ev);
                while let Ok(ev) = rx.try_recv() {
                    put(ev);
                }
            }
            Err(RecvTimeoutError::Timeout) => {}
            Err(RecvTimeoutError::Disconnected) => {}
        }
        let term = TERM.load(Ordering::Relaxed);
        if cfg.final_recompress && !rc_done && Instant::now() >= rc_next && !term && inc.n < inst.ub && !slots.is_empty() && Instant::now() + Duration::from_secs_f64(cfg.recompress_time) >= clock.start + clock.hard.saturating_sub(Duration::from_millis(1500)) {
            if !recompress_plan_exists(&inst, &cfg, &slots, inc.n + 1) {
                if !rc_logged {
                    rc_logged = true;
                    eprintln!("kas: [{:6.2}s] recompress: no n={} plan within {:.0} mm now; stage not started, solver continues (re-checked every 3 s, logged once)", clock.elapsed(), inc.n + 1, cfg.recompress_slack);
                }
                rc_next = Instant::now() + Duration::from_secs(3);
            } else {
            rc_done = true;
            inc.final_started = true; // the LP-only forced attempt is only the fallback of this stage
            // stop the block workers (all threads go to the separator), then compose what they delivered
            stop.store(true, Ordering::SeqCst);
            let w_end = Instant::now() + Duration::from_secs(3);
            while alive.load(Ordering::SeqCst) > 0 && Instant::now() < w_end {
                std::thread::sleep(Duration::from_millis(20));
            }
            while let Ok(ev) = rx.try_recv() {
                let e = slots.get(&(ev.k, ev.seed_ix));
                if e.is_none_or(|o| ev.block.width < o.width - 1e-9) {
                    slots.insert((ev.k, ev.seed_ix), ev.block);
                }
            }
            if let Some(rxp) = inc.pending.take() {
                // a background compaction still running: give it a few seconds, then go on without it
                if let Ok(res) = rxp.recv_timeout(Duration::from_secs(3)) {
                    commit_squeeze(&inst, &cfg, &mut inc, res, &clock);
                }
            }
            compose_and_commit(&inst, &cfg, &mut inc, &slots, &clock);
            dirty = false;
            if inc.n < inst.ub && !final_recompress(&inst, &cfg, &mut inc, &slots, &clock) {
                // load failure: the existing LP-only forced attempt on the best n+1 plan
                squeeze_and_commit(&inst, &cfg, &mut inc, &slots, &clock, true);
            }
            finish_squeeze(&inst, &cfg, &mut inc, &clock);
            break;
            }
        }
        if cfg.final_compact {
            poll_squeeze(&inst, &cfg, &mut inc, &clock);
            // forced attempt on the best n+1 plan, started early enough to finish inside the job window
            if !inc.final_started && inc.pending.is_none() && !term && inc.n < inst.ub && !slots.is_empty() && clock.remaining_to_jobs() <= cfg.compact_time.min(0.2 * clock.hard.as_secs_f64()) {
                squeeze_and_commit(&inst, &cfg, &mut inc, &slots, &clock, true);
            }
        }
        if cfg.tail_chain && b_started && dirty && alive.load(Ordering::SeqCst) == 0 && !term {
            // phase-B jobs ended: commit their last block before deciding whether to plan another round
            compose_and_commit(&inst, &cfg, &mut inc, &slots, &clock);
            dirty = false;
            last_compose = Instant::now();
        }
        // phase B: all phase-A jobs finished -> spend the rest of the budget on the blocks that limit the next kit
        if cfg.tail && (!b_started || (cfg.tail_chain && inc.n > b_n)) && alive.load(Ordering::SeqCst) == 0 && !term && inc.n < inst.ub && !slots.is_empty() && clock.remaining_to_jobs() >= 3.0 {
            b_started = true;
            inc.tail = true;
            while let Ok(ev) = rx.try_recv() {
                let e = slots.get(&(ev.k, ev.seed_ix));
                if e.is_none_or(|o| ev.block.width < o.width - 1e-9) {
                    slots.insert((ev.k, ev.seed_ix), ev.block);
                    dirty = true;
                }
            }
            if dirty {
                compose_and_commit(&inst, &cfg, &mut inc, &slots, &clock);
                dirty = false;
                last_compose = Instant::now();
            }
            b_n = inc.n;
            let jobs = plan_tail(&inst, &cfg, &slots, inc.n, n_slots);
            alive.fetch_add(jobs.len(), Ordering::SeqCst);
            for (i, j) in jobs.into_iter().enumerate() {
                let (i2, st, tx2, al) = (inst.clone(), stop.clone(), tx_b.clone(), alive.clone());
                let (seed, verbose, rots) = (cfg.seed, cfg.verbose, cfg.rotations.clone());
                let ori = cfg.orient.clone();
                std::thread::spawn(move || run_warm(i2, j, w, clock, seed, i as u64, st, tx2, al, verbose, rots, ori));
            }
        }
        let all_done = alive.load(Ordering::SeqCst) == 0;
        if dirty && (last_compose.elapsed() >= Duration::from_millis(1500) || all_done || term) {
            compose_and_commit(&inst, &cfg, &mut inc, &slots, &clock);
            dirty = false;
            last_compose = Instant::now();
        }
        if inc.n >= inst.ub {
            eprintln!("kas: reached UB, stopping");
            break;
        }
        if all_done || term || Instant::now() >= clock.job_deadline() + Duration::from_millis(300) {
            break;
        }
    }
    stop.store(true, Ordering::SeqCst);
    // jobs obey `stop`/deadline; wait for them but never past the hard limit
    let hard_end = clock.start + clock.hard;
    while alive.load(Ordering::SeqCst) > 0 && Instant::now() < hard_end.saturating_sub_dur(Duration::from_millis(400)) {
        std::thread::sleep(Duration::from_millis(20));
    }
    while let Ok(ev) = rx.try_recv() {
        let e = slots.get(&(ev.k, ev.seed_ix));
        if e.is_none_or(|o| ev.block.width < o.width - 1e-9) {
            slots.insert((ev.k, ev.seed_ix), ev.block);
            dirty = true;
        }
    }
    if dirty {
        compose_and_commit(&inst, &cfg, &mut inc, &slots, &clock);
    }
    if cfg.final_compact {
        finish_squeeze(&inst, &cfg, &mut inc, &clock);
    }
    eprintln!("kas: done n={}/{} source={} wall={:.2}s", inc.n, inst.ub, inc.source, clock.elapsed());
    finished.store(true, Ordering::SeqCst);
    drop(handles); // detached; process exit ends any straggler
    Ok(())
}

trait InstantExt {
    fn saturating_sub_dur(self, d: Duration) -> Instant;
}
impl InstantExt for Instant {
    fn saturating_sub_dur(self, d: Duration) -> Instant {
        self.checked_sub(d).unwrap_or(self)
    }
}

extern "C" fn on_term(_: libc::c_int) {
    TERM.store(true, Ordering::SeqCst);
}

fn install_signals() {
    unsafe {
        libc::signal(libc::SIGTERM, on_term as extern "C" fn(libc::c_int) as libc::sighandler_t);
        libc::signal(libc::SIGINT, on_term as extern "C" fn(libc::c_int) as libc::sighandler_t);
    }
}
