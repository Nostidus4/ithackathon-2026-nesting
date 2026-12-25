//! KAS V5 (`SeparatorConfig::sym`): centrally symmetric layouts.
//!
//! Invariant kept by the separator when `sym` is on: every placed item has a twin of the same type whose pose is the
//! point reflection about the container centre `c`: rotation `theta + pi`, translation `2c - t`.  For any reference
//! shape `S` the placed shape is `R(theta) S + t`, and `2c - (R(theta) S + t) = R(theta + pi) S + (2c - t)`, so the
//! formula does not depend on the item's reference point.
//!
//! Twins are found geometrically (nearest pose to the mirrored pose among the same-type items): placed-item keys
//! change on every move, so no key-based pairing would survive.

use itertools::Itertools;
use jagua_rs::entities::{Layout, PItemKey};
use jagua_rs::geometry::geo_traits::CollidesWith;
use jagua_rs::geometry::primitives::SPolygon;
use jagua_rs::geometry::DTransformation;
use std::f32::consts::PI;

/// Centre of the collision container.
pub fn centre(l: &Layout) -> (f32, f32) {
    let b = l.container().outer_cd().bbox();
    (0.5 * (b.x_min + b.x_max), 0.5 * (b.y_min + b.y_max))
}

/// Pose of the point reflection about `c`.
pub fn mirror(dt: DTransformation, c: (f32, f32)) -> DTransformation {
    let (tx, ty) = dt.translation();
    let mut r = dt.rotation() + PI;
    if r > PI {
        r -= 2.0 * PI;
    }
    DTransformation::new(r, (2.0 * c.0 - tx, 2.0 * c.1 - ty)).with_reflection(dt.reflected)
}

fn mismatch(a: &DTransformation, b: &DTransformation, diam: f32) -> f32 {
    let ((ax, ay), (bx, by)) = (a.translation(), b.translation());
    let mut dr = (a.rotation() - b.rotation()).rem_euclid(2.0 * PI);
    if dr > PI {
        dr = 2.0 * PI - dr;
    }
    (ax - bx).abs() + (ay - by).abs() + dr * diam
}

/// The same-type item whose pose is closest to the mirror image of `pk`.
pub fn twin_of(l: &Layout, pk: PItemKey, c: (f32, f32)) -> Option<PItemKey> {
    let pi = &l.placed_items()[pk];
    let want = mirror(pi.d_transf(), c);
    let (id, diam) = (pi.item().idx(), pi.shape().diameter());
    l.placed_items().iter()
        .filter(|(k, p)| *k != pk && p.item().idx() == id)
        .min_by(|a, b| mismatch(&a.1.d_transf(), &want, diam).partial_cmp(&mismatch(&b.1.d_transf(), &want, diam)).unwrap())
        .map(|(k, _)| k)
}

/// Pairs (primary, twin) covering the layout; the primary is the member with the smaller centroid x.
/// `exact`: the layout is (nearly) symmetric, pair by nearest mirror pose (greedy).  Otherwise (fresh constructive
/// start): per type, the left half by centroid x are the primaries.
pub fn pairs(l: &Layout, c: (f32, f32), exact: bool) -> Vec<(PItemKey, PItemKey)> {
    let cx = |k: PItemKey| l.placed_items()[k].shape().centroid().0;
    let mut by_type: std::collections::BTreeMap<usize, Vec<PItemKey>> = Default::default();
    for (k, p) in l.placed_items().iter() {
        by_type.entry(p.item().idx()).or_default().push(k);
    }
    let mut out = vec![];
    for (_, mut keys) in by_type {
        keys.sort_by(|a, b| cx(*a).partial_cmp(&cx(*b)).unwrap());
        if !exact {
            let h = keys.len() / 2;
            for i in 0..h {
                out.push((keys[i], keys[i + h]));
            }
            continue;
        }
        let diam = l.placed_items()[keys[0]].shape().diameter();
        let cand = (0..keys.len()).flat_map(|i| ((i + 1)..keys.len()).map(move |j| (i, j)))
            .map(|(i, j)| (mismatch(&mirror(l.placed_items()[keys[i]].d_transf(), c), &l.placed_items()[keys[j]].d_transf(), diam), i, j))
            .sorted_by(|a, b| a.0.partial_cmp(&b.0).unwrap())
            .collect_vec();
        let mut used = vec![false; keys.len()];
        for (_, i, j) in cand {
            if !used[i] && !used[j] {
                used[i] = true;
                used[j] = true;
                // keys are sorted by centroid x and i < j
                out.push((keys[i], keys[j]));
            }
        }
    }
    out
}

/// Largest pose mismatch between an item and the mirror image of its twin (0 for an exactly symmetric layout).
pub fn max_mismatch(l: &Layout) -> f32 {
    let c = centre(l);
    pairs(l, c, true).iter()
        .map(|(a, b)| mismatch(&mirror(l.placed_items()[*a].d_transf(), c), &l.placed_items()[*b].d_transf(), 1.0))
        .fold(0.0, f32::max)
}

/// Exact polygon/polygon collision test (edges cross, or one polygon contains the other).
pub fn polys_collide(a: &SPolygon, b: &SPolygon) -> bool {
    for ea in a.edge_iter() {
        for eb in b.edge_iter() {
            if ea.collides_with(&eb) {
                return true;
            }
        }
    }
    a.collides_with(&b.vertex(0)) || b.collides_with(&a.vertex(0))
}
