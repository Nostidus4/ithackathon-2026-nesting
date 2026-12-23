//! Dev/test driver for kas-blocks:
//!   blk batch --sets s1,s2 --k 1,2 --seeds 0,1,2 --t 20 --workers 2 --jobs 4 --out DIR [--no-split] [--explore-frac 0.5]
//!   blk kill  --set s --k 4 --after 3 --workers 2 --out DIR
//! Output: DIR/results.jsonl, DIR/blocks/<key>.json ([[set,type,theta,tx,ty],..], normalised xmin=0, h3e format),
//!         DIR/official/<key>.json (official output format, k complete kits, validate with nesting.validate).
use anyhow::{bail, Result};
use kas_blocks::convert::{from_sparrow, normalise_block, BlockTag};
use kas_blocks::{run_block, BlockSpec};
use kas_core::io::{load_instance, write_output};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const TRAIN: &str = "/Users/mac/Documents/ITHackathon/data/official_repo/train";

fn arg(a: &[String], name: &str) -> Option<String> {
    a.iter().position(|x| x == name).and_then(|i| a.get(i + 1).cloned())
}

fn dump(out: &Path, key: &str, inst: &kas_core::model::Instance, k: u8, seed: u64, best: &sparrow::optimizer::BlockLayout, t_found: f32) -> Result<(f64, f64)> {
    let lay = from_sparrow(inst, k, best);
    let blk = normalise_block(inst, k, &lay, BlockTag { seed, rot180: false, t_found });
    std::fs::create_dir_all(out.join("blocks"))?;
    std::fs::create_dir_all(out.join("official"))?;
    let rows: Vec<serde_json::Value> = blk.lay.placements.iter()
        .map(|p| serde_json::json!([p.set_id, p.type_index, p.theta, p.tx, p.ty])).collect();
    std::fs::write(out.join("blocks").join(format!("{key}.json")), serde_json::to_string(&rows)?)?;
    let comp = blk.lay.complete_sets(inst);
    let mut f = std::fs::File::create(out.join("official").join(format!("{key}.json")))?;
    write_output(inst, &comp, &mut f, 10)?;
    Ok((blk.width, comp.n_sets() as f64))
}

fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    match a.get(1).map(|s| s.as_str()) {
        Some("batch") => batch(&a),
        Some("kill") => kill(&a),
        _ => bail!("usage: blk batch|kill ..."),
    }
}

fn batch(a: &[String]) -> Result<()> {
    let sets: Vec<String> = arg(a, "--sets").unwrap().split(',').map(String::from).collect();
    let ks: Vec<u8> = arg(a, "--k").unwrap().split(',').map(|x| x.parse().unwrap()).collect();
    let seeds: Vec<u64> = arg(a, "--seeds").unwrap().split(',').map(|x| x.parse().unwrap()).collect();
    let t: u64 = arg(a, "--t").unwrap().parse()?;
    let workers: usize = arg(a, "--workers").map(|x| x.parse().unwrap()).unwrap_or(2);
    let jobs: usize = arg(a, "--jobs").map(|x| x.parse().unwrap()).unwrap_or(1);
    let out = PathBuf::from(arg(a, "--out").unwrap());
    // `--rotations 0,180` / `0,90,180,270` / `free` (default): allowed piece angles in degrees (KAS experiment flag)
    let rots: Option<Vec<f32>> = arg(a, "--rotations").filter(|x| x != "free").map(|x| x.split(',').map(|v| v.trim().parse::<f64>().unwrap().rem_euclid(360.0) as f32).collect());
    // `--explore-frac F` (WP3): explore share of T; absent = historical integer split t/2 (bit-identical default)
    let explore_frac: Option<f64> = arg(a, "--explore-frac").map(|x| x.parse().unwrap());
    // V3-D22: `--orient SCHED` (e.g. `1:0` plain S3, `0.7:0,0.3:free` two-stage, `0.5:0,0.2:2,0.15:5,0.15:free`): S3 + relaxation schedule
    let orient: Option<String> = arg(a, "--orient");
    std::fs::create_dir_all(&out)?;
    let mut queue = vec![];
    for s in &sets { for &k in &ks { for &sd in seeds.iter() { queue.push((s.clone(), k, sd)); } } }
    let queue = Arc::new(queue);
    let next = Arc::new(AtomicUsize::new(0));
    let log = Arc::new(Mutex::new(std::fs::OpenOptions::new().create(true).append(true).open(out.join("results.jsonl"))?));
    let stop = Arc::new(AtomicBool::new(false));
    let (e, c) = match explore_frac { None => (Duration::from_secs(t / 2), Duration::from_secs(t - t / 2)), Some(f) => kas_blocks::split_budget(t as f64, f) }; // default: same split as experiments/h3e/blkrun.py
    let hs: Vec<_> = (0..jobs).map(|_| {
        let (queue, next, log, out, stop, rots, orient) = (queue.clone(), next.clone(), log.clone(), out.clone(), stop.clone(), rots.clone(), orient.clone());
        std::thread::spawn(move || -> Result<()> {
            loop {
                let i = next.fetch_add(1, Ordering::SeqCst);
                let Some((s, k, sd)) = queue.get(i).cloned() else { return Ok(()) };
                let inst = load_instance(&PathBuf::from(format!("{TRAIN}/{s}.json")))?;
                let mut spec = BlockSpec::new(k, sd, workers, e, c);
                spec.rotations = rots.clone();
                let t0 = Instant::now();
                let r = match orient.as_ref() {
                    None => run_block(&inst, &spec, &stop, None, None)?,
                    Some(sp) => {
                        let map = kas_blocks::orient::s3_map(&inst);
                        let stages = kas_blocks::orient::build_stages(&map, sp).ok_or_else(|| anyhow::anyhow!("bad --orient"))?;
                        let tot = t as f64;
                        let (e1, c1) = match explore_frac { None => kas_blocks::split_budget(tot * stages[0].0, 0.5), Some(f) => kas_blocks::split_budget(tot * stages[0].0, f) };
                        let mut s1 = BlockSpec::new(k, sd, workers, e1, c1);
                        s1.rotations = rots.clone();
                        s1.rot_map = stages[0].1.clone();
                        let mut r = run_block(&inst, &s1, &stop, None, None)?;
                        let mut trace = r.trace.clone();
                        let mut off = tot * stages[0].0;
                        for (f, m) in stages.iter().skip(1) {
                            let Some(b1) = r.best.clone() else { break };
                            let mut s2 = BlockSpec::new(k, sd, workers, Duration::ZERO, Duration::from_secs_f64(tot * f));
                            s2.rotations = rots.clone();
                            s2.rot_map = m.clone();
                            s2.warm = Some(Arc::new(b1.clone()));
                            let r2 = run_block(&inst, &s2, &stop, None, None)?;
                            trace.extend(r2.trace.iter().map(|&(t, w)| (t + off as f32, w)));
                            off += tot * f;
                            if r2.best.as_ref().is_some_and(|b| b.strip_width <= b1.strip_width) { r = r2; }
                        }
                        r.trace = trace;
                        r
                    }
                };
                let wall = t0.elapsed().as_secs_f64();
                let Some(best) = r.best.as_ref() else { bail!("no result: {:?}", r.panicked) };
                let key = format!("{s}_k{k}_T{t}_s{sd}");
                let t_found = r.trace.last().map(|x| x.0).unwrap_or(0.0);
                let (width, nsets) = dump(&out, &key, &inst, k, sd, best, t_found)?;
                let line = serde_json::json!({"set": s, "k": k, "T": t, "seed": sd, "workers": workers, "jobs": jobs, "explore_frac": explore_frac.unwrap_or(0.5),
                    "wall": wall, "width": width, "sp_width": best.strip_width, "n_sets": nsets,
                    "evals": r.stats.prof.evals, "moves": r.stats.prof.moves, "iters": r.stats.prof.n_iter,
                    "n_feas": r.stats.n_feasible, "t_last_improve": t_found, "trace": r.trace});
                use std::io::Write;
                writeln!(log.lock().unwrap(), "{line}")?;
                println!("{line}");
            }
        })
    }).collect();
    for h in hs { h.join().unwrap()?; }
    Ok(())
}

/// Start a long run, raise the stop flag after `--after` seconds, report latency + validity artefacts.
fn kill(a: &[String]) -> Result<()> {
    let s = arg(a, "--set").unwrap();
    let k: u8 = arg(a, "--k").unwrap().parse()?;
    let after: f64 = arg(a, "--after").unwrap().parse()?;
    let workers: usize = arg(a, "--workers").map(|x| x.parse().unwrap()).unwrap_or(2);
    let out = PathBuf::from(arg(a, "--out").unwrap());
    let inst = load_instance(&PathBuf::from(format!("{TRAIN}/{s}.json")))?;
    let spec = BlockSpec::new(k, 0, workers, Duration::from_secs(60), Duration::from_secs(60));
    let stop = Arc::new(AtomicBool::new(false));
    let st2 = stop.clone();
    let t0 = Instant::now();
    let h = std::thread::spawn(move || { std::thread::sleep(Duration::from_secs_f64(after)); st2.store(true, Ordering::SeqCst); Instant::now() });
    let r = run_block(&inst, &spec, &stop, None, None)?;
    let end = Instant::now();
    let t_kill = h.join().unwrap();
    let best = r.best.as_ref().expect("feasible block expected");
    let key = format!("{s}_k{k}_kill");
    let (width, nsets) = dump(&out, &key, &inst, k, 0, best, 0.0)?;
    println!("{}", serde_json::json!({"set": s, "k": k, "after": after, "total_wall": (end - t0).as_secs_f64(),
        "kill_latency": end.duration_since(t_kill).as_secs_f64(), "width": width, "n_sets": nsets, "key": key,
        "n_feas": r.stats.n_feasible}));
    Ok(())
}
