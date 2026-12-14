//! GATE 2 (ACC-1): compose the SAVED H3e blocks (results/bench/h3e/blocks/*.json) with the Rust DP and
//! compare the kit count with Python (`final_S2.jsonl`, or `final_rot.jsonl` with `--rot`).
//!   replay [--rot] [--out DIR] [--sets a,b]      (writes DIR/<set>.json official output, via finalize_layout)
use anyhow::Result;
use kas_blocks::convert::{normalise_block, BlockTag};
use kas_compose::{compose_best, Lib};
use kas_core::io::load_instance;
use kas_core::model::{Layout, Placement};
use kas_core::safety::finalize_layout;
use std::time::Instant;

const ROOT: &str = "/Users/mac/Documents/ITHackathon";

fn load_block(inst: &kas_core::model::Instance, set: &str, k: u8, seed: u64) -> Result<kas_blocks::convert::Block> {
    let f = format!("{ROOT}/results/bench/h3e/blocks/{set}_k{k}_T80_s{seed}.json");
    let v: serde_json::Value = serde_json::from_slice(&std::fs::read(f)?)?;
    let mut lay = Layout::default();
    for p in v.as_array().unwrap() {
        let a = p.as_array().unwrap();
        lay.placements.push(Placement {
            set_id: a[0].as_u64().unwrap() as u32,
            type_index: a[1].as_u64().unwrap() as u32,
            theta: a[2].as_f64().unwrap(),
            tx: a[3].as_f64().unwrap(),
            ty: a[4].as_f64().unwrap(),
        });
    }
    Ok(normalise_block(inst, k, &lay, BlockTag { seed, rot180: false, t_found: 0.0 }))
}

fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    let rot = a.iter().any(|x| x == "--rot");
    let out = a.iter().position(|x| x == "--out").map(|i| a[i + 1].clone());
    let sets: Vec<String> = match a.iter().position(|x| x == "--sets") {
        Some(i) => a[i + 1].split(',').map(String::from).collect(),
        None => {
            let v: serde_json::Value = serde_json::from_slice(&std::fs::read(format!("{ROOT}/results/dataset_analysis/split.json"))?)?;
            v["mini_30"].as_array().unwrap().iter().map(|s| s.as_str().unwrap().to_string()).collect()
        }
    };
    let refname = if rot { "h3f/final_rot.jsonl" } else { "h3e/final_S2.jsonl" };
    let mut refn = std::collections::HashMap::new();
    for l in std::fs::read_to_string(format!("{ROOT}/results/bench/{refname}"))?.lines() {
        let d: serde_json::Value = serde_json::from_str(l)?;
        refn.insert(d["set"].as_str().unwrap().to_string(), (d["n"].as_u64().unwrap(), d["n_dp"].as_u64().unwrap(), d["xmax"].as_f64().unwrap_or(0.0)));
    }
    if let Some(o) = &out {
        std::fs::create_dir_all(o)?;
    }
    let (mut tot, mut tot_ref, mut same, mut bad) = (0u64, 0u64, 0, 0);
    let mut max_t = 0f64;
    for s in &sets {
        let inst = load_instance(std::path::Path::new(&format!("{ROOT}/data/official_repo/train/{s}.json")))?;
        let t0 = Instant::now();
        let mut lib = Lib::new();
        if rot {
            // h3f `rot`: every (k, seed in 0,1) block as its own entry, both orientations
            for k in [1u8, 2] {
                for sd in [0u64, 1] {
                    lib.add_with_rot(&inst, &format!("k{k}s{sd}"), load_block(&inst, s, k, sd)?, true);
                }
            }
        } else {
            // h3e S=2: best-of-2-seeds (by width) per k
            for k in [1u8, 2] {
                let b0 = load_block(&inst, s, k, 0)?;
                let b1 = load_block(&inst, s, k, 1)?;
                let b = if b1.width < b0.width { b1 } else { b0 };
                lib.add_with_rot(&inst, &format!("b{k}"), b, false);
            }
        }
        let res = compose_best(&mut lib, &inst, inst.l, 3);
        let tc = t0.elapsed().as_secs_f64();
        max_t = max_t.max(tc);
        let Some((lay, n_dp, seq)) = res else { println!("{s} no plan"); bad += 1; continue };
        let t1 = Instant::now();
        let fin = finalize_layout(&inst, &lay, 0);
        let tf = t1.elapsed().as_secs_f64();
        let xmax = kas_compose::layout_xrange(&inst, &fin.layout).1;
        let (rn, rdp, rx) = refn[s];
        let ok = fin.report.valid && fin.report.n as u32 == n_dp;
        if !ok { bad += 1; }
        if fin.report.n as u64 == rn { same += 1; }
        tot += fin.report.n as u64;
        tot_ref += rn;
        let names: Vec<&str> = seq.iter().map(|&i| lib.entries[i].name.as_str()).collect();
        println!("{s} UB={} n_dp={n_dp} n={} ref_n={rn} ref_dp={rdp} valid={} xmax={:.3} ref_xmax={:.3} t_compose={:.3}s t_final={:.3}s seq={}",
            inst.ub, fin.report.n, fin.report.valid, xmax, rx, tc, tf, names.join(","));
        if let Some(o) = &out {
            std::fs::write(format!("{o}/{s}.json"), &fin.text)?;
        }
    }
    println!("SUMMARY sets={} same_n={} total_n={} ref_total={} bad={} max_compose={:.3}s", sets.len(), same, tot, tot_ref, bad, max_t);
    Ok(())
}
