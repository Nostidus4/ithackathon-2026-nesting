//! f64 polygon utilities with the exact semantics of `src/nesting/validate.py`.

use crate::model::P2;

pub fn bbox(v: &[P2]) -> [f64; 4] {
    let mut b = [f64::INFINITY, f64::INFINITY, f64::NEG_INFINITY, f64::NEG_INFINITY];
    for p in v {
        b[0] = b[0].min(p.x);
        b[1] = b[1].min(p.y);
        b[2] = b[2].max(p.x);
        b[3] = b[3].max(p.y);
    }
    b
}

/// (area >= 0, area centroid).  Same as Python `poly_area_centroid` (degenerate -> vertex mean).
pub fn poly_area_centroid(v: &[P2]) -> (f64, P2) {
    let n = v.len();
    let (mut a2, mut sx, mut sy) = (0.0, 0.0, 0.0);
    for i in 0..n {
        let (p, q) = (v[i], v[(i + 1) % n]);
        let cr = p.x * q.y - q.x * p.y;
        a2 += cr;
        sx += (p.x + q.x) * cr;
        sy += (p.y + q.y) * cr;
    }
    if a2 == 0.0 {
        let m = n.max(1) as f64;
        let c = P2::new(v.iter().map(|p| p.x).sum::<f64>() / m, v.iter().map(|p| p.y).sum::<f64>() / m);
        return (0.0, c);
    }
    (a2.abs() * 0.5, P2::new(sx / (3.0 * a2), sy / (3.0 * a2)))
}

pub fn translate(v: &[P2], dx: f64, dy: f64) -> Vec<P2> {
    v.iter().map(|p| P2::new(p.x + dx, p.y + dy)).collect()
}

/// Rotate CCW by `theta` about `about`.
pub fn rotate_about(v: &[P2], theta: f64, about: P2) -> Vec<P2> {
    let (s, c) = theta.sin_cos();
    v.iter()
        .map(|p| {
            let (dx, dy) = (p.x - about.x, p.y - about.y);
            P2::new(c * dx - s * dy + about.x, s * dx + c * dy + about.y)
        })
        .collect()
}

/// Q = T + Rot(theta)(P - G)
pub fn place(v: &[P2], g: P2, theta: f64, t: P2) -> Vec<P2> {
    let (s, c) = theta.sin_cos();
    v.iter()
        .map(|p| {
            let (dx, dy) = (p.x - g.x, p.y - g.y);
            P2::new(c * dx - s * dy + t.x, s * dx + c * dy + t.y)
        })
        .collect()
}

#[inline]
fn orient(p: P2, q: P2, r: P2) -> f64 {
    (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x)
}

/// Strict proper crossing test (identical to Python `_cross_any` per edge pair).
#[inline]
pub fn segs_cross(a0: P2, a1: P2, b0: P2, b1: P2) -> bool {
    let d1 = orient(b0, b1, a0);
    let d2 = orient(b0, b1, a1);
    let d3 = orient(a0, a1, b0);
    let d4 = orient(a0, a1, b1);
    ((d1 > 0.0 && d2 < 0.0) || (d1 < 0.0 && d2 > 0.0)) && ((d3 > 0.0 && d4 < 0.0) || (d3 < 0.0 && d4 > 0.0))
}

/// Ray casting, same as Python `_pip`.
pub fn point_in_polygon(pt: P2, v: &[P2]) -> bool {
    let n = v.len();
    let mut inside = false;
    for i in 0..n {
        let (a, b) = (v[i], v[(i + 1) % n]);
        if (a.y > pt.y) != (b.y > pt.y) {
            let xi = (b.x - a.x) * (pt.y - a.y) / (b.y - a.y) + a.x;
            if pt.x < xi {
                inside = !inside;
            }
        }
    }
    inside
}

/// Squared distance point -> segment (same arithmetic as Python `_seg_dist2_points`).
#[inline]
pub fn pt_seg_d2(p: P2, a: P2, b: P2) -> f64 {
    let (dx, dy) = (b.x - a.x, b.y - a.y);
    let dd = dx * dx + dy * dy;
    let t = if dd == 0.0 {
        0.0
    } else {
        (((p.x - a.x) * dx + (p.y - a.y) * dy) / dd).clamp(0.0, 1.0)
    };
    let (px, py) = (a.x + t * dx, a.y + t * dy);
    let (ex, ey) = (p.x - px, p.y - py);
    ex * ex + ey * ey
}

#[inline]
fn bbox_overlap(a: &[f64; 4], b: &[f64; 4], slack: f64) -> bool {
    a[0] <= b[2] + slack && b[0] <= a[2] + slack && a[1] <= b[3] + slack && b[1] <= a[3] + slack
}

/// Euclidean distance between two axis-aligned boxes (0 if overlapping).
#[inline]
pub fn bbox_dist(a: &[f64; 4], b: &[f64; 4]) -> f64 {
    let dx = (a[0] - b[2]).max(b[0] - a[2]).max(0.0);
    let dy = (a[1] - b[3]).max(b[1] - a[3]).max(0.0);
    dx.hypot(dy)
}

#[inline]
fn pt_bbox_d2(p: P2, b: &[f64; 4]) -> f64 {
    let dx = (b[0] - p.x).max(p.x - b[2]).max(0.0);
    let dy = (b[1] - p.y).max(p.y - b[3]).max(0.0);
    dx * dx + dy * dy
}

/// Exact polygon distance with the Python semantics: 0 if edges properly cross, or one first
/// vertex lies inside the other polygon; otherwise min vertex-edge distance (both ways).
/// `cutoff`: if the true distance exceeds `cutoff` the function may return any value > cutoff
/// (used for pruning); pass `f64::INFINITY` for the exact value.
pub fn exact_polygon_distance(a: &[P2], b: &[P2], cutoff: f64) -> f64 {
    let (ba, bb) = (bbox(a), bbox(b));
    let (na, nb) = (a.len(), b.len());
    if bbox_overlap(&ba, &bb, 1e-9) {
        // crossing test restricted to edges touching the other's bbox (necessary condition)
        let ea: Vec<usize> = (0..na)
            .filter(|&i| {
                let (p, q) = (a[i], a[(i + 1) % na]);
                bbox_overlap(&[p.x.min(q.x), p.y.min(q.y), p.x.max(q.x), p.y.max(q.y)], &bb, 1e-9)
            })
            .collect();
        let eb: Vec<usize> = (0..nb)
            .filter(|&j| {
                let (p, q) = (b[j], b[(j + 1) % nb]);
                bbox_overlap(&[p.x.min(q.x), p.y.min(q.y), p.x.max(q.x), p.y.max(q.y)], &ba, 1e-9)
            })
            .collect();
        for &i in &ea {
            let (p0, p1) = (a[i], a[(i + 1) % na]);
            let eb_box = [p0.x.min(p1.x), p0.y.min(p1.y), p0.x.max(p1.x), p0.y.max(p1.y)];
            for &j in &eb {
                let (q0, q1) = (b[j], b[(j + 1) % nb]);
                if !bbox_overlap(&eb_box, &[q0.x.min(q1.x), q0.y.min(q1.y), q0.x.max(q1.x), q0.y.max(q1.y)], 1e-9) {
                    continue;
                }
                if segs_cross(p0, p1, q0, q1) {
                    return 0.0;
                }
            }
        }
        if point_in_polygon(a[0], b) || point_in_polygon(b[0], a) {
            return 0.0;
        }
    }
    let mut best = if cutoff.is_finite() { cutoff * cutoff * (1.0 + 1e-9) + 1e-18 } else { f64::INFINITY };
    let mut found = false;
    for (pts, other, obox) in [(a, b, &bb), (b, a, &ba)] {
        let no = other.len();
        for &p in pts {
            if pt_bbox_d2(p, obox) > best {
                continue;
            }
            for j in 0..no {
                let d2 = pt_seg_d2(p, other[j], other[(j + 1) % no]);
                if d2 < best {
                    best = d2;
                    found = true;
                }
            }
        }
    }
    if !found && cutoff.is_finite() {
        return f64::INFINITY;
    }
    best.sqrt()
}

/// Distance from a circle centre to a polygon region (0 if inside).
pub fn point_polygon_distance(c: P2, v: &[P2]) -> f64 {
    if point_in_polygon(c, v) {
        return 0.0;
    }
    let n = v.len();
    let mut d2 = f64::INFINITY;
    for i in 0..n {
        d2 = d2.min(pt_seg_d2(c, v[i], v[(i + 1) % n]));
    }
    d2.sqrt()
}

/// Edge-pair test of the demo checker's `ft` (float path, i.e. not all four endpoints integral).
pub fn ft_hit(t: P2, n: P2, e: P2, s: P2) -> bool {
    if t.x.max(n.x) < e.x.min(s.x) - 1e-5
        || e.x.max(s.x) < t.x.min(n.x) - 1e-5
        || t.y.max(n.y) < e.y.min(s.y) - 1e-5
        || e.y.max(s.y) < t.y.min(n.y) - 1e-5
    {
        return false;
    }
    let (r, c, o, f) = (n.x - t.x, n.y - t.y, s.x - e.x, s.y - e.y);
    let m = r * f - c * o;
    if m.abs() > 1e-12 {
        let g = ((e.x - t.x) * c - (e.y - t.y) * r) / m;
        let h = ((e.x - t.x) * f - (e.y - t.y) * o) / m;
        return (-1e-9..=1.0 + 1e-9).contains(&h) && (-1e-9..=1.0 + 1e-9).contains(&g);
    }
    // "collinear" branch X(): bbox containment only (this is the demo checker's false positive)
    let x = |p: P2, a: P2, b: P2, c2: P2, d: P2| -> bool {
        p.x >= a.x.min(b.x) - 1e-9
            && p.x <= a.x.max(b.x) + 1e-9
            && p.y >= a.y.min(b.y) - 1e-9
            && p.y <= a.y.max(b.y) + 1e-9
            && p.x >= c2.x.min(d.x) - 1e-9
            && p.x <= c2.x.max(d.x) + 1e-9
            && p.y >= c2.y.min(d.y) - 1e-9
            && p.y <= c2.y.max(d.y) + 1e-9
    };
    x(t, t, n, e, s) || x(n, t, n, e, s) || x(e, t, n, e, s) || x(s, t, n, e, s)
}

/// True iff some edge pair is in the checker's parallel ("|cross| <= 1e-12") branch AND `ft_hit`.
pub fn parallel_false_positive(a: &[P2], b: &[P2]) -> bool {
    let (na, nb) = (a.len(), b.len());
    for i in 0..na {
        let (t, n) = (a[i], a[(i + 1) % na]);
        for j in 0..nb {
            let (e, s) = (b[j], b[(j + 1) % nb]);
            let m = (n.x - t.x) * (s.y - e.y) - (n.y - t.y) * (s.x - e.x);
            if m.abs() <= 1e-12 && ft_hit(t, n, e, s) {
                return true;
            }
        }
    }
    false
}
