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

/// What a schedule stage allows.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Kind {
    /// S3 angle +{-t,-t/2,0,t/2,t} degrees (t = 0: pure S3), minus the types already released
    Tol(f64),
    /// all types free
    Free,
    /// selective release (E4): probe each still-restricted type (short compress with only that type free), then free the `m`
    /// types with the largest width gain and keep compressing; released types stay released in later stages
    Sel(usize),
}

/// One schedule stage: fraction of the job budget, what is allowed, and whether it is a full search (explore + compress,
/// from the previous best as warm start) or compress-only. Stage 1 is always a full search from scratch.
#[derive(Clone, Copy, Debug)]
pub struct StageSpec {
    pub frac: f64,
    pub kind: Kind,
    pub full: bool,
}

/// Parse `"0.5:0,0.2:2,0.15:5,0.15:free"`; each item `fraction:tol[:full]`, tol = degrees | `free` | `sel<m>`. Fractions are normalised.
pub fn parse_sched(spec: &str) -> Option<Vec<StageSpec>> {
    let mut v: Vec<StageSpec> = vec![];
    for x in spec.split(',') {
        let parts: Vec<&str> = x.trim().split(':').collect();
        if parts.len() < 2 {
            continue;
        }
        let frac = parts[0].trim().parse::<f64>().ok()?;
        let t = parts[1].trim();
        let kind = if t == "free" { Kind::Free } else if let Some(m) = t.strip_prefix("sel") { Kind::Sel(m.parse().ok()?) } else { Kind::Tol(t.parse().ok()?) };
        v.push(StageSpec { frac, kind, full: parts.get(2).is_some_and(|m| *m == "full") });
    }
    let tot: f64 = v.iter().map(|s| s.frac).sum();
    if v.is_empty() || tot <= 0.0 {
        return None;
    }
    for s in v.iter_mut() {
        s.frac /= tot;
    }
    Some(v)
}

/// Run a whole schedule as one block job of `budget` seconds. Later stages warm-start from the best layout so far; the result
/// is the narrowest layout over all stages (trace times are cumulative). `cb` receives every improving layout of the main stages.
pub fn run_schedule(inst: &Instance, base: &crate::run::BlockSpec, map: &[Option<Vec<f32>>], sched: &[StageSpec], budget: f64, explore_frac: f64,
                    stop: &std::sync::atomic::AtomicBool, deadline: Option<jagua_rs::Instant>, mut cb: Option<&mut dyn FnMut(&crate::BlockLayout)>)
                    -> anyhow::Result<crate::BlockResult> {
    use crate::run::{run_block, split_budget, BlockSpec};
    use std::sync::Arc;
    use std::time::Duration;
    let mut released: Vec<bool> = vec![false; map.len()];
    let mut offs = vec![0.0f64];
    let mut best: Option<crate::BlockResult> = None;
    let mut trace: Vec<(f32, f32)> = vec![];
    let mut off = 0.0f64;
    let cur_map = |kind: Kind, offs: &[f64], released: &[bool]| -> Option<Arc<Vec<Option<Vec<f32>>>>> {
        match kind {
            Kind::Free => None,
            _ => {
                let mut m = with_offsets(map, offs);
                for (i, r) in released.iter().enumerate() {
                    if *r {
                        m[i] = None;
                    }
                }
                Some(Arc::new(m))
            }
        }
    };
    for (si, st) in sched.iter().enumerate() {
        let b = budget * st.frac;
        if si > 0 && (b < 1.0 || stop.load(std::sync::atomic::Ordering::Relaxed)) {
            break;
        }
        let mut spec: BlockSpec = base.clone();
        let mut b_main = b;
        match st.kind {
            Kind::Tol(t) => {
                if t > 0.0 {
                    offs.extend([-t, -t / 2.0, t / 2.0, t]);
                }
            }
            Kind::Free => {}
            Kind::Sel(m) => {
                // probes: 30 % of the stage budget, split over the still-restricted types
                let cand: Vec<usize> = (0..map.len()).filter(|&i| map[i].is_some() && !released[i]).collect();
                let Some(b1) = best.as_ref().and_then(|r| r.best.clone()) else { continue };
                if cand.is_empty() {
                    continue;
                }
                let pb = (0.3 * b / cand.len() as f64).max(0.5);
                let mut gains: Vec<(f32, usize)> = vec![];
                for &i in &cand {
                    if stop.load(std::sync::atomic::Ordering::Relaxed) {
                        break;
                    }
                    let mut rel = released.clone();
                    rel[i] = true;
                    let mut sp = base.clone();
                    sp.rot_map = cur_map(Kind::Tol(0.0), &offs, &rel);
                    sp.explore = Duration::ZERO;
                    sp.compress = Duration::from_secs_f64(pb);
                    sp.warm = Some(Arc::new(b1.clone()));
                    sp.seed = base.seed + 7919 * (i as u64 + 1);
                    let w = run_block(inst, &sp, stop, deadline, None).ok().and_then(|r| r.best).map_or(b1.strip_width, |x| x.strip_width);
                    gains.push((b1.strip_width - w, i));
                }
                gains.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap());
                for &(g, i) in gains.iter().take(m) {
                    if g > 0.0 {
                        released[i] = true;
                    }
                }
                eprintln!("kas: orient sel: gains {:?} -> released {:?}", gains.iter().map(|g| (g.1, (g.0 * 10.0).round() / 10.0)).collect::<Vec<_>>(), released.iter().enumerate().filter(|x| *x.1).map(|x| x.0).collect::<Vec<_>>());
                b_main = b - pb * cand.len() as f64;
                if b_main < 1.0 {
                    continue;
                }
            }
        }
        spec.rot_map = cur_map(st.kind, &offs, &released);
        if si == 0 {
            let (e, c) = split_budget(b_main, explore_frac);
            spec.explore = e;
            spec.compress = c;
        } else {
            let (e, c) = if st.full { split_budget(b_main, explore_frac) } else { (Duration::ZERO, Duration::from_secs_f64(b_main)) };
            spec.explore = e;
            spec.compress = c;
            spec.warm = best.as_ref().and_then(|r| r.best.clone()).map(Arc::new);
            spec.seed = base.seed + 104729 * si as u64;
        }
        let r = run_block(inst, &spec, stop, deadline, cb.as_mut().map(|c| &mut **c as &mut dyn FnMut(&crate::BlockLayout)))?;
        trace.extend(r.trace.iter().map(|&(t, w)| (t + off as f32, w)));
        off += b;
        let better = match (&best, &r.best) {
            (None, _) => true,
            (Some(o), Some(n)) => o.best.as_ref().is_none_or(|ob| n.strip_width <= ob.strip_width),
            _ => false,
        };
        if better {
            best = Some(r);
        }
    }
    let mut r = best.ok_or_else(|| anyhow::anyhow!("empty schedule"))?;
    r.trace = trace;
    Ok(r)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rect(w: f64, h: f64, rot_deg: f64) -> Vec<P2> {
        let (c, s) = (rot_deg.to_radians().cos(), rot_deg.to_radians().sin());
        [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)].iter().map(|&(x, y)| P2::new(x * c - y * s, x * s + y * c)).collect()
    }

    #[test]
    fn parse_schedule() {
        let v = parse_sched("1:0,1:sel2,2:free:full").unwrap();
        assert_eq!(v.len(), 3);
        assert!((v[2].frac - 0.5).abs() < 1e-12 && v[2].full && v[2].kind == Kind::Free);
        assert_eq!(v[1].kind, Kind::Sel(2));
        assert!(parse_sched("junk").is_none());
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
