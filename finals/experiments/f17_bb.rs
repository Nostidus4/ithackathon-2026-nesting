//! F17 (#77): exact window solver. `m` free pieces (0/180 only) must fit between a frozen left part A and a frozen right part B that is
//! translated left by d; maximise d. Spatial branch and bound over position boxes:
//!   * raster propagation: a cell of piece k is deleted when every position of piece i inside its box overlaps every position in the cell
//!     (NFP eroded by the box), or when A or B covers it;
//!   * LP bound: for each pair, the relative position must lie in the convex hull of (box minus NFP); maximise d;
//!   * a box is closed only by one of these two proofs, so an exhausted tree proves that no placement with d in the asked range exists.
//! std only: rustc -C opt-level=3 -C target-cpu=native f17_bb.rs
use std::io::Read;
use std::time::Instant;

type P2 = (f64, f64);
const TOL: f64 = 0.003; // accepted penetration of the final point (mm)

struct Soup { e: Vec<[f64; 4]> }
impl Soup {
    fn inside(&self, p: P2) -> bool {
        let mut c = false;
        for s in &self.e { if (s[1] > p.1) != (s[3] > p.1) && p.0 < (s[2] - s[0]) * (p.1 - s[1]) / (s[3] - s[1]) + s[0] { c = !c; } }
        c
    }
    fn dist(&self, p: P2) -> f64 {
        let mut b = f64::MAX;
        for s in &self.e {
            let (dx, dy) = (s[2] - s[0], s[3] - s[1]); let l = dx * dx + dy * dy;
            let t = if l > 0.0 { (((p.0 - s[0]) * dx + (p.1 - s[1]) * dy) / l).clamp(0.0, 1.0) } else { 0.0 };
            b = b.min((p.0 - s[0] - t * dx).hypot(p.1 - s[1] - t * dy));
        }
        b
    }
    fn depth(&self, p: P2) -> f64 { if self.inside(p) { self.dist(p) } else { 0.0 } }
    /// Half-planes n.p <= c valid for hull(R minus NFP). None: R is covered.
    fn cuts(&self, r: &[f64; 4], out: &mut Vec<[f64; 3]>) -> bool {
        out.clear();
        let mut pts: Vec<P2> = Vec::with_capacity(32);
        for s in &self.e {
            if s[0].max(s[2]) < r[0] || s[0].min(s[2]) > r[1] || s[1].max(s[3]) < r[2] || s[1].min(s[3]) > r[3] { continue; }
            let (dx, dy) = (s[2] - s[0], s[3] - s[1]); let (mut t0, mut t1) = (0.0f64, 1.0f64); let mut ok = true;
            for (p, q) in [(-dx, s[0] - r[0]), (dx, r[1] - s[0]), (-dy, s[1] - r[2]), (dy, r[3] - s[1])] {
                if p == 0.0 { if q < 0.0 { ok = false; break; } } else { let t = q / p; if p < 0.0 { t0 = t0.max(t) } else { t1 = t1.min(t) } }
            }
            if ok && t0 <= t1 { pts.push((s[0] + t0 * dx, s[1] + t0 * dy)); pts.push((s[0] + t1 * dx, s[1] + t1 * dy)); }
        }
        if pts.is_empty() { return !self.inside(((r[0] + r[1]) / 2.0, (r[2] + r[3]) / 2.0)); }
        let mut n_in = 0;
        for c in [(r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3])] { if self.inside(c) { n_in += 1 } else { pts.push(c) } }
        if n_in == 0 { return true; }
        pts.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let mut h: Vec<P2> = Vec::with_capacity(pts.len() + 2);
        for pass in 0..2 {
            let st = h.len();
            let it: Box<dyn Iterator<Item = &P2>> = if pass == 0 { Box::new(pts.iter()) } else { Box::new(pts.iter().rev()) };
            for &p in it {
                while h.len() >= st + 2 { let a = h[h.len() - 2]; let b = h[h.len() - 1]; if (b.0 - a.0) * (p.1 - a.1) - (b.1 - a.1) * (p.0 - a.0) <= 1e-12 { h.pop(); } else { break; } }
                h.push(p);
            }
            h.pop();
        }
        if h.len() < 2 { h = vec![pts[0], pts[pts.len() - 1]]; }
        let e = 1e-7; let k = h.len();
        for i in 0..k {
            let (a, b) = (h[i], h[(i + 1) % k]); let (dx, dy) = (b.0 - a.0, b.1 - a.1); let l = dx.hypot(dy); if l < 1e-9 { continue; }
            if (a.0 - r[0]).abs() < e && (b.0 - r[0]).abs() < e || (a.0 - r[1]).abs() < e && (b.0 - r[1]).abs() < e || (a.1 - r[2]).abs() < e && (b.1 - r[2]).abs() < e || (a.1 - r[3]).abs() < e && (b.1 - r[3]).abs() < e { continue; }
            let n = (dy / l, -dx / l); out.push([n.0, n.1, n.0 * a.0 + n.1 * a.1 + 1e-7]);
        }
        true
    }
}

// ---------------------------------------------------------------- bit rasters (x along words)
#[derive(Clone)]
struct Bits { nx: usize, ny: usize, wd: usize, b: Vec<u64> }
impl Bits {
    fn new(nx: usize, ny: usize) -> Self { let wd = nx / 64 + 2; Bits { nx, ny, wd, b: vec![0; wd * ny] } }
    fn set(&mut self, x: usize, y: usize) { self.b[y * self.wd + x / 64] |= 1 << (x % 64) }
    fn range(&mut self, y: usize, x0: i64, x1: i64, v: bool) { for x in x0.max(0)..=x1.min(self.nx as i64 - 1) { let i = y * self.wd + x as usize / 64; let m = 1u64 << (x % 64); if v { self.b[i] |= m } else { self.b[i] &= !m } } }
    #[inline] fn word(&self, x: i64, y: i64) -> u64 { // 64 bits starting at (x, y), zero outside
        if y < 0 || y >= self.ny as i64 { return 0; }
        let w = x.div_euclid(64); let s = x.rem_euclid(64) as u32; let row = y as usize * self.wd;
        let g = |w: i64| if w >= 0 && (w as usize) < self.wd { self.b[row + w as usize] } else { 0 };
        if s == 0 { g(w) } else { g(w) >> s | g(w + 1) << (64 - s) }
    }
    /// v is kept when v and v + (dx, dy) are both set
    fn and_shift(&self, dx: i64, dy: i64) -> Bits {
        let mut o = Bits::new(self.nx, self.ny);
        for y in 0..self.ny { for w in 0..self.wd { o.b[y * self.wd + w] = self.b[y * self.wd + w] & self.word(w as i64 * 64 + dx, y as i64 + dy); } }
        o
    }
    fn bbox(&self) -> Option<[i64; 4]> {
        let (mut y0, mut y1) = (usize::MAX, 0); let mut acc = vec![0u64; self.wd];
        for y in 0..self.ny { let mut any = 0; for w in 0..self.wd { let v = self.b[y * self.wd + w]; any |= v; acc[w] |= v; } if any != 0 { if y0 == usize::MAX { y0 = y } y1 = y; } }
        if y0 == usize::MAX { return None; }
        let a = acc.iter().position(|v| *v != 0).unwrap(); let b = acc.iter().rposition(|v| *v != 0).unwrap();
        Some([(a * 64) as i64 + acc[a].trailing_zeros() as i64, (b * 64 + 63) as i64 - acc[b].leading_zeros() as i64, y0 as i64, y1 as i64])
    }
}
/// cells [u r + org, (u+1) r + org] that lie completely inside the soup
fn raster(s: &Soup, org: P2, r: f64, nx: usize, ny: usize) -> Bits {
    let mut m = Bits::new(nx, ny); let mut xs: Vec<Vec<f64>> = vec![vec![]; ny];
    let t = |p: P2| ((p.0 - org.0) / r, (p.1 - org.1) / r);
    for e in &s.e {
        let (a, b) = (t((e[0], e[1])), t((e[2], e[3]))); let (lo, hi) = if a.1 < b.1 { (a, b) } else { (b, a) };
        let y0 = (lo.1 - 0.5).ceil().max(0.0) as usize; let mut y = y0;
        while (y as f64 + 0.5) < hi.1 && y < ny { let yc = y as f64 + 0.5; if yc >= lo.1 { xs[y].push(lo.0 + (hi.0 - lo.0) * (yc - lo.1) / (hi.1 - lo.1)); } y += 1; }
    }
    for y in 0..ny { let v = &mut xs[y]; v.sort_by(|a, b| a.partial_cmp(b).unwrap()); for c in v.chunks(2) { if c.len() == 2 { m.range(y, (c[0] - 0.5).ceil() as i64, (c[1] - 0.5).floor() as i64, true); } } }
    for e in &s.e {
        let (a, b) = (t((e[0], e[1])), t((e[2], e[3]))); let (lo, hi) = if a.1 < b.1 { (a, b) } else { (b, a) };
        let f = 1e-6; let y0 = (lo.1 - f).floor().max(0.0) as i64; let y1 = ((hi.1 + f).floor() as i64).min(ny as i64 - 1);
        for y in y0..=y1 {
            let (mut xa, mut xb) = (lo.0, hi.0);
            if hi.1 - lo.1 > 1e-12 { let g = |yy: f64| lo.0 + (hi.0 - lo.0) * ((yy - lo.1) / (hi.1 - lo.1)).clamp(0.0, 1.0); xa = g(y as f64); xb = g(y as f64 + 1.0); }
            m.range(y as usize, (xa.min(xb) - f).floor() as i64, (xa.max(xb) + f).floor() as i64, false);
        }
    }
    m
}

// ---------------------------------------------------------------- LP: max x[obj], rows a.x <= b, box bounds; dual simplex, dense
struct Lp { n: usize, t: Vec<f64>, rhs: Vec<f64>, lo: Vec<f64>, up: Vec<f64> }
enum LpR { Inf, Opt(Vec<f64>), Unk }
impl Lp {
    fn new(n: usize, lo: Vec<f64>, up: Vec<f64>) -> Self { Lp { n, t: vec![], rhs: vec![], lo, up } }
    fn row(&mut self, c: &[(usize, f64)], b: f64) { let k = self.t.len(); self.t.resize(k + self.n, 0.0); for &(i, v) in c { self.t[k + i] += v; } self.rhs.push(b); }
    fn solve(&mut self, obj: usize) -> LpR {
        let (n, m) = (self.n, self.rhs.len()); let e = 1e-9;
        // variable ids: 0..n structural, n..n+m slack in [0, inf). Basic var = beta - sum T x_N (x_N measured as actual values)
        let mut lo = self.lo.clone(); let mut up = self.up.clone(); lo.resize(n + m, 0.0); up.resize(n + m, f64::INFINITY);
        let mut nb: Vec<usize> = (0..n).collect(); let mut bs: Vec<usize> = (n..n + m).collect();
        let mut val: Vec<f64> = (0..n).map(|j| if j == obj { up[j] } else { lo[j] }).collect();
        let mut cost = vec![0.0; n]; cost[obj] = 1.0;
        let mut xb: Vec<f64> = (0..m).map(|i| self.rhs[i] - (0..n).map(|j| self.t[i * n + j] * val[j]).sum::<f64>()).collect();
        let mut keep = usize::MAX; // after a bound flip the same row is continued, which keeps the costs dual feasible
        for it in 0..400 + 20 * n {
            let (mut r, mut worst) = (usize::MAX, 1e-7);
            for i in 0..m { if keep != usize::MAX && i != keep { continue; } let v = (lo[bs[i]] - xb[i]).max(xb[i] - up[bs[i]]); if v > worst { worst = v; r = i; if it > 200 { break; } } }
            if r == usize::MAX && keep != usize::MAX { keep = usize::MAX; continue; }
            if r == usize::MAX {
                let mut x = vec![0.0; n]; for j in 0..n { if nb[j] < n { x[nb[j]] = val[j] } } for i in 0..m { if bs[i] < n { x[bs[i]] = xb[i] } }
                return LpR::Opt(x);
            }
            let inc = xb[r] < lo[bs[r]]; let target = if inc { lo[bs[r]] } else { up[bs[r]] };
            let row = r * n; let mut q = usize::MAX; let mut best = (f64::MAX, 0.0); let mut slack = 0.0;
            for j in 0..n {
                let a = self.t[row + j]; if a.abs() < e { continue; }
                let dir_up = (a < 0.0) == inc; let room = if dir_up { up[nb[j]] - val[j] } else { val[j] - lo[nb[j]] };
                if room <= 1e-12 { continue; }
                slack += room * a.abs();
                let c: f64 = if dir_up { -cost[j] } else { cost[j] }; let ratio = c.max(0.0) / a.abs(); // objective lost per unit
                if ratio < best.0 - 1e-12 || (ratio < best.0 + 1e-12 && a.abs() > best.1) { best = (ratio, a.abs()); q = j; }
            }
            if q == usize::MAX || slack < worst - 1e-6 { return LpR::Inf; }
            let a = self.t[row + q]; let need = (target - xb[r]) / -a; let room = if need > 0.0 { up[nb[q]] - val[q] } else { lo[nb[q]] - val[q] };
            if need.abs() > room.abs() { for i in 0..m { xb[i] -= self.t[i * n + q] * room; } val[q] += room; keep = r; continue; }
            keep = usize::MAX;
            for i in 0..m { xb[i] -= self.t[i * n + q] * need; }
            let newval = val[q] + need; let ia = 1.0 / a;
            for j in 0..n { self.t[row + j] = if j == q { ia } else { self.t[row + j] * ia }; }
            let pr: Vec<f64> = self.t[row..row + n].to_vec();
            for i in 0..m { if i == r { continue; } let f = self.t[i * n + q]; if f == 0.0 { continue; } let ti = &mut self.t[i * n..i * n + n]; for j in 0..n { if j == q { ti[j] = -f * ia } else { ti[j] -= f * pr[j] } } }
            let f = cost[q]; for j in 0..n { if j == q { cost[j] = -f * ia } else { cost[j] -= f * pr[j] } }
            // the leaving variable takes column q at its bound; f and ia signs keep its cost dual feasible
            val[q] = target; xb[r] = newval; std::mem::swap(&mut nb[q], &mut bs[r]);
        }
        LpR::Unk
    }
}

// ---------------------------------------------------------------- problem
struct Piece { ty: usize, area: f64, nrot: usize, ifp: [[f64; 4]; 2], fa: [Soup; 2], fb: [Soup; 2] }
const LV: [i64; 7] = [1, 2, 3, 5, 9, 17, 33];
struct Mask { l: Vec<Bits>, ox: i64, oy: i64 }
#[derive(Clone)]
struct Node { rot: Vec<u8>, bx: Vec<[f64; 4]>, dom: Vec<Bits> } // rot 2 = both; bx valid when rot < 2; dom[2k + rot]
struct S<'a> {
    m: usize, r: f64, pc: &'a [Piece], pair: &'a [Soup], mk: &'a [Mask], d0: f64, d1: f64, step: f64, t0: Instant, tl: f64,
    sols: Vec<(f64, Vec<(u8, f64, f64)>)>, nsol: usize, rho: f64, rng: u64, nodes: u64, lps: u64, unk: u64, tiny: u64, best: Option<(f64, Vec<(u8, f64, f64)>)>, stop: bool, hint: Vec<(u8, f64, f64)>, first: f64,
}
fn pidx(m: usize, i: usize, j: usize, a: usize, b: usize) -> usize { (i * m + j) * 4 + a * 2 + b }

impl<'a> S<'a> {
    fn boxcells(&self, k: usize, rot: usize, b: &[f64; 4]) -> [i64; 4] {
        let o = &self.pc[k].ifp[rot]; let f = |v: f64, o: f64| (v - o) / self.r;
        let a = [(f(b[0], o[0]) + 1e-9).floor() as i64, (f(b[1], o[0]) - 1e-9).ceil() as i64 - 1, (f(b[2], o[2]) + 1e-9).floor() as i64, (f(b[3], o[2]) - 1e-9).ceil() as i64 - 1];
        [a[0], a[1].max(a[0]), a[2], a[3].max(a[2])]
    }
    /// trims dom to the box and the box to dom; false if empty
    fn tighten(&self, n: &mut Node, k: usize) -> bool {
        let r = n.rot[k] as usize; if r == 2 {
            let (a, b) = (n.dom[2 * k].bbox(), n.dom[2 * k + 1].bbox());
            match (a, b) { (None, None) => return false, (Some(_), Some(_)) => return true, (Some(_), None) => n.rot[k] = 0, _ => n.rot[k] = 1 }
            n.bx[k] = self.pc[k].ifp[n.rot[k] as usize]; return self.tighten(n, k);
        }
        let c = self.boxcells(k, r, &n.bx[k]); let d = &mut n.dom[2 * k + r];
        for y in 0..d.ny { for w in 0..d.wd { let i = y * d.wd + w; if d.b[i] == 0 { continue; } if (y as i64) < c[2] || y as i64 > c[3] { d.b[i] = 0; continue; }
            let base = w as i64 * 64; let (lo, hi) = (c[0] - base, c[1] - base); if hi < 0 || lo > 63 { d.b[i] = 0; continue; }
            let mut m = !0u64; if lo > 0 { m &= !0 << lo } if hi < 63 { m &= !0 >> (63 - hi) } d.b[i] &= m; } }
        let Some(b) = d.bbox() else { return false }; let o = &self.pc[k].ifp[r]; let q = &mut n.bx[k];
        q[0] = q[0].max(o[0] + b[0] as f64 * self.r); q[1] = q[1].min(o[0] + (b[1] + 1) as f64 * self.r); q[2] = q[2].max(o[2] + b[2] as f64 * self.r); q[3] = q[3].min(o[2] + (b[3] + 1) as f64 * self.r);
        q[0] <= q[1] && q[2] <= q[3]
    }
    /// removes from every other piece the cells that overlap piece i wherever it is in its box
    fn propagate(&self, n: &mut Node, start: usize) -> bool {
        let m = self.m; let mut q = vec![start]; let mut lv = vec![usize::MAX; m];
        while let Some(i) = q.pop() {
            let ri = n.rot[i] as usize; if ri == 2 { continue; }
            let c = self.boxcells(i, ri, &n.bx[i]); let (w, h) = (c[1] - c[0] + 1, c[3] - c[2] + 1);
            let Some(l) = LV.iter().position(|v| *v >= w.max(h)) else { continue }; lv[i] = l;
            for k in 0..m { if k == i { continue; }
                let old = if n.rot[k] < 2 { let b = &n.bx[k]; (b[1] - b[0]).max(b[3] - b[2]) } else { f64::MAX }; let mut ch = false;
                if old <= self.r { continue; }
                for rk in 0..2usize { if n.rot[k] != 2 && n.rot[k] as usize != rk { continue; }
                    let mk = &self.mk[pidx(m, i, k, ri, rk)]; let e = &mk.l[l]; let d = &mut n.dom[2 * k + rk];
                    // relative cell v = c - a - w, eroded over w+1 cells; the level covers LV[l] >= w cells, anchored at the box's lower corner
                    let (sx, sy) = (mk.ox - c[0] - LV[l], mk.oy - c[2] - LV[l]);
                    for y in 0..d.ny { for wd in 0..d.wd { let j = y * d.wd + wd; let v = d.b[j]; if v == 0 { continue; } let f = v & e.word(wd as i64 * 64 + sx, y as i64 + sy); if f != 0 { d.b[j] = v & !f; ch = true; } } }
                }
                if ch { if !self.tighten(n, k) { return false; }
                    if n.rot[k] < 2 { let b = &n.bx[k]; let s = (b[1] - b[0]).max(b[3] - b[2]); if s < 0.75 * old && !q.contains(&k) { q.push(k); } } }
            }
        }
        true
    }
    fn go(&mut self, mut n: Node, depth: usize, changed: usize) {
        if self.stop { return; }
        self.nodes += 1; if self.nodes % 64 == 0 && self.t0.elapsed().as_secs_f64() > self.tl { self.stop = true; return; }
        let m = self.m;
        if changed < m { if !self.tighten(&mut n, changed) || !self.propagate(&mut n, changed) { return; } }
        else { for k in 0..m { if !self.tighten(&mut n, k) { return; } } for k in 0..m { if !self.propagate(&mut n, k) { return; } } }
        // identical pieces: ordered by x
        for i in 0..m { for j in i + 1..m { if self.pc[i].ty == self.pc[j].ty && n.rot[i] < 2 && n.rot[j] < 2 && n.bx[i][0] > n.bx[j][1] { return; } } }
        let near = |n: &Node, s: &Vec<(u8, f64, f64)>, far: f64| (0..m).all(|k| (0..m).any(|j| self.pc[j].ty == self.pc[k].ty && n.rot[k] == s[j].0 && { let b = &n.bx[k];
            b[0] >= s[j].1 - far && b[1] <= s[j].1 + far && b[2] >= s[j].2 - far && b[3] <= s[j].2 + far }));
        if self.nsol > 0 && self.sols.iter().any(|s| near(&n, &s.1, self.rho)) { return; }
        let dlo = if self.nsol > 0 { self.d0 } else { self.best.as_ref().map_or(self.d0, |b| b.0 + self.step) }; if dlo > self.d1 { return; }
        // LP bound
        let mut lo = vec![0.0; 2 * m + 1]; let mut up = lo.clone();
        for k in 0..m { let b = if n.rot[k] < 2 { n.bx[k] } else { [0.0; 4] }; lo[2 * k] = b[0]; up[2 * k] = b[1]; lo[2 * k + 1] = b[2]; up[2 * k + 1] = b[3]; }
        lo[2 * m] = dlo; up[2 * m] = self.d1;
        let mut lp = Lp::new(2 * m + 1, lo, up); let mut c: Vec<[f64; 3]> = vec![]; let big = 60.0 * self.r;
        for i in 0..m { if n.rot[i] == 2 { continue; } let ri = n.rot[i] as usize; let b = n.bx[i];
            if (b[1] - b[0]).min(b[3] - b[2]) < big {
                if !self.pc[i].fa[ri].cuts(&b, &mut c) { return; } for h in &c { lp.row(&[(2 * i, h[0]), (2 * i + 1, h[1])], h[2]); }
                if !self.pc[i].fb[ri].cuts(&[b[0] + dlo, b[1] + self.d1, b[2], b[3]], &mut c) { return; } for h in &c { lp.row(&[(2 * i, h[0]), (2 * i + 1, h[1]), (2 * m, h[0])], h[2]); }
            }
            for j in i + 1..m { if n.rot[j] == 2 { continue; } let e = n.bx[j]; let q = [e[0] - b[1], e[1] - b[0], e[2] - b[3], e[3] - b[2]];
                if (q[1] - q[0]).min(q[3] - q[2]) < big {
                    if !self.pair[pidx(m, i, j, ri, n.rot[j] as usize)].cuts(&q, &mut c) { return; }
                    for h in &c { lp.row(&[(2 * j, h[0]), (2 * j + 1, h[1]), (2 * i, -h[0]), (2 * i + 1, -h[1])], h[2]); } }
                if self.pc[i].ty == self.pc[j].ty { lp.row(&[(2 * i, 1.0), (2 * j, -1.0)], 0.0); }
            }
        }
        self.lps += 1; let mut pt: Option<Vec<f64>> = None;
        match lp.solve(2 * m) { LpR::Inf => return, LpR::Opt(x) => pt = Some(x), LpR::Unk => self.unk += 1 }
        // branching: rotation of the largest undecided piece, then the most violated pair at the LP point
        let undec = (0..m).filter(|k| n.rot[*k] == 2).max_by(|a, b| self.pc[*a].area.partial_cmp(&self.pc[*b].area).unwrap());
        let size = |n: &Node, k: usize| if n.rot[k] < 2 { let b = &n.bx[k]; (b[1] - b[0]).max(b[3] - b[2]) } else { f64::MAX };
        let mut pick = usize::MAX;
        // coarse phase: big pieces first, down to 32 cells, then 8 cells
        for th in [32.0 * self.r, 12.0 * self.r] {
            let v = (0..m).filter(|k| size(&n, *k) > th && self.pc[*k].area * 5.0 > self.pc[0].area).max_by(|a, b| self.pc[*a].area.partial_cmp(&self.pc[*b].area).unwrap());
            if let Some(k) = v { pick = k; break; }
        }
        if pick == usize::MAX { if let Some(k) = undec { pick = k; } }
        if pick == usize::MAX {
            if let Some(x) = &pt {
                let (mut w, mut wi, mut wj) = (TOL, usize::MAX, usize::MAX);
                for i in 0..m { let ri = n.rot[i] as usize; let p = (x[2 * i], x[2 * i + 1]);
                    let v = self.pc[i].fa[ri].depth(p).max(self.pc[i].fb[ri].depth((p.0 + x[2 * m], p.1))); if v > w { w = v; wi = i; wj = i; }
                    for j in i + 1..m { let v = self.pair[pidx(m, i, j, ri, n.rot[j] as usize)].depth((x[2 * j] - p.0, x[2 * j + 1] - p.1)); if v > w { w = v; wi = i; wj = j; } } }
                if wi == usize::MAX { // valid placement
                    if self.best.is_none() { self.first = self.t0.elapsed().as_secs_f64(); }
                    if self.nsol > 0 {
                        let p: Vec<(u8, f64, f64)> = (0..m).map(|k| (n.rot[k], x[2 * k], x[2 * k + 1])).collect();
                        let known = self.sols.iter().any(|s| (0..m).all(|k| (0..m).any(|j| self.pc[j].ty == self.pc[k].ty && p[k].0 == s.1[j].0 && (p[k].1 - s.1[j].1).abs() <= self.rho && (p[k].2 - s.1[j].2).abs() <= self.rho)));
                        if !known { self.sols.push((x[2 * m], p)); if self.sols.iter().filter(|s| s.0 > -1e8).count() >= self.nsol { self.stop = true; } return; }
                        // the point is an arrangement already kept: split the largest box, both halves stay open
                        let k = (0..m).max_by(|a, b| size(&n, *a).partial_cmp(&size(&n, *b)).unwrap()).unwrap(); let b = n.bx[k]; let ax = if b[1] - b[0] >= b[3] - b[2] { 0 } else { 2 };
                        if b[ax + 1] - b[ax] < self.rho * 0.5 { return; }
                        let mid = 0.5 * (b[ax] + b[ax + 1]); let mut a1 = n.clone(); a1.bx[k][ax + 1] = mid; let mut a2 = n; a2.bx[k][ax] = mid;
                        let v = x[2 * k + ax / 2]; if v > mid { self.go(a1, depth + 1, k); self.go(a2, depth + 1, k); } else { self.go(a2, depth + 1, k); self.go(a1, depth + 1, k); }
                        return;
                    }
                    self.best = Some((x[2 * m], (0..m).map(|k| (n.rot[k], x[2 * k], x[2 * k + 1])).collect()));
                    return self.go(n, depth + 1, usize::MAX - 1); // same box, higher target
                }
                pick = if size(&n, wi) >= size(&n, wj) { wi } else { wj };
            } else { pick = (0..m).max_by(|a, b| size(&n, *a).partial_cmp(&size(&n, *b)).unwrap()).unwrap(); }
        }
        let k = pick;
        if n.rot[k] == 2 {
            let f = if self.hint.is_empty() { 0 } else { self.hint[k].0 };
            self.rng ^= self.rng << 13; self.rng ^= self.rng >> 7; self.rng ^= self.rng << 17; let f = if self.nsol > 0 && self.rng % 2 == 0 { 1 - f } else { f };
            for q in [f, 1 - f] { let mut c = n.clone(); c.rot[k] = q; c.bx[k] = self.pc[k].ifp[q as usize]; self.go(c, depth + 1, k); }
            return;
        }
        let b = n.bx[k]; let ax = if b[1] - b[0] >= b[3] - b[2] { 0 } else { 2 };
        if b[ax + 1] - b[ax] < 0.01 { self.tiny += 1; return; }
        let mut mid = 0.5 * (b[ax] + b[ax + 1]); let o = self.pc[k].ifp[n.rot[k] as usize][ax];
        if b[ax + 1] - b[ax] > 1.5 * self.r { mid = o + ((mid - o) / self.r).round() * self.r; }
        let v = pt.as_ref().map_or(mid, |x| x[2 * k + ax / 2]);
        let mut a1 = n.clone(); a1.bx[k][ax + 1] = mid; let mut a2 = n; a2.bx[k][ax] = mid;
        self.rng ^= self.rng << 13; self.rng ^= self.rng >> 7; self.rng ^= self.rng << 17; let turn = self.nsol > 0 && self.rng % 100 < 25; // enumeration: random order
        if (v <= mid) != turn { self.go(a1, depth + 1, k); self.go(a2, depth + 1, k); } else { self.go(a2, depth + 1, k); self.go(a1, depth + 1, k); }
    }
}

fn main() {
    let mut s = String::new(); std::io::stdin().read_to_string(&mut s).unwrap();
    let mut it = s.split_ascii_whitespace().map(|v| v.parse::<f64>().unwrap()); let mut f = || it.next().unwrap();
    if std::env::args().nth(1).as_deref() == Some("lp") { // self-test: n m lo up rows (a.. b), objective = last variable
        let k = f() as usize; for _ in 0..k { let n = f() as usize; let m = f() as usize; let lo = (0..n).map(|_| f()).collect(); let up = (0..n).map(|_| f()).collect(); let mut lp = Lp::new(n, lo, up);
            for _ in 0..m { let c: Vec<(usize, f64)> = (0..n).map(|j| (j, f())).collect(); let b = f(); lp.row(&c, b); }
            match lp.solve(n - 1) { LpR::Inf => println!("inf"), LpR::Unk => println!("unk"), LpR::Opt(x) => println!("{}", x[n - 1]) } }
        return;
    }
    let r = f(); let step = f(); let tl = f(); let nsol = f() as usize; let rho = f(); let seed = f() as u64;
    let nk = f() as usize; let mut known: Vec<Vec<(u8, f64, f64)>> = vec![]; let ns = f() as usize; let stages: Vec<(f64, f64)> = (0..ns).map(|_| (f(), f())).collect(); let m = f() as usize; for _ in 0..nk { known.push((0..m).map(|_| (f() as u8, f(), f())).collect()); }
    fn soup(f: &mut dyn FnMut() -> f64) -> Soup { let k = f() as usize; Soup { e: (0..k).map(|_| [f(), f(), f(), f()]).collect() } }
    let mut pc = vec![];
    for _ in 0..m {
        let ty = f() as usize; let area = f(); let nrot = f() as usize; let mut ifp = [[0.0; 4]; 2]; let mut fa = [Soup { e: vec![] }, Soup { e: vec![] }]; let mut fb = [Soup { e: vec![] }, Soup { e: vec![] }];
        for q in 0..2 { for v in 0..4 { ifp[q][v] = f(); } fa[q] = soup(&mut f); fb[q] = soup(&mut f); }
        pc.push(Piece { ty, area, nrot, ifp, fa, fb });
    }
    let mut pair: Vec<Soup> = (0..m * m * 4).map(|_| Soup { e: vec![] }).collect();
    for i in 0..m { for j in i + 1..m { for a in 0..2 { for b in 0..2 { let q = soup(&mut f); let neg = Soup { e: q.e.iter().map(|e| [-e[0], -e[1], -e[2], -e[3]]).collect() }; pair[pidx(m, i, j, a, b)] = q; pair[pidx(m, j, i, b, a)] = neg; } } } }
    let t0 = Instant::now();
    let dims = |k: usize, q: usize| { let b = &pc[k].ifp[q]; (((b[1] - b[0]).max(0.0) / r).ceil() as usize + 1, ((b[3] - b[2]).max(0.0) / r).ceil() as usize + 1) };
    let mut mk: Vec<Mask> = Vec::with_capacity(m * m * 4);
    for i in 0..m { for j in 0..m { for a in 0..2 { for b in 0..2 {
        if i == j || a >= pc[i].nrot || b >= pc[j].nrot { mk.push(Mask { l: vec![], ox: 0, oy: 0 }); continue; }
        let (di, dj) = (dims(i, a), dims(j, b)); let (ox, oy) = (di.0 as i64 + 34, di.1 as i64 + 34); let (nx, ny) = (di.0 + dj.0 + 36, di.1 + dj.1 + 36);
        let (oi, oj) = (&pc[i].ifp[a], &pc[j].ifp[b]);
        let base = raster(&pair[pidx(m, i, j, a, b)], (oj[0] - oi[0] - ox as f64 * r, oj[2] - oi[2] - oy as f64 * r), r, nx, ny);
        let mut l = vec![]; let mut cur = base; let mut have = 1i64; // cur = eroded over `have` cells per axis
        for lv in LV { while have < lv + 1 { let s = have.min(lv + 1 - have); cur = cur.and_shift(s, 0); cur = cur.and_shift(0, s); have += s; } l.push(cur.clone()); }
        mk.push(Mask { l, ox, oy });
    } } } }
    let setup = t0.elapsed().as_secs_f64(); let mut best: Option<(f64, Vec<(u8, f64, f64)>)> = None; let mut out = vec![]; let mut many: Vec<(f64, Vec<(u8, f64, f64)>)> = vec![];
    for (d0, d1) in stages {
        let left = tl - t0.elapsed().as_secs_f64(); if left <= 0.0 { out.push(format!("{{\"d0\":{d0},\"d1\":{d1},\"status\":\"skipped\",\"nodes\":0,\"lps\":0,\"unk\":0,\"tiny\":0,\"t\":0,\"first\":0,\"d\":null}}")); continue; }
        let mut root = Node { rot: vec![2; m], bx: vec![[0.0; 4]; m], dom: vec![] };
        for k in 0..m { if pc[k].nrot == 1 { root.rot[k] = 0; root.bx[k] = pc[k].ifp[0]; }
            for q in 0..2 { let (nx, ny) = dims(k, q); let b = pc[k].ifp[q]; let mut d = Bits::new(nx, ny); if q < pc[k].nrot && b[1] >= b[0] && b[3] >= b[2] {
                let a = raster(&pc[k].fa[q], (b[0], b[2]), r, nx, ny); let nb = ((d1 - d0) / r).ceil() as i64; let mut e = raster(&pc[k].fb[q], (b[0] + d0, b[2]), r, nx + nb as usize + 1, ny);
                for s in 1..=nb { let _ = s; e = e.and_shift(1, 0); }
                for y in 0..ny { for x in 0..nx { if a.b[y * a.wd + x / 64] >> (x % 64) & 1 == 0 && e.b[y * e.wd + x / 64] >> (x % 64) & 1 == 0 { d.set(x, y); } } } }
                root.dom.push(d); } }
        let t1 = Instant::now(); let mut sv = S { m, r, pc: &pc, pair: &pair, mk: &mk, d0, d1, step, t0: t1, tl: left, sols: vec![], nsol, rho, rng: seed | 1, nodes: 0, lps: 0, unk: 0, tiny: 0, best: None, stop: false, hint: vec![], first: 0.0 };
        for k in &known { sv.sols.push((-1e9, k.clone())); }
        sv.go(root, 0, usize::MAX - 1);
        let st = if sv.stop { "timeout" } else if sv.tiny > 0 { "tolerance" } else { "proved" };
        out.push(format!("{{\"d0\":{d0},\"d1\":{d1},\"status\":\"{st}\",\"nodes\":{},\"lps\":{},\"unk\":{},\"tiny\":{},\"t\":{:.3},\"first\":{:.3},\"d\":{}}}", sv.nodes, sv.lps, sv.unk, sv.tiny, t1.elapsed().as_secs_f64(), sv.first, sv.best.as_ref().map_or("null".into(), |b| b.0.to_string())));
        for q in sv.sols.iter().filter(|q| q.0 > -1e8) { many.push(q.clone()); }
        if let Some(b) = sv.best { if best.as_ref().map_or(true, |q| q.0 < b.0) { best = Some(b) } }
    }
    let fmt = |b: &(f64, Vec<(u8, f64, f64)>)| format!("{{\"d\":{},\"pos\":[{}]}}", b.0, b.1.iter().map(|p| format!("[{},{},{}]", p.0, p.1, p.2)).collect::<Vec<_>>().join(","));
    let all = many.iter().map(|b| fmt(b)).collect::<Vec<_>>().join(",");
    let sol = best.map_or("null".into(), |b| format!("{{\"d\":{},\"pos\":[{}]}}", b.0, b.1.iter().map(|p| format!("[{},{},{}]", p.0, p.1, p.2)).collect::<Vec<_>>().join(",")));
    println!("{{\"setup\":{setup:.3},\"total\":{:.3},\"stages\":[{}],\"sols\":[{all}],\"sol\":{sol}}}", t0.elapsed().as_secs_f64(), out.join(","));
}
