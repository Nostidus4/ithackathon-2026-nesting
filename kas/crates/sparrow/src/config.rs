use crate::optimizer::separator::SeparatorConfig;
use crate::sample::search::SampleConfig;
use jagua_rs::collision_detection::CDEConfig;
use jagua_rs::geometry::fail_fast::SPSurrogateConfig;
use jagua_rs::probs::spp::entities::SPSolution;
use rayon::ThreadPool;
use std::sync::Arc;
use std::sync::atomic::AtomicU32;
use std::time::Duration;

#[derive(Debug, Clone, Copy)]
pub struct SparrowConfig {
    pub rng_seed: Option<usize>,
    pub expl_cfg: ExplorationConfig,
    pub cmpr_cfg: CompressionConfig,
    /// Configuration for the collision detection engine.
    /// See [`CDEConfig`] for more details.
    pub cde_config: CDEConfig,
    /// Defines the polygon simplification tolerance: maximum allowable inflation of items when simplifying their shape.
    /// Disabled if `None`.
    /// See [`jagua_rs::io::import::Importer::new`] for more details.
    pub poly_simpl_tolerance: Option<f32>,
    /// Defines a maximum distance and area of a concavity to be considered "narrow" (which will be closed).
    /// Disabled if `None`.
    /// See [`jagua_rs::io::import::Importer::new`] for more details.
    pub narrow_concavity_cutoff_ratio: Option<(f32, f32)>,
}

#[derive(Debug, Clone, Copy)]
pub struct ExplorationConfig {
    pub shrink_step: f32,
    pub time_limit: Duration,
    pub max_conseq_failed_attempts: Option<usize>,
    pub solution_pool_distribution_stddev: f32,
    pub separator_config: SeparatorConfig,
    pub large_item_ch_area_cutoff_percentile: f32
}

#[derive(Debug, Clone, Copy)]
pub struct CompressionConfig {
    pub shrink_range: (f32, f32),
    pub time_limit: Duration,
    pub shrink_decay: ShrinkDecayStrategy,
    pub separator_config: SeparatorConfig,
}

#[derive(Debug, Clone, Copy)]
pub enum ShrinkDecayStrategy {
    /// The shrink ratio decays linearly with time
    TimeBased,
    /// The shrink ratio decays by a fixed ratio every time it fails to compress into a feasible solution
    FailureBased(f32),
}

pub const DEFAULT_SPARROW_CONFIG: SparrowConfig = SparrowConfig {
    rng_seed: None,
    expl_cfg: ExplorationConfig {
        shrink_step: 0.001,
        time_limit: Duration::from_secs(9 * 60),
        max_conseq_failed_attempts: None,
        solution_pool_distribution_stddev: 0.25,
        separator_config: SeparatorConfig {
            iter_no_imprv_limit: 200,
            strike_limit: 3,
            log_level: log::Level::Info,
            n_workers: 3,
            sample_config: SampleConfig {
                n_container_samples: 50,
                n_focussed_samples: 25,
                n_coord_descents: 3,
            },
        },
        large_item_ch_area_cutoff_percentile: 0.75
    },
    cmpr_cfg: CompressionConfig {
        shrink_range: (0.0005, 0.00001),
        time_limit: Duration::from_secs(60),
        shrink_decay: ShrinkDecayStrategy::TimeBased,
        separator_config: SeparatorConfig {
            iter_no_imprv_limit: 100,
            strike_limit: 5,
            log_level: log::Level::Debug,
            n_workers: 3,
            sample_config: SampleConfig {
                n_container_samples: 50,
                n_focussed_samples: 25,
                n_coord_descents: 3,
            },
        },
    },
    cde_config: CDEConfig {
        item_surrogate_config: SPSurrogateConfig {
            n_pole_limits: [(64, 0.0), (16, 0.8), (8, 0.9)],
            ff_pole_area_ratio: 0.5,
        },
    },
    poly_simpl_tolerance: Some(0.001),
    narrow_concavity_cutoff_ratio: Some((0.01, 0.01)),
};


/// KAS: P4 placeholder -- pinned-item spec for LNS (not implemented; always `None`).
#[derive(Debug, Clone, Copy, Default)]
pub struct PinSpec {}

/// KAS: P2 -- everything that parametrises one in-process block run (`optimizer::run_block`).
#[derive(Clone)]
pub struct BlockSpec {
    pub seed: u64,
    /// separator workers (1 => sequential, no rayon)
    pub n_workers: usize,
    pub explore: Duration,
    pub compress: Duration,
    /// warm start (e.g. a rot180 copy of an earlier block); `None` => LBF construction
    pub warm: Option<SPSolution>,
    /// stop as soon as a feasible solution with strip width <= target exists (f32 bits, may be updated live)
    pub target_width: Option<Arc<AtomicU32>>,
    /// reserved (P4 / LNS); must be `None` for now
    pub pins: Option<Arc<PinSpec>>,
    /// optional shared rayon pool (used if `n_workers > 1`); `None` => a private pool per stage like the original
    pub pool: Option<Arc<ThreadPool>>,
    /// KAS D8: the warm start may be infeasible (overlaps allowed): separate it first (widening the strip if needed)
    /// and only then run explore/compress. The time spent counts against `explore`.
    pub presep: bool,
}

impl BlockSpec {
    pub fn new(seed: u64, n_workers: usize, explore: Duration, compress: Duration) -> Self {
        Self { seed, n_workers, explore, compress, warm: None, target_width: None, pins: None, pool: None, presep: false }
    }

    /// The `SparrowConfig` equivalent to the CLI defaults + `-e/-c/--workers/-s` overrides.
    pub fn sparrow_config(&self) -> SparrowConfig {
        let mut c = DEFAULT_SPARROW_CONFIG;
        c.rng_seed = Some(self.seed as usize);
        c.expl_cfg.time_limit = self.explore;
        c.cmpr_cfg.time_limit = self.compress;
        c.expl_cfg.separator_config.n_workers = self.n_workers.max(1);
        c.cmpr_cfg.separator_config.n_workers = self.n_workers.max(1);
        c
    }
}
