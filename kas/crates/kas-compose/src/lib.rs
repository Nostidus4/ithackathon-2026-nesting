//! M7 compose: rigid slide of blocks, pairwise-offset DP over a block library, assembly.
//! Port of `experiments/h3/h3.py` (`pair_offset`, `compose`, `assemble`), `h3lib.slide_left`,
//! and `experiments/h3f/lib.py` (`offsets`, `min_extent`, rot180 library entries).

use kas_blocks::convert::{rot180, Block};
use kas_core::geom::{bbox, bbox_dist, exact_polygon_distance};
use kas_core::model::{materialise_proxy as materialise, Instance, Layout, Placement, P2};
use std::collections::HashMap;

pub mod compact;
pub mod lp;
pub mod slp;

pub const GAP: f64 = 1.0;
/// target distance of the slide (h3lib `slide_left` default `GAP + 0.003`)
pub const TARGET: f64 = GAP + 0.003;
pub const STEP: f64 = 3.0;

/// A set of placed polygons with cached bboxes (x offset 0 = the block's own coordinates).
#[derive(Clone, Debug, Default)]
pub struct PolyGroup {
    pub polys: Vec<Vec<P2>>,
    pub bbs: Vec<[f64; 4]>,
    pub bb: [f64; 4],
}

impl PolyGroup {
    pub fn from_layout(inst: &Instance, lay: &Layout, dx: f64) -> PolyGroup {
        let mut g = PolyGroup::default();
        for p in &lay.placements {
            let v: Vec<P2> = materialise(inst, p).into_iter().map(|q| P2 { x: q.x + dx, y: q.y }).collect();
            g.push(v);
        }
        g
    }
    pub fn push(&mut self, v: Vec<P2>) {
        let b = bbox(&v);
        if self.polys.is_empty() {
            self.bb = b;
        } else {
            self.bb = [self.bb[0].min(b[0]), self.bb[1].min(b[1]), self.bb[2].max(b[2]), self.bb[3].max(b[3])];
        }
        self.bbs.push(b);
        self.polys.push(v);
    }
    pub fn extend_shifted(&mut self, other: &PolyGroup, dx: f64) {
        for v in &other.polys {
            self.push(v.iter().map(|q| P2 { x: q.x + dx, y: q.y }).collect());
        }
    }
}

/// True if some pair (fixed, mov shifted by `dx`) is closer than `target`.
fn too_close(fixed: &PolyGroup, mov: &PolyGroup, dx: f64, target: f64, buf: &mut Vec<P2>) -> bool {
    if fixed.polys.is_empty() || mov.polys.is_empty() {
        return false;
    }
    let mb = [mov.bb[0] + dx, mov.bb[1], mov.bb[2] + dx, mov.bb[3]];
    if bbox_dist(&mb, &fixed.bb) >= target {
        return false;
    }
    for (i, mv) in mov.polys.iter().enumerate() {
        let b = [mov.bbs[i][0] + dx, mov.bbs[i][1], mov.bbs[i][2] + dx, mov.bbs[i][3]];
        if b[2] < fixed.bb[0] - target || b[0] > fixed.bb[2] + target {
            continue;
        }
        let mut shifted = false;
        for (j, fv) in fixed.polys.iter().enumerate() {
            let fb = &fixed.bbs[j];
            if b[0] > fb[2] + target || b[2] < fb[0] - target || b[1] > fb[3] + target || b[3] < fb[1] - target {
                continue;
            }
            if bbox_dist(&b, fb) >= target {
                continue;
            }
            if !shifted {
                buf.clear();
                buf.extend(mv.iter().map(|q| P2 { x: q.x + dx, y: q.y }));
                shifted = true;
            }
            if exact_polygon_distance(fv, buf, target) < target {
                return true;
            }
        }
    }
    false
}

/// `h3lib.slide_left`: slide `mov` (a rigid group at x offset 0) left from `start_dx` in steps of `step`
/// until the first dx with dist < target, then 14 bisections; returns the smallest feasible dx.
pub fn slide_left(fixed: &PolyGroup, mov: &PolyGroup, start_dx: f64, step: f64, target: f64, floor: f64) -> f64 {
    let mut buf = Vec::new();
    let mut ok = start_dx;
    let mut dx = start_dx - step;
    let mut bad = None;
    while dx > floor {
        if too_close(fixed, mov, dx, target, &mut buf) {
            bad = Some(dx);
            break;
        }
        ok = dx;
        dx -= step;
    }
    let Some(bad) = bad else { return ok };
    let (mut lo, mut hi) = (bad, ok);
    for _ in 0..14 {
        let mid = 0.5 * (lo + hi);
        if !too_close(fixed, mov, mid, target, &mut buf) {
            hi = mid;
        } else {
            lo = mid;
        }
    }
    hi
}

/// `h3.pair_offset`: minimal dx of B's origin relative to A's origin (both normalised, x0 = 0).
pub fn pair_offset(a: &PolyGroup, b: &PolyGroup) -> f64 {
    let (a0, a1) = (a.bb[0], a.bb[2]);
    let (b0, b1) = (b.bb[0], b.bb[2]);
    slide_left(a, b, a1 + GAP + 0.01 - b0, STEP, TARGET, a0 - (b1 - b0))
}

#[derive(Clone, Debug)]
pub struct Entry {
    pub name: String,
    pub block: Block,
    pub group: PolyGroup,
}

impl Entry {
    pub fn new(inst: &Instance, name: impl Into<String>, block: Block) -> Entry {
        let group = PolyGroup::from_layout(inst, &block.lay, 0.0);
        Entry { name: name.into(), block, group }
    }
}

/// Block library with a pair-offset cache.  Entries are immutable once added; replace by adding a new one.
#[derive(Default)]
pub struct Lib {
    pub entries: Vec<Entry>,
    offs: HashMap<(usize, usize), f64>,
}

#[derive(Clone, Debug)]
pub struct Plan {
    /// total kits
    pub n: u32,
    /// entry indices
    pub seq: Vec<usize>,
    /// DP estimate of the used length (x of last origin + its width)
    pub length: f64,
}

impl Lib {
    pub fn new() -> Lib {
        Lib::default()
    }
    pub fn add(&mut self, e: Entry) -> usize {
        self.entries.push(e);
        self.entries.len() - 1
    }
    /// Add `b` and its rot180 variant (names `name`, `nameR`).
    pub fn add_with_rot(&mut self, inst: &Instance, name: &str, b: Block, with_rot: bool) {
        if with_rot {
            let r = rot180(inst, &b);
            self.add(Entry::new(inst, name, b));
            self.add(Entry::new(inst, format!("{name}R"), r));
        } else {
            self.add(Entry::new(inst, name, b));
        }
    }
    pub fn offset(&mut self, a: usize, b: usize) -> f64 {
        if let Some(&v) = self.offs.get(&(a, b)) {
            return v;
        }
        let v = pair_offset(&self.entries[a].group, &self.entries[b].group);
        self.offs.insert((a, b), v);
        v
    }
    pub fn ignore_entries_cache(&mut self) {
        self.offs.clear();
    }

    /// DP (h3f `min_extent`): for each kit count K <= kmax the minimal extent sequence.
    /// Returns plans indexed by K (None if unreachable).  Parent pointers instead of cloned sequences
    /// (O(kmax * ne^2) time and memory), same tie-breaking as the original.
    pub fn min_extent(&mut self, kmax: u32) -> Vec<Option<Plan>> {
        self.min_extent_masked(kmax, &[])
    }

    /// `min_extent` with some library entries excluded (`excl[i]` = entry i may not be used; shorter slice = no more
    /// exclusions).  An empty mask is exactly `min_extent`.
    pub fn min_extent_masked(&mut self, kmax: u32, excl: &[bool]) -> Vec<Option<Plan>> {
        let ne = self.entries.len();
        let ex = |i: usize| excl.get(i).copied().unwrap_or(false);
        // best[K][last] = (x of last origin, parent (K', last') or none for a sequence start)
        type Cell = Option<(f64, Option<(usize, usize)>)>;
        let mut best: Vec<Vec<Cell>> = vec![vec![None; ne]; kmax as usize + 1];
        for a in 0..ne {
            if ex(a) {
                continue;
            }
            let k = self.entries[a].block.k as usize;
            if k <= kmax as usize {
                best[k][a] = Some((0.0, None));
            }
        }
        for kk in 1..=kmax as usize {
            for last in 0..ne {
                let Some((x, _)) = best[kk][last] else { continue };
                for b in 0..ne {
                    if ex(b) {
                        continue;
                    }
                    let k2 = kk + self.entries[b].block.k as usize;
                    if k2 > kmax as usize {
                        continue;
                    }
                    let nx = x + self.offset(last, b);
                    let better = match &best[k2][b] {
                        None => true,
                        Some((bx, _)) => nx < *bx,
                    };
                    if better {
                        best[k2][b] = Some((nx, Some((kk, last))));
                    }
                }
            }
        }
        let mut res: Vec<Option<Plan>> = vec![None; kmax as usize + 1];
        for k in 1..=kmax as usize {
            let mut pick: Option<(usize, f64)> = None;
            for last in 0..ne {
                if let Some((x, _)) = &best[k][last] {
                    let e = x + self.entries[last].block.width;
                    if pick.is_none_or(|(_, pe)| e < pe) {
                        pick = Some((last, e));
                    }
                }
            }
            if let Some((last, e)) = pick {
                let mut seq = vec![last];
                let (mut ck, mut cl) = (k, last);
                while let Some((_, Some((pk, pl)))) = best[ck][cl] {
                    seq.push(pl);
                    ck = pk;
                    cl = pl;
                }
                seq.reverse();
                res[k] = Some(Plan { n: k as u32, seq, length: e });
            }
        }
        res
    }

    /// V3-D21: up to `k` distinct plans (by block composition = sorted entry multiset) for exactly `want` kits whose DP
    /// length is at most `max_len`, ordered by length.  Lawler-style partition: after taking a plan, every entry of it
    /// is excluded in turn and the DP is re-run.  The first plan is the plain `min_extent` plan.
    pub fn k_best_plans(&mut self, want: u32, k: usize, max_len: f64) -> Vec<Plan> {
        let mut out: Vec<Plan> = vec![];
        let mut seen: std::collections::HashSet<Vec<usize>> = Default::default();
        let mut frontier: Vec<(Plan, Vec<bool>)> = vec![];
        if let Some(p) = self.min_extent_masked(want, &[]).get(want as usize).cloned().flatten() {
            if p.length <= max_len {
                frontier.push((p, vec![]));
            }
        }
        let mut pops = 0;
        while out.len() < k && pops < 6 * k + 6 {
            let Some(ix) = (0..frontier.len()).min_by(|&a, &b| frontier[a].0.length.total_cmp(&frontier[b].0.length)) else { break };
            let (p, mask) = frontier.swap_remove(ix);
            pops += 1;
            let mut key = p.seq.clone();
            key.sort_unstable();
            if seen.insert(key.clone()) {
                out.push(p.clone());
            }
            key.dedup();
            for e in key {
                let mut m = mask.clone();
                if m.len() <= e {
                    m.resize(self.entries.len(), false);
                }
                m[e] = true;
                if let Some(q) = self.min_extent_masked(want, &m).get(want as usize).cloned().flatten() {
                    if q.length <= max_len {
                        frontier.push((q, m));
                    }
                }
            }
        }
        out
    }

    /// `h3.compose` / h3f: maximal K with DP extent <= l.  Plans for K = best, next lower, ... are
    /// available through `min_extent`; this returns the best one.
    pub fn dp_compose(&mut self, inst: &Instance, l: f64) -> Option<Plan> {
        let kmax = inst.ub + 2;
        let r = self.min_extent(kmax);
        (1..=kmax as usize).rev().find_map(|k| r[k].as_ref().filter(|p| p.length <= l).cloned())
    }

    /// DP extent of the cheapest sequence with exactly `n_plus` kits minus `l` (for tail / scheduler).
    pub fn excess_for(&mut self, inst: &Instance, n_plus: u32, l: f64) -> Option<f64> {
        let r = self.min_extent((inst.ub + 2).max(n_plus));
        r.get(n_plus as usize).and_then(|p| p.as_ref()).map(|p| p.length - l)
    }

    /// `h3.assemble`: place the blocks in sequence, each slid left against the union of everything placed.
    pub fn assemble(&self, seq: &[usize]) -> Layout {
        self.assemble_until(seq, None).unwrap_or_default()
    }

    /// Same, but gives up (None) once `deadline` has passed.  For long sequences (> `PRUNE_AT` placed polygons)
    /// the slide only sees the polygons near the right end (the mover stops at the first contact long before
    /// it could reach older blocks); small instances are not affected.
    pub fn assemble_until(&self, seq: &[usize], deadline: Option<std::time::Instant>) -> Option<Layout> {
        const PRUNE_AT: usize = 600;
        let mut out = Layout::default();
        let mut placed = PolyGroup::default();
        let mut kit = 0u32;
        let wmax = self.entries.iter().map(|e| e.block.width).fold(0.0, f64::max);
        for &i in seq {
            if deadline.is_some_and(|d| std::time::Instant::now() >= d) {
                return None;
            }
            let e = &self.entries[i];
            let w = e.block.width;
            let dx = if placed.polys.is_empty() {
                0.0
            } else if placed.polys.len() <= PRUNE_AT {
                slide_left(&placed, &e.group, placed.bb[2] + GAP + 0.01, STEP, TARGET, placed.bb[0] - w)
            } else {
                let cut = placed.bb[2] - 3.0 * wmax - 10.0;
                let mut near = PolyGroup::default();
                for (v, b) in placed.polys.iter().zip(&placed.bbs) {
                    if b[2] >= cut {
                        near.push(v.clone());
                    }
                }
                slide_left(&near, &e.group, placed.bb[2] + GAP + 0.01, STEP, TARGET, near.bb[0] - w)
            };
            for p in &e.block.lay.placements {
                out.placements.push(Placement { set_id: p.set_id + kit, tx: p.tx + dx, ..*p });
            }
            kit += e.block.k as u32;
            placed.extend_shifted(&e.group, dx);
        }
        Some(out)
    }
}

/// x-extent of a layout.
pub fn layout_xrange(inst: &Instance, lay: &Layout) -> (f64, f64) {
    kas_blocks::convert::x_range(inst, lay)
}

/// DP then assemble; if the really assembled extent exceeds `l` fall back to smaller K (up to `tries`).
/// Returns (layout, n, seq).
pub fn compose_best(lib: &mut Lib, inst: &Instance, l: f64, tries: usize) -> Option<(Layout, u32, Vec<usize>)> {
    compose_best_until(lib, inst, l, tries, None)
}

/// `compose_best` with a wall-clock deadline for the assembly (None = give up when it passes).
pub fn compose_best_until(lib: &mut Lib, inst: &Instance, l: f64, tries: usize, deadline: Option<std::time::Instant>) -> Option<(Layout, u32, Vec<usize>)> {
    let kmax = inst.ub + 2;
    let r = lib.min_extent(kmax);
    let mut cnt = 0;
    for k in (1..=kmax as usize).rev() {
        let Some(p) = r[k].as_ref().filter(|p| p.length <= l) else { continue };
        let lay = lib.assemble_until(&p.seq, deadline)?;
        let (lo, hi) = layout_xrange(inst, &lay);
        if hi <= l && lo >= -1e-6 {
            return Some((lay, p.n, p.seq.clone()));
        }
        cnt += 1;
        if cnt >= tries {
            break;
        }
    }
    None
}

/// V3-D15 (`--final-compact`): parameters of the squeeze step.
#[derive(Clone, Debug)]
pub struct SqueezeParams {
    /// plans for more kits whose DP length exceeds `l` by at most this (mm) are assembled and compacted
    pub slack: f64,
    /// maximum number of plans tried per call
    pub tries: usize,
    pub compact: compact::CompactParams,
    pub allow_rot: bool,
    /// time cap (seconds) of one compaction
    pub budget: f64,
    pub method: SqueezeMethod,
}

/// Which compaction `compose_squeeze_until` applies.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SqueezeMethod {
    /// greedy per-piece moves (`compact::compact`, full move set)
    Greedy,
    /// iterated LP (`lp::lp_compact`)
    Lp,
    /// LP, then greedy moves if still too long
    LpGreedy,
    /// sequential LP, translation only
    Slp,
    /// sequential LP with rotation
    SlpRot,
    /// V3-D21: LP, then rotation SLP from the LP result in the remaining time
    LpSlpRot,
}

impl std::str::FromStr for SqueezeMethod {
    type Err = String;
    fn from_str(s: &str) -> Result<Self, String> {
        match s {
            "greedy" => Ok(Self::Greedy),
            "lp" => Ok(Self::Lp),
            "lp+greedy" => Ok(Self::LpGreedy),
            "slp" => Ok(Self::Slp),
            "slp-rot" => Ok(Self::SlpRot),
            "lp+slp-rot" => Ok(Self::LpSlpRot),
            o => Err(format!("unknown compact method {o} (greedy | lp | lp+greedy)")),
        }
    }
}

impl SqueezeParams {
    pub fn new(slack: f64, budget: f64, allow_rot: bool, method: SqueezeMethod) -> SqueezeParams {
        SqueezeParams { slack, tries: 2, compact: compact::CompactParams::full(), allow_rot, budget, method }
    }
}

#[derive(Clone, Debug, Default)]
pub struct SqueezeInfo {
    pub n: u32,
    /// real assembled extent minus `l` before / after compaction (mm)
    pub excess_before: f64,
    pub excess_after: f64,
    pub stats: compact::CompactStats,
}

/// Policy state of the squeeze step across calls (no repeated or hopeless compactions, time cap).
#[derive(Clone, Debug)]
pub struct SqueezeMemo {
    /// fingerprint of every compacted plan -> whether that attempt hit its time limit
    pub seen: HashMap<u64, bool>,
    /// largest observed gain (mm) per plan size n
    pub max_gain: HashMap<u32, f64>,
    /// total compaction seconds used so far
    pub secs_used: f64,
    /// cap on `secs_used` (seconds); ignored when `force`
    pub cap_secs: f64,
    /// final attempt: ignore the cap and the hopeless rule, try only the best n+1 plan
    pub force: bool,
    pub calls: u32,
    pub skipped_memo: u32,
    pub skipped_hopeless: u32,
    pub skipped_cap: u32,
}

/// Gain (mm) assumed for an attempt that hit its time limit (its observed gain underestimates what it could do).
pub const PRIOR_GAIN: f64 = 60.0;
/// Skip when the excess is more than this times the largest gain seen for that n.
pub const HOPELESS_FACTOR: f64 = 1.3;

impl SqueezeMemo {
    pub fn new(cap_secs: f64) -> SqueezeMemo {
        SqueezeMemo { seen: HashMap::new(), max_gain: HashMap::new(), secs_used: 0.0, cap_secs, force: false, calls: 0, skipped_memo: 0, skipped_hopeless: 0, skipped_cap: 0 }
    }
    fn fingerprint(n: u32, seq: &[usize], excess: f64) -> u64 {
        use std::hash::{Hash, Hasher};
        let mut v = seq.to_vec();
        v.sort_unstable();
        let mut h = std::collections::hash_map::DefaultHasher::new();
        n.hash(&mut h);
        v.hash(&mut h);
        ((excess * 2.0).round() as i64).hash(&mut h);
        h.finish()
    }
}

/// Plans for `n > min_n` kits (up to `slack` mm too long) are assembled and compacted; the first one whose compacted
/// extent is <= `l` is returned (largest n first).  Never returns a layout that does not fit.  `info` collects one
/// entry per attempted compaction (also failed ones).
pub fn compose_squeeze_until(
    lib: &mut Lib,
    inst: &Instance,
    l: f64,
    min_n: u32,
    sp: &SqueezeParams,
    deadline: Option<std::time::Instant>,
    info: &mut Vec<SqueezeInfo>,
    mut memo: Option<&mut SqueezeMemo>,
) -> Option<(Layout, u32, Vec<usize>)> {
    let kmax = inst.ub + 2;
    let r = lib.min_extent(kmax);
    let mut tried = 0;
    for k in ((min_n as usize + 1)..=kmax as usize).rev() {
        let Some(p) = r[k].as_ref().filter(|p| p.length <= l + sp.slack) else { continue };
        if tried >= sp.tries {
            break;
        }
        let mut budget = sp.budget;
        let mut fp = 0u64;
        if let Some(m) = memo.as_deref_mut() {
            let est = p.length - l;
            fp = SqueezeMemo::fingerprint(p.n, &p.seq, est);
            if let Some(&timed_out) = m.seen.get(&fp) {
                if !(m.force && timed_out) {
                    m.skipped_memo += 1;
                    eprintln!("kas: compact skip n={} excess~{:.1} (already compacted)", p.n, est);
                    continue;
                }
            }
            if !m.force {
                if let Some(&g) = m.max_gain.get(&p.n) {
                    if est > HOPELESS_FACTOR * g.max(10.0) {
                        m.skipped_hopeless += 1;
                        eprintln!("kas: compact skip n={} excess~{:.1} (hopeless: best gain so far {:.1} mm)", p.n, est, g);
                        continue;
                    }
                }
                let left = m.cap_secs - m.secs_used;
                if left < 1.0 {
                    m.skipped_cap += 1;
                    eprintln!("kas: compact skip n={} excess~{:.1} (time cap, used {:.1}s of {:.1}s)", p.n, est, m.secs_used, m.cap_secs);
                    continue;
                }
                budget = budget.min(left);
            }
        }
        tried += 1;
        let lay = lib.assemble_until(&p.seq, deadline)?;
        let (lo, hi) = layout_xrange(inst, &lay);
        if lo < -1e-6 {
            continue;
        }
        if hi <= l {
            info.push(SqueezeInfo { n: p.n, excess_before: hi - l, excess_after: hi - l, ..Default::default() });
            return Some((lay, p.n, p.seq.clone()));
        }
        if hi > l + 1.5 * sp.slack {
            continue;
        }
        if let Ok(dir) = std::env::var("KAS_DUMP_PLAN") {
            // measurement hook: the assembled (not yet compacted) plan, for offline method comparison
            let name = format!("{}_n{}_ex{:.1}_{}.json", inst.name, p.n, hi - l, info.len());
            let _ = std::fs::create_dir_all(&dir);
            let _ = std::fs::write(std::path::Path::new(&dir).join(name), kas_core::io::output_to_string(inst, &lay, 10));
        }
        let mut cp = sp.compact.clone();
        cp.stop_at = Some(l - 0.01);
        let dl = std::time::Instant::now() + std::time::Duration::from_secs_f64(budget);
        cp.deadline = Some(deadline.map_or(dl, |d| d.min(dl)));
        let t_c = std::time::Instant::now();
        let (mut out, mut stats) = (lay.clone(), compact::CompactStats::default());
        if matches!(sp.method, SqueezeMethod::Lp | SqueezeMethod::LpGreedy | SqueezeMethod::LpSlpRot) {
            let lpp = lp::LpParams { stop_at: cp.stop_at, deadline: cp.deadline, ..Default::default() };
            let (o, ls) = lp::lp_compact(inst, &lay, &lpp);
            out = o;
            stats = compact::CompactStats { extent_before: ls.extent_before, extent_after: ls.extent_after, sweeps: ls.iters, timed_out: ls.timed_out, lp_rejected: ls.rejected_steps, ..Default::default() };
        }
        if sp.method == SqueezeMethod::LpSlpRot && layout_xrange(inst, &out).1 > l && sp.allow_rot {
            let mut sparams = slp::SlpParams::new(true);
            sparams.stop_at = cp.stop_at;
            sparams.deadline = cp.deadline;
            let (o, ss) = slp::slp_compact(inst, &out, &sparams);
            if layout_xrange(inst, &o).1 < layout_xrange(inst, &out).1 {
                out = o;
            }
            stats.sweeps += ss.iters;
            stats.lp_rejected += ss.rejected_steps;
            stats.timed_out |= ss.timed_out;
            stats.extent_after = layout_xrange(inst, &out).1;
        }
        if matches!(sp.method, SqueezeMethod::Slp | SqueezeMethod::SlpRot) {
            // rotation only when the instance allows free rotation
            let mut sparams = slp::SlpParams::new(sp.method == SqueezeMethod::SlpRot && sp.allow_rot);
            sparams.stop_at = cp.stop_at;
            sparams.deadline = cp.deadline;
            let (o, ss) = slp::slp_compact(inst, &lay, &sparams);
            out = o;
            stats = compact::CompactStats { extent_before: ss.extent_before, extent_after: ss.extent_after, sweeps: ss.iters, timed_out: ss.timed_out, ..Default::default() };
        }
        if matches!(sp.method, SqueezeMethod::Greedy | SqueezeMethod::LpGreedy) && layout_xrange(inst, &out).1 > l {
            let (o, gs) = compact::compact(inst, &out, &cp, sp.allow_rot);
            let (b, it) = (stats.extent_before, stats.sweeps);
            out = o;
            stats = gs;
            if sp.method == SqueezeMethod::LpGreedy {
                stats.extent_before = b;
                stats.sweeps += it;
            }
        }
        stats.secs = t_c.elapsed().as_secs_f64();
        let (lo2, hi2) = layout_xrange(inst, &out);
        if let Some(m) = memo.as_deref_mut() {
            m.calls += 1;
            m.secs_used += stats.secs;
            m.seen.insert(fp, stats.timed_out);
            let gain = (hi - hi2).max(0.0);
            let g = if stats.timed_out { gain.max(PRIOR_GAIN) } else { gain };
            let e = m.max_gain.entry(p.n).or_insert(0.0);
            *e = e.max(g);
        }
        info.push(SqueezeInfo { n: p.n, excess_before: hi - l, excess_after: hi2 - l, stats });
        if hi2 <= l && lo2 >= -1e-6 {
            return Some((out, p.n, p.seq.clone()));
        }
    }
    None
}

#[cfg(test)]
mod tests;
