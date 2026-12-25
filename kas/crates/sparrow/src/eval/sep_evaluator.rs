use crate::eval::collision_loss::CollisionLossEvaluator;
use crate::eval::sample_eval::{SampleEval, SampleEvaluator};
use crate::quantify::tracker::CollisionTracker;
use jagua_rs::collision_detection::hazards::collector::BasicHazardCollector;
use jagua_rs::collision_detection::hazards::filter::NoFilter;
use jagua_rs::collision_detection::hazards::{BasicHazardEntity, HazKey};
use jagua_rs::entities::{Item, Layout, PItemKey};
use jagua_rs::geometry::geo_traits::TransformableFrom;
use jagua_rs::geometry::primitives::SPolygon;
use jagua_rs::geometry::DTransformation;

pub struct SeparationEvaluator<'a> {
    layout: &'a Layout,
    item: &'a Item,
    collector: BasicHazardCollector,
    current_hazard: (HazKey, BasicHazardEntity),
    loss_evaluator: CollisionLossEvaluator<'a>,
    shape_buff: SPolygon,
    n_evals: usize,
    /// KAS V5: twin hazard (skipped by the traversal), symmetry centre, pair weight, buffer for the mirrored shape
    sym: Option<((HazKey, BasicHazardEntity), (f32, f32), f32, SPolygon)>,
}

impl<'a> SeparationEvaluator<'a> {
    pub fn new(
        layout: &'a Layout,
        item: &'a Item,
        current_pk: PItemKey,
        ct: &'a CollisionTracker,
    ) -> Self {
        let current_entity = BasicHazardEntity::from((current_pk, &layout.placed_items()[current_pk]));
        let current_haz_key = layout
            .cde()
            .haz_key(&current_entity)
            .expect("placed item should be registered in the CDE");
        let current_hazard = (current_haz_key, current_entity);

        Self {
            layout,
            item,
            collector: BasicHazardCollector::with_capacity(layout.placed_items().len() + 1),
            current_hazard,
            loss_evaluator: CollisionLossEvaluator::new(layout, ct, current_pk),
            shape_buff: item.shape_cd().as_ref().clone(),
            n_evals: 0,
            sym: None,
        }
    }

    /// KAS V5: evaluator for a symmetric move: the twin `twin_pk` will be placed at the mirror image of every sampled
    /// pose, so its current shape is ignored and the collision item / mirrored item is scored explicitly.  By symmetry
    /// the twin's collisions with the other items equal the item's own, so nothing else changes.
    pub fn new_sym(layout: &'a Layout, item: &'a Item, current_pk: PItemKey, ct: &'a CollisionTracker, twin_pk: PItemKey, centre: (f32, f32)) -> Self {
        let mut e = Self::new(layout, item, current_pk, ct);
        let twin_entity = BasicHazardEntity::from((twin_pk, &layout.placed_items()[twin_pk]));
        let twin_key = layout.cde().haz_key(&twin_entity).expect("placed item should be registered in the CDE");
        e.sym = Some(((twin_key, twin_entity), centre, ct.get_pair_weight(current_pk, twin_pk), item.shape_cd().as_ref().clone()));
        e
    }
}

impl<'a> SampleEvaluator for SeparationEvaluator<'a> {
    /// Evaluates a transformation. An upper bound can be provided to early terminate the process.
    /// Algorithm 7 from https://doi.org/10.48550/arXiv.2509.13329
    fn evaluate_sample(&mut self, dt: DTransformation, upper_bound: Option<SampleEval>) -> SampleEval {
        self.n_evals += 1;
        let cde = self.layout.cde();

        // Calculate an upper bound of quantification, above which samples are guaranteed to be rejected (because they are dominated by previous ones).
        let loss_bound = match upper_bound {
            Some(SampleEval::Collision { loss }) => loss,
            Some(SampleEval::Clear { .. }) => 0.0,
            _ => f32::INFINITY,
        };
        let shape = self
            .shape_buff
            .transform_from(self.item.shape_cd().as_ref(), &dt.compose());
        self.collector.clear();
        // Mark the moving item's existing hazard as already collected so traversal skips it.
        self.collector.insert(self.current_hazard.0, self.current_hazard.1);
        if let Some((twin, ..)) = &self.sym { self.collector.insert(twin.0, twin.1); } // KAS V5
        let n_ignored_hazards = self.collector.len();
        self.loss_evaluator.reload(loss_bound, shape);

        let mut should_stop = |hazard| self.loss_evaluator.add(hazard, shape);
        let stopped_during_surrogate_check = cde.collect_surrogate_collisions_until(
            shape,
            &NoFilter,
            &mut self.collector,
            &mut should_stop,
        );

        match stopped_during_surrogate_check {
            true => SampleEval::Invalid,
            false => {
                let stopped_during_precise_check = cde.collect_poly_collisions_until(
                    shape,
                    &NoFilter,
                    &mut self.collector,
                    &mut should_stop,
                );

                // KAS V5: item vs its own mirror image.  A shape meets its point reflection about c only if c lies in
                // its bounding box.  Weighted 1/2: the pair is counted once, every other collision twice (item + twin).
                let twin_loss = match self.sym.as_mut() {
                    None => 0.0,
                    Some((_, c, weight, buff)) => {
                        let bb = shape.bbox();
                        if c.0 < bb.x_min || c.0 > bb.x_max || c.1 < bb.y_min || c.1 > bb.y_max {
                            0.0
                        } else {
                            let tw = buff.transform_from(self.item.shape_cd().as_ref(), &crate::optimizer::sym::mirror(dt, *c).compose());
                            if crate::optimizer::sym::polys_collide(shape, tw) {
                                0.5 * *weight * crate::quantify::quantify_collision_poly_poly(shape, tw)
                            } else {
                                0.0
                            }
                        }
                    }
                };

                match stopped_during_precise_check {
                    true => SampleEval::Invalid,
                    false if twin_loss > 0.0 => SampleEval::Collision {
                        loss: self.loss_evaluator.loss() + twin_loss,
                    },
                    false if self.collector.len() == n_ignored_hazards => {
                        SampleEval::Clear { loss: 0.0 }
                    }
                    false => SampleEval::Collision {
                        loss: self.loss_evaluator.loss(),
                    },
                }
            }
        }
    }

    fn n_evals(&self) -> usize {
        self.n_evals
    }
}
