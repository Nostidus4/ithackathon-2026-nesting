//! V3-D22: per-type orientation restriction (strategy S3 of V3-D16).
//!
//! S3: every "large" type (qty * area >= 5 % of the kit area) may only take the 4 axis orientations
//! `v + 0/90/180/270` deg, where `v = 90 - a` turns the long axis `a` of its minimum-area bounding rectangle
//! onto the 1500 mm (y) direction. Small types stay free. Angles are rotations about the centroid, CCW, in the input
//! frame (the frame `to_sparrow_instance_rot` hands to sparrow).

use kas_core::model::{Instance, Shape, P2};

/// Share threshold of "large" (qty * area / kit area).
pub const LARGE_SHARE: f64 = 0.05;

fn hull(pts: &[P2]) -> Vec<P2> {
    let mut p: Vec<P2> = pts.to_vec();
    p.sort_by(|a, b| a.x.partial_cmp(&b.x).unwrap().then(a.y.partial_cmp(&b.y).unwrap()));
    p.dedup_by(|a, b| a.x == b.x && a.y == b.y);
    if p.len() < 3 {
        return p;
    }
    let cross = |o: P2, a: P2, b: P2| (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
    let mut h: Vec<P2> = vec![];
    for &q in &p {
        while h.len() >= 2 && cross(h[h.len() - 2], h[h.len() - 1], q) <= 0.0 {
            h.pop();
        }
        h.push(q);
    }
    let lo = h.len() + 1;
    for &q in p.iter().rev().skip(1) {
        while h.len() >= lo && cross(h[h.len() - 2], h[h.len() - 1], q) <= 0.0 {
            h.pop();
        }
        h.push(q);
    }
    h.pop();
    h
}

/// Direction (deg, [0,180)) of the long side of the minimum-area rotated bounding rectangle.
pub fn long_axis_deg(poly: &[P2]) -> f64 {
    let h = hull(poly);
    let n = h.len();
    if n < 3 {
        return 0.0;
    }
    let mut best: Option<(f64, f64)> = None; // (area, long-axis angle in rad)
    for i in 0..n {
        let (a, b) = (h[i], h[(i + 1) % n]);
        let (ex, ey) = (b.x - a.x, b.y - a.y);
        let l = ex.hypot(ey);
        if l < 1e-12 {
            continue;
        }
        let (ux, uy) = (ex / l, ey / l);
        let (mut u0, mut u1, mut v0, mut v1) = (f64::MAX, f64::MIN, f64::MAX, f64::MIN);
        for q in &h {
            let (pu, pv) = (q.x * ux + q.y * uy, -q.x * uy + q.y * ux);
            u0 = u0.min(pu);
            u1 = u1.max(pu);
            v0 = v0.min(pv);
            v1 = v1.max(pv);
        }
        let (wu, wv) = (u1 - u0, v1 - v0);
        let area = wu * wv;
        let ang = if wu >= wv { uy.atan2(ux) } else { (ux).atan2(-uy) }; // direction of the long side
        if best.is_none_or(|(ba, _)| area < ba - 1e-9) {
            best = Some((area, ang));
        }
    }
    best.map_or(0.0, |(_, a)| a.to_degrees().rem_euclid(180.0))
}

fn norm(x: f64) -> f32 {
    ((x.rem_euclid(360.0) * 1000.0).round() / 1000.0) as f32
}

/// S3 map indexed like `inst.pieces`: `Some(4 angles)` for large polygon types, `None` (free) otherwise.
pub fn s3_map(inst: &Instance) -> Vec<Option<Vec<f32>>> {
    let total: f64 = inst.pieces.iter().map(|t| t.quantity as f64 * t.area).sum();
    inst.pieces.iter().map(|t| match &t.shape {
        Shape::Poly(v) if total > 0.0 && t.quantity as f64 * t.area / total >= LARGE_SHARE => {
            let vv = 90.0 - long_axis_deg(v);
            let mut a: Vec<f32> = (0..4).map(|i| norm(vv + 90.0 * i as f64)).collect();
            a.sort_by(|x, y| x.partial_cmp(y).unwrap());
            a.dedup();
            Some(a)
        }
        _ => None,
    }).collect()
}

/// Widen a restricted map: every angle `a` becomes `a + d` for each offset `d` (degrees); free types stay `None`.
pub fn with_offsets(map: &[Option<Vec<f32>>], offsets: &[f64]) -> Vec<Option<Vec<f32>>> {
    map.iter().map(|m| m.as_ref().map(|a| {
        let mut v: Vec<f32> = a.iter().flat_map(|&x| offsets.iter().map(move |d| norm(x as f64 + d))).collect();
        v.sort_by(|x, y| x.partial_cmp(y).unwrap());
        v.dedup();
        v
    })).collect()
}

/// One schedule stage: (fraction of the job budget, rot_map; `None` = free rotation).
pub type Stage = (f64, Option<std::sync::Arc<Vec<Option<Vec<f32>>>>>);

/// Parse `"0.5:0,0.2:2,0.15:5,0.15:free"` (fraction:tolerance deg | free) into stages. Tolerance `t` widens every S3 angle
/// `a` to `a + {-t,-t/2,0,t/2,t}`, cumulatively over the stages so every stage contains the previous one.
/// Fractions are normalised. Returns `None` if the string has no valid stage.
pub fn build_stages(map: &[Option<Vec<f32>>], spec: &str) -> Option<Vec<Stage>> {
    let p: Vec<(f64, Option<f64>)> = spec.split(',').filter_map(|x| {
        let (f, t) = x.split_once(':')?;
        let t = if t.trim() == "free" { None } else { Some(t.trim().parse::<f64>().ok()?) };
        Some((f.trim().parse::<f64>().ok()?, t))
    }).collect();
    if p.is_empty() {
        return None;
    }
    let tot: f64 = p.iter().map(|s| s.0).sum();
    let mut offs = vec![0.0f64];
    Some(p.into_iter().map(|(f, t)| {
        let m = t.map(|t| {
            offs.extend([-t, -t / 2.0, t / 2.0, t]);
            std::sync::Arc::new(with_offsets(map, &offs))
        });
        (f / tot, m)
    }).collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rect(w: f64, h: f64, rot_deg: f64) -> Vec<P2> {
        let (c, s) = (rot_deg.to_radians().cos(), rot_deg.to_radians().sin());
        [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)].iter().map(|&(x, y)| P2::new(x * c - y * s, x * s + y * c)).collect()
    }

    #[test]
    fn offsets_widen() {
        let m = vec![Some(vec![10.0f32, 100.0]), None];
        let w = with_offsets(&m, &[-2.0, 0.0, 2.0]);
        assert_eq!(w[0].as_ref().unwrap().len(), 6);
        assert!(w[1].is_none());
    }

    #[test]
    fn long_axis_of_rectangles() {
        for (w, h, r, want) in [(400.0, 100.0, 0.0, 0.0), (100.0, 400.0, 0.0, 90.0), (400.0, 100.0, 30.0, 30.0), (400.0, 100.0, 120.0, 120.0), (100.0, 400.0, 30.0, 120.0)] {
            let a = long_axis_deg(&rect(w, h, r));
            assert!((a - want).abs() < 1e-6 || (a - want).abs() > 179.999999, "got {a} want {want}");
        }
    }
}
