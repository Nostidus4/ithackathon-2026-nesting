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
    target: bool,
    round_secs: f64,
    job_frac_set: bool,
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
    let mut a = Args { input: None, output: None, seed: 0, time: 110.0, threads: 0, mode_validate: false, instance: None, json: false, rot180: true, job_frac: 0.8, explore_frac: 0.5, workers: None, verbose: false, k34: true, rounds: 1, kmax: 4, tail: true, jobs: None, snapshots: None, tail_window: sched::TAIL_FRAC, tail_seeds: false, tail_blocks: 1, tail_chain: false, rotations: None, target: false, round_secs: 30.0, job_frac_set: false, final_compact: false, compact_slack: 60.0, compact_time: 12.0, compact_method: kas_compose::SqueezeMethod::Lp, compact_frac: 0.15, final_recompress: false, recompress_time: None, recompress_slack: 100.0, final_k: 1, rc_iter: 0.0, rc_iter_raw: false, rc_retry: false, rc_slp: false, rc_lp_first: false, rc_margins: vec![], rc_sep2: 1.0015, rc_round: 0.0, rc_offset: 0.0, wall_margin: 0.0, mode_compact: false, mode_recompress: false, mode_rcstage: false, window: None, rc_attempt: 8.0, rc_then_lp: false, rc_step0: 10.0, win_width: None, win_pitch: 800.0, rc_widen: 3.0, rc_sep: 1.005, layout: None, compact_mode: "full".into() };
    let mut it = std::env::args().skip(1).peekable();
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
        tail_blocks: 1, tail_chain: false, rotations: a.rotations.clone(), target: false, round_secs: 30.0, final_compact: false, compact_slack: a.compact_slack, compact_time: a.compact_time,
        compact_method: a.compact_method, compact_frac: a.compact_frac, final_recompress: true, recompress_time: 90.0, recompress_slack: a.recompress_slack,
        final_k: a.final_k, rc_iter: a.rc_iter, rc_iter_raw: a.rc_iter_raw, rc_retry: a.rc_retry, rc_slp: a.rc_slp, rc_lp_first: a.rc_lp_first, rc_margins: a.rc_margins.clone(), rc_sep2: a.rc_sep2, rc_round: a.rc_round,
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

/// V3-D28 diagnostic: `kas lpx --instance I --layout L.json --out O.json [--drop IDX.json] [--slp] [--time S]
/// [--dump-duals D.json] [--trust MM] [--perturb MM --seed S]`.  Drops the listed placement indices, LP-compacts
/// (optionally followed by rotation SLP), writes the RAW layout (no finalize, incomplete kits allowed) and, if asked,
/// the row duals of every LP iteration (indices into the kept layout + `orig` map, no geometry besides bbox centres).
fn run_lpx() -> Result<()> {
    use serde_json::json;
    let mut it = std::env::args().skip(2);
    let (mut inst_p, mut lay_p, mut out_p, mut drop_p, mut dump_p) = (None, None, None, None, None);
    let (mut slp, mut time, mut trust, mut perturb, mut seed) = (false, 600.0f64, 5.0f64, 0.0f64, 0u64);
    while let Some(k) = it.next() {
        let mut v = || it.next().context("missing value");
        match k.as_str() {
            "--instance" => inst_p = Some(v()?),
            "--layout" => lay_p = Some(v()?),
            "--out" => out_p = Some(v()?),
            "--drop" => drop_p = Some(v()?),
            "--dump-duals" => dump_p = Some(v()?),
            "--slp" => slp = true,
            "--time" => time = v()?.parse()?,
            "--trust" => trust = v()?.parse()?,
            "--perturb" => perturb = v()?.parse()?,
            "--seed" => seed = v()?.parse()?,
            o => bail!("unknown lpx argument {o}"),
        }
    }
    let inst = io::load_instance(std::path::Path::new(&inst_p.context("--instance")?))?;
    let doc: serde_json::Value = io::parse_output_json(&std::fs::read(lay_p.context("--layout")?)?)?;
    let (pls, errs) = validate::recover_placements(&inst, &doc);
    anyhow::ensure!(errs.is_empty(), "layout does not parse: {:?}", errs.first());
    anyhow::ensure!(pls.len() == doc["placements"].as_array().map_or(0, |a| a.len()), "placement count mismatch");
    let drop: std::collections::HashSet<usize> = match drop_p {
        Some(f) => serde_json::from_slice::<Vec<usize>>(&std::fs::read(f)?)?.into_iter().collect(),
        None => Default::default(),
    };
    let orig: Vec<usize> = (0..pls.len()).filter(|i| !drop.contains(i)).collect();
    let mut lay = kas_core::model::Layout { placements: orig.iter().map(|&i| pls[i]).collect() };
    if perturb > 0.0 {
        // deterministic tiny translation noise (xorshift), then the LP starts from a slightly different point
        let mut s = seed.wrapping_mul(0x9E3779B97F4A7C15) | 1;
        let mut rnd = || {
            s ^= s << 13;
            s ^= s >> 7;
            s ^= s << 17;
            (s >> 11) as f64 / (1u64 << 53) as f64 - 0.5
        };
        for pl in lay.placements.iter_mut() {
            pl.tx += 2.0 * perturb * rnd();
            pl.ty += 2.0 * perturb * rnd();
        }
    }
    let t0 = Instant::now();
    let dl = t0 + std::time::Duration::from_secs_f64(time);
    let lpp = kas_compose::lp::LpParams { deadline: Some(dl), want_duals: dump_p.is_some(), trust, wall_margin: 2e-6, ..Default::default() };
    let (mut l2, ls) = kas_compose::lp::lp_compact(&inst, &lay, &lpp);
    let mut slp_info = serde_json::Value::Null;
    if slp {
        let mut sp = kas_compose::slp::SlpParams::new(true);
        sp.deadline = Some(dl);
        let (l3, ss) = kas_compose::slp::slp_compact(&inst, &l2, &sp);
        slp_info = json!({"before": ss.extent_before, "after": ss.extent_after, "secs": ss.secs, "iters": ss.iters});
        l2 = l3;
    }
    let ext = kas_compose::layout_xrange(&inst, &l2).1;
    if let Some(o) = out_p {
        io::write_atomic(std::path::Path::new(&o), io::output_to_string(&inst, &l2, 10).as_bytes())?;
    }
    if let Some(f) = dump_p {
        let bbc: Vec<[f64; 2]> = lay.placements.iter().map(|p| {
            let m = kas_core::model::materialise_proxy(&inst, p);
            let b = kas_core::geom::bbox(&m);
            [(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0]
        }).collect();
        let types: Vec<&str> = lay.placements.iter().map(|p| inst.pieces[p.type_index as usize].id.as_str()).collect();
        let dumps: Vec<serde_json::Value> = ls.dumps.iter().map(|d| json!({
            "extent_before": d.extent_before, "gain": d.gain, "z_ext_sum": d.z_ext_sum,
            "pairs": d.pairs, "piece": d.piece, "xlo_wall": d.xlo_wall })).collect();
        // bbox centres of the START layout of the LAST dump are enough for the cut analysis; types and orig map once
        std::fs::write(f, serde_json::to_vec(&json!({"orig": orig, "types": types, "start_bbox_centre": bbc, "dumps": dumps, "trust": trust}))?)?;
    }
    println!("{}", json!({"n": lay.placements.len(), "extent_start": ls.extent_before, "extent_after": ext, "iters": ls.iters, "gains": ls.gains,
        "rejected": ls.rejected_steps, "timed_out": ls.timed_out, "secs": t0.elapsed().as_secs_f64(), "slp": slp_info}));
    Ok(())
}

fn main() -> Result<()> {
    if std::env::args().nth(1).as_deref() == Some("lpx") {
        return run_lpx();
    }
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
        target: a.target,
        round_secs: a.round_secs,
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
        rc_sep2: a.rc_sep2,
        rc_round: a.rc_round,
        wall_margin: a.wall_margin,
        instance_stem: inp.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default(),
    };
    sched::run(inst, cfg, t0)
}
