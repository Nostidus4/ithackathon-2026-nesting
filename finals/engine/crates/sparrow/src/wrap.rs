//! F62: periodic (wrap-around) mode: the block repeats with a period P in x, so there is no left or right wall.
//!
//! The layout holds ONE block. Its pieces ("leaders") are kept with the left side of their bounding box in the window `[margin, margin + P)`
//! of a container that is wider than P by a fixed `slack`: P is always `container width - slack`, so the code that shrinks the strip shrinks P.
//! A collision query runs once for every shift kP that brings the shape near the leaders. That is the same as testing it against the leaders
//! and all their copies, for any k, also for pieces wider than P. Losses of a pair at different shifts add up.
use crate::sample::uniform_sampler::allowed_poses;
use anyhow::{bail, ensure};
use jagua_rs::collision_detection::hazards::filter::HazKeyFilter;
use jagua_rs::collision_detection::hazards::BasicHazardEntity;
use jagua_rs::entities::{Item, Layout};
use jagua_rs::geometry::geo_enums::RotationRange;
use jagua_rs::geometry::geo_traits::TransformableFrom;
use jagua_rs::geometry::primitives::{Rect, SPolygon};
use jagua_rs::geometry::DTransformation;
use jagua_rs::probs::spp::entities::{SPInstance, SPPlacement, SPProblem, SPSolution};
use std::ops::RangeInclusive;
use std::sync::Arc;

/// Slack at both ends of the window (mm), so that a piece on its border is not wrapped back and forth by rounding.
const EDGE: f32 = 0.5;

#[derive(Debug, Clone)]
pub struct Wrap {
    /// left end of the window (whole number)
    pub margin: f32,
    /// container width - period (whole number)
    pub slack: f32,
    /// smallest period allowed: no piece overlaps its own copies from here on, and the pieces' area fits
    pub min_period: f32,
    /// widest extent of every item over its allowed poses
    widths: Arc<[f32]>,
}

pub fn translated(dt: DTransformation, dx: f32) -> DTransformation {
    let (x, y) = dt.translation();
    DTransformation::new(dt.rotation(), (x + dx, y)).with_reflection(dt.reflected)
}

fn posed(item: &Item, dt: DTransformation) -> SPolygon {
    let mut s = item.shape_cd().as_ref().clone();
    s.transform_from(item.shape_cd().as_ref(), &dt.compose());
    s
}

impl Wrap {
    pub fn new(prob: &SPProblem) -> anyhow::Result<Self> {
        let c = prob.layout().container();
        ensure!(c.outer_cd().bbox() == c.outer_orig().bbox(), "periodic mode does not support a minimum item separation");
        let height = c.outer_cd().bbox().height();
        let mut widths = vec![];
        let (mut min_period, mut area) = (0.0f32, 0.0f64);
        for (item, qty) in &prob.instance().items {
            if item.allowed_orientations().rotations() == &RotationRange::Continuous { bail!("periodic mode needs discrete rotations"); }
            let mut w = 0.0f32;
            for (reflected, r) in allowed_poses(item) {
                let dt = DTransformation::new(r, (0.0, 0.0)).with_reflection(reflected);
                w = w.max(posed(item, dt).bbox().width());
                min_period = min_period.max(own_period(prob, item, dt)?);
            }
            widths.push(w);
            area += f64::from(item.shape_cd().area()) * *qty as f64;
        }
        let widest = widths.iter().copied().fold(0.0f32, f32::max).ceil();
        min_period = min_period.max((area / f64::from(height)) as f32);
        Ok(Self { margin: widest + 2.0, slack: 3.0 * widest + 4.0, min_period, widths: widths.into() })
    }

    pub fn period(&self, l: &Layout) -> f32 { l.container().outer_cd().bbox().x_max - self.slack }

    /// Number of periods that `b` lies off the window.
    fn turns(&self, b: Rect, p: f32) -> f32 {
        let x = b.x_min - self.margin;
        if x < -EDGE || x >= p + EDGE { (x / p).floor() } else { 0.0 }
    }

    /// The equivalent pose inside the window. `buf` must be a copy of the item's shape; it holds the shape at the returned pose.
    pub fn normalise(&self, dt: DTransformation, item: &Item, p: f32, buf: &mut SPolygon) -> DTransformation {
        let n = self.turns(buf.transform_from(item.shape_cd().as_ref(), &dt.compose()).bbox(), p);
        if n == 0.0 { return dt; }
        let dt = translated(dt, -n * p);
        buf.transform_from(item.shape_cd().as_ref(), &dt.compose());
        dt
    }

    pub fn normalised(&self, dt: DTransformation, item: &Item, l: &Layout) -> DTransformation {
        self.normalise(dt, item, self.period(l), &mut item.shape_cd().as_ref().clone())
    }

    /// Every k for which `b` moved by kP can touch something between `x_min` and `x_max`.
    pub fn shifts(b: Rect, p: f32, x_min: f32, x_max: f32) -> RangeInclusive<i32> {
        ((x_min - b.x_max) / p).ceil() as i32..=((x_max - b.x_min) / p).floor() as i32
    }

    /// x range of all leaders
    pub fn extent(l: &Layout) -> (f32, f32) {
        l.placed_items().values().map(|pi| pi.shape().bbox()).fold((f32::INFINITY, f32::NEG_INFINITY), |(a, b), r| (a.min(r.x_min), b.max(r.x_max)))
    }

    /// Container to sample poses of `item` from: the left side of its box falls uniformly in one period.
    pub fn sample_box(&self, l: &Layout, item: &Item) -> Rect {
        let b = l.container().outer_cd().bbox();
        Rect { x_min: self.margin, x_max: self.margin + self.period(l) + self.widths[item.idx()], ..b }
    }

    /// The layout of `sol` (period = its strip width, any x) as a problem in the wide container.
    pub fn problem(&self, sol: &SPSolution, instance: &SPInstance) -> anyhow::Result<SPProblem> {
        let mut prob = SPProblem::new(instance.clone())?;
        prob.change_strip_width(sol.strip_width().max(self.min_period) + self.slack)?;
        for pi in sol.layout_snapshot().placed_items().values() {
            let d_transf = self.normalised(translated(pi.d_transf(), self.margin), pi.item(), prob.layout());
            prob.place_item(SPPlacement { item_idx: pi.item().idx(), d_transf });
        }
        Ok(prob)
    }
}

/// Container width after changing the period (or, without `wrap`, the strip) by `factor`.
pub fn scaled(wrap: Option<&Wrap>, width: f32, factor: f32) -> f32 {
    match wrap {
        None => width * factor,
        Some(w) => (width - w.slack) * factor + w.slack,
    }
}

/// From this distance on, the item at this pose does not overlap a copy of itself moved along x.
fn own_period(prob: &SPProblem, item: &Item, dt: DTransformation) -> anyhow::Result<f32> {
    let b = posed(item, dt).bbox();
    let w = b.width();
    let mut p = SPProblem::new(prob.instance().clone())?;
    // the engine treats anything outside the (square) box around the container as a hit: make it larger than the piece on every side
    let h = p.layout().container().outer_cd().bbox().height();
    p.change_strip_width(3.0 * w + h + 4.0)?;
    let at = |d: f32| DTransformation::new(dt.rotation(), (1.0 - b.x_min + d, 0.5 * (h - b.y_min - b.y_max))).with_reflection(dt.reflected);
    p.place_item(SPPlacement { item_idx: item.idx(), d_transf: at(0.0) });
    let cde = p.layout().cde();
    let mut buf = item.shape_cd().as_ref().clone();
    let filter = HazKeyFilter::from_keys(cde.haz_key(&BasicHazardEntity::Exterior));
    let mut hit = |d: f32| cde.detect_poly_collision(buf.transform_from(item.shape_cd().as_ref(), &at(d).compose()), &filter);
    // Scan down from the full width. A thin overlap between two steps can be missed here; the tracker would still see it (`recompute_wrapped`).
    let step = (w / 1000.0).max(0.5);
    let (mut free, mut bad) = (w + 0.01, 0.0);
    while free > step {
        if hit(free - step) { bad = free - step; break; }
        free -= step;
    }
    for _ in 0..12 { let m = 0.5 * (free + bad); if hit(m) { bad = m } else { free = m } }
    Ok(free + 0.01)
}
