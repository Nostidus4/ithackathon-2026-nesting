//! `kas` binary skeleton (M0-M4 scope): parse args, read input, fallback layout, validate, write.
//! The block search / compose stages are added by later modules.

use anyhow::{Context, Result, bail};
use kas_core::{io, validate};

mod clock;
mod sched;
#[cfg(test)]
mod plan_tests;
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
    explore_frac: f64,
    workers: Option<usize>,
    verbose: bool,
    k34: bool,
    rounds: usize,
    kmax: u8,
    tail: bool,
    jobs: Option<Vec<(u8, u64)>>,
    snapshots: Option<PathBuf>,
    tail_window: f64,
    tail_seeds: bool,
    tail_blocks: usize,
    tail_chain: bool,
    rotations: Option<Vec<f32>>,
    final_compact: bool,
    compact_slack: f64,
    compact_time: f64,
    compact_method: kas_compose::SqueezeMethod,
    compact_frac: f64,
    final_recompress: bool,
    recompress_time: Option<f64>,
    recompress_slack: f64,
    final_k: usize,
    rc_iter: f64,
    rc_iter_raw: bool,
    rc_retry: bool,
    rc_slp: bool,
    rc_lp_first: bool,
    rc_margins: Vec<f64>,
    rc_max_excess: f64,
    rc_wide: bool,
    rc_near: f64,
    rc_adaptive: bool,
    rc_chain_est: f64,
    rc_sep2: f64,
    rc_round: f64,
    rc_offset: f64,
    wall_margin: f64,
    mode_compact: bool,
    mode_recompress: bool,
    mode_rcstage: bool,
    window: Option<f64>,
    rc_attempt: f64,
    rc_then_lp: bool,
    rc_step0: f64,
    win_width: Option<f64>,
    win_pitch: f64,
    rc_widen: f64,
    rc_sep: f64,
    layout: Option<PathBuf>,
    compact_mode: String,
}

fn parse_args() -> Result<Args> {
    let mut a = Args { input: None, output: None, seed: 0, time: 110.0, threads: 0, mode_validate: false, instance: None, json: false, rot180: true, job_frac: 0.8, explore_frac: 0.5, workers: None, verbose: false, k34: true, rounds: 1, kmax: 4, tail: true, jobs: None, snapshots: None, tail_window: sched::TAIL_FRAC, tail_seeds: false, tail_blocks: 1, tail_chain: false, rotations: None, final_compact: false, compact_slack: 60.0, compact_time: 12.0, compact_method: kas_compose::SqueezeMethod::Lp, compact_frac: 0.15, final_recompress: false, recompress_time: None, recompress_slack: 100.0, final_k: 1, rc_iter: 0.0, rc_iter_raw: false, rc_retry: false, rc_slp: false, rc_lp_first: false, rc_margins: vec![], rc_max_excess: 0.0, rc_wide: false, rc_near: 0.0, rc_adaptive: false, rc_chain_est: 35.0, rc_sep2: 1.0015, rc_round: 0.0, rc_offset: 0.0, wall_margin: 0.0, mode_compact: false, mode_recompress: false, mode_rcstage: false, window: None, rc_attempt: 8.0, rc_then_lp: false, rc_step0: 10.0, win_width: None, win_pitch: 800.0, rc_widen: 3.0, rc_sep: 1.005, layout: None, compact_mode: "full".into() };
    let argv: Vec<String> = std::env::args().skip(1).collect();
    // V4 preset: `--preset v4` or KAS_PRESET=v4.  It only supplies defaults: every flag/env given explicitly overrides it.
    let preset = argv.windows(2).find(|w| w[0] == "--preset").map(|w| w[1].clone()).or_else(|| std::env::var("KAS_PRESET").ok());
    match preset.as_deref() {
        None | Some("") | Some("none") => {}
        Some("v4") => apply_preset_v4(&mut a),
        Some(o) => bail!("unknown preset {o} (known: v4)"),
    }
    let mut it = argv.into_iter().peekable();
    if it.peek().map(|s| s.as_str()) == Some("validate") {
        a.mode_validate = true;
        it.next();
    } else if it.peek().map(|s| s.as_str()) == Some("compact") {
        a.mode_compact = true;
        it.next();
    } else if it.peek().map(|s| s.as_str()) == Some("rcstage") {
        a.mode_rcstage = true;
        it.next();
    } else if it.peek().map(|s| s.as_str()) == Some("recompress") {
        a.mode_recompress = true;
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
            // `--explore-frac F` (WP3) = explore share of each block job; compress gets 1-F (default 0.5)
            "--explore-frac" => a.explore_frac = val("--explore-frac")?.parse()?,
            "--job-frac" | "--tail-frac" => a.job_frac = val(&k)?.parse()?,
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
            "--rounds" => a.rounds = val(&k)?.parse::<usize>()?.max(1),
            "--kmax" => a.kmax = val(&k)?.parse::<u8>()?.clamp(1, 8),
            "--jobs" => a.jobs = Some(sched::parse_jobs(&val("--jobs")?)?),
            "--snapshots" => a.snapshots = Some(val("--snapshots")?.into()),
            "--rotations" => a.rotations = Some(parse_rotations(&val("--rotations")?)?),
            "--final-compact" => a.final_compact = true,
            "--compact-slack" => a.compact_slack = val(&k)?.parse()?,
            "--final-recompress" => a.final_recompress = true,
            "--recompress-time" => a.recompress_time = Some(val(&k)?.parse()?),
            "--final-k" => a.final_k = val(&k)?.parse::<usize>()?.max(1),
            "--rc-iter" => a.rc_iter = val(&k)?.parse()?,
            "--rc-iter-mode" => a.rc_iter_raw = match val(&k)?.as_str() { "raw" => true, "lp" => false, o => bail!("--rc-iter-mode lp|raw, got {o}") },
            "--rc-slp" => a.rc_slp = true,
            "--rc-lp-first" => a.rc_lp_first = true,
            "--preset" => {
                val(&k)?;
            }
            "--rc-max-excess" => a.rc_max_excess = val(&k)?.parse()?,
            "--rc-wide-margins" => a.rc_wide = val(&k)? != "0",
            "--rc-near" => a.rc_near = val(&k)?.parse()?,
            "--rc-adaptive" => a.rc_adaptive = val(&k)? != "0",
            "--rc-chain-est" => a.rc_chain_est = val(&k)?.parse()?,
            "--rc-margins" => a.rc_margins = val(&k)?.split(',').map(|x| x.parse()).collect::<Result<_, _>>()?,
            // V3-D25: left-wall margin (mm) of every LP that does not set its own (background squeeze, polish, compact)
            "--lp-wall" => { let v = val(&k)?; unsafe { std::env::set_var("KAS_LP_WALL", v) } }
            "--rc-retry" => a.rc_retry = true,
            "--rc-sep2" => a.rc_sep2 = val(&k)?.parse()?,
            "--rc-round" => a.rc_round = val(&k)?.parse()?,
            "--rc-offset" => a.rc_offset = val(&k)?.parse()?,
            "--wall-margin" => a.wall_margin = val(&k)?.parse()?,
            "--recompress-slack" => a.recompress_slack = val(&k)?.parse()?,
            "--compact-frac" => a.compact_frac = val(&k)?.parse()?,
            "--compact-time" => a.compact_time = val(&k)?.parse()?,
            "--compact-method" => a.compact_method = val(&k)?.parse().map_err(|e: String| anyhow::anyhow!(e))?,
            "--window" => a.window = Some(val(&k)?.parse()?),
            "--attempt" => a.rc_attempt = val(&k)?.parse()?,
            "--win-width" => a.win_width = Some(val(&k)?.parse()?),
            "--win-pitch" => a.win_pitch = val(&k)?.parse()?,
            "--sep" => a.rc_sep = val(&k)?.parse()?,
            "--widen" => a.rc_widen = val(&k)?.parse()?,
            "--step0" => a.rc_step0 = val(&k)?.parse()?,
            "--then-lp" => a.rc_then_lp = true,
            "--layout" => a.layout = Some(val(&k)?.into()),
            "--compact-mode" => a.compact_mode = val(&k)?,
            "--no-safety" => {}
            other => bail!("unknown argument {other}"),
        }
    }
    Ok(a)
}

/// V4: sets `a` and the env knobs to the tuned combination (env only when not already set by the caller; flags parsed
/// afterwards override `a`).  Equivalent command line: see research/exp_V4_combined.md.
fn apply_preset_v4(a: &mut Args) {
    for (k, v) in [
        ("KAS_ROTBIAS", "8"),
        ("KAS_POLES", "32:0,8:0.8,4:0.9"),
        ("KAS_ORIENT", "s3"),
        ("KAS_ORIENT_SCHED", "0.7:0,0.3:free"),
        ("KAS_EXPLORE_STALL", "3"),
        ("KAS_LP_WALL", "1e-4"),
    ] {
        if std::env::var_os(k).is_none() {
            unsafe { std::env::set_var(k, v) }
        }
    }
    a.final_compact = true;
    a.compact_slack = 120.0;
    a.compact_time = 20.0;
    a.compact_method = kas_compose::SqueezeMethod::Lp;
    a.final_recompress = true;
    a.recompress_time = Some(110.0);
    a.recompress_slack = 120.0;
    a.rc_retry = true;
    a.rc_slp = true;
    a.rc_lp_first = true;
    a.wall_margin = 5.0;
    a.final_k = 3;
    a.rc_max_excess = 80.0;
    a.rc_wide = true;
    a.rc_near = 15.0;
    a.rc_adaptive = true;
}

/// One line with the effective configuration (stderr, once, preset or not only when a preset is active).
fn print_effective(a: &Args) {
    let e = |k: &str| std::env::var(k).unwrap_or_else(|_| "-".into());
    eprintln!(
        "kas: preset v4 effective: KAS_ROTBIAS={} KAS_POLES={} KAS_ORIENT={} KAS_ORIENT_SCHED={} KAS_EXPLORE_STALL={} KAS_LP_WALL={} | final_compact={} compact_slack={} compact_time={} compact_method={:?} final_recompress={} recompress_time={:?} recompress_slack={} rc_retry={} rc_slp={} rc_lp_first={} wall_margin={} final_k={} rc_max_excess={} rc_wide={} rc_near={} rc_adaptive={} rc_chain_est={} rc_margins={:?}",
        e("KAS_ROTBIAS"), e("KAS_POLES"), e("KAS_ORIENT"), e("KAS_ORIENT_SCHED"), e("KAS_EXPLORE_STALL"), e("KAS_LP_WALL"),
        a.final_compact, a.compact_slack, a.compact_time, a.compact_method, a.final_recompress, a.recompress_time, a.recompress_slack, a.rc_retry, a.rc_slp, a.rc_lp_first, a.wall_margin, a.final_k, a.rc_max_excess, a.rc_wide, a.rc_near, a.rc_adaptive, a.rc_chain_est, a.rc_margins
    );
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
        "full" | "lp" | "lp+full" | "lp+slp-rot" | "slp" | "slp-rot" => CompactParams::full(),
        o => bail!("unknown --compact-mode {o}"),
    };
    p.deadline = Some(dl);
    let mut lp_info = serde_json::Value::Null;
    let mut lay_in = lay.clone();
    let mut lp_before = None;
    if a.compact_mode == "lp" || a.compact_mode == "lp+full" || a.compact_mode == "lp+slp-rot" {
        let lpp = kas_compose::lp::LpParams { deadline: Some(dl), ..Default::default() };
        let (l2, ls) = kas_compose::lp::lp_compact(&inst, &lay, &lpp);
        lp_before = Some(ls.extent_before);
        lp_info = serde_json::json!({"iters": ls.iters, "rows": ls.max_rows, "secs": ls.secs, "timed_out": ls.timed_out, "rejected_steps": ls.rejected_steps, "extent": ls.extent_after});
        lay_in = l2;
    }
    if a.compact_mode == "slp" || a.compact_mode == "slp-rot" || a.compact_mode == "lp+slp-rot" {
        let mut sp = kas_compose::slp::SlpParams::new(a.compact_mode != "slp");
        sp.deadline = Some(dl);
        let src = if a.compact_mode == "lp+slp-rot" { lay_in.clone() } else { lay.clone() };
        let (l2, ss) = kas_compose::slp::slp_compact(&inst, &src, &sp);
        if lp_before.is_none() {
            lp_before = Some(ss.extent_before);
        } else {
            lp_info["slp_gain_after_lp"] = serde_json::json!(ss.extent_before - ss.extent_after);
        }
        lp_info = serde_json::json!({"iters": ss.iters, "rows": ss.max_rows, "secs": ss.secs, "timed_out": ss.timed_out, "rejected_steps": ss.rejected_steps, "extent": ss.extent_after});
        lay_in = l2;
    }
    let (out, mut st) = if a.compact_mode == "lp" || a.compact_mode == "slp" || a.compact_mode == "slp-rot" || a.compact_mode == "lp+slp-rot" {
        let ext = kas_compose::layout_xrange(&inst, &lay_in).1;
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
    // V3-D25: KAS_RAW_OUT=1 writes the raw compacted layout (needed when it is still longer than the sheet)
    let txt = if std::env::var("KAS_RAW_OUT").is_ok() { io::output_to_string(&inst, &out, 10) } else { fin.text.clone() };
    io::write_atomic(a.output.as_ref().context("--out/--output required")?, txt.as_bytes())?;
    println!(
        "{}",
        serde_json::json!({"n_in": lay.n_sets(), "n_out": fin.report.n, "valid": fin.report.valid, "min_gap": fin.report.min_gap,
            "extent_before": st.extent_before, "extent_after": st.extent_after, "gain_mm": st.extent_before - st.extent_after,
            "sweeps": st.sweeps, "rounds": st.rounds, "dy_moves": st.dy_moves, "rot_moves": st.rot_moves, "secs": st.secs, "timed_out": st.timed_out, "rejected": st.rejected, "lp": lp_info})
    );
    Ok(())
}

/// `kas recompress --instance I --layout PLAN.json --out O.json --time S [--window MM] [--threads N] [--attempt S] [--then-lp]`
/// (V3-D19): warm-start sparrow's separator on an assembled n-kit plan and shrink it to <= L.  Prints one JSON line.
/// `kas rcstage --instance I --layout P1.json[,P2.json..] --out O.json --time S [--threads N] [--rc-iter MM] [--rc-slp]
/// [--rc-iter-mode raw|lp] [--rc-round S] [--seed S] [--rotations ..]`: the V3-D21 final stage (LP on all plans, then
/// sparrow-window + LP rounds, best first) offline on assembled plans.  Prints one JSON line.
fn run_rcstage_cmd(a: &Args) -> Result<()> {
    let inst = io::load_instance(a.instance.as_ref().context("--instance required")?)?;
    let mut plans = vec![];
    for f in a.layout.as_ref().context("--layout required")?.to_string_lossy().split(',') {
        let doc: serde_json::Value = io::parse_output_json(&std::fs::read(f)?)?;
        let (pls, errs) = validate::recover_placements(&inst, &doc);
        anyhow::ensure!(errs.is_empty(), "layout {f} does not parse: {:?}", errs.first());
        plans.push(kas_core::model::Layout { placements: pls });
    }
    let t0 = Instant::now();
    let cfg = sched_cfg_for_offline(a, &inst);
    let before: Vec<f64> = plans.iter().map(|p| kas_compose::layout_xrange(&inst, p).1 - inst.l).collect();
    let (res, lay) = sched::run_rcstage(&inst, &cfg, plans, a.time);
    let rep = validate::validate_layout(&inst, &lay);
    io::write_atomic(a.output.as_ref().context("--out required")?, io::output_to_string(&inst, &lay, 10).as_bytes())?;
    println!("{}", serde_json::json!({"excess_before": before, "residual": res, "fits": res <= 0.0, "valid": rep.valid, "secs": t0.elapsed().as_secs_f64()}));
    Ok(())
}

fn sched_cfg_for_offline(a: &Args, inst: &kas_core::model::Instance) -> sched::Config {
    let _ = inst;
    sched::Config {
        output: PathBuf::new(), time: a.time, threads: a.threads.max(1), seed: a.seed, rot180: true, job_frac: a.job_frac, explore_frac: a.explore_frac,
        workers: None, verbose: false, k34: true, rounds: 1, kmax: 4, tail: true, jobs: None, snapshots: None, tail_window: sched::TAIL_FRAC, tail_seeds: false,
        tail_blocks: 1, tail_chain: false, rotations: a.rotations.clone(), final_compact: false, compact_slack: a.compact_slack, compact_time: a.compact_time,
        compact_method: a.compact_method, compact_frac: a.compact_frac, final_recompress: true, recompress_time: 90.0, recompress_slack: a.recompress_slack,
        final_k: a.final_k, rc_iter: a.rc_iter, rc_iter_raw: a.rc_iter_raw, rc_retry: a.rc_retry, rc_slp: a.rc_slp, rc_lp_first: a.rc_lp_first, rc_margins: a.rc_margins.clone(), rc_max_excess: a.rc_max_excess, rc_wide: a.rc_wide, rc_near: a.rc_near, rc_adaptive: a.rc_adaptive, rc_chain_est: a.rc_chain_est, rc_sep2: a.rc_sep2, rc_round: a.rc_round,
        wall_margin: 0.0, instance_stem: String::new(), orient: None,
    }
}

fn run_recompress(a: &Args) -> Result<()> {
    use kas_blocks::recompress::{recompress_layout, RecompressOpts};
    let inst = io::load_instance(a.instance.as_ref().context("--instance required")?)?;
    let doc: serde_json::Value = io::parse_output_json(&std::fs::read(a.layout.as_ref().context("--layout required")?)?)?;
    let (pls, errs) = validate::recover_placements(&inst, &doc);
    anyhow::ensure!(errs.is_empty(), "layout does not parse: {:?}", errs.first());
    let lay = kas_core::model::Layout { placements: pls };
    let k = lay.n_sets() as u8;
    let t0 = Instant::now();
    let o = RecompressOpts { seed: a.seed, workers: a.threads.max(1), target_extent: inst.l, window: a.window, moving: a.win_width.map(|w| (w, a.win_pitch)), attempt_secs: a.rc_attempt,
        total_secs: a.time, widen: a.rc_widen as f32, sep: a.rc_sep as f32, min_step: 0.05, step0: a.rc_step0 as f32, init_secs: None, abort_on_init_fail: false, pool: None, offset: a.rc_offset, simpl_tol: None };
    let stop = std::sync::atomic::AtomicBool::new(false);
    let r = recompress_layout(&inst, &lay, k, &o, &stop)?;
    let t_sep = t0.elapsed().as_secs_f64();
    let mut out = r.layout.clone().unwrap_or_else(|| lay.clone());
    let mut ext_after = r.extent_after.unwrap_or(r.extent_before);
    let mut lp_info = serde_json::Value::Null;
    if a.rc_then_lp && r.layout.is_some() && ext_after > inst.l {
        let lpp = kas_compose::lp::LpParams { deadline: Some(Instant::now() + std::time::Duration::from_secs_f64(a.compact_time)), ..Default::default() };
        let (l2, ls) = kas_compose::lp::lp_compact(&inst, &out, &lpp);
        lp_info = serde_json::json!({"before": ls.extent_before, "after": ls.extent_after, "secs": ls.secs});
        if ls.extent_after < ext_after {
            ext_after = ls.extent_after;
            out = l2;
        }
    }
    let rep = validate::validate_layout(&inst, &out);
    let codes: Vec<String> = rep.codes.iter().map(|c| format!("{c:?}")).collect();
    io::write_atomic(a.output.as_ref().context("--out required")?, io::output_to_string(&inst, &out, 10).as_bytes())?;
    println!(
        "{}",
        serde_json::json!({"k": k, "extent_before": r.extent_before, "excess_before": r.extent_before - inst.l, "extent_after": ext_after,
            "excess_after": ext_after - inst.l, "gain_mm": r.extent_before - ext_after, "fits": ext_after <= inst.l, "valid": rep.valid, "n": rep.n,
            "min_gap": rep.min_gap, "codes": codes, "init_ok": r.stats.init_ok, "attempts": r.stats.attempts, "successes": r.stats.successes,
            "trace": r.stats.trace, "secs_sep": t_sep, "secs": t0.elapsed().as_secs_f64(), "lp": lp_info, "window": a.window})
    );
    Ok(())
}

fn main() -> Result<()> {
    let t0 = Instant::now();
    let a = parse_args()?;
    if std::env::args().any(|x| x == "--preset") || std::env::var("KAS_PRESET").is_ok() {
        print_effective(&a);
    }
    if a.mode_validate {
        return run_validate(&a);
    }
    if a.mode_compact {
        return run_compact(&a);
    }
    if a.mode_recompress {
        return run_recompress(&a);
    }
    if a.mode_rcstage {
        return run_rcstage_cmd(&a);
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
        explore_frac: a.explore_frac,
        workers: a.workers,
        verbose: a.verbose,
        k34: a.k34,
        rounds: a.rounds,
        kmax: a.kmax,
        tail: a.tail,
        jobs: a.jobs.clone(),
        snapshots: a.snapshots.clone(),
        tail_window: a.tail_window,
        tail_seeds: a.tail_seeds,
        tail_blocks: a.tail_blocks,
        tail_chain: a.tail_chain,
        rotations: a.rotations.clone(),
        orient: if a.rotations.is_none() { sched::Orient::from_env(&inst) } else { None },
        final_compact: a.final_compact,
        compact_slack: a.compact_slack,
        compact_time: a.compact_time,
        compact_method: a.compact_method,
        compact_frac: a.compact_frac,
        final_recompress: a.final_recompress,
        recompress_time: a.recompress_time.unwrap_or((0.3 * a.time).min(100.0)),
        recompress_slack: a.recompress_slack,
        final_k: a.final_k,
        rc_iter: a.rc_iter,
        rc_iter_raw: a.rc_iter_raw,
        rc_retry: a.rc_retry,
        rc_slp: a.rc_slp,
        rc_lp_first: a.rc_lp_first,
        rc_margins: a.rc_margins.clone(),
        rc_max_excess: a.rc_max_excess,
        rc_wide: a.rc_wide,
        rc_near: a.rc_near,
        rc_adaptive: a.rc_adaptive,
        rc_chain_est: a.rc_chain_est,
        rc_sep2: a.rc_sep2,
        rc_round: a.rc_round,
        wall_margin: a.wall_margin,
        instance_stem: inp.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default(),
    };
    sched::run(inst, cfg, t0)
}
