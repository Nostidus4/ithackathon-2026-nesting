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
/// generic schedule of stages. Env knobs (nothing changes without `KAS_ORIENT`):
/// `KAS_ORIENT_SCHED="0.5:0,0.2:2,0.15:5,0.15:free"`: items `fraction:tol[:full]`, tol = degrees (S3 angle +{-t,-t/2,0,t/2,t},
/// cumulative) | `free` | `sel<m>` (release the m restricted types with the largest probed gain); later stages compress from the
/// previous best, `:full` = explore + compress instead. Default `1:0` = plain S3. `KAS_ORIENT_STAGE2=f` = `(1-f):0,f:free`,
/// `KAS_ORIENT_K=2,1` only jobs of these k restrict (default all), `KAS_ORIENT_SEEDS=0,1` only these seed indices,
/// `KAS_ORIENT_TAIL=free` phase-B warm jobs run free (default: S3 if the schedule is the single stage `1:0`, else free).
#[derive(Clone, Debug)]
pub struct Orient {
    pub map: Arc<Vec<Option<Vec<f32>>>>,
    pub sched: Vec<kas_blocks::orient::StageSpec>,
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
        let sched = spec.and_then(|sp| kas_blocks::orient::parse_sched(&sp)).unwrap_or_else(|| kas_blocks::orient::parse_sched("1:0").unwrap());
        eprintln!("kas: orient schedule: {:?}", sched);
        Some(Orient {
            map: Arc::new(map),
            sched,
            ks: list("KAS_ORIENT_K").map(|v| v.into_iter().map(|x| x as u8).collect()),
            seeds: list("KAS_ORIENT_SEEDS"),
            tail_free: std::env::var("KAS_ORIENT_TAIL").map(|v| v == "free").unwrap_or(false),
        })
    }
    pub fn applies(&self, k: u8, seed_ix: u64) -> bool {
        self.ks.as_ref().is_none_or(|v| v.contains(&k)) && self.seeds.as_ref().is_none_or(|v| v.contains(&(seed_ix % ROUND_SEED_STRIDE)))
    }
    /// plain S3 (single stage, tolerance 0): the only case where the tail keeps the restriction
    pub fn plain(&self) -> bool {
        self.sched.len() == 1 && matches!(self.sched[0].kind, kas_blocks::orient::Kind::Tol(t) if t == 0.0)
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
    /// V3-D13 `--schedule target300`: phase B runs in rounds that warm-compress only the blocks of the cheapest
    /// plan for the next kit, re-planning after every round (default off)
    pub target: bool,
    /// length of one phase-B round in seconds (`--round-secs`, target schedule only)
    pub round_secs: f64,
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
    /// V3-D21 `--final-k K`: the final stage works on the K best distinct n+1 plans (1 = the single plan of before)
    pub final_k: usize,
    /// V3-D21 `--rc-iter MM`: keep iterating sparrow/LP rounds while the residual excess is below MM (0 = single pass)
    pub rc_iter: f64,
    /// `--rc-iter-mode raw`: later rounds restart from the raw plan (other seed/window offset) instead of the compacted layout
    pub rc_iter_raw: bool,
    /// `--rc-retry`: use the V3-D21 stage (lower load separation on a failed load, next candidate) even with K = 1, no iteration
    pub rc_retry: bool,
    /// `--rc-slp`: after the LP also run the rotation SLP (only when the instance allows free rotation)
    pub rc_slp: bool,
    /// V3-D25 `--rc-lp-first`: the final stage runs LP+SLP chains (portfolio over left-wall margins `rc_margins`, up to 3
    /// passes each, one thread per margin) on the raw plan BEFORE sparrow, and after every sparrow round
    pub rc_lp_first: bool,
    pub rc_margins: Vec<f64>,
    /// separation used by sparrow when it loads an LP-compacted layout (LP leaves gaps of about 1.002)
    pub rc_sep2: f64,
    /// seconds of one sparrow round in the iterating stage (0 = auto)
    pub rc_round: f64,
    /// `--wall-margin S`: the clock's hard limit is `time - S`
    pub wall_margin: f64,
}

/// One block job: (k kits, seed index).
#[derive(Clone, Copy, Debug)]
pub struct JobPlan {
    pub k: u8,
    pub seed_ix: u64,
    /// share of the per-slot job budget (1.0 unless run sequentially)
    pub share: f64,
    /// V5 (`KAS_SYM`): centrally symmetric block job (even k only)
    pub sym: bool,
}

/// V5: seed-index offset of the symmetric twin of a k=2 job (keeps its block in a separate library slot).
pub const SYM_SEED_OFFSET: u64 = 500;

/// V5 `KAS_SYM=1` (unset => plan unchanged): the first k=2 job hands `KAS_SYM_FRAC` (default 0.5) of its budget to a
/// centrally symmetric k=2 job in the same slot, so the library gets one more block at no extra compute.
pub fn add_sym_job(mut slots: Vec<Vec<JobPlan>>) -> Vec<Vec<JobPlan>> {
    if std::env::var("KAS_SYM").map(|v| v != "1").unwrap_or(true) {
        return slots;
    }
    let f = std::env::var("KAS_SYM_FRAC").ok().and_then(|v| v.parse::<f64>().ok()).unwrap_or(0.5).clamp(0.05, 0.95);
    for slot in slots.iter_mut() {
        if let Some(i) = slot.iter().position(|jp| jp.k == 2 && !jp.sym) {
            let base = slot[i];
            slot[i].share = base.share * (1.0 - f);
            slot.insert(i + 1, JobPlan { k: 2, seed_ix: base.seed_ix + SYM_SEED_OFFSET, share: base.share * f, sym: true });
            break;
        }
    }
    slots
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
    let mk = |&(k, s): &(u8, u64)| vec![JobPlan { k, seed_ix: s, share: 1.0, sym: false }];
    let single = t == 1 && jobs.is_none();
    let (w, mut slots): (usize, Vec<Vec<JobPlan>>) = if single {
        (1, vec![vec![JobPlan { k: 1, seed_ix: 0, share: 0.4, sym: false }, JobPlan { k: 2, seed_ix: 0, share: 0.6, sym: false }]])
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
                slot.extend(base.iter().map(|jp| JobPlan { k: jp.k, seed_ix: jp.seed_ix + ROUND_SEED_STRIDE * round, share: jp.share / r, sym: jp.sym }));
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
            let (expl, cmpr) = kas_blocks::split_budget(budget, explore_frac);
            let seed = base_seed * 1000 + jp.seed_ix + 100 * seed_try;
            let mut spec = BlockSpec::new(jp.k, seed, workers, expl, cmpr);
            spec.rotations = rotations.clone();
            spec.sym = jp.sym; // V5
            let ori = if jp.sym { None } else { ori }; // the S3 schedule is not combined with the symmetric job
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
            let r = catch_unwind(AssertUnwindSafe(|| match ori {
                // V3-D22: S3 + relaxation schedule (the whole job budget is split over the stages)
                Some(o) => kas_blocks::orient::run_schedule(&inst, &spec, &o.map, &o.sched, budget, explore_frac, &stop, Some(clock.job_deadline()), Some(&mut cb)),
                None => run_block(&inst, &spec, &stop, Some(clock.job_deadline()), Some(&mut cb)),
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
/// V3-D22: block count per library key of an assembled layout, e.g. `k2s0:5 k1s1:2` (only logged with `KAS_ORIENT`).
fn block_mix(lib: &Lib, seq: &[usize]) -> String {
    let mut c: BTreeMap<String, u32> = BTreeMap::new();
    for &i in seq {
        *c.entry(lib.entries[i].name.trim_end_matches('R').to_string()).or_default() += 1;
    }
    c.iter().map(|(k, v)| format!("{k}:{v}")).collect::<Vec<_>>().join(" ")
}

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
    let orient_on = cfg.orient.is_some();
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
                if orient_on {
                    if let Some((_, nn, seq)) = res.as_ref() {
                        if *nn > n_now {
                            eprintln!("kas: squeeze mix n={nn} rot180={rot}: {}", block_mix(&lib, seq));
                        }
                    }
                }
                let bi = res.as_ref().filter(|_| want_bi).map(|(_, _, seq)| blocks_info(&lib, seq));
                (res, info, bi)
            }));
            match r {
                Ok((res, info, bi)) => {
                    for i in &info {
                        eprintln!(
                            "kas: compact n={} excess {:.2} -> {:.2} mm (sweeps={} rounds={} dy={} rot={} rej={} {:.2}s{})",
                            i.n, i.excess_before, i.excess_after, i.stats.sweeps, i.stats.rounds, i.stats.dy_moves, i.stats.rot_moves, i.stats.lp_rejected, i.stats.secs,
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
            offset: 0.0,
            simpl_tol: None,
        };
        let stop = std::sync::atomic::AtomicBool::new(false);
        let t0 = Instant::now();
        if let Ok(dir) = std::env::var("KAS_DUMP_PLAN") {
            let _ = std::fs::create_dir_all(&dir);
            let _ = std::fs::write(std::path::Path::new(&dir).join(format!("{}_n{}_ex{:.1}_rc.json", inst.name, want, hi - inst.l)), kas_core::io::output_to_string(inst, &lay, 10));
        }
        let rc = kas_blocks::recompress::recompress_layout(inst, &lay, k, &o, &stop).map_err(|e| eprintln!("kas: recompress: sparrow load/run error: {e:#}")).ok()?;
        if rc.layout.is_none() {
            eprintln!("kas: recompress: sparrow returned no layout (init_ok={}, attempts={})", rc.stats.init_ok, rc.stats.attempts);
        }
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

/// One candidate n+1 plan of the V3-D21 final stage.
/// Loading the raw plan: the assembled seams sit at a gap of about 1.003 mm, so the default separation 1.005 starts
/// with overlaps that sparrow cannot always remove in the init time (seen: set_000026/000227 `plan could not be loaded`).
const RAW_SEPS: [f32; 3] = [1.005, 1.005, 1.005];
/// polygon simplification tolerance used with the same rung (root cause of the load failures: see the D21 write-up)
const RAW_TOLS: [Option<f32>; 3] = [None, Some(1e-4), Some(1e-5)];

pub struct Cand {
    raw: kas_core::model::Layout,
    /// best layout so far (raw, LP result, or a later round) and its right edge
    cur: kas_core::model::Layout,
    cur_hi: f64,
    raw_hi: f64,
    rounds: usize,
    /// loading the compacted layout into sparrow failed once: later rounds restart from the raw plan
    load_failed: bool,
    /// index into `RAW_SEPS`: separation used when sparrow loads the raw plan (lowered when the load fails)
    sep_ix: usize,
    dead: bool,
    label: String,
}

/// LP, then (V3-D21 `--rc-slp`, free rotation only) rotation SLP, both stopping once the right edge is <= L - 0.01.
/// Returns the better layout and its right edge; a result that leaves the sheet on the left is discarded.
pub const DEFAULT_MARGINS: [f64; 5] = [5e-5, 1e-4, 5e-4, 7e-4, 1e-3];

/// V3-D25: LP (+ rotation SLP when `rc_slp`) chains in parallel, one per left-wall margin (mm), up to 3 passes each (a
/// pass starts from the verified result of the previous one; stops when a pass gains < 0.05 mm).  The margin only
/// tightens the LP's left-wall bound; every accepted step of LP/SLP is still gated by the exact check (`verify`), and
/// the caller commits through `commit`/`finalize_layout`.  The first chain that reaches the right edge <= L - 0.01
/// cancels the others.  Returns the best layout and its right edge (never worse than the input).
fn portfolio(inst: &Instance, cfg: &Config, lay: &kas_core::model::Layout, deadline: Instant) -> (kas_core::model::Layout, f64) {
    let l = inst.l;
    let (_, hi0) = kas_compose::layout_xrange(inst, lay);
    let margins: Vec<f64> = if cfg.rc_margins.is_empty() { DEFAULT_MARGINS.to_vec() } else { cfg.rc_margins.clone() };
    let cancel = Arc::new(std::sync::atomic::AtomicBool::new(false));
    let t0 = Instant::now();
    let res: Vec<(f64, kas_core::model::Layout, f64, usize)> = std::thread::scope(|sc| {
        let hs: Vec<_> = margins
            .iter()
            .map(|&m| {
                let cancel = cancel.clone();
                sc.spawn(move || {
                    let mut cur = lay.clone();
                    let mut hi = hi0;
                    let mut rej = 0usize;
                    for _pass in 0..3 {
                        if cancel.load(Ordering::Relaxed) || Instant::now() >= deadline || hi <= l - 0.01 {
                            break;
                        }
                        let before = hi;
                        let lpp = kas_compose::lp::LpParams { stop_at: Some(l - 0.01), deadline: Some(deadline), wall_margin: m, cancel: Some(cancel.clone()), ..Default::default() };
                        let (l2, ls) = kas_compose::lp::lp_compact(inst, &cur, &lpp);
                        rej += ls.rejected_steps;
                        let (lo2, hi2) = kas_compose::layout_xrange(inst, &l2);
                        if lo2 >= -1e-6 && hi2 < hi {
                            cur = l2;
                            hi = hi2;
                        }
                        if cfg.rc_slp && cfg.rotations.is_none() && hi > l - 0.01 && Instant::now() < deadline && !cancel.load(Ordering::Relaxed) {
                            let mut sp = kas_compose::slp::SlpParams::new(true);
                            sp.stop_at = Some(l - 0.01);
                            sp.deadline = Some(deadline);
                            sp.cancel = Some(cancel.clone());
                            let (l3, ss) = kas_compose::slp::slp_compact(inst, &cur, &sp);
                            rej += ss.rejected_steps;
                            let (lo3, hi3) = kas_compose::layout_xrange(inst, &l3);
                            if lo3 >= -1e-6 && hi3 < hi {
                                cur = l3;
                                hi = hi3;
                            }
                        }
                        if hi <= l - 0.01 {
                            cancel.store(true, Ordering::Relaxed);
                        }
                        if before - hi < 0.05 {
                            break;
                        }
                    }
                    (m, cur, hi, rej)
                })
            })
            .collect();
        hs.into_iter().filter_map(|h| h.join().ok()).collect()
    });
    let mut best = (lay.clone(), hi0);
    let mut win = f64::NAN;
    for (m, cur, hi, rej) in &res {
        eprintln!("kas: portfolio margin {m:e}: residual {:.2} mm (rejected steps {rej})", hi - l);
        if *hi < best.1 {
            best = (cur.clone(), *hi);
            win = *m;
        }
    }
    eprintln!("kas: portfolio {:.1} -> {:.2} mm (winner margin {win:e}, {:.1}s, {} chains)", hi0 - l, best.1 - l, t0.elapsed().as_secs_f64(), margins.len());
    best
}

fn polish(inst: &Instance, cfg: &Config, lay: &kas_core::model::Layout, deadline: Instant) -> (kas_core::model::Layout, f64) {
    if cfg.rc_lp_first {
        return portfolio(inst, cfg, lay, deadline);
    }
    let l = inst.l;
    let (_, hi0) = kas_compose::layout_xrange(inst, lay);
    let mut best = (lay.clone(), hi0);
    let lpp = kas_compose::lp::LpParams { stop_at: Some(l - 0.01), deadline: Some(deadline), ..Default::default() };
    let (l2, _) = kas_compose::lp::lp_compact(inst, lay, &lpp);
    let (lo2, hi2) = kas_compose::layout_xrange(inst, &l2);
    if lo2 >= -1e-6 && hi2 < best.1 {
        best = (l2, hi2);
    }
    if cfg.rc_slp && cfg.rotations.is_none() && best.1 > l && Instant::now() < deadline {
        let mut sp = kas_compose::slp::SlpParams::new(true);
        sp.stop_at = Some(l - 0.01);
        sp.deadline = Some(deadline);
        let (l3, _) = kas_compose::slp::slp_compact(inst, &best.0, &sp);
        let (lo3, hi3) = kas_compose::layout_xrange(inst, &l3);
        if lo3 >= -1e-6 && hi3 < best.1 {
            best = (l3, hi3);
        }
    }
    best
}

/// Phases 1 and 2 of the V3-D21 stage on assembled candidates (shared by the scheduler and `kas rcstage`).  `fits` is
/// called with every layout whose right edge is <= L and returns true when it was accepted (then the stage ends).
fn stage_cands(inst: &Instance, cfg: &Config, st: &mut Vec<Cand>, end: Instant, clock: &Clock, fits: &mut dyn FnMut(&kas_core::model::Layout) -> bool) -> bool {
    let l = inst.l;
    let left = |e: Instant| e.saturating_duration_since(Instant::now()).as_secs_f64();
    // an assembled plan that already fits
    for c in st.iter() {
        if c.raw_hi <= l && fits(&c.raw) {
            return true;
        }
    }
    // phase 0 (V3-D25 `--rc-lp-first`): LP+SLP portfolio on the raw plans, best plan first, before any sparrow time
    if cfg.rc_lp_first {
        let mut order: Vec<usize> = (0..st.len()).collect();
        order.sort_by(|&a, &b| st[a].raw_hi.total_cmp(&st[b].raw_hi));
        let kc = order.len().max(1) as f64;
        for ix in order {
            if left(end) < 6.0 {
                break;
            }
            let cap = (0.6 * left(end) / kc).clamp(8.0, 50.0);
            let (lay2, hi2) = portfolio(inst, cfg, &st[ix].raw, end.min(Instant::now() + Duration::from_secs_f64(cap)));
            let c = &mut st[ix];
            eprintln!("kas: recompress2: {} LP-first residual {:.1} -> {:.1} mm", c.label, c.raw_hi - l, hi2 - l);
            if hi2 < c.cur_hi {
                c.cur = lay2;
                c.cur_hi = hi2;
            }
            if c.cur_hi <= l && fits(&c.cur) {
                return true;
            }
        }
    }
    // phase 1: cheap LP on every candidate (parallel) when there is more than one
    if st.len() > 1 && !cfg.rc_lp_first {
        let p1 = if cfg.rc_slp { (0.25 * left(end)).clamp(10.0, 30.0) } else { (0.15 * left(end)).clamp(6.0, 20.0) };
        let dl = Instant::now() + Duration::from_secs_f64(p1);
        let nthr = cfg.threads.max(1);
        for wave in st.chunks_mut(nthr) {
            std::thread::scope(|sc| {
                for c in wave.iter_mut() {
                    sc.spawn(move || {
                        let (l2, hi2) = polish(inst, cfg, &c.raw, dl.min(end));
                        if hi2 < c.cur_hi {
                            c.cur = l2;
                            c.cur_hi = hi2;
                        }
                    });
                }
            });
        }
        for c in st.iter() {
            eprintln!("kas: recompress2: {} LP-only residual {:.1} -> {:.1} mm", c.label, c.raw_hi - l, c.cur_hi - l);
        }
        st.sort_by(|a, b| a.cur_hi.total_cmp(&b.cur_hi));
        for c in st.iter() {
            if c.cur_hi <= l && fits(&c.cur) {
                return true;
            }
        }
    }
    // phase 2: sparrow + LP rounds, best first
    let planned = if cfg.rc_iter > 0.0 { 3 } else { st.len().min(2) };
    let mut round = 0usize;
    while left(end) > 14.0 && st.iter().any(|c| !c.dead) {
        let rem = left(end);
        let slice = if cfg.rc_round > 0.0 { cfg.rc_round.min(rem) } else if round + 1 >= planned { rem } else { (rem / (planned - round) as f64).max(14.0).min(rem) };
        // choose the candidate: the best one while it is promising (small residual) or never tried, else the next untried one
        let best_ix = (0..st.len()).filter(|&i| !st[i].dead).min_by(|&a, &b| st[a].cur_hi.total_cmp(&st[b].cur_hi)).unwrap_or(0);
        let ix = if round == 0 || st[best_ix].cur_hi - l < cfg.rc_iter {
            best_ix
        } else {
            (0..st.len()).filter(|&i| st[i].rounds == 0 && !st[i].dead).min_by(|&a, &b| st[a].cur_hi.total_cmp(&st[b].cur_hi)).unwrap_or(best_ix)
        };
        let c = &mut st[ix];
        let raw_mode = c.rounds == 0 || cfg.rc_iter_raw || c.load_failed;
        let (src, sep) = if raw_mode { (c.raw.clone(), RAW_SEPS[c.sep_ix.min(2)]) } else { (c.cur.clone(), cfg.rc_sep2 as f32) };
        let lp_secs = if cfg.rc_slp { (0.3 * slice).clamp(8.0, 35.0) } else { (0.2 * slice).clamp(3.0, 25.0) };
        let rc_secs = (slice - lp_secs - 2.0).max(1.0);
        let offset = if c.rounds % 2 == 1 { 400.0 } else { 0.0 };
        let o = kas_blocks::recompress::RecompressOpts {
            seed: cfg.seed.wrapping_add(7919 * c.rounds as u64),
            workers: cfg.threads.max(1),
            target_extent: l,
            window: None,
            moving: Some((800.0, 800.0)),
            attempt_secs: 4.0,
            total_secs: rc_secs,
            widen: 3.0,
            sep,
            min_step: 0.05,
            step0: 4.0,
            init_secs: Some(5.0),
            // the last separation of the ladder keeps going when one window cannot be loaded (the others may be fine)
            abort_on_init_fail: !(raw_mode && c.sep_ix + 1 >= RAW_SEPS.len()),
            pool: None,
            offset,
            simpl_tol: RAW_TOLS[c.sep_ix.min(2)],
        };
        let stop = std::sync::atomic::AtomicBool::new(false);
        let t0 = Instant::now();
        let k = src.n_sets() as u8;
        let (_, src_hi) = kas_compose::layout_xrange(inst, &src);
        let mut new_best: Option<(kas_core::model::Layout, f64)> = None;
        match kas_blocks::recompress::recompress_layout(inst, &src, k, &o, &stop) {
            Ok(rc) => match rc.layout {
                Some(lay1) => {
                    let (lo1, hi1) = kas_compose::layout_xrange(inst, &lay1);
                    eprintln!("kas: recompress2: round {round} {} #{} {} sparrow {:.1} -> {:.1} mm in {:.1}s (attempts={} successes={})", c.label, c.rounds, if raw_mode { "raw" } else { "lp-loaded" }, src_hi - l, hi1 - l, t0.elapsed().as_secs_f64(), rc.stats.attempts, rc.stats.successes);
                    let mut b = (lay1.clone(), hi1);
                    if lo1 >= -1e-6 && hi1 > l {
                        let (l2, hi2) = polish(inst, cfg, &lay1, end.min(Instant::now() + Duration::from_secs_f64(lp_secs)));
                        eprintln!("kas: recompress2: round {round} {} LP{} {:.1} -> {:.1} mm", c.label, if cfg.rc_slp { "+SLP" } else { "" }, hi1 - l, hi2 - l);
                        if hi2 < hi1 {
                            b = (l2, hi2);
                        }
                    }
                    if lo1 >= -1e-6 {
                        new_best = Some(b);
                    }
                }
                None => {
                    eprintln!("kas: recompress2: round {round} {} #{} sparrow returned no layout (init_ok={})", c.label, c.rounds, rc.stats.init_ok);
                    if !raw_mode {
                        c.load_failed = true;
                    } else {
                        c.sep_ix += 1;
                        c.dead = c.sep_ix >= RAW_SEPS.len();
                    }
                }
            },
            Err(e) => {
                eprintln!("kas: recompress2: round {round} {} sparrow error {e}", c.label);
                if !raw_mode {
                    c.load_failed = true;
                } else {
                    c.sep_ix += 1;
                    c.dead = c.sep_ix >= RAW_SEPS.len();
                }
            }
        }
        if !(raw_mode && c.rounds == 0 && new_best.is_none()) {
            c.rounds += 1;
        }
        if let Some((lay, hi)) = new_best {
            if hi < c.cur_hi {
                c.cur = lay;
                c.cur_hi = hi;
            }
            if c.cur_hi <= l && fits(&c.cur) {
                return true;
            }
        }
        eprintln!("kas: recompress2: round {round} done, {} residual {:.1} mm, {:.0}s left", c.label, c.cur_hi - l, left(end));
        round += 1;
    }
    let best = st.iter().map(|c| c.cur_hi - l).fold(f64::INFINITY, f64::min);
    eprintln!("kas: recompress2: no candidate fits (best residual {best:.1} mm)");
    false
}

/// `kas rcstage` (offline): run phases 1 and 2 on given assembled plans for `secs` seconds.  Returns the best right edge
/// minus L and the best layout (fits = residual <= 0).
pub fn run_rcstage(inst: &Instance, cfg: &Config, plans: Vec<kas_core::model::Layout>, secs: f64) -> (f64, kas_core::model::Layout) {
    let clock = Clock::new(Instant::now(), secs + 1.5);
    let end = Instant::now() + Duration::from_secs_f64(secs);
    let mut st: Vec<Cand> = vec![];
    for lay in plans {
        let (lo, hi) = kas_compose::layout_xrange(inst, &lay);
        if lo < -1e-6 {
            continue;
        }
        st.push(Cand { raw: lay.clone(), cur: lay, cur_hi: hi, raw_hi: hi, rounds: 0, load_failed: false, sep_ix: 0, dead: false, label: format!("c{}", st.len()) });
    }
    let mut got: Option<kas_core::model::Layout> = None;
    stage_cands(inst, cfg, &mut st, end, &clock, &mut |lay| {
        got = Some(lay.clone());
        true
    });
    let l = inst.l;
    if let Some(g) = got {
        let (_, hi) = kas_compose::layout_xrange(inst, &g);
        return (hi - l, g);
    }
    let b = st.iter().min_by(|a, b| a.cur_hi.total_cmp(&b.cur_hi)).expect("no plan");
    (b.cur_hi - l, b.cur.clone())
}

/// V3-D21 final stage (`--final-k K > 1` and/or `--rc-iter MM > 0`; the K = 1, no-iteration stage is
/// `final_recompress`, unchanged).  Takes the K best distinct n+1 plans (DP length order), assembles them, runs a cheap
/// LP on all of them in parallel, then spends the sparrow-window time best-first: the plan with the smallest residual
/// gets a round (sparrow windows from the raw plan, then LP); while a plan's residual is below `rc_iter` mm it gets
/// further rounds (from the compacted layout with the small separation `rc_sep2`, or from the raw plan with another seed
/// and window offset), otherwise the next plan is tried.  Commits as soon as a layout fits (exact checks in `commit`).
/// Returns false when nothing could be assembled (the caller then falls back to the LP-only forced attempt).
fn final_recompress_k(inst: &Arc<Instance>, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) -> bool {
    let end = clock.start + clock.hard.saturating_sub(Duration::from_millis(1500));
    let left = |e: Instant| e.saturating_duration_since(Instant::now()).as_secs_f64();
    if left(end) < 8.0 || slots.is_empty() {
        return false;
    }
    let want = inc.n + 1;
    let kk = cfg.final_k.max(1);
    let l = inst.l;
    let r = catch_unwind(AssertUnwindSafe(|| -> Option<bool> {
        let mut libs: Vec<(bool, Lib)> = vec![];
        let mut cands: Vec<(f64, bool, kas_compose::Plan)> = vec![];
        for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            for p in lib.k_best_plans(want, kk, l + cfg.recompress_slack) {
                cands.push((p.length - l, rot, p));
            }
            libs.push((rot, lib));
        }
        cands.sort_by(|a, b| a.0.total_cmp(&b.0));
        // the old stage prefers more blocks among plans within 10 mm of the best; keep that for the first pick
        if let Some(best) = cands.first().map(|c| c.0) {
            if let Some(ix) = (0..cands.len()).filter(|&i| cands[i].0 <= best + 10.0).max_by_key(|&i| (cands[i].2.seq.len(), std::cmp::Reverse((cands[i].0 * 100.0) as i64))) {
                let c = cands.remove(ix);
                cands.insert(0, c);
            }
        }
        cands.truncate(kk);
        let mut st: Vec<Cand> = vec![];
        for (ex, rot, p) in &cands {
            let lib = &libs.iter().find(|(r, _)| r == rot)?.1;
            let Some(lay) = lib.assemble_until(&p.seq, Some(end)) else { continue };
            let (lo, hi) = kas_compose::layout_xrange(inst, &lay);
            if let Ok(dir) = std::env::var("KAS_DUMP_PLAN") {
                let _ = std::fs::create_dir_all(&dir);
                let _ = std::fs::write(std::path::Path::new(&dir).join(format!("{}_n{}_ex{:.1}_rc{}.json", inst.name, want, hi - l, st.len())), kas_core::io::output_to_string(inst, &lay, 10));
            }
            eprintln!("kas: [{:6.2}s] recompress2: cand {} n={want} plan excess~{:.1} mm (assembled {:.1}), {} blocks, rot180={rot}", clock.elapsed(), st.len(), ex, hi - l, p.seq.len());
            let (lay, hi) = if lo < -1e-6 {
                // a block slid left of x = 0: translate the whole plan right (rigid, geometry unchanged)
                eprintln!("kas: recompress2: cand {} protrudes {:.2} mm left of x=0; shifted", st.len(), -lo);
                (kas_core::model::Layout { placements: lay.placements.iter().map(|p| kas_core::model::Placement { tx: p.tx - lo, ..*p }).collect() }, hi - lo)
            } else {
                (lay, hi)
            };
            st.push(Cand { raw: lay.clone(), cur: lay, cur_hi: hi, raw_hi: hi, rounds: 0, load_failed: false, sep_ix: 0, dead: false, label: format!("c{}", st.len()) });
        }
        if st.is_empty() {
            return None;
        }
        if stage_cands(inst, cfg, &mut st, end, clock, &mut |lay| commit(inst, cfg, inc, lay, "recompress2", clock, None)) {
            return Some(true);
        }
        Some(true)
    }));
    match r {
        Ok(Some(_)) => true,
        Ok(None) => {
            eprintln!("kas: recompress2: no plan could be assembled; falling back");
            false
        }
        Err(_) => {
            eprintln!("kas: recompress2 panicked (ignored)");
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
    let inc_n = inc.n;
    for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
        let r = catch_unwind(AssertUnwindSafe(|| {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            let want = cfg.snapshots.is_some();
            compose_best_until(&mut lib, inst, inst.l, 3, Some(dl)).map(|(lay, n, seq)| {
                if cfg.orient.is_some() && n > inc_n {
                    eprintln!("kas: [{:6.2}s] dp mix n={n} rot180={rot}: {}", clock.elapsed(), block_mix(&lib, &seq));
                }
                (lay, n, if want { Some(blocks_info(&lib, &seq)) } else { None })
            })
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
    /// compress budget in seconds (`None` = all the time left); the target schedule uses one round
    pub budget: Option<f64>,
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
                    WarmJob { key, base, target_w: Some(tw), attempt: i as u64, cell: Some(cells[i].clone()), peers: Some(peers.clone()), budget: None }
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
            WarmJob { key, base, target_w, attempt: i as u64, cell, peers: None, budget: None }
        })
        .collect()
}

/// V3-D13 phase A job layout (4 slots at 8 threads): k2, k1 then a second k2 seed, k3, k4.  The k=1 block converges
/// fast and is only needed for the DP remainder, so it gets half a slot; k=3/4 are 1.5 % / 0.9 % narrower per kit
/// than k=2 (D9) and keep a full slot.  Extra slots (> 4) take second seeds of k3/k4.
pub fn target_slots(j: usize) -> Vec<Vec<JobPlan>> {
    let jp = |k: u8, s: u64, share: f64| JobPlan { k, seed_ix: s, share, sym: false };
    let all = vec![
        vec![jp(2, 0, 1.0)],
        vec![jp(1, 0, 0.5), jp(2, 1, 0.5)],
        vec![jp(3, 0, 1.0)],
        vec![jp(4, 0, 1.0)],
        vec![jp(3, 1, 1.0)],
        vec![jp(4, 1, 1.0)],
        vec![jp(2, 2, 1.0)],
        vec![jp(1, 1, 1.0)],
    ];
    all.into_iter().take(j.clamp(1, 8)).collect()
}

/// Spread `n` slots over the blocks of a plan: each block (heaviest first, weight = copies x width) gets one slot
/// while slots remain, extra slots go to the block with the largest weight per assigned slot.
pub fn assign_slots(weights: &[((u8, u64), f64)], n: usize) -> Vec<(u8, u64)> {
    let mut w: Vec<((u8, u64), f64)> = weights.to_vec();
    w.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap());
    if w.is_empty() || n == 0 {
        return vec![];
    }
    let mut cnt = vec![0usize; w.len()];
    for i in 0..n.min(w.len()) {
        cnt[i] = 1;
    }
    let mut left = n.saturating_sub(w.len());
    while left > 0 {
        let i = (0..w.len()).max_by(|&a, &b| (w[a].1 / cnt[a] as f64).partial_cmp(&(w[b].1 / cnt[b] as f64)).unwrap()).unwrap();
        cnt[i] += 1;
        left -= 1;
    }
    let mut out = vec![];
    for (i, c) in cnt.iter().enumerate() {
        for _ in 0..*c {
            out.push(w[i].0);
        }
    }
    out
}

/// V3-D13 phase-B round: the cheapest plan for `n_target` kits in the current library, its excess over L (mm,
/// `INF` if there is no plan) and one warm job per slot on the plan's blocks (compress budget `budget` s).
pub fn plan_round(inst: &Instance, cfg: &Config, slots: &BTreeMap<(u8, u64), Block>, n_target: u32, n_slots: usize, budget: f64) -> (f64, Vec<WarmJob>) {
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
    let plan = r.get(n_target as usize).and_then(|p| p.as_ref());
    let mut weights: Vec<((u8, u64), f64)> = vec![];
    let excess = match plan {
        Some(p) => {
            let mut c: BTreeMap<(u8, u64), u32> = BTreeMap::new();
            for &i in &p.seq {
                *c.entry(keys[i]).or_default() += 1;
            }
            weights = c.iter().map(|(k, &n)| (*k, n as f64 * slots[k].width)).collect();
            p.length - inst.l
        }
        None => {
            // no plan reaches n_target: squeeze the widest-per-kit large blocks
            weights = slots.iter().map(|(k, b)| (*k, b.width / k.0 as f64)).collect();
            f64::INFINITY
        }
    };
    let jobs = assign_slots(&weights, n_slots)
        .into_iter()
        .enumerate()
        .map(|(i, key)| WarmJob { key, base: slots[&key].clone(), target_w: None, attempt: i as u64, cell: None, peers: None, budget: Some(budget) })
        .collect();
    (excess, jobs)
}

/// Excess (mm) of the cheapest plan for `n` kits over L, `INF` if none.
fn plan_excess(inst: &Instance, cfg: &Config, slots: &BTreeMap<(u8, u64), Block>, n: u32) -> f64 {
    let mut lib = Lib::new();
    for (&(k, s), b) in slots {
        lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), cfg.rot180);
    }
    let r = lib.min_extent(inst.ub + 2);
    r.get(n as usize).and_then(|p| p.as_ref()).map_or(f64::INFINITY, |p| p.length - inst.l)
}

fn run_warm(inst: Arc<Instance>, job: WarmJob, workers: usize, clock: Clock, base_seed: u64, jix: u64,
            stop: Arc<AtomicBool>, tx: Sender<Event>, alive: Arc<AtomicUsize>, verbose: bool, rotations: Option<Vec<f32>>, orient: Option<Orient>) {
    let (k, six) = job.key;
    let budget = job.budget.map_or(clock.remaining_to_jobs(), |b| b.min(clock.remaining_to_jobs()));
    if budget >= 1.0 {
        let seed = base_seed * 1000 + 500 + jix.max(job.attempt);
        let mut spec = BlockSpec::new(k, seed, workers, Duration::ZERO, Duration::from_secs_f64(budget));
        spec.rotations = rotations;
        spec.rot_map = orient.filter(|o| !o.tail_free && o.plain() && o.applies(k, six)).map(|o| o.map.clone());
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
    let clock = Clock::new(t0, cfg.time - cfg.wall_margin);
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
    let slots_plan = if cfg.target && cfg.jobs.is_none() && cfg.threads > 1 { target_slots(slots_plan.len()) } else { slots_plan };
    let slots_plan = add_sym_job(slots_plan); // V5: no-op unless KAS_SYM=1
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
    // V3-D13 target schedule state
    let round_stop: Arc<std::sync::Mutex<Arc<AtomicBool>>> = Arc::new(std::sync::Mutex::new(Arc::new(AtomicBool::new(false))));
    let mut a_done = false;
    let mut round: Option<(Instant, u32)> = None; // (end, n_target)
    let mut round_ix = 0u64;
    let mut n_a = inc.n;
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
            if inc.n < inst.ub && !(if cfg.final_k > 1 || cfg.rc_iter > 0.0 || cfg.rc_retry || cfg.rc_slp || cfg.rc_lp_first { final_recompress_k(&inst, &cfg, &mut inc, &slots, &clock) } else { final_recompress(&inst, &cfg, &mut inc, &slots, &clock) }) {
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
        if cfg.tail && !cfg.target && (!b_started || (cfg.tail_chain && inc.n > b_n)) && alive.load(Ordering::SeqCst) == 0 && !term && inc.n < inst.ub && !slots.is_empty() && clock.remaining_to_jobs() >= 3.0 {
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
        if cfg.target && !term {
            if !a_done && alive.load(Ordering::SeqCst) == 0 {
                a_done = true;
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
                n_a = inc.n;
                if !slots.is_empty() {
                    eprintln!("kas: phase A end t={:.1}s n={} excess(n+1)={:.2} mm", clock.elapsed(), inc.n, plan_excess(&inst, &cfg, &slots, inc.n + 1));
                }
            }
            if a_done {
                if let Some((end, nt)) = round {
                    if inc.n >= nt || Instant::now() >= end {
                        round_stop.lock().unwrap().store(true, Ordering::SeqCst);
                    }
                }
                if alive.load(Ordering::SeqCst) == 0 {
                    // between rounds: take the last blocks, commit, then plan the next round
                    round = None;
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
                    let rem = clock.remaining_to_jobs();
                    if inc.n < inst.ub && !slots.is_empty() && rem >= 3.0 {
                        // last round takes the remainder instead of leaving a stub
                        let len = if rem < 1.5 * cfg.round_secs { rem } else { cfg.round_secs };
                        let nt = inc.n + 1;
                        let (ex, jobs) = plan_round(&inst, &cfg, &slots, nt, n_slots, len);
                        let names: Vec<String> = jobs.iter().map(|j| format!("k{}s{}", j.key.0, j.key.1)).collect();
                        eprintln!("kas: round {} t={:.1}s n={} target {} excess={:.2} mm{} len={:.0}s blocks={}", round_ix, clock.elapsed(), inc.n, nt, ex,
                                  if ex > 0.06 * inst.l { " (hopeless >6%)" } else { "" }, len, names.join(","));
                        let rs = Arc::new(AtomicBool::new(false));
                        *round_stop.lock().unwrap() = rs.clone();
                        round = Some((Instant::now() + Duration::from_secs_f64(len), nt));
                        alive.fetch_add(jobs.len(), Ordering::SeqCst);
                        for (i, j) in jobs.into_iter().enumerate() {
                            let (i2, tx2, al, rs) = (inst.clone(), tx_b.clone(), alive.clone(), rs.clone());
                            let (seed, verbose, rots) = (cfg.seed, cfg.verbose, cfg.rotations.clone());
                            let ori2 = cfg.orient.clone();
                            let jix = round_ix * 16 + i as u64;
                            std::thread::spawn(move || run_warm(i2, j, w, clock, seed, jix, rs, tx2, al, verbose, rots, ori2));
                        }
                        round_ix += 1;
                    }
                }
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
    round_stop.lock().unwrap().store(true, Ordering::SeqCst);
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
    if cfg.target && a_done {
        eprintln!("kas: target summary n_A={} n_final={} excess(n_final+1)={:.2} mm rounds={}", n_a, inc.n, plan_excess(&inst, &cfg, &slots, inc.n + 1), round_ix);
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

#[cfg(test)]
mod target_tests {
    use super::*;

    #[test]
    fn target_slots_layout() {
        let s = target_slots(4);
        assert_eq!(s.len(), 4);
        assert_eq!(s[1].len(), 2);
        assert!((s[1][0].share + s[1][1].share - 1.0).abs() < 1e-9);
        assert_eq!(target_slots(2).len(), 2);
        assert_eq!(target_slots(20).len(), 8);
    }

    #[test]
    fn assign_slots_spreads_by_weight() {
        let w = [((2, 0), 6000.0), ((3, 0), 1500.0), ((1, 0), 500.0)];
        let a = assign_slots(&w, 4);
        assert_eq!(a.len(), 4);
        assert_eq!(a.iter().filter(|k| **k == (2, 0)).count(), 2);
        assert!(a.contains(&(3, 0)) && a.contains(&(1, 0)));
        let a = assign_slots(&w, 2);
        assert_eq!(a, vec![(2, 0), (3, 0)]);
        assert_eq!(assign_slots(&w[..1], 4), vec![(2, 0); 4]);
        assert!(assign_slots(&[], 4).is_empty());
    }
}
