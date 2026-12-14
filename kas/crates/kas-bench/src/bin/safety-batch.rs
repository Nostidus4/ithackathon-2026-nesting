//! safety-batch manifest.json outdir [--only-valid]
//! For each manifest entry (python-valid ones with --only-valid): recover placements, run
//! `finalize_layout` (clamp + jitter + validate) and write `<outdir>/<id>.json`.
//! Prints a JSON summary (max displacement is checked by scripts/check_safety.py).

use anyhow::{Context, Result};
use kas_core::{Layout, io, safety, validate};
use serde_json::{Value, json};

fn main() -> Result<()> {
    let mut a = std::env::args().skip(1);
    let manifest = a.next().context("usage: safety-batch manifest.json outdir [--only-valid]")?;
    let outdir = a.next().context("outdir")?;
    let only_valid = a.any(|x| x == "--only-valid");
    std::fs::create_dir_all(&outdir)?;
    let man: Vec<Value> = serde_json::from_slice(&std::fs::read(&manifest)?)?;
    let mut res = vec![];
    let mut cache: std::collections::HashMap<String, kas_core::Instance> = Default::default();
    for e in &man {
        if only_valid && !e["py"]["valid"].as_bool().unwrap_or(false) {
            continue;
        }
        let ip = e["instance"].as_str().unwrap().to_string();
        if !cache.contains_key(&ip) {
            cache.insert(ip.clone(), io::load_instance(std::path::Path::new(&ip))?);
        }
        let inst = &cache[&ip];
        let doc = io::parse_output_json(&std::fs::read(e["output"].as_str().unwrap())?)?;
        let (pls, errs) = validate::recover_placements(inst, &doc);
        if !errs.is_empty() {
            continue;
        }
        let lay = Layout { placements: pls };
        let before = safety::parallel_risk_pairs(inst, &lay).len();
        let t0 = std::time::Instant::now();
        let fin = safety::finalize_layout(inst, &lay, 0);
        let secs = t0.elapsed().as_secs_f64();
        let after = safety::parallel_risk_pairs(inst, &fin.layout).len();
        let id = e["id"].as_str().unwrap();
        std::fs::write(format!("{outdir}/{id}.json"), fin.text.as_bytes())?;
        res.push(json!({"id": id, "instance": ip, "n_in": lay.n_sets(), "n_out": fin.report.n, "valid": fin.report.valid,
                        "min_gap": fin.report.min_gap, "risk_before": before, "risk_after": after, "secs": secs}));
    }
    println!("{}", serde_json::to_string(&json!({"results": res}))?);
    Ok(())
}
