use jagua_rs::geometry::fail_fast::SPSurrogate;
use jagua_rs::geometry::geo_traits::DistanceTo;
use std::f32::consts::PI;

/// Calculates a proxy for the overlap area between two simple polygons (using poles).
/// Algorithm 3 from https://doi.org/10.48550/arXiv.2509.13329
#[inline(always)]
pub fn overlap_area_proxy(sp1: &SPSurrogate, sp2: &SPSurrogate, epsilon: f32) -> f32 {
    let mut total_overlap = 0.0;
    for p1 in &sp1.poles {
        for p2 in &sp2.poles {
            // Penetration depth between the two poles (circles)
            let pd = (p1.radius + p2.radius) - p1.center.distance_to(&p2.center);

            let pd_decay = match pd >= epsilon {
                true => pd,
                false => epsilon.powi(2) / (-pd + 2.0 * epsilon),
            };

            total_overlap += pd_decay * f32::min(p1.radius, p2.radius);
        }
    }
    total_overlap *= PI;
    debug_assert!(total_overlap.is_normal());
    
    total_overlap
}

/// F38: as `overlap_area_proxy`, but gives up with `None` as soon as the partial sum (before the factor PI) exceeds `max_unscaled`
/// (all terms are positive, so the sum only grows; same summation order, so bit-identical when it completes). With `prune > 0`
/// pole pairs whose gap exceeds `prune * epsilon` are skipped without the sqrt and the division (their term is below
/// eps / (prune + 2) * min radius).
#[inline(always)]
pub fn overlap_area_proxy_bounded(sp1: &SPSurrogate, sp2: &SPSurrogate, epsilon: f32, max_unscaled: f32, prune: f32) -> Option<f32> {
    let eps2 = epsilon.powi(2);
    let gap = prune * epsilon;
    let mut total_overlap = 0.0;
    for p1 in &sp1.poles {
        for p2 in &sp2.poles {
            if prune > 0.0 {
                let (dx, dy) = (p1.center.0 - p2.center.0, p1.center.1 - p2.center.1);
                let lim = p1.radius + p2.radius + gap;
                if dx * dx + dy * dy > lim * lim { continue; }
            }
            let pd = (p1.radius + p2.radius) - p1.center.distance_to(&p2.center);
            let pd_decay = match pd >= epsilon {
                true => pd,
                false => eps2 / (-pd + 2.0 * epsilon),
            };
            total_overlap += pd_decay * f32::min(p1.radius, p2.radius);
        }
        if total_overlap > max_unscaled { return None; }
    }
    Some(total_overlap * PI)
}
