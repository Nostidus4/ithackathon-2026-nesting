//! DP / assembly with block sizes up to k = 6 on synthetic blocks.
use super::*;
use kas_blocks::convert::BlockTag;

/// Synthetic block of `k` kits: k 10 x 10 squares stacked in y, width 10, set ids 0..k.
fn entry(k: u8) -> Entry {
    let mut lay = Layout::default();
    let mut group = PolyGroup::default();
    for i in 0..k as u32 {
        let y = 12.0 * i as f64;
        lay.placements.push(Placement { set_id: i, type_index: 0, theta: 0.0, tx: 0.0, ty: y });
        group.push(vec![P2 { x: 0.0, y }, P2 { x: 10.0, y }, P2 { x: 10.0, y: y + 10.0 }, P2 { x: 0.0, y: y + 10.0 }]);
    }
    let block = Block { k, lay, width: 10.0, tag: BlockTag { seed: 0, rot180: false, t_found: 0.0 } };
    Entry { name: format!("k{k}"), block, group }
}

/// DP and assembly are generic in the block size: with blocks k = 1..6 the DP for K kits uses the fewest
/// blocks, the sequence covers exactly K kits, and the assembled layout has K distinct set ids and a gap >= 1 mm.
#[test]
fn dp_and_assembly_with_k_up_to_6() {
    let mut lib = Lib::new();
    for k in 1..=6u8 {
        lib.add(entry(k));
    }
    let r = lib.min_extent(14);
    let step = lib.offset(5, 5);
    assert!(step > 10.9 && step < 11.2, "pitch {step}");
    for kits in 1..=14usize {
        let p = r[kits].as_ref().unwrap_or_else(|| panic!("no plan for {kits}"));
        let sum: usize = p.seq.iter().map(|&i| lib.entries[i].block.k as usize).sum();
        assert_eq!(sum, kits);
        let nblocks = kits.div_ceil(6);
        assert_eq!(p.seq.len(), nblocks, "K={kits} should use ceil(K/6) blocks");
        assert!((p.length - (10.0 + (nblocks as f64 - 1.0) * step)).abs() < 1e-6, "K={kits} length {}", p.length);
        let lay = lib.assemble(&p.seq);
        assert_eq!(lay.placements.len(), kits);
        let mut ids: Vec<u32> = lay.placements.iter().map(|p| p.set_id).collect();
        ids.sort();
        assert_eq!(ids, (0..kits as u32).collect::<Vec<_>>());
        let mut xs: Vec<f64> = lay.placements.iter().map(|p| p.tx).collect();
        xs.sort_by(|a, b| a.partial_cmp(b).unwrap());
        xs.dedup_by(|a, b| (*a - *b).abs() < 1e-9);
        assert_eq!(xs.len(), nblocks);
        for w in xs.windows(2) {
            assert!(w[1] - w[0] >= 11.0 - 1e-6, "blocks closer than width+1mm: {:?}", w);
        }
    }
}

/// V3-D21: `k_best_plans` returns distinct compositions in non-decreasing length, the first one is the DP plan, and an
/// empty exclusion mask is the plain DP.
#[test]
fn k_best_plans_distinct_and_ordered() {
    let mut lib = Lib::new();
    for k in 1..=3u8 {
        lib.add(entry(k));
    }
    let plain = lib.min_extent(7)[7].clone().unwrap();
    assert_eq!(lib.min_extent_masked(7, &[])[7].as_ref().unwrap().seq, plain.seq);
    let v = lib.k_best_plans(7, 4, 1e9);
    assert!(v.len() >= 2 && v.len() <= 4, "{}", v.len());
    assert_eq!(v[0].seq, plain.seq);
    let mut keys = std::collections::HashSet::new();
    for (i, p) in v.iter().enumerate() {
        let mut k = p.seq.clone();
        k.sort_unstable();
        assert!(keys.insert(k), "duplicate composition");
        assert_eq!(p.seq.iter().map(|&j| lib.entries[j].block.k as usize).sum::<usize>(), 7);
        if i > 0 {
            assert!(p.length >= v[i - 1].length - 1e-9);
        }
    }
}
