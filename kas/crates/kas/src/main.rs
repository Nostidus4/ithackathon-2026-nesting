//! `kas` binary skeleton (M0-M4 scope): parse args, read input, fallback layout, validate, write.
//! The block search / compose stages are added by later modules.

use anyhow::{Context, Result, bail};
use kas_core::{fallback, io, safety, validate};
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
}

fn parse_args() -> Result<Args> {
    let mut a = Args { input: None, output: None, seed: 0, time: 110.0, threads: 0, mode_validate: false, instance: None, json: false };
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
            "--policy" | "--workers-per-job" | "--dump-trace" => {
                val(&k)?;
            }
            "--no-rot180" | "--no-tail" | "--no-safety" => {}
            other => bail!("unknown argument {other}"),
        }
    }
    Ok(a)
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
    let a = parse_args()?;
    if a.mode_validate {
        return run_validate(&a);
    }
    let (inp, outp) = (a.input.clone().context("--input required")?, a.output.clone().context("--output required")?);
    let inst = io::load_instance(&inp)?;
    // Stage 0: fallback, written immediately so a valid answer always exists.
    let lay = fallback::shelf_layout(&inst);
    let fin = safety::finalize_layout(&inst, &lay, a.seed);
    io::write_atomic(&outp, fin.text.as_bytes())?;
    eprintln!(
        "kas: {} n={}/{} (fallback shelf) jitter={} min_gap={:?} threads={} budget={}s elapsed={:.3}s",
        inst.name,
        fin.report.n,
        inst.ub,
        fin.jittered,
        fin.report.min_gap,
        a.threads,
        a.time,
        t0.elapsed().as_secs_f64()
    );
    Ok(())
}
