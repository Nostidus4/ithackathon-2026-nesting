use crate::config::ExplorationConfig;
use crate::optimizer::separator::{Separator, SeparatorConfig};
use crate::sample::uniform_sampler::convert_sample_to_closest_feasible;
use crate::util::listener::{ReportType, SolutionListener};
use crate::util::terminator::Terminator;
use crate::FMT;
use float_cmp::approx_eq;
use itertools::Itertools;
use jagua_rs::collision_detection::hazards::collector::BasicHazardCollector;
use jagua_rs::collision_detection::hazards::BasicHazardEntity;
use jagua_rs::collision_detection::hazards::filter::NoFilter;
use jagua_rs::entities::{Layout, PItemKey};
use jagua_rs::geometry::geo_traits::CollidesWith;
use jagua_rs::probs::spp::entities::SPSolution;
use jagua_rs::Instant;
use log::{debug, info, warn};
use ordered_float::OrderedFloat;
use rand::prelude::{Distribution, IteratorRandom};
use rand_distr::Normal;
use std::cmp::Reverse;
use crate::consts::LBF_SAMPLE_CONFIG;
use crate::optimizer::lbf::LBFBuilder;
use rand::rngs::Xoshiro256PlusPlus;
use rand::{Rng, SeedableRng};

/// V3-D32 exploration kick (env `KAS_KICK=relax|swap3|kick|restart`; unset => behaviour unchanged).
#[derive(Clone, Copy, PartialEq, Debug)]
enum KickMode { Relax, Swap3, Kick, Restart }

#[derive(Clone, Copy)]
struct KickCfg { mode: KickMode, relax: f32, fails: usize, log: bool }

fn kick_cfg() -> Option<KickCfg> {
    let mode = match std::env::var("KAS_KICK").ok()?.as_str() {
        "relax" => KickMode::Relax, "swap3" => KickMode::Swap3, "kick" => KickMode::Kick, "restart" => KickMode::Restart,
        _ => return None,
    };
    let f = |k: &str| std::env::var(k).ok().and_then(|v| v.parse::<f32>().ok());
    Some(KickCfg {
        mode,
        relax: f("KAS_KICK_RELAX").unwrap_or(0.02),
        fails: f("KAS_KICK_FAILS").map(|v| v as usize).unwrap_or(4).max(1),
        log: std::env::var("KAS_KICK_LOG").map(|v| v == "1").unwrap_or(false),
    })
}

/// A kick in flight: logged once the strip is back at (or below) `target`, or as failed at the end of the phase.
struct KickState { t: f64, before: f32, relaxed: f32, target: f32 }

/// Algorithm 12 from https://doi.org/10.48550/arXiv.2509.13329
pub fn exploration_phase(sep: &mut Separator, sol_listener: &mut impl SolutionListener, term: &impl Terminator, config: &ExplorationConfig) -> Vec<SPSolution> {
    let start = Instant::now();
    let initial_eval_count = sep.total_evals;
    let width_lower_bound = super::strip_width_lower_bound(&sep.prob);
    let mut current_width = sep.prob.strip_width();
    let mut best_width = current_width;

    let mut feasible_sols = vec![sep.prob.save()];

    sol_listener.report(ReportType::ExplFeas, &feasible_sols[0]);
    info!("[EXPL] starting optimization with initial width: {:.3} ({:.3}%)",current_width,sep.prob.density() * 100.0);

    let mut infeas_sol_pool: Vec<(SPSolution, f32)> = vec![];
    let kcfg = kick_cfg();
    let mut kick: Option<KickState> = None;
    let mut n_kicks = 0usize;
    let mut n_regained = 0usize;
    let mut kick_log = |k: &KickState, after: f32, ok: bool| {
        if kcfg.is_some_and(|c| c.log) {
            eprintln!("[KICK] t={:.1}s before={:.3} relaxed={:.3} after={:.3} success={}", k.t, k.before, k.relaxed, after, ok);
        }
    };

    while !term.kill() {
        // Attempt to separate the current layout
        let local_best = sep.separate(term, sol_listener);
        let total_loss = local_best.1.get_total_loss();

        if total_loss == 0.0 {
            // If successfully separated
            if current_width < best_width {
                info!("[EXPL] feasible solution found! (width: {:.3}, dens: {:.3}%)",current_width,sep.prob.density() * 100.0);
                best_width = current_width;
                feasible_sols.push(local_best.0.clone());
                sol_listener.report(ReportType::ExplFeas, &local_best.0);
            }
            // V3-D32: a kick counts as regained only when separation SUCCEEDED at a width <= the pre-kick width
            // (checked before moving on to the next, untested width).
            if kick.as_ref().is_some_and(|k| current_width <= k.target) {
                let k = kick.take().unwrap();
                n_regained += 1;
                kick_log(&k, current_width, true);
            }
            // Shrink the strip width and clear the infeasible solution pool
            let next_width = current_width * (1.0 - config.shrink_step);
            if next_width < width_lower_bound || next_width >= current_width {
                info!("[EXPL] stopping at strip width lower bound: {:.3}", width_lower_bound);
                break;
            }
            info!("[EXPL] shrinking strip by {}%: {:.3} -> {:.3}", config.shrink_step * 100.0, current_width, next_width);
            if sep.change_strip_width(next_width, None).is_err() {
                break;
            }
            current_width = next_width;
            infeas_sol_pool.clear();

        } else {
            info!("[EXPL] unable to reach feasibility (width: {:.3}, dens: {:.3}%, min loss: {})", current_width, sep.prob.density() * 100.0, FMT().fmt2(total_loss));
            sol_listener.report(ReportType::ExplInfeas, &local_best.0);

            // Separation was not successful add it to the pool of infeasible solutions
            match infeas_sol_pool.binary_search_by(|(_, o)| o.partial_cmp(&total_loss).unwrap()) {
                Ok(idx) | Err(idx) => infeas_sol_pool.insert(idx, (local_best.0.clone(), total_loss)),
            }

            if infeas_sol_pool.len() >= config.max_conseq_failed_attempts.unwrap_or(usize::MAX) {
                info!("[EXPL] max consecutive failed attempts ({}), terminating", infeas_sol_pool.len());
                break;
            }

            // V3-D32: stall = `fails` consecutive failed separations at this width (pool is cleared on every success).
            // Relax/swap3/kick are not re-triggered while a previous relaxation is still being regained; restart is.
            let stalled = kcfg.is_some_and(|c| infeas_sol_pool.len() >= c.fails
                && (c.mode == KickMode::Restart || kick.is_none()));

            // Restore to a random solution from the pool, with better solutions having more chance to be selected
            let selected_sol = {
                // Sample a value in range [0.0, 1.0[ from a normal distribution
                let distribution = Normal::new(0.0, config.solution_pool_distribution_stddev).unwrap();
                let sample = distribution.sample(&mut sep.rng).abs().min(0.999);
                // Map it to an index in the infeasible solution pool (better solutions are at the start of the pool)
                let selected_idx = (sample * infeas_sol_pool.len() as f32) as usize;

                let (selected_sol, loss) = &infeas_sol_pool[selected_idx];
                info!("[EXPL] starting solution {}/{} selected from solution pool (l: {}) to disrupt", selected_idx, infeas_sol_pool.len(), FMT().fmt2(*loss));
                selected_sol
            };

            // Rollback to this solution and disrupt it.
            if stalled {
                let c = kcfg.unwrap();
                let selected_sol = selected_sol.clone();
                if let Some(old) = kick.take() { kick_log(&old, current_width, false); }
                n_kicks += 1;
                let before = current_width;
                let t = start.elapsed().as_secs_f64();
                if c.mode == KickMode::Restart {
                    let inst = sep.prob.instance().clone();
                    let rng = Xoshiro256PlusPlus::seed_from_u64(sep.rng.next_u64());
                    match LBFBuilder::new(inst, rng, LBF_SAMPLE_CONFIG).and_then(|b| b.construct()) {
                        Ok(b) => {
                            sep.reset_prob(b.prob);
                            current_width = sep.prob.strip_width();
                            kick = Some(KickState { t, before, relaxed: current_width, target: before });
                        }
                        Err(_) => { sep.rollback(&selected_sol, None); disrupt_solution(sep, config); }
                    }
                } else {
                    sep.rollback(&selected_sol, None);
                    if matches!(c.mode, KickMode::Swap3 | KickMode::Kick) { disrupt_pairs(sep, config, 3); } else { disrupt_solution(sep, config); }
                    if matches!(c.mode, KickMode::Relax | KickMode::Kick) {
                        let relaxed = current_width * (1.0 + c.relax);
                        if sep.resize_keep_items(relaxed).is_ok() {
                            current_width = relaxed;
                            kick = Some(KickState { t, before, relaxed, target: before });
                        }
                    }
                }
                infeas_sol_pool.clear();
            } else {
                sep.rollback(selected_sol, None);
                disrupt_solution(sep, config);
            }
        }
    }

    if let Some(k) = kick.take() { kick_log(&k, current_width, false); }
    if kcfg.is_some() {
        if kcfg.unwrap().log { eprintln!("[KICK] summary kicks={} regained={}", n_kicks, n_regained); }
        // leave the separator on the best feasible solution (it may be sitting in a relaxed/restarted state)
        let best = feasible_sols.last().unwrap().clone();
        if sep.prob.strip_width() != best.strip_width() && sep.resize_keep_items(best.strip_width()).is_ok() { }
        sep.rollback(&best, None);
    }
    let elapsed_seconds = start.elapsed().as_secs_f64();
    let total_evals = sep.total_evals - initial_eval_count;
    info!("[EXPL] finished, best feasible solution: width: {:.3} ({:.3}%), evals/s: {}, elapsed: {:.3}s",best_width,feasible_sols.last().unwrap().density() * 100.0, FMT().fmt2(total_evals as f64 / elapsed_seconds), elapsed_seconds);

    feasible_sols
}

fn disrupt_solution(sep: &mut Separator, config: &ExplorationConfig) {
    for _ in 0..crate::config::knobs().disrupt_n { disrupt_once(sep, config, &[]); }
}

/// V3-D32: `n` swaps of disjoint pairs in one go.
fn disrupt_pairs(sep: &mut Separator, config: &ExplorationConfig, n: usize) {
    let mut touched: Vec<PItemKey> = vec![];
    for _ in 0..n {
        if let Some((a, b)) = disrupt_once(sep, config, &touched) { touched.push(a); touched.push(b); }
    }
}

fn disrupt_once(sep: &mut Separator, config: &ExplorationConfig, touched: &[PItemKey]) -> Option<(PItemKey, PItemKey)> {
    if sep.prob.layout().placed_items().len() < 2 {
        warn!("[DSRP] cannot disrupt solution with less than 2 items");
        return None;
    }

    // The general idea is to disrupt a solution by swapping two 'large' items in the layout.
    // 'Large' items are those whose convex hull area falls within a certain top percentile
    // of the total convex hull area of all items in the layout.

    // Step 1: Define what constitutes a 'large' item.

    // Calculate the total convex hull area of all items, considering quantities.
    let total_convex_hull_area: f32 = sep
        .prob
        .instance()
        .items
        .iter()
        .map(|(item, quantity)| item.shape_cd().surrogate().convex_hull_area * (*quantity as f32))
        .sum();

    let cutoff_threshold_area = total_convex_hull_area * config.large_item_ch_area_cutoff_percentile;

    // Sort items by convex hull area in descending order.
    let sorted_items_by_ch_area = sep
        .prob
        .instance()
        .items
        .iter()
        .sorted_by_key(|(item, _)| Reverse(OrderedFloat(item.shape_cd().surrogate().convex_hull_area)))
        .peekable();

    let mut cumulative_ch_area = 0.0;
    let mut ch_area_cutoff = 0.0;

    // Iterate through items, accumulating their convex hull areas until the cumulative sum
    // exceeds the cutoff_threshold_area. The convex hull area of the item that causes
    // this excess becomes the ch_area_cutoff.
    for (item, quantity) in sorted_items_by_ch_area {
        let item_ch_area = item.shape_cd().surrogate().convex_hull_area;
        cumulative_ch_area += item_ch_area * (*quantity as f32);
        if cumulative_ch_area > cutoff_threshold_area {
            ch_area_cutoff = item_ch_area;
            debug!("[DSRP] cutoff ch area: {}, for item idx: {}, bbox: {:?}",ch_area_cutoff, item.idx(), item.shape_cd().bbox());
            break;
        }
    }

    // Step 2: Select two 'large' items and 'swap' them.

    let large_items = sep.prob.layout().placed_items().iter()
        .filter(|(pk, pi)| pi.shape().surrogate().convex_hull_area >= ch_area_cutoff && !touched.contains(pk));

    //Choose a first item with a large enough convex hull
    let Some((pk1, pi1)) = large_items.clone().choose(&mut sep.rng) else {
        warn!("[DSRP] no untouched large item left for a further disjoint swap");
        return None;
    };

    //Choose a second item with a large enough convex hull and different enough from the first.
    //If no such item is found, choose a random one.
    let sim_choice = if crate::config::knobs().swap_sim {
        // V3-D17 M5: swap with a different-type item of similar size (any item)
        let d1 = pi1.shape().diameter();
        sep.prob.layout().placed_items().iter()
            .filter(|(pk, pi)| *pk != pk1 && !touched.contains(pk) && pi.item().idx() != pi1.item().idx()
                && pi.shape().diameter() > 0.7 * d1 && pi.shape().diameter() < 1.43 * d1)
            .choose(&mut sep.rng)
    } else { None };
    let (pk2, pi2) = sim_choice.or_else(|| large_items.clone()
        .filter(|(_, pi)|
            // Ensure the second item is different from the first
            !approx_eq!(f32, pi.shape().area(),pi1.shape().area(), epsilon = pi1.shape().area() * 0.01) &&
                !approx_eq!(f32, pi.shape().diameter(), pi1.shape().diameter(), epsilon = pi1.shape().diameter() * 0.01)
        )
        .choose(&mut sep.rng))
        .or_else(|| {
            sep.prob.layout().placed_items().iter()
                .filter(|(pk, _)| *pk != pk1 && !touched.contains(pk)) // Ensure the second item is not the same as the first
                .choose(&mut sep.rng)
        }) // As a fallback, choose any item
        .expect("[EXPL] failed to choose second item for disruption");

    // Step 3: Swap the two items' positions in the layout.

    let dt1_old = pi1.d_transf();
    let dt2_old = pi2.d_transf();

    // Make sure the swaps do not violate feasibility (rotation).
    let dt1_new = convert_sample_to_closest_feasible(dt2_old, pi1.item());
    let dt2_new = convert_sample_to_closest_feasible(dt1_old, pi2.item());

    info!("[EXPL] disrupting by swapping two large items (id: {} <-> {})", pi1.item().idx(), pi2.item().idx());

    let pk1 = sep.move_item(pk1, dt1_new);
    let pk2 = sep.move_item(pk2, dt2_new);


    // Step 4: Move all items that are practically contained by one of the swapped items to the "empty space" created by the moved item.
    //         This is particularly important when huge items are swapped with smaller items. 
    //         The huge item will create a large empty space and many of the items which previously 
    //         surrounded the smaller one will be contained by the huge one.
    {
        // transformation to convert the contained items' position (relative to the old and new positions of the swapped items)
        let converting_transformation = dt1_new.compose().inverse()
            .transform(&dt1_old.compose());

        for c1_pk in practically_contained_items(sep.prob.layout(), pk1).into_iter().filter(|c1_pk| *c1_pk != pk2) {
            let c1_pi = &sep.prob.layout().placed_items()[c1_pk];

            let new_dt = c1_pi.d_transf()
                .compose()
                .transform(&converting_transformation)
                .decompose();

            //Ensure the sure the new position is feasible
            let new_feasible_dt = convert_sample_to_closest_feasible(new_dt, c1_pi.item());
            sep.move_item(c1_pk, new_feasible_dt);
        }
    }

    // Do the same for the second item, but using the second transformation
    {
        let converting_transformation = dt2_new.compose().inverse()
            .transform(&dt2_old.compose());

        for c2_pk in practically_contained_items(sep.prob.layout(), pk2).into_iter().filter(|c2_pk| *c2_pk != pk1) {
            let c2_pi = &sep.prob.layout().placed_items()[c2_pk];
            let new_dt = c2_pi.d_transf()
                .compose()
                .transform(&converting_transformation)
                .decompose();

            //make sure the new position is feasible
            let new_feasible_dt = convert_sample_to_closest_feasible(new_dt, c2_pi.item());
            sep.move_item(c2_pk, new_feasible_dt);
        }
    }
    Some((pk1, pk2))
}

/// Collects all items which point of inaccessibility (POI) is contained by pk_c's shape.
fn practically_contained_items(layout: &Layout, pk_c: PItemKey) -> Vec<PItemKey> {
    let pi_c = &layout.placed_items()[pk_c];
    // Detect all collisions with the item pk_c's shape.
    let mut collector = BasicHazardCollector::new();
    layout.cde().collect_poly_collisions(pi_c.shape(), &NoFilter, &mut collector);

    // Filter out the items that have their POI contained by pk_c's shape.
    collector.iter()
        .filter_map(|(_,he)| {
            match he {
                BasicHazardEntity::PlacedItem { pk, .. } => Some(*pk),
                _ => None
            }
        })
        .filter(|pk| *pk != pk_c) // Ensure we don't include the item itself
        .filter(|pk| {
            // Check if the POI of the item is contained by pk_c's shape
            let poi = layout.placed_items()[*pk].shape().poi();
            pi_c.shape().collides_with(&poi.center)
        })
        .collect_vec()
}
