//! Wall-clock policy: `hard` is the `--time` budget measured from the start of `main`.
use std::time::{Duration, Instant};

#[derive(Clone, Copy, Debug)]
pub struct Clock {
    pub start: Instant,
    pub hard: Duration,
    /// time kept free at the end for the last compose + finalize + write
    pub reserve: Duration,
}

impl Clock {
    pub fn new(start: Instant, hard_secs: f64) -> Clock {
        let hard = Duration::from_secs_f64(hard_secs.max(0.5));
        let reserve = Duration::from_secs_f64((hard_secs * 0.03).clamp(0.5, 3.0));
        Clock { start, hard, reserve }
    }
    pub fn elapsed(&self) -> f64 {
        self.start.elapsed().as_secs_f64()
    }
    /// Instant after which block jobs must stop.
    pub fn job_deadline(&self) -> Instant {
        self.start + self.hard.saturating_sub(self.reserve)
    }
    /// The watchdog fires shortly after the hard limit.
    pub fn watchdog_at(&self) -> Instant {
        self.start + self.hard + Duration::from_millis(1500)
    }
    pub fn remaining_to_jobs(&self) -> f64 {
        self.job_deadline().saturating_duration_since(Instant::now()).as_secs_f64()
    }
}
