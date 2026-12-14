use kas_core::fallback::shelf_layout;
use kas_core::io::*;
use kas_core::model::*;
use kas_core::safety::*;
use kas_core::validate::*;
use serde_json::{Value, json};
use std::path::PathBuf;
use std::time::Instant;

fn root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..")
}

fn two_sq(gap: f64) -> (Instance, Value) {
    let inst = parse_instance(br#"{"L":100,"W":50,"pieces":[{"id":"s","quantity":2,"vertices":[[0,0],[10,0],[10,10],[0,10]]}]}"#, "t").unwrap();
    let sq = |x: f64| json!([[x, 5.0], [x + 10.0, 5.0], [x + 10.0, 15.0], [x, 15.0]]);
    let doc = json!({"placements":[{"set_id":1,"piece_id":"s","vertices":sq(0.0)},{"set_id":1,"piece_id":"s","vertices":sq(10.0 + gap)}]});
    (inst, doc)
}

#[test]
fn gap_thresholds() {
    for (gap, ok) in [(1.0, true), (1.0 - 0.5e-6, true), (1.0 - 2e-6, false), (0.0, false), (-1.0, false), (5.0, true)] {
        let (inst, doc) = two_sq(gap);
        let r = validate(&inst, &doc);
        assert_eq!(r.valid, ok, "gap {gap}: {:?}", r.errors);
        if ok {
            assert_eq!(r.n, 1);
            if gap <= 2.0 {
                assert!((r.min_gap.unwrap() - gap).abs() < 1e-9);
            } else {
                assert!(r.min_gap.is_none()); // beyond the broad-phase margin (as in Python)
            }
        } else {
            assert_eq!(r.n, 0);
            assert!(r.codes.contains_key("GAP_VIOLATION"));
        }
    }
}

#[test]
fn bounds_kits_and_structure() {
    let (inst, mut doc) = two_sq(1.0);
    // out of sheet by 0.5e-6 (ok) and 2e-6 (bad)
    for (dx, ok) in [(-0.5e-6, true), (-2e-6, false)] {
        let mut d = doc.clone();
        let v = d["placements"][0]["vertices"].as_array_mut().unwrap();
        for p in v.iter_mut() {
            p[0] = json!(p[0].as_f64().unwrap() + dx);
        }
        assert_eq!(validate(&inst, &d).valid, ok);
    }
    // missing piece -> INCOMPLETE_KIT
    let mut d = doc.clone();
    d["placements"].as_array_mut().unwrap().pop();
    let r = validate(&inst, &d);
    assert!(!r.valid && r.codes.contains_key("INCOMPLETE_KIT"));
    // unknown piece
    let mut d = doc.clone();
    d["placements"][1]["piece_id"] = json!("zzz");
    let r = validate(&inst, &d);
    assert!(r.codes.contains_key("UNKNOWN_PIECE") && r.codes.contains_key("INCOMPLETE_KIT"));
    // mirrored / noisy => NOT_RIGID
    let mut d = doc.clone();
    d["placements"][1]["vertices"][0][0] = json!(11.0 + 2e-6);
    assert!(validate(&inst, &d).codes.contains_key("NOT_RIGID"));
    let mut d = doc.clone();
    d["placements"][1]["vertices"] = json!([[30.0, 5.0], [30.0, 15.0], [20.0, 15.0], [20.0, 5.0]]); // reversed order => rotation 90? still rigid
    let _ = validate(&inst, &d);
    // wrong vertex count
    let mut d = doc.clone();
    d["placements"][1]["vertices"].as_array_mut().unwrap().pop();
    assert!(validate(&inst, &d).codes.contains_key("NOT_RIGID"));
    // set_id float / bad format / no placements
    let mut d = doc.clone();
    d["placements"][0]["set_id"] = json!(1.5);
    assert!(validate(&inst, &d).codes.contains_key("BAD_FORMAT"));
    assert!(validate(&inst, &json!({"x":1})).codes.contains_key("BAD_FORMAT"));
    // duplicate piece in a kit
    let first = doc["placements"][0].clone();
    doc["placements"].as_array_mut().unwrap().push(first);
    assert!(!validate(&inst, &doc).valid);
}

#[test]
fn circles() {
    let inst = parse_instance(br#"{"L":100,"W":50,"pieces":[{"id":"c","quantity":2,"radius":5}]}"#, "t").unwrap();
    for (d, ok) in [(11.0, true), (10.9999995, true), (10.999998, false), (9.0, false), (0.0, false)] {
        let doc = json!({"placements":[{"set_id":1,"piece_id":"c","center":[10.0,10.0]},{"set_id":1,"piece_id":"c","center":[10.0+d,10.0]}]});
        let r = validate(&inst, &doc);
        assert_eq!(r.valid, ok, "d={d} {:?}", r.errors);
    }
    // circle against polygon, centre inside polygon => gap = -r
    let inst = parse_instance(br#"{"L":100,"W":50,"pieces":[{"id":"c","quantity":1,"radius":2},{"id":"s","quantity":1,"vertices":[[0,0],[10,0],[10,10],[0,10]]}]}"#, "t").unwrap();
    let doc = json!({"placements":[{"set_id":1,"piece_id":"c","center":[5.0,5.0]},{"set_id":1,"piece_id":"s","vertices":[[0,0],[10,0],[10,10],[0,10]]}]});
    assert!(!validate(&inst, &doc).valid);
    let doc = json!({"placements":[{"set_id":1,"piece_id":"c","center":[13.0,5.0]},{"set_id":1,"piece_id":"s","vertices":[[0,0],[10,0],[10,10],[0,10]]}]});
    let r = validate(&inst, &doc);
    assert!(r.valid && (r.min_gap.unwrap() - 1.0).abs() < 1e-12);
}

#[test]
fn shelf_is_valid_on_train_sets_and_fast() {
    let mut tot = 0;
    for i in (0..1000).step_by(20) {
        let p = root().join(format!("data/official_repo/train/set_{i:06}.json"));
        if !p.exists() {
            continue;
        }
        let inst = load_instance(&p).unwrap();
        let t0 = Instant::now();
        let lay = shelf_layout(&inst);
        let fin = finalize_layout(&inst, &lay, 0);
        assert!(fin.report.valid, "{} {:?}", inst.name, fin.report.errors);
        assert_eq!(fin.report.n as usize, lay.n_sets(), "{}", inst.name);
        assert!(fin.report.n <= inst.ub);
        assert!(t0.elapsed().as_secs_f64() < if cfg!(debug_assertions) { 20.0 } else { 1.0 }, "{} slow", inst.name);
        // in-memory validate agrees with text validate
        assert!(validate_layout(&inst, &fin.layout).valid);
        tot += fin.report.n;
    }
    assert!(tot > 0);
}

#[test]
fn jitter_clamp_properties() {
    let inst = load_instance(&root().join("data/official_repo/train/set_000033.json")).unwrap();
    let lay = shelf_layout(&inst);
    let mut j = lay.clone();
    let rep = preventive_jitter(&inst, &mut j, 7);
    let rmax = inst.pieces.iter().map(|t| t.rmax).fold(0.0, f64::max);
    assert!(rep.max_disp <= rmax * 5e-8 * 2.1 + 1e-12, "{} vs {}", rep.max_disp, rmax * 5e-8);
    // distinct nearby levels: jittered thetas differ from original by 1e-8..5e-8
    for (a, b) in lay.placements.iter().zip(&j.placements) {
        let d = b.theta - a.theta;
        assert!(d >= 1e-8 - 1e-15 && d <= 5e-8 + 1e-15);
    }
    assert!(validate_layout(&inst, &j).valid);
    // deterministic for a seed
    let mut j2 = lay.clone();
    preventive_jitter(&inst, &mut j2, 7);
    assert!(j.placements.iter().zip(&j2.placements).all(|(a, b)| a == b));
    // clamp: protrusion 5e-4 fixed, 5e-3 not
    let mut c = lay.clone();
    let b0 = kas_core::geom::bbox(&materialise(&inst, &c.placements[0]));
    c.placements[0].tx -= b0[0] + 5e-4;
    let r = clamp_into_sheet(&inst, &mut c);
    assert_eq!(r.n_fixed, 1);
    assert!(kas_core::geom::bbox(&materialise(&inst, &c.placements[0]))[0] >= -1e-12);
    let mut c = lay.clone();
    c.placements[0].tx -= b0[0] + 5e-3;
    let r = clamp_into_sheet(&inst, &mut c);
    assert_eq!((r.n_fixed, r.n_unfixable), (0, 1));
    // risk pairs: parallel slanted copies detected before jitter, not after
    let tri = parse_instance(br#"{"L":200,"W":100,"pieces":[{"id":"t","quantity":2,"vertices":[[0,0],[10,10],[0,10]]}]}"#, "t").unwrap();
    let lay = Layout {
        placements: vec![
            Placement { set_id: 1, type_index: 0, theta: 0.0, tx: 20.0, ty: 20.0 },
            Placement { set_id: 1, type_index: 0, theta: std::f64::consts::PI, tx: 20.0, ty: 9.0 },
        ],
    };
    assert_eq!(parallel_risk_pairs(&tri, &lay).len(), 1);
    let mut lj = lay.clone();
    preventive_jitter(&tri, &mut lj, 1);
    assert!(parallel_risk_pairs(&tri, &lj).is_empty());
}

#[test]
fn perf_1500_pieces() {
    // synthetic grid of 1500 interlocking-free squares at gap exactly 1 (worst-case many candidate pairs)
    let inst = parse_instance(br#"{"L":6000,"W":1500,"pieces":[{"id":"s","quantity":1500,"vertices":[[0,0],[40,0],[40,40],[0,40],[20,41]]}]}"#, "t").unwrap();
    let mut lay = Layout::default();
    for k in 0..1500u32 {
        let (cx, cy) = ((k % 100) as f64 * 41.0, (k / 100) as f64 * 42.0);
        let c = inst.pieces[0].centroid;
        lay.placements.push(Placement { set_id: 1, type_index: 0, theta: 0.0, tx: cx + c.x, ty: cy + c.y });
    }
    let text = output_to_string(&inst, &lay, 10);
    let t0 = Instant::now();
    let doc: Value = serde_json::from_str(&text).unwrap();
    let t_parse = t0.elapsed().as_secs_f64();
    let t1 = Instant::now();
    let r = validate(&inst, &doc);
    let t_val = t1.elapsed().as_secs_f64();
    eprintln!("1500 pieces: parse {t_parse:.3}s validate {t_val:.3}s valid={} pairs={}", r.valid, r.n_pairs_checked);
    if !cfg!(debug_assertions) {
        assert!(t_val < 0.3, "validate too slow: {t_val}");
    }
}
