use kas_blocks::convert::*;
use kas_blocks::{run_block, BlockSpec};
use kas_core::io::{load_instance, write_output};
use kas_core::model::{Layout, Placement};
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
use std::sync::Arc;
use std::time::Duration;

const ROOT: &str = "/Users/mac/Documents/ITHackathon";

fn load_block(set: &str, key: &str) -> (kas_core::model::Instance, Layout) {
    let inst = load_instance(&PathBuf::from(format!("{ROOT}/data/official_repo/train/{set}.json"))).unwrap();
    let rows: Vec<[f64; 5]> = serde_json::from_slice(&std::fs::read(format!("{ROOT}/results/bench/h3e/blocks/{key}.json")).unwrap()).unwrap();
    let lay = Layout { placements: rows.iter().map(|r| Placement { set_id: r[0] as u32, type_index: r[1] as u32, theta: r[2], tx: r[3], ty: r[4] }).collect() };
    (inst, lay)
}

#[test]
fn rot180_preserves_width_and_roundtrips() {
    let out = std::env::var("KAS_TEST_OUT").ok();
    for (set, key) in [("set_000033", "set_000033_k1_T20_s0"), ("set_000096", "set_000096_k2_T20_s1"), ("set_000537", "set_000537_k2_T80_s0")] {
        let (inst, lay) = load_block(set, key);
        let k = lay.n_sets() as u8;
        let b = normalise_block(&inst, k, &lay, BlockTag { seed: 0, rot180: false, t_found: 0.0 });
        let r = rot180(&inst, &b);
        assert!((r.width - b.width).abs() < 1e-9, "{} {}", r.width, b.width);
        let (x0, _) = x_range(&inst, &r.lay);
        assert!(x0.abs() < 1e-9);
        let rr = rot180(&inst, &r);
        assert!((rr.width - b.width).abs() < 1e-9);
        for (p, q) in b.lay.placements.iter().zip(&rr.lay.placements) {
            assert!((p.tx - q.tx).abs() < 1e-6 && (p.ty - q.ty).abs() < 1e-6);
        }
        if let Some(o) = &out {
            let mut f = std::fs::File::create(format!("{o}/{key}_rot.json")).unwrap();
            write_output(&inst, &r.lay.complete_sets(&inst), &mut f, 10).unwrap();
        }
    }
}

#[test]
fn warm_compress_never_worse() {
    let (inst, lay) = load_block("set_000033", "set_000033_k1_T20_s0");
    let b = normalise_block(&inst, 1, &lay, BlockTag { seed: 0, rot180: false, t_found: 0.0 });
    let r = rot180(&inst, &b);
    let sw0 = kas_blocks::strip_width_from_block_width(r.width);
    let warm = to_sparrow_layout(&inst, &r.lay, sw0 + 0.01);
    let mut spec = BlockSpec::new(1, 7, 2, Duration::ZERO, Duration::from_secs(4));
    spec.warm = Some(Arc::new(warm));
    let res = run_block(&inst, &spec, &AtomicBool::new(false), None, None).unwrap();
    let best = res.best.unwrap();
    let nb = normalise_block(&inst, 1, &from_sparrow(&inst, 1, &best), BlockTag { seed: 7, rot180: true, t_found: 0.0 });
    eprintln!("warm: start {:.3} -> {:.3}, n_feas {}", r.width, nb.width, res.stats.n_feasible);
    assert!(nb.width <= r.width + 0.05);
}

#[test]
fn target_stops_early() {
    let (inst, _) = load_block("set_000033", "set_000033_k1_T20_s0");
    // target far above anything: the very first feasible (LBF) solution satisfies it -> stops almost immediately
    let t = Arc::new(std::sync::atomic::AtomicU32::new(1.0e9f32.to_bits()));
    let mut spec = BlockSpec::new(1, 0, 2, Duration::from_secs(30), Duration::from_secs(30));
    spec.target = Some(t);
    let t0 = std::time::Instant::now();
    let res = run_block(&inst, &spec, &AtomicBool::new(false), None, None).unwrap();
    assert!(t0.elapsed().as_secs_f64() < 2.0 && res.stats.hit_target && res.best.is_some());
}
