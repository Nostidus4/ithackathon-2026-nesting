//! `kas` binary skeleton (M0-M4 scope): parse args, read input, fallback layout, validate, write.
//! The block search / compose stages are added by later modules.

use anyhow::{Context, Result, bail};
use kas_core::{io, validate};

mod clock;
mod sched;
use std::path::PathBuf;
use std::time::Instant;

struct Args {
    input: Option<PathBuf>,
    output: Option<PathBuf>,
    seed: u64,
    time: f64,
    threads: usize,
    mode_validate: bool,
    instance: Option<PathBuf>,
    json: bool,
    rot180: bool,
    job_frac: f64,
    workers: Option<usize>,
    verbose: bool,
    k34: bool,
    tail: bool,
    jobs: Option<Vec<(u8, u64)>>,
    snapshots: Option<PathBuf>,
    tail_window: f64,
    tail_seeds: bool,
    tail_blocks: usize,
    tail_chain: bool,
    rotations: Option<Vec<f32>>,
    target: bool,
    round_secs: f64,
    job_frac_set: bool,
}

fn parse_args() -> Result<Args> {
    let mut a = Args { input: None, output: None, seed: 0, time: 110.0, threads: 0, mode_validate: false, instance: None, json: false, rot180: true, job_frac: 0.8, workers: None, verbose: false, k34: true, tail: true, jobs: None, snapshots: None, tail_window: sched::TAIL_FRAC, tail_seeds: false, tail_blocks: 1, tail_chain: false, rotations: None, target: false, round_secs: 30.0, job_frac_set: false };
    let mut it = std::env::args().skip(1).peekable();
    if it.peek().map(|s| s.as_str()) == Some("validate") {
        a.mode_validate = true;
        it.next();
    }
    while let Some(k) = it.next() {
        let mut val = |name: &str| it.next().with_context(|| format!("{name} needs a value"));
        match k.as_str() {
            "--input" => a.input = Some(val("--input")?.into()),
            "--output" => a.output = Some(val("--output")?.into()),
            "--instance" => a.instance = Some(val("--instance")?.into()),
            "--seed" => a.seed = val("--seed")?.parse()?,
            "--time" => a.time = val("--time")?.parse()?,
            "--threads" => a.threads = val("--threads")?.parse()?,
            "--json" => a.json = true,
            "--workers-per-job" => a.workers = Some(val(&k)?.parse()?),
            // `--tail-frac F` (C2 V1) = share of --time given to phase A (same knob as --job-frac); phase B gets the rest
            "--job-frac" | "--tail-frac" => {
                a.job_frac = val(&k)?.parse()?;
                a.job_frac_set = true;
            }
            // V3-D13: `--schedule target300` = 40 % broad phase A, then rounds that squeeze the n+1 plan
            "--schedule" => match val(&k)?.as_str() {
                "default" => a.target = false,
                "target300" | "target" => a.target = true,
                o => bail!("unknown --schedule {o}"),
            },
            "--round-secs" => a.round_secs = val(&k)?.parse()?,
            "--tail-window" => a.tail_window = val(&k)?.parse()?,
            "--tail-seeds" => a.tail_seeds = true,
            "--tail-chain" => a.tail_chain = true,
            "--tail-blocks" => a.tail_blocks = val(&k)?.parse()?,
            "--policy" | "--dump-trace" => {
                val(&k)?;
            }
            "--no-rot180" => a.rot180 = false,
            "--verbose" => a.verbose = true,
            "--no-tail" => a.tail = false,
            "--no-k34" => a.k34 = false,
            "--jobs" => a.jobs = Some(sched::parse_jobs(&val("--jobs")?)?),
            "--snapshots" => a.snapshots = Some(val("--snapshots")?.into()),
            "--rotations" => a.rotations = Some(parse_rotations(&val("--rotations")?)?),
            "--no-safety" => {}
            other => bail!("unknown argument {other}"),
        }
    }
    Ok(a)
}

/// `--rotations 0,180`: allowed piece orientations in degrees, normalised to [0,360), deduplicated, non-empty.
fn parse_rotations(s: &str) -> Result<Vec<f32>> {
    let mut v: Vec<f32> = vec![];
    for t in s.split(',').map(str::trim).filter(|t| !t.is_empty()) {
        let a: f64 = t.parse().with_context(|| format!("bad angle {t}"))?;
        anyhow::ensure!(a.is_finite(), "bad angle {t}");
        let a = a.rem_euclid(360.0) as f32;
        if !v.iter().any(|b| (b - a).abs() < 1e-4) {
            v.push(a);
        }
    }
    anyhow::ensure!(!v.is_empty(), "empty --rotations");
    Ok(v)
}

/// The block rot180 flip maps every piece angle a -> a+180, so it is legal only if the set is closed under it.
fn closed_under_180(v: &[f32]) -> bool {
    v.iter().all(|a| v.iter().any(|b| ((a + 180.0 - b).rem_euclid(360.0)).min((b - a - 180.0).rem_euclid(360.0)) < 1e-3))
}

fn run_validate(a: &Args) -> Result<()> {
    let inst = io::load_instance(a.instance.as_ref().context("--instance required")?)?;
    let doc: serde_json::Value = io::parse_output_json(&std::fs::read(a.output.as_ref().context("--output required")?)?)?;
    let t0 = Instant::now();
    let r = validate::validate(&inst, &doc);
    if a.json {
        println!(
            "{}",
            serde_json::json!({"valid": r.valid, "n": r.n, "min_gap": r.min_gap, "n_errors": r.n_errors, "codes": r.codes,
                "errors": r.errors, "n_pairs": r.n_pairs_checked, "secs": t0.elapsed().as_secs_f64()})
        );
    } else {
        println!("valid={} n={} min_gap={:?} errors={} ({:.3}s)", r.valid, r.n, r.min_gap, r.n_errors, t0.elapsed().as_secs_f64());
        for e in r.errors.iter().take(10) {
            println!("  {e}");
        }
    }
    std::process::exit(if r.valid { 0 } else { 1 });
}

fn main() -> Result<()> {
    let t0 = Instant::now();
    let mut a = parse_args()?;
    if a.target && !a.job_frac_set {
        a.job_frac = 0.4;
    }
    if a.mode_validate {
        return run_validate(&a);
    }
    let (inp, outp) = (a.input.clone().context("--input required")?, a.output.clone().context("--output required")?);
    let inst = io::load_instance(&inp)?;
    let threads = if a.threads == 0 { std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1) } else { a.threads };
    let cfg = sched::Config {
        output: outp,
        time: a.time,
        threads,
        seed: a.seed,
        rot180: a.rot180 && a.rotations.as_ref().is_none_or(|v| closed_under_180(v)),
        job_frac: a.job_frac,
        workers: a.workers,
        verbose: a.verbose,
        k34: a.k34,
        tail: a.tail,
        jobs: a.jobs.clone(),
        snapshots: a.snapshots.clone(),
        tail_window: a.tail_window,
        tail_seeds: a.tail_seeds,
        tail_blocks: a.tail_blocks,
        tail_chain: a.tail_chain,
        rotations: a.rotations.clone(),
        target: a.target,
        round_secs: a.round_secs,
        instance_stem: inp.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default(),
    };
    sched::run(inst, cfg, t0)
}
