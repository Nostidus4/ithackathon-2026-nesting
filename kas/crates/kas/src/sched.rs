//! M8 scheduler: fallback first, then J block jobs (sparrow, w workers each), a coordinator that
//! re-composes (DP + assemble) whenever blocks improve, and commits only `finalize_layout`-valid
//! layouts with strictly more kits via atomic writes.
use crate::clock::Clock;
use anyhow::Result;
use kas_blocks::convert::{from_sparrow, normalise_block, to_sparrow_layout, Block, BlockTag};
use kas_blocks::strip_width_from_block_width;
use kas_blocks::{run_block, BlockSpec};
use kas_compose::{compose_best_until, compose_squeeze_until, Lib, SqueezeParams};
use kas_core::model::Instance;
use kas_core::{fallback, io, safety};
use std::collections::BTreeMap;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicUsize, Ordering};
use std::sync::mpsc::{channel, RecvTimeoutError, Sender};
use std::sync::Arc;
use std::time::{Duration, Instant};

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
    /// V3-D15 `--final-compact`: also assemble plans for more kits that are up to `compact_slack` mm too long and
    /// squeeze them under L with a per-piece compaction (the existing path stays as the fallback)
    pub final_compact: bool,
    pub compact_slack: f64,
    /// time cap (s) of one compaction
    pub compact_time: f64,
    pub compact_method: kas_compose::SqueezeMethod,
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
            stop: Arc<AtomicBool>, tx: Sender<Event>, alive: Arc<AtomicUsize>, verbose: bool, rotations: Option<Vec<f32>>, explore_frac: f64) {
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
            let (expl, cmpr) = kas_blocks::split_budget(budget, explore_frac);
            let seed = base_seed * 1000 + jp.seed_ix + 100 * seed_try;
            let mut spec = BlockSpec::new(jp.k, seed, workers, expl, cmpr);
            spec.rotations = rotations.clone();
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
                run_block(&inst, &spec, &stop, Some(clock.job_deadline()), Some(&mut cb))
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
}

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
fn compose_and_commit(inst: &Instance, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) {
    compose_and_commit_base(inst, cfg, inc, slots, clock);
    if cfg.final_compact && inc.n < inst.ub && !slots.is_empty() {
        squeeze_and_commit(inst, cfg, inc, slots, clock);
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

fn squeeze_and_commit(inst: &Instance, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) {
    if !inc.squeezed.insert(slots_fingerprint(slots, inc.n)) {
        return;
    }
    let dl = clock.start + clock.hard.saturating_sub(Duration::from_millis(900));
    let sp = SqueezeParams::new(cfg.compact_slack, cfg.compact_time, cfg.rotations.is_none(), cfg.compact_method);
    for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
        if Instant::now() >= dl {
            return;
        }
        let t0 = Instant::now();
        let r = catch_unwind(AssertUnwindSafe(|| {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            let mut info = vec![];
            let res = compose_squeeze_until(&mut lib, inst, inst.l, inc.n, &sp, Some(dl), &mut info);
            let bi = res.as_ref().filter(|_| cfg.snapshots.is_some()).map(|(_, _, seq)| blocks_info(&lib, seq));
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
                    if n > inc.n && commit(inst, cfg, inc, &lay, if rot { "squeeze+rot180" } else { "squeeze" }, clock, bi) {
                        eprintln!("kas: squeeze committed n={n} ({:.2}s)", t0.elapsed().as_secs_f64());
                        return;
                    }
                }
            }
            Err(_) => eprintln!("kas: squeeze panicked (ignored)"),
        }
    }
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
    let jp = |k: u8, s: u64, share: f64| JobPlan { k, seed_ix: s, share };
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
            stop: Arc<AtomicBool>, tx: Sender<Event>, alive: Arc<AtomicUsize>, verbose: bool, rotations: Option<Vec<f32>>) {
    let (k, six) = job.key;
    let budget = job.budget.map_or(clock.remaining_to_jobs(), |b| b.min(clock.remaining_to_jobs()));
    if budget >= 1.0 {
        let seed = base_seed * 1000 + 500 + jix.max(job.attempt);
        let mut spec = BlockSpec::new(k, seed, workers, Duration::ZERO, Duration::from_secs_f64(budget));
        spec.rotations = rotations;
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
    let mut inc = Incumbent { n: fin.report.n, source: "fallback".into(), tail: false, snaps: Snapshots::new(&cfg), squeezed: Default::default() };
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
        handles.push(std::thread::spawn(move || run_slot(i2, slot, w, clock, job_total, seed, st, tx2, al, verbose, rots, ef)));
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
                std::thread::spawn(move || run_warm(i2, j, w, clock, seed, i as u64, st, tx2, al, verbose, rots));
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
                            let jix = round_ix * 16 + i as u64;
                            std::thread::spawn(move || run_warm(i2, j, w, clock, seed, jix, rs, tx2, al, verbose, rots));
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
