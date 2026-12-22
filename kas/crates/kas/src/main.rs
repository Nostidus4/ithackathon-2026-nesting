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
    final_compact: bool,
    compact_slack: f64,
    compact_time: f64,
    compact_method: kas_compose::SqueezeMethod,
    mode_compact: bool,
    layout: Option<PathBuf>,
    compact_mode: String,
}

fn parse_args() -> Result<Args> {
    let mut a = Args { input: None, output: None, seed: 0, time: 110.0, threads: 0, mode_validate: false, instance: None, json: false, rot180: true, job_frac: 0.8, workers: None, verbose: false, k34: true, tail: true, jobs: None, snapshots: None, tail_window: sched::TAIL_FRAC, tail_seeds: false, tail_blocks: 1, tail_chain: false, rotations: None, target: false, round_secs: 30.0, job_frac_set: false, final_compact: false, compact_slack: 60.0, compact_time: 12.0, compact_method: kas_compose::SqueezeMethod::Lp, mode_compact: false, layout: None, compact_mode: "full".into() };
    let mut it = std::env::args().skip(1).peekable();
    if it.peek().map(|s| s.as_str()) == Some("validate") {
        a.mode_validate = true;
        it.next();
    } else if it.peek().map(|s| s.as_str()) == Some("compact") {
        a.mode_compact = true;
        it.next();
    }
    while let Some(k) = it.next() {
        let mut val = |name: &str| it.next().with_context(|| format!("{name} needs a value"));
        match k.as_str() {
            "--input" => a.input = Some(val("--input")?.into()),
            "--output" | "--out" => a.output = Some(val("--output")?.into()),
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
            "--final-compact" => a.final_compact = true,
            "--compact-slack" => a.compact_slack = val(&k)?.parse()?,
            "--compact-time" => a.compact_time = val(&k)?.parse()?,
            "--compact-method" => a.compact_method = val(&k)?.parse().map_err(|e: String| anyhow::anyhow!(e))?,
            "--layout" => a.layout = Some(val(&k)?.into()),
            "--compact-mode" => a.compact_mode = val(&k)?,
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

/// `kas compact --instance I --layout L.json --out O.json [--compact-mode xpush|full] [--compact-time S]`:
/// offline compaction of a finished layout (V3-D15 measurement entry point).  Prints one JSON line.
fn run_compact(a: &Args) -> Result<()> {
    use kas_compose::compact::{compact, CompactParams};
    let inst = io::load_instance(a.instance.as_ref().context("--instance required")?)?;
    let doc: serde_json::Value = io::parse_output_json(&std::fs::read(a.layout.as_ref().context("--layout required")?)?)?;
    let (pls, errs) = validate::recover_placements(&inst, &doc);
    anyhow::ensure!(errs.is_empty(), "layout does not parse: {:?}", errs.first());
    let lay = kas_core::model::Layout { placements: pls };
    let dl = Instant::now() + std::time::Duration::from_secs_f64(a.compact_time);
    let mut p = match a.compact_mode.as_str() {
        "xpush" => CompactParams::xpush(),
        "full" | "lp" | "lp+full" | "slp" | "slp-rot" => CompactParams::full(),
        o => bail!("unknown --compact-mode {o}"),
    };
    p.deadline = Some(dl);
    let mut lp_info = serde_json::Value::Null;
    let mut lay_in = lay.clone();
    let mut lp_before = None;
    if a.compact_mode == "lp" || a.compact_mode == "lp+full" {
        let lpp = kas_compose::lp::LpParams { deadline: Some(dl), ..Default::default() };
        let (l2, ls) = kas_compose::lp::lp_compact(&inst, &lay, &lpp);
        lp_before = Some(ls.extent_before);
        lp_info = serde_json::json!({"iters": ls.iters, "rows": ls.max_rows, "secs": ls.secs, "timed_out": ls.timed_out, "rejected_steps": ls.rejected_steps, "extent": ls.extent_after});
        lay_in = l2;
    }
    if a.compact_mode == "slp" || a.compact_mode == "slp-rot" {
        let mut sp = kas_compose::slp::SlpParams::new(a.compact_mode == "slp-rot");
        sp.deadline = Some(dl);
        let (l2, ss) = kas_compose::slp::slp_compact(&inst, &lay, &sp);
        lp_before = Some(ss.extent_before);
        lp_info = serde_json::json!({"iters": ss.iters, "rows": ss.max_rows, "secs": ss.secs, "timed_out": ss.timed_out, "rejected_steps": ss.rejected_steps, "extent": ss.extent_after});
        lay_in = l2;
    }
    let (out, mut st) = if a.compact_mode == "lp" || a.compact_mode == "slp" || a.compact_mode == "slp-rot" {
        let ext = lp_info["extent"].as_f64().unwrap_or(0.0);
        (lay_in.clone(), kas_compose::compact::CompactStats { extent_before: lp_before.unwrap_or(0.0), extent_after: ext, secs: lp_info["secs"].as_f64().unwrap_or(0.0), ..Default::default() })
    } else {
        compact(&inst, &lay_in, &p, a.rotations.is_none())
    };
    if let Some(b) = lp_before {
        st.extent_before = b;
    }
    if std::env::var("KAS_DEBUG").is_ok() {
        let r = validate::validate_layout(&inst, &out);
        eprintln!("raw compacted: valid={} n={} min_gap={:?} errs={:?}", r.valid, r.n, r.min_gap, r.errors.iter().take(5).collect::<Vec<_>>());
    }
    let fin = kas_core::safety::finalize_layout(&inst, &out, a.seed);
    io::write_atomic(a.output.as_ref().context("--out/--output required")?, fin.text.as_bytes())?;
    println!(
        "{}",
        serde_json::json!({"n_in": lay.n_sets(), "n_out": fin.report.n, "valid": fin.report.valid, "min_gap": fin.report.min_gap,
            "extent_before": st.extent_before, "extent_after": st.extent_after, "gain_mm": st.extent_before - st.extent_after,
            "sweeps": st.sweeps, "rounds": st.rounds, "dy_moves": st.dy_moves, "rot_moves": st.rot_moves, "secs": st.secs, "timed_out": st.timed_out, "rejected": st.rejected, "lp": lp_info})
    );
    Ok(())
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
    if a.mode_compact {
        return run_compact(&a);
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
        final_compact: a.final_compact,
        compact_slack: a.compact_slack,
        compact_time: a.compact_time,
        compact_method: a.compact_method,
        instance_stem: inp.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default(),
    };
    sched::run(inst, cfg, t0)
}
