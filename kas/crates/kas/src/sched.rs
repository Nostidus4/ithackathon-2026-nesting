//! M8 scheduler: fallback first, then J block jobs (sparrow, w workers each), a coordinator that
//! re-composes (DP + assemble) whenever blocks improve, and commits only `finalize_layout`-valid
//! layouts with strictly more kits via atomic writes.
use crate::clock::Clock;
use anyhow::Result;
use kas_blocks::convert::{from_sparrow, normalise_block, Block, BlockTag};
use kas_blocks::{run_block, BlockSpec};
use kas_compose::{compose_best, Lib};
use kas_core::model::Instance;
use kas_core::{fallback, io, safety};
use std::collections::BTreeMap;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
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
    pub workers: Option<usize>,
    pub verbose: bool,
}

/// One block job: (k kits, seed index).
#[derive(Clone, Copy, Debug)]
pub struct JobPlan {
    pub k: u8,
    pub seed_ix: u64,
    /// share of the per-slot job budget (1.0 unless run sequentially)
    pub share: f64,
}

/// Slots run in parallel; the jobs of one slot run one after another.  Returns (workers per job, slots).
pub fn plan_jobs(threads: usize, workers_override: Option<usize>) -> (usize, Vec<Vec<JobPlan>>) {
    let t = threads.max(1);
    let order = [(2u8, 0u64), (1, 0), (2, 1), (1, 1), (2, 2), (1, 2), (2, 3), (1, 3)];
    let mk = |&(k, s): &(u8, u64)| vec![JobPlan { k, seed_ix: s, share: 1.0 }];
    if t == 1 {
        return (1, vec![vec![JobPlan { k: 1, seed_ix: 0, share: 0.4 }, JobPlan { k: 2, seed_ix: 0, share: 0.6 }]]);
    }
    let (mut w, mut j) = if t >= 4 { (2, (t / 2).min(8)) } else { (1, 2) };
    if t >= 4 && t < 8 {
        j = (t / 2).max(2);
    }
    if let Some(wo) = workers_override {
        w = wo.max(1);
        j = (t / w).clamp(1, 8);
    }
    (w, order.iter().take(j).map(mk).collect())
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
            stop: Arc<AtomicBool>, tx: Sender<Event>, alive: Arc<AtomicUsize>, verbose: bool) {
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
            let expl = Duration::from_secs_f64(budget / 2.0);
            let cmpr = Duration::from_secs_f64(budget - budget / 2.0);
            let seed = base_seed * 1000 + jp.seed_ix + 100 * seed_try;
            let spec = BlockSpec::new(jp.k, seed, workers, expl, cmpr);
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
}

fn commit(inst: &Instance, cfg: &Config, inc: &mut Incumbent, lay: &kas_core::model::Layout, source: &str, clock: &Clock) -> bool {
    let fin = safety::finalize_layout(inst, lay, cfg.seed);
    if fin.report.valid && fin.report.n > inc.n {
        if io::write_atomic(&cfg.output, fin.text.as_bytes()).is_ok() {
            eprintln!("kas: [{:6.2}s] commit n={}/{} ({source}) min_gap={:?} jitter={}", clock.elapsed(), fin.report.n, inst.ub, fin.report.min_gap, fin.jittered);
            inc.n = fin.report.n;
            inc.source = source.to_string();
            return true;
        }
    }
    false
}

/// Compose from the current block slots; commit if better.  Returns the new incumbent n.
fn compose_and_commit(inst: &Instance, cfg: &Config, inc: &mut Incumbent, slots: &BTreeMap<(u8, u64), Block>, clock: &Clock) {
    if slots.is_empty() {
        return;
    }
    for rot in if cfg.rot180 { vec![true, false] } else { vec![false] } {
        let r = catch_unwind(AssertUnwindSafe(|| {
            let mut lib = Lib::new();
            for (&(k, s), b) in slots {
                lib.add_with_rot(inst, &format!("k{k}s{s}"), b.clone(), rot);
            }
            compose_best(&mut lib, inst, inst.l, 3).map(|(lay, n, _)| (lay, n))
        }));
        match r {
            Ok(Some((lay, n))) => {
                if n <= inc.n {
                    return;
                }
                let before = inc.n;
                if commit(inst, cfg, inc, &lay, if rot { "dp+rot180" } else { "dp" }, clock) && inc.n >= n {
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

pub fn run(inst: Instance, cfg: Config, t0: Instant) -> Result<()> {
    let clock = Clock::new(t0, cfg.time);
    let inst = Arc::new(inst);
    let finished = Arc::new(AtomicBool::new(false));

    // Stage 0: fallback, written immediately.
    let fb = fallback::shelf_layout(&inst);
    let fin = safety::finalize_layout(&inst, &fb, cfg.seed);
    io::write_atomic(&cfg.output, fin.text.as_bytes())?;
    let mut inc = Incumbent { n: fin.report.n, source: "fallback".into() };
    eprintln!("kas: {} fallback n={}/{} threads={} budget={}s t={:.3}s", inst.name, inc.n, inst.ub, cfg.threads, cfg.time, clock.elapsed());

    // watchdog: the file on disk is always valid, so exiting is safe.
    {
        let fin_flag = finished.clone();
        let at = clock.watchdog_at();
        std::thread::spawn(move || {
            loop {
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

    if inst.ub == 0 || inst.ub > 500 || inst.pieces_per_set() > 400 || inst.pieces.iter().any(|p| p.polygon().is_none()) {
        eprintln!("kas: out of the block-search scope (ub=0 / ub>500 / >400 pieces per kit / circles); keeping fallback");
        finished.store(true, Ordering::SeqCst);
        return Ok(());
    }

    let (w, slots_plan) = plan_jobs(cfg.threads, cfg.workers);
    let job_total = (cfg.job_frac * clock.hard.as_secs_f64()).min(clock.hard.as_secs_f64() - clock.reserve.as_secs_f64() - 1.5).max(1.0);
    eprintln!("kas: plan w={} slots={} job_budget={:.1}s", w, slots_plan.len(), job_total);
    let stop = Arc::new(AtomicBool::new(false));
    let (tx, rx) = channel::<Event>();
    let alive = Arc::new(AtomicUsize::new(slots_plan.len()));
    let mut handles = vec![];
    for slot in slots_plan {
        let (i2, st, tx2, al) = (inst.clone(), stop.clone(), tx.clone(), alive.clone());
        let (seed, verbose) = (cfg.seed, cfg.verbose);
        handles.push(std::thread::spawn(move || run_slot(i2, slot, w, clock, job_total, seed, st, tx2, al, verbose)));
    }
    drop(tx);

    let mut slots: BTreeMap<(u8, u64), Block> = BTreeMap::new();
    let mut dirty = false;
    let mut last_compose = Instant::now() - Duration::from_secs(10);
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
        let all_done = alive.load(Ordering::SeqCst) == 0;
        let term = TERM.load(Ordering::Relaxed);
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
