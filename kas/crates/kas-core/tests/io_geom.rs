use kas_core::geom::*;
use kas_core::io::*;
use kas_core::model::*;
use serde_json::Value;
use std::path::PathBuf;

fn root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..")
}
fn fix(p: &str) -> PathBuf {
    root().join("kas/tests/fixtures").join(p)
}

#[test]
fn instances_match_python() {
    let exp: Value = serde_json::from_slice(&std::fs::read(fix("io/instances_expected.json")).unwrap()).unwrap();
    let mut n = 0;
    for (name, e) in exp.as_object().unwrap() {
        let inst = load_instance(&root().join(format!("data/official_repo/train/{name}.json"))).unwrap();
        assert_eq!(inst.l, e["L"].as_f64().unwrap());
        assert_eq!(inst.w, e["W"].as_f64().unwrap());
        assert_eq!(inst.ub as u64, e["ub"].as_u64().unwrap(), "{name} ub");
        assert!((inst.a_set - e["A_set"].as_f64().unwrap()).abs() <= 1e-9 * inst.a_set.max(1.0), "{name} a_set");
        let ps = e["pieces"].as_array().unwrap();
        assert_eq!(ps.len(), inst.pieces.len());
        for (t, p) in inst.pieces.iter().zip(ps) {
            assert_eq!(t.id, p["id"].as_str().unwrap());
            assert_eq!(t.quantity as u64, p["q"].as_u64().unwrap());
            assert!((t.area - p["area"].as_f64().unwrap()).abs() <= 1e-9, "{name} area");
            assert!((t.centroid.x - p["g"][0].as_f64().unwrap()).abs() <= 1e-9, "{name} gx");
            assert!((t.centroid.y - p["g"][1].as_f64().unwrap()).abs() <= 1e-9, "{name} gy");
            assert!((t.rmax - p["rmax"].as_f64().unwrap()).abs() <= 1e-9, "{name} rmax");
            for k in 0..4 {
                assert!((t.bbox[k] - p["bbox"][k].as_f64().unwrap()).abs() <= 1e-12);
            }
        }
        n += 1;
    }
    assert_eq!(n, 1000);
}

/// Token-wise comparison: identical text structure, numbers within 1.5e-10 (libm differences may flip the
/// 10th decimal).
fn text_close(a: &str, b: &str) -> Result<(), String> {
    let split = |s: &str| -> Vec<String> {
        let mut out = vec![];
        let mut cur = String::new();
        let mut in_num = false;
        for ch in s.chars() {
            let isn = ch.is_ascii_digit() || ch == '.' || ch == '-';
            if isn != in_num && !cur.is_empty() {
                out.push(std::mem::take(&mut cur));
            }
            in_num = isn;
            cur.push(ch);
        }
        out.push(cur);
        out
    };
    let (ta, tb) = (split(a), split(b));
    if ta.len() != tb.len() {
        return Err(format!("token count {} vs {}", ta.len(), tb.len()));
    }
    for (x, y) in ta.iter().zip(&tb) {
        if x == y {
            continue;
        }
        match (x.parse::<f64>(), y.parse::<f64>()) {
            (Ok(p), Ok(q)) if (p - q).abs() <= 1.5e-10 && x.split('.').nth(1).map(|d| d.len()) == y.split('.').nth(1).map(|d| d.len()) => {}
            _ => return Err(format!("token mismatch {x:?} vs {y:?}")),
        }
    }
    Ok(())
}

#[test]
fn write_output_matches_python() {
    for name in ["set_000033", "set_000037", "set_000041"] {
        let inst = load_instance(&root().join(format!("data/official_repo/train/{name}.json"))).unwrap();
        let d: Value = serde_json::from_slice(&std::fs::read(fix(&format!("io/{name}.layout.json"))).unwrap()).unwrap();
        let lay = Layout {
            placements: d["layout"]
                .as_array()
                .unwrap()
                .iter()
                .map(|r| Placement {
                    set_id: r[0].as_u64().unwrap() as u32,
                    type_index: r[1].as_u64().unwrap() as u32,
                    theta: r[2].as_f64().unwrap(),
                    tx: r[3].as_f64().unwrap(),
                    ty: r[4].as_f64().unwrap(),
                })
                .collect(),
        };
        let got = output_to_string(&inst, &lay, 10);
        let want = std::fs::read_to_string(fix(&format!("io/{name}.expected.json"))).unwrap();
        text_close(&got, &want).unwrap_or_else(|e| panic!("{name}: {e}"));
        assert!(got.ends_with("\n]}\n") && got.starts_with("{\"placements\":[\n"), "format");
        assert!(!got.contains("NaN") && !got.contains("e-"));
        let _: Value = serde_json::from_str(&got).unwrap();
    }
}

#[test]
fn set_ids_renumbered_from_one_and_circle_center() {
    let inst = parse_instance(
        br#"{"L":100,"W":50,"pieces":[{"id":"a","quantity":1,"radius":3},{"id":"b","quantity":2,"vertices":[[0,0],[4,0],[4,4],[0,4]]}]}"#,
        "t",
    )
    .unwrap();
    let lay = Layout {
        placements: vec![
            Placement { set_id: 77, type_index: 0, theta: 0.0, tx: 10.0, ty: 10.0 },
            Placement { set_id: 5, type_index: 1, theta: 0.0, tx: 30.0, ty: 10.0 },
            Placement { set_id: 77, type_index: 1, theta: 0.5, tx: 50.0, ty: 10.0 },
        ],
    };
    let s = output_to_string(&inst, &lay, 10);
    let v: Value = serde_json::from_str(&s).unwrap();
    let p = v["placements"].as_array().unwrap();
    assert_eq!(p[0]["set_id"], 1);
    assert_eq!(p[1]["set_id"], 2);
    assert_eq!(p[2]["set_id"], 1);
    assert_eq!(p[0]["center"][0].as_f64().unwrap(), 10.0);
    assert!(s.contains("[10.0000000000,10.0000000000]"));
    assert_eq!(inst.pieces[0].area, std::f64::consts::PI * 9.0);
}

#[test]
fn malformed_inputs_never_panic() {
    let base = std::fs::read(root().join("data/official_repo/train/set_000033.json")).unwrap();
    assert!(parse_instance(&base, "x").is_ok());
    let mut state = 0x1234_5678_9abc_def0u64;
    let mut rnd = move || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        state
    };
    let junk = [b'{', b'}', b'[', b']', b'"', b',', b':', b'0', b'-', b'e', b'n', b' '];
    for _ in 0..1000 {
        let mut b = base.clone();
        for _ in 0..(1 + rnd() % 4) {
            let i = (rnd() as usize) % b.len();
            match rnd() % 3 {
                0 => b[i] = junk[(rnd() as usize) % junk.len()],
                1 => {
                    b.remove(i);
                }
                _ => b.truncate(i.max(1)),
            }
        }
        let _ = parse_instance(&b, "fuzz");
    }
    for s in [
        &b""[..],
        b"null",
        b"[]",
        br#"{"L":1,"W":1,"pieces":[]}"#,
        br#"{"L":1,"W":1,"pieces":[{"id":"a","quantity":1,"vertices":[[0,0],[1,1]]}]}"#,
        br#"{"L":1,"W":1,"pieces":[{"id":"a","quantity":0,"radius":1}]}"#,
        br#"{"L":1,"W":1,"pieces":[{"id":"a","quantity":1,"vertices":[[0,0],[1,1],[2,2]]}]}"#,
        br#"{"L":-1,"W":1,"pieces":[{"id":"a","quantity":1,"radius":1}]}"#,
    ] {
        assert!(parse_instance(s, "bad").is_err(), "{:?}", String::from_utf8_lossy(s));
    }
}

#[test]
fn geom_basics() {
    let sq = |x: f64, y: f64, s: f64| vec![P2::new(x, y), P2::new(x + s, y), P2::new(x + s, y + s), P2::new(x, y + s)];
    let (a, g) = poly_area_centroid(&sq(0.0, 0.0, 2.0));
    assert!((a - 4.0).abs() < 1e-12 && (g.x - 1.0).abs() < 1e-12 && (g.y - 1.0).abs() < 1e-12);
    let inf = f64::INFINITY;
    assert!((exact_polygon_distance(&sq(0.0, 0.0, 2.0), &sq(3.0, 0.0, 2.0), inf) - 1.0).abs() < 1e-12);
    assert!((exact_polygon_distance(&sq(0.0, 0.0, 2.0), &sq(3.0, 3.0, 2.0), inf) - 2f64.sqrt()).abs() < 1e-12);
    assert_eq!(exact_polygon_distance(&sq(0.0, 0.0, 2.0), &sq(1.0, 1.0, 2.0), inf), 0.0); // crossing
    assert_eq!(exact_polygon_distance(&sq(0.0, 0.0, 10.0), &sq(3.0, 3.0, 2.0), inf), 0.0); // containment
    assert_eq!(exact_polygon_distance(&sq(0.0, 0.0, 10.0), &sq(3.0, 3.0, 2.0), 1.0), 0.0);
    // cutoff pruning: far pair may return anything > cutoff
    assert!(exact_polygon_distance(&sq(0.0, 0.0, 2.0), &sq(30.0, 0.0, 2.0), 1.5) > 1.5);
    // parallel slanted edges 7 mm apart: demo checker false positive, true distance large
    let a = vec![P2::new(0.0, 0.0), P2::new(10.0, 10.0), P2::new(0.0, 10.0)];
    let b = vec![P2::new(3.0, 0.0), P2::new(10.0, 7.0), P2::new(10.0, 0.0)];
    assert!(parallel_false_positive(&a, &b));
    assert!(exact_polygon_distance(&a, &b, inf) > 1.5);
}

#[test]
fn circle_polygon_is_circumscribed() {
    let p = circle_to_polygon(P2::new(0.0, 0.0), 10.0, 32);
    let (a, _) = poly_area_centroid(&p);
    assert!(a > std::f64::consts::PI * 100.0 && a < std::f64::consts::PI * 100.0 * 1.01);
}

#[test]
fn circle_proxy_circumscribes_and_fits_sheet() {
    use kas_core::model::{circle_proxy, circle_sides, P2};
    for (r, w) in [(1.0, 1500.0), (60.0, 1500.0), (250.0, 1500.0), (749.0, 1500.0)] {
        let m = circle_sides(r, w);
        assert!(m >= 48 && m % 8 == 0);
        let poly = circle_proxy(P2::new(10.0, -5.0), r, m, 0.37);
        // every edge is at distance >= r from the centre (polygon contains the circle) and the polygon fits the sheet height
        let c = P2::new(10.0, -5.0);
        for i in 0..m {
            let (a, b) = (poly[i], poly[(i + 1) % m]);
            let (dx, dy) = (b.x - a.x, b.y - a.y);
            let t = (((c.x - a.x) * dx + (c.y - a.y) * dy) / (dx * dx + dy * dy)).clamp(0.0, 1.0);
            let d = (a.x + t * dx - c.x).hypot(a.y + t * dy - c.y);
            assert!(d >= r - 1e-9, "r={r} edge {i} d={d}");
        }
        let (ymin, ymax) = poly.iter().fold((f64::MAX, f64::MIN), |(lo, hi), p| (lo.min(p.y), hi.max(p.y)));
        assert!(ymax - ymin <= w - 0.4 + 1e-9, "r={r} height {}", ymax - ymin);
    }
}
