//! validate-batch: `validate-batch manifest.json [--out results.json]`
//! manifest: [{"id":..,"instance":path,"output":path}, ...]  (paths relative to cwd).
//! Prints/writes one JSON result per entry (valid, n, min_gap, codes, n_errors, secs).

use anyhow::{Context, Result};
use kas_core::{io, safety, validate};
use serde_json::{Value, json};
use std::time::Instant;

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let manifest = args.next().context("usage: validate-batch manifest.json [--out file]")?;
    let mut out_path = None;
    let mut want_risk = false;
    while let Some(k) = args.next() {
        if k == "--out" {
            out_path = args.next();
        } else if k == "--risk" {
            want_risk = true;
        }
    }
    let man: Vec<Value> = serde_json::from_slice(&std::fs::read(&manifest)?)?;
    let mut results = vec![];
    let mut cache: std::collections::HashMap<String, kas_core::Instance> = Default::default();
    let t_all = Instant::now();
    for e in &man {
        let id = e["id"].clone();
        let ip = e["instance"].as_str().context("instance")?.to_string();
        let op = e["output"].as_str().context("output")?;
        let res = (|| -> Result<Value> {
            if !cache.contains_key(&ip) {
                cache.insert(ip.clone(), io::load_instance(std::path::Path::new(&ip))?);
            }
            let inst = &cache[&ip];
            let raw = std::fs::read(op)?;
            let t0 = Instant::now();
            let r = match io::parse_output_json(&raw) {
                Ok(doc) => validate::validate(inst, &doc),
                Err(_) => validate::Report {
                    valid: false,
                    n: 0,
                    n_errors: 1,
                    codes: [("BAD_FORMAT".to_string(), 1)].into(),
                    ..Default::default()
                },
            };
            let risk = if want_risk {
                io::parse_output_json(&raw).ok().map(|d| {
                    let (pls, _) = validate::recover_placements(inst, &d);
                    safety::parallel_risk_pairs(inst, &kas_core::Layout { placements: pls }).len()
                })
            } else {
                None
            };
            Ok(json!({"id": id, "risk_pairs": risk, "valid": r.valid, "n": r.n, "min_gap": r.min_gap, "n_errors": r.n_errors,
                      "codes": r.codes, "n_pairs": r.n_pairs_checked, "secs": t0.elapsed().as_secs_f64()}))
        })();
        results.push(res.unwrap_or_else(|err| json!({"id": e["id"], "error": err.to_string()})));
    }
    let doc = json!({"results": results, "total_secs": t_all.elapsed().as_secs_f64()});
    match out_path {
        Some(p) => std::fs::write(p, serde_json::to_vec(&doc)?)?,
        None => println!("{}", serde_json::to_string(&doc)?),
    }
    Ok(())
}
