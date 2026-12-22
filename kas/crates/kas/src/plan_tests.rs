//! Unit tests of `plan_jobs` for `--rounds` / `--kmax`.
use crate::sched::*;

#[test]
fn defaults_unchanged() {
    for t in [1usize, 2, 3, 4, 8, 16] {
        let a = plan_jobs(t, None, true, None, 1, 4);
        let j = a.1.len();
        if t > 1 {
            assert_eq!(a.1.iter().map(|s| (s[0].k, s[0].seed_ix)).collect::<Vec<_>>(), ORDER_K34[..j].to_vec(), "t={t}");
        }
        assert!(a.1.iter().all(|s| s.len() == 1 || t == 1));
        assert!(a.1.iter().all(|s| s.iter().all(|j| j.seed_ix < ROUND_SEED_STRIDE)));
    }
    assert_eq!(order_kmax(4)[..8].to_vec(), ORDER_K34.to_vec());
}

#[test]
fn rounds_split_budget_and_seeds() {
    let a = plan_jobs(8, None, true, None, 3, 4);
    assert_eq!(a.1.len(), 4);
    for s in &a.1 {
        assert_eq!(s.len(), 3);
        assert!((s.iter().map(|j| j.share).sum::<f64>() - 1.0).abs() < 1e-9);
        assert_eq!(s[1].seed_ix, s[0].seed_ix + 10);
        assert_eq!(s[2].seed_ix, s[0].seed_ix + 20);
    }
    let b = plan_jobs(1, None, true, None, 2, 4);
    assert_eq!(b.1[0].len(), 4);
    assert!((b.1[0].iter().map(|j| j.share).sum::<f64>() - 1.0).abs() < 1e-9);
}

#[test]
fn explicit_jobs_accept_large_k() {
    let j = parse_jobs("k2s0,k1s0,k5s0,k6s0").unwrap();
    let a = plan_jobs(8, None, true, Some(&j), 1, 4);
    assert_eq!(a.0, 2);
    assert_eq!(a.1.iter().map(|s| s[0].k).collect::<Vec<_>>(), vec![2, 1, 5, 6]);
    assert_eq!(parse_jobs("k8s0").unwrap(), vec![(8, 0)]);
}

#[test]
fn kmax_extends_jobs() {
    let a = plan_jobs(8, None, true, None, 1, 6);
    let ks: Vec<u8> = a.1.iter().map(|s| s[0].k).collect();
    assert_eq!(ks, vec![2, 1, 3, 4, 5, 6]);
    let b = plan_jobs(16, None, true, None, 1, 6);
    assert_eq!(b.1.len(), 8);
    assert!(b.1.iter().any(|s| s[0].k == 6));
}
