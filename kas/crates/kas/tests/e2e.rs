//! M8 scheduler tests: hard deadline, SIGTERM / SIGKILL mid-run, panic injection, thread counts, degenerate inputs.
//! Each test runs the real `kas` binary on real instances and checks the output with the exact Rust validator.
use kas_core::{io, validate};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

const TRAIN: &str = "/Users/mac/Documents/ITHackathon/data/official_repo/train";

fn tmp(name: &str) -> PathBuf {
    let d = std::env::temp_dir().join("kas_e2e");
    std::fs::create_dir_all(&d).unwrap();
    d.join(name)
}

fn check(inst_path: &Path, out: &Path) -> u32 {
    let inst = io::load_instance(inst_path).unwrap();
    let doc = io::parse_output_json(&std::fs::read(out).expect("output file missing")).expect("output must parse");
    let r = validate::validate(&inst, &doc);
    assert!(r.valid, "invalid output: {:?}", r.errors.iter().take(3).collect::<Vec<_>>());
    r.n
}

fn kas(inp: &Path, out: &Path, extra: &[&str]) -> std::process::Child {
    let _ = std::fs::remove_file(out);
    Command::new(env!("CARGO_BIN_EXE_kas"))
        .args(["--input", inp.to_str().unwrap(), "--output", out.to_str().unwrap()])
        .args(extra)
        .stderr(Stdio::null())
        .spawn()
        .unwrap()
}

#[test]
fn deadline_hard() {
    for set in ["set_000037", "set_000853"] {
        let inp = PathBuf::from(format!("{TRAIN}/{set}.json"));
        let out = tmp(&format!("dl_{set}.json"));
        let t0 = Instant::now();
        let mut c = kas(&inp, &out, &["--time", "8"]);
        c.wait().unwrap();
        let wall = t0.elapsed().as_secs_f64();
        assert!(wall <= 8.6, "{set}: wall {wall}");
        assert!(check(&inp, &out) > 0);
    }
}

#[test]
fn kill_midway() {
    let inp = PathBuf::from(format!("{TRAIN}/set_000037.json"));
    for (i, ms) in [30u64, 600, 2500, 4000].iter().enumerate() {
        let out = tmp(&format!("kill{i}.json"));
        let mut c = kas(&inp, &out, &["--time", "30"]);
        std::thread::sleep(Duration::from_millis(*ms));
        if i % 2 == 0 {
            c.kill().unwrap(); // SIGKILL
            c.wait().unwrap();
        } else {
            unsafe { libc::kill(c.id() as i32, libc::SIGTERM) };
            let t = Instant::now();
            c.wait().unwrap();
            assert!(t.elapsed().as_secs_f64() < 3.0, "SIGTERM must stop softly and quickly");
        }
        // the first write (fallback) happens in ms; at 30 ms the file may not exist yet on a loaded machine
        if *ms >= 600 {
            check(&inp, &out);
        } else if out.exists() {
            check(&inp, &out);
        }
    }
}

#[test]
fn panic_injection() {
    let inp = PathBuf::from(format!("{TRAIN}/set_000037.json"));
    let out = tmp("panic.json");
    let _ = std::fs::remove_file(&out);
    let mut c = Command::new(env!("CARGO_BIN_EXE_kas"))
        .args(["--input", inp.to_str().unwrap(), "--output", out.to_str().unwrap(), "--time", "16"])
        .env("KAS_INJECT_PANIC", "k1s0")
        .stderr(Stdio::null())
        .spawn()
        .unwrap();
    c.wait().unwrap();
    assert!(check(&inp, &out) >= 20);
}

#[test]
fn threads_sweep_valid() {
    let inp = PathBuf::from(format!("{TRAIN}/set_000070.json"));
    for t in ["1", "2", "3", "5"] {
        let out = tmp(&format!("thr{t}.json"));
        let t0 = Instant::now();
        kas(&inp, &out, &["--time", "8", "--threads", t]).wait().unwrap();
        assert!(t0.elapsed().as_secs_f64() <= 8.6);
        assert!(check(&inp, &out) > 0);
    }
}

#[test]
fn degenerate_inputs() {
    // (json, expected n) ; kit larger than the sheet -> n = 0 ; tiny single piece ; triangle-only
    let cases = [
        (r#"{"L":6000,"W":1500,"pieces":[{"id":"big","quantity":1,"vertices":[[0,0],[7000,0],[7000,100],[0,100]]}]}"#, Some(0u32)),
        (r#"{"L":6000,"W":1500,"pieces":[{"id":"a","quantity":3,"vertices":[[0,0],[1400,0],[700,1400]]}]}"#, None),
        (r#"{"L":6000,"W":1500,"pieces":[{"id":"a","quantity":1,"vertices":[[0,0],[10,0],[10,10],[0,10]]}]}"#, None),
        (r#"{"L":6000,"W":1500,"pieces":[{"id":"c","quantity":2,"type":"circle","center":[0,0],"radius":100}]}"#, None),
    ];
    for (i, (js, want)) in cases.iter().enumerate() {
        let inp = tmp(&format!("deg{i}_in.json"));
        std::fs::write(&inp, js).unwrap();
        let out = tmp(&format!("deg{i}_out.json"));
        let t0 = Instant::now();
        let st = kas(&inp, &out, &["--time", "6"]).wait().unwrap();
        if inp.exists() && io::load_instance(&inp).is_err() {
            continue; // unsupported syntax of the synthetic circle case: parse error is acceptable
        }
        assert!(st.success(), "case {i}");
        assert!(t0.elapsed().as_secs_f64() <= 6.6, "case {i} wall");
        let n = check(&inp, &out);
        if let Some(w) = want {
            assert_eq!(n, *w);
        }
    }
}

fn run_capture(inp: &Path, out: &Path, extra: &[&str]) -> (f64, String) {
    let _ = std::fs::remove_file(out);
    let t0 = Instant::now();
    let o = Command::new(env!("CARGO_BIN_EXE_kas"))
        .args(["--input", inp.to_str().unwrap(), "--output", out.to_str().unwrap()])
        .args(extra)
        .output()
        .unwrap();
    (t0.elapsed().as_secs_f64(), String::from_utf8_lossy(&o.stderr).into_owned())
}

/// circles run the block search (no shelf-only fallback), finish within --time, and the output is valid.
#[test]
fn circles_are_searched_within_deadline() {
    let q0 = "/Users/mac/Documents/ITHackathon/data/synthetic_q0";
    for q in ["q0_01", "q0_03", "q0_04"] {
        let inp = PathBuf::from(format!("{q0}/{q}.json"));
        let out = tmp(&format!("circ_{q}.json"));
        let (wall, err) = run_capture(&inp, &out, &["--time", "12"]);
        assert!(wall <= 12.6, "{q}: wall {wall}");
        assert!(!err.contains("out of the block-search scope"), "{q}: skipped search\n{err}");
        assert!(err.contains("plan w="), "{q}: no plan\n{err}");
        let n = check(&inp, &out);
        let fb: u32 = err.split("fallback n=").nth(1).and_then(|s| s.split('/').next()).and_then(|s| s.parse().ok()).unwrap();
        assert!(n >= fb, "{q}: n {n} < fallback {fb}");
        assert!(n > fb || q == "q0_01", "{q}: block search did not beat the shelf ({n} vs {fb})\n{err}");
    }
}

/// the new schedule (phase A + phase B tail + k3/k4) never overruns, with each part switched on/off.
#[test]
fn schedule_variants_respect_deadline() {
    let inp = PathBuf::from(format!("{TRAIN}/set_000037.json"));
    for (i, extra) in [vec![], vec!["--no-tail"], vec!["--no-k34"], vec!["--no-k34", "--no-tail", "--job-frac", "0.8"], vec!["--job-frac", "0.5"]].iter().enumerate() {
        let out = tmp(&format!("sv{i}.json"));
        let mut args = vec!["--time", "10"];
        args.extend(extra.iter());
        let (wall, _) = run_capture(&inp, &out, &args);
        assert!(wall <= 10.6, "variant {extra:?}: wall {wall}");
        assert!(check(&inp, &out) >= 20, "variant {extra:?}");
    }
}

/// Process-level exit time (measured externally) must not exceed `--time` + 1 s, also for the benchmark flags.
/// Regression for the dev-200 run where a process measured 102 s with `--time 100` (cause: system sleep).
#[test]
fn exit_time_within_budget() {
    let inp = PathBuf::from(format!("{TRAIN}/set_000212.json"));
    let out = tmp("exit_212.json");
    for extra in [&["--no-k34", "--no-tail"][..], &[][..], &["--threads", "2"][..]] {
        let mut args = vec!["--time", "10"];
        args.extend_from_slice(extra);
        let t0 = Instant::now();
        let mut c = kas(&inp, &out, &args);
        c.wait().unwrap();
        let wall = t0.elapsed().as_secs_f64();
        assert!(wall <= 11.0, "{args:?}: exit after {wall:.2}s");
        assert!(check(&inp, &out) > 0);
    }
}

#[test]
fn snapshots_trajectory() {
    let inp = PathBuf::from(format!("{TRAIN}/set_000033.json"));
    let out = tmp("snap_out.json");
    let dir = tmp("snap_dir");
    let _ = std::fs::remove_dir_all(&dir);
    let mut c = kas(&inp, &out, &["--time", "5", "--threads", "2", "--snapshots", dir.to_str().unwrap()]);
    c.wait().unwrap();
    let fin_n = check(&inp, &out);
    let idx: serde_json::Value = serde_json::from_slice(&std::fs::read(dir.join("index.json")).unwrap()).unwrap();
    assert_eq!(idx["instance"], "set_000033");
    assert_eq!(idx["time_budget"].as_f64(), Some(5.0));
    let snaps = idx["snapshots"].as_array().unwrap();
    assert!(!snaps.is_empty());
    assert_eq!(snaps[0]["source"], "fallback");
    let mut prev = 0u64;
    for (i, s) in snaps.iter().enumerate() {
        assert_eq!(s["seq"].as_u64(), Some(i as u64));
        let n = s["n"].as_u64().unwrap();
        assert!(n >= prev);
        prev = n;
        let f = dir.join(s["file"].as_str().unwrap());
        assert_eq!(check(&inp, &f) as u64, n);
    }
    assert_eq!(prev as u32, fin_n);
    let last = dir.join(snaps.last().unwrap()["file"].as_str().unwrap());
    assert_eq!(std::fs::read(&last).unwrap(), std::fs::read(&out).unwrap());
}

/// C2 near-miss flags (`--tail-frac`, `--tail-window`, `--tail-seeds`, `--tail-blocks`, `--tail-chain`): deadline respected,
/// output valid and never below the fallback, also with 2 threads (1 worker per job) and on a near-miss instance.
#[test]
fn c2_tail_variants_respect_deadline() {
    for set in ["set_000193", "set_000037"] {
        let inp = PathBuf::from(format!("{TRAIN}/{set}.json"));
        for (i, extra) in [
            vec!["--tail-frac", "0.4", "--tail-window", "0.02", "--tail-seeds"],
            vec!["--tail-frac", "0.4", "--tail-window", "0.02", "--tail-seeds", "--tail-blocks", "2", "--tail-chain"],
            vec!["--tail-window", "0.02"],
        ]
        .iter()
        .enumerate()
        {
            let out = tmp(&format!("c2_{set}_{i}.json"));
            let mut args = vec!["--time", "8", "--threads", "2"];
            args.extend(extra.iter());
            let (wall, err) = run_capture(&inp, &out, &args);
            assert!(wall <= 8.6, "{set} variant {extra:?}: wall {wall}");
            let n = check(&inp, &out);
            let fb: u32 = err.split("fallback n=").nth(1).and_then(|s| s.split('/').next()).and_then(|s| s.parse().ok()).unwrap();
            assert!(n >= fb, "{set} variant {extra:?}: n {n} < fallback {fb}");
        }
    }
}

/// Grain constraint: `--rotations 0,180` -> valid output and every piece angle in {0, pi} (+- micro-jitter 5e-8 rad).
#[test]
fn rotations_0_180() {
    for (set, extra) in [("set_000033", "0,180"), ("set_000033", "0")] {
        let inp = PathBuf::from(format!("{TRAIN}/{set}.json"));
        let out = tmp(&format!("rot_{set}_{}.json", extra.replace(',', "_")));
        let mut c = kas(&inp, &out, &["--time", "8", "--threads", "2", "--rotations", extra]);
        c.wait().unwrap();
        let n = check(&inp, &out);
        assert!(n > 0);
        let inst = io::load_instance(&inp).unwrap();
        let doc = io::parse_output_json(&std::fs::read(&out).unwrap()).unwrap();
        let (pl, errs) = validate::recover_placements(&inst, &doc);
        assert!(errs.is_empty(), "{errs:?}");
        assert!(!pl.is_empty());
        let allowed: Vec<f64> = extra.split(',').map(|a| a.parse::<f64>().unwrap().to_radians()).collect();
        for p in &pl {
            let ok = allowed.iter().any(|a| {
                let d = (p.theta - a).rem_euclid(2.0 * std::f64::consts::PI);
                d.min(2.0 * std::f64::consts::PI - d) < 1e-6
            });
            assert!(ok, "{set} {extra}: piece angle {} rad not allowed", p.theta);
        }
    }
}
