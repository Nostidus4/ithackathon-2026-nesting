//! Exact port of `src/nesting/validate.py` (method="exact") semantics.

use crate::geom::*;
use crate::model::*;
use serde_json::Value;
use std::collections::{BTreeMap, HashMap};

pub const EPS: f64 = 1e-6;
pub const GAP: f64 = 1.0;
pub const A_THR: f64 = 1.0 - 1e-6;
pub const DIST_SLACK: f64 = 1e-10;
pub const BROAD_MARGIN: f64 = 2.0;
pub const MAX_ERRORS: usize = 50;

#[derive(Clone, Debug, Default)]
pub struct Report {
    pub valid: bool,
    pub n: u32,
    pub min_gap: Option<f64>,
    pub n_errors: usize,
    pub codes: BTreeMap<String, usize>,
    pub errors: Vec<String>,
    pub n_pairs_checked: usize,
    pub n_placements: usize,
}

/// Rigid fit result of Q onto P (Python `fit_rigid`): unit complex u=(ur,ui), means, max residual.
struct Fit {
    ur: f64,
    ui: f64,
    mp: P2,
    mq: P2,
    res: f64,
}

fn fit_rigid(p: &[P2], q: &[P2]) -> Fit {
    let n = p.len() as f64;
    let mp = P2::new(p.iter().map(|v| v.x).sum::<f64>() / n, p.iter().map(|v| v.y).sum::<f64>() / n);
    let mq = P2::new(q.iter().map(|v| v.x).sum::<f64>() / n, q.iter().map(|v| v.y).sum::<f64>() / n);
    // z = sum conj(p) * q
    let (mut zr, mut zi) = (0.0, 0.0);
    for (a, b) in p.iter().zip(q) {
        let (pr, pi) = (a.x - mp.x, a.y - mp.y);
        let (qr, qi) = (b.x - mq.x, b.y - mq.y);
        zr += pr * qr + pi * qi;
        zi += pr * qi - pi * qr;
    }
    let nz = zr.hypot(zi);
    if nz < 1e-300 {
        return Fit { ur: 1.0, ui: 0.0, mp, mq, res: f64::INFINITY };
    }
    let (ur, ui) = (zr / nz, zi / nz);
    let mut res: f64 = 0.0;
    for (a, b) in p.iter().zip(q) {
        let (pr, pi) = (a.x - mp.x, a.y - mp.y);
        let (qr, qi) = (b.x - mq.x, b.y - mq.y);
        let (fr, fi) = (ur * pr - ui * pi, ur * pi + ui * pr);
        res = res.max((fr - qr).hypot(fi - qi));
    }
    Fit { ur, ui, mp, mq, res }
}

/// Identity key of a `piece_id` JSON value (strings keyed by content).
fn pid_key(v: Option<&Value>) -> String {
    match v {
        None => "null".to_string(),
        Some(v) => v.to_string(),
    }
}

enum Geom {
    Poly(Vec<P2>),
    Circle(P2),
}

struct Item {
    set_id: Option<i64>,
    pid: String,
    ty: Option<usize>,
    /// verified-rigid geometry (None when the placement already produced an error)
    geom: Option<Geom>,
    placement: Option<Placement>,
}

fn parse_pt_list(v: &Value) -> Option<Vec<P2>> {
    let a = v.as_array()?;
    let mut out = Vec::with_capacity(a.len());
    for r in a {
        let r = r.as_array()?;
        if r.len() != 2 {
            return None;
        }
        out.push(P2::new(r[0].as_f64()?, r[1].as_f64()?));
    }
    Some(out)
}

fn parse_pt_single(v: &Value) -> Option<P2> {
    let a = v.as_array()?;
    if a.len() != 2 {
        return None;
    }
    Some(P2::new(a[0].as_f64()?, a[1].as_f64()?))
}

/// Interpret one JSON placement exactly like `_recover_one` + validate's geometry re-read.
fn parse_item(inst: &Instance, k: usize, it: &Value, tid: &HashMap<&str, usize>, errs: &mut Vec<String>) -> Item {
    let mut item = Item { set_id: None, pid: pid_key(it.get("piece_id")), ty: None, geom: None, placement: None };
    let Some(obj) = it.as_object() else {
        errs.push(format!("BAD_FORMAT: placement #{k} lacks set_id/piece_id"));
        item.pid = String::new();
        return item;
    };
    let (sid, pid) = (obj.get("set_id"), obj.get("piece_id"));
    // kit counting (Python: `isinstance(sid, int) and not bool`) happens regardless of other errors
    let sid_i = sid.and_then(|s| if s.is_i64() { s.as_i64() } else { s.as_u64().map(|u| u as i64) });
    item.set_id = sid_i;
    let (Some(sid), Some(pid)) = (sid, pid) else {
        errs.push(format!("BAD_FORMAT: placement #{k} lacks set_id/piece_id"));
        return item;
    };
    let Some(sid_i) = sid_i else {
        errs.push(format!("BAD_FORMAT: placement #{k} set_id {sid} is not an int"));
        return item;
    };
    let Some(ti) = pid.as_str().and_then(|s| tid.get(s).copied()) else {
        errs.push(format!("UNKNOWN_PIECE: placement #{k} piece_id {pid}"));
        return item;
    };
    item.ty = Some(ti);
    let t = &inst.pieces[ti];
    let sid_u = sid_i as u32;
    match &t.shape {
        Shape::Circle { .. } => match obj.get("center").and_then(parse_pt_single) {
            Some(c) if c.x.is_finite() && c.y.is_finite() => {
                item.geom = Some(Geom::Circle(c));
                item.placement = Some(Placement { set_id: sid_u, type_index: ti as u32, theta: 0.0, tx: c.x, ty: c.y });
            }
            _ => errs.push(format!("BAD_FORMAT: placement #{k} (circle {}) needs finite 'center':[x,y]", t.id)),
        },
        Shape::Poly(p) => {
            let Some(q) = obj.get("vertices").and_then(parse_pt_list) else {
                errs.push(format!("BAD_FORMAT: placement #{k} ({}) has no valid 'vertices'", t.id));
                return item;
            };
            if q.len() != p.len() {
                errs.push(format!("NOT_RIGID: placement #{k} ({}) has ({}, 2) vertices, expected ({}, 2)", t.id, q.len(), p.len()));
                return item;
            }
            if q.iter().any(|v| !v.x.is_finite() || !v.y.is_finite()) {
                errs.push(format!("BAD_FORMAT: placement #{k} ({}) non-finite vertex", t.id));
                return item;
            }
            let f = fit_rigid(p, &q);
            if !(f.res <= EPS) {
                errs.push(format!("NOT_RIGID: placement #{k} ({}) max deviation from rigid fit {:.3e} > {EPS}", t.id, f.res));
                return item;
            }
            let theta = f.ui.atan2(f.ur);
            // T = mq - u (mp - G)
            let (dx, dy) = (f.mp.x - t.centroid.x, f.mp.y - t.centroid.y);
            let tx = f.mq.x - (f.ur * dx - f.ui * dy);
            let ty = f.mq.y - (f.ur * dy + f.ui * dx);
            item.placement = Some(Placement { set_id: sid_u, type_index: ti as u32, theta, tx, ty });
            item.geom = Some(Geom::Poly(q));
        }
    }
    item
}

fn items_from_doc(inst: &Instance, out: &Value, errs: &mut Vec<String>) -> Vec<Item> {
    let tid: HashMap<&str, usize> = inst.pieces.iter().map(|t| (t.id.as_str(), t.index)).collect();
    let Some(arr) = out.get("placements").and_then(|p| p.as_array()) else {
        errs.push("BAD_FORMAT: missing 'placements' list".to_string());
        return vec![];
    };
    arr.iter().enumerate().map(|(k, it)| parse_item(inst, k, it, &tid, errs)).collect()
}

/// Python `recover_placements`: output JSON -> placements + error strings.
pub fn recover_placements(inst: &Instance, out: &Value) -> (Vec<Placement>, Vec<String>) {
    let mut errs = vec![];
    let items = items_from_doc(inst, out, &mut errs);
    (items.into_iter().filter_map(|i| i.placement).collect(), errs)
}

/// Validate an official output document (`{"placements":[...]}`).
pub fn validate(inst: &Instance, out: &Value) -> Report {
    let mut errors = vec![];
    let items = items_from_doc(inst, out, &mut errors);
    validate_items(inst, items, errors)
}

/// Validate an in-memory layout (infinite-precision vertices, set ids renumbered like the writer).
pub fn validate_layout(inst: &Instance, lay: &Layout) -> Report {
    let mut ids: HashMap<u32, i64> = HashMap::new();
    let items = lay
        .placements
        .iter()
        .map(|p| {
            let next = ids.len() as i64 + 1;
            let sid = *ids.entry(p.set_id).or_insert(next);
            let t = &inst.pieces[p.type_index as usize];
            let m = materialise(inst, p);
            Item {
                set_id: Some(sid),
                pid: Value::String(t.id.clone()).to_string(),
                ty: Some(t.index),
                geom: Some(if t.is_circle() { Geom::Circle(m[0]) } else { Geom::Poly(m) }),
                placement: Some(*p),
            }
        })
        .collect();
    validate_items(inst, items, vec![])
}

struct Meta {
    k: usize,
    ty: usize,
    bx: [f64; 4],
}

fn validate_items(inst: &Instance, items: Vec<Item>, mut errors: Vec<String>) -> Report {
    let (l, w) = (inst.l, inst.w);
    let mut meta: Vec<Meta> = vec![];
    let mut geoms: Vec<&Geom> = vec![];
    for (k, it) in items.iter().enumerate() {
        let (Some(ty), Some(g)) = (it.ty, it.geom.as_ref()) else { continue };
        let t = &inst.pieces[ty];
        let bx = match g {
            Geom::Circle(c) => {
                let r = t.radius().unwrap();
                [c.x - r, c.y - r, c.x + r, c.y + r]
            }
            Geom::Poly(q) => bbox(q),
        };
        meta.push(Meta { k, ty, bx });
        geoms.push(g);
    }
    // bounds
    for m in &meta {
        let b = m.bx;
        if b[0] < -EPS || b[1] < -EPS || b[2] > l + EPS || b[3] > w + EPS {
            errors.push(format!(
                "OUT_OF_SHEET: placement #{} ({}, set {}) bbox [{:.9},{:.9}]x[{:.9},{:.9}]",
                m.k,
                inst.pieces[m.ty].id,
                items[m.k].set_id.unwrap_or(0),
                b[0],
                b[2],
                b[1],
                b[3]
            ));
        }
    }
    // pairwise gap
    let n = meta.len();
    let mut min_gap: Option<f64> = None;
    let mut npairs = 0usize;
    if n > 1 {
        // broad phase (sweep on minx).  pair (i<j) is a candidate iff expanded(box_i) intersects box_j
        let mut order: Vec<usize> = (0..n).collect();
        order.sort_by(|&a, &b| meta[a].bx[0].total_cmp(&meta[b].bx[0]));
        let maxw = meta.iter().map(|m| m.bx[2] - m.bx[0]).fold(0.0, f64::max);
        let xs: Vec<f64> = order.iter().map(|&i| meta[i].bx[0]).collect();
        let mut cands: Vec<(u32, u32)> = vec![];
        for i in 0..n {
            let bi = meta[i].bx;
            let (lo_x, hi_x) = (bi[0] - BROAD_MARGIN - maxw - 1e-9, bi[2] + BROAD_MARGIN + 1e-9);
            let start = xs.partition_point(|&x| x < lo_x);
            for &j in &order[start..] {
                if meta[j].bx[0] > hi_x {
                    break;
                }
                if j <= i {
                    continue;
                }
                let bj = meta[j].bx;
                if bi[0] - BROAD_MARGIN <= bj[2]
                    && bj[0] <= bi[2] + BROAD_MARGIN
                    && bi[1] - BROAD_MARGIN <= bj[3]
                    && bj[1] <= bi[3] + BROAD_MARGIN
                {
                    cands.push((i as u32, j as u32));
                }
            }
        }
        cands.sort_unstable();
        npairs = cands.len();
        let mut run_min = f64::INFINITY;
        let mut bad: Vec<(usize, usize, f64)> = vec![];
        let mut n_bad = 0usize;
        for &(i, j) in &cands {
            let (i, j) = (i as usize, j as usize);
            let (ri, rj) = (inst.pieces[meta[i].ty].radius(), inst.pieces[meta[j].ty].radius());
            let gap = match (geoms[i], geoms[j]) {
                (Geom::Poly(a), Geom::Poly(b)) => {
                    let lb = bbox_dist(&meta[i].bx, &meta[j].bx);
                    if lb > run_min && lb > A_THR + 1e-9 {
                        continue; // cannot lower the minimum nor violate
                    }
                    exact_polygon_distance(a, b, run_min.max(A_THR + 1e-6))
                }
                (Geom::Circle(a), Geom::Circle(b)) => (a.x - b.x).hypot(a.y - b.y) - ri.unwrap() - rj.unwrap(),
                (Geom::Circle(c), Geom::Poly(p)) => point_polygon_distance(*c, p) - ri.unwrap(),
                (Geom::Poly(p), Geom::Circle(c)) => point_polygon_distance(*c, p) - rj.unwrap(),
            };
            if gap < run_min {
                run_min = gap;
            }
            if gap + DIST_SLACK < A_THR {
                n_bad += 1;
                if bad.len() < MAX_ERRORS {
                    bad.push((i, j, gap));
                }
            }
        }
        if npairs > 0 {
            min_gap = Some(run_min);
        }
        for (i, j, gap) in bad {
            let (a, b) = (meta[i].k, meta[j].k);
            errors.push(format!(
                "GAP_VIOLATION: placements #{a} ({}, set {}) and #{b} ({}, set {}) gap {gap:.9} < {A_THR}",
                inst.pieces[meta[i].ty].id,
                items[a].set_id.unwrap_or(0),
                inst.pieces[meta[j].ty].id,
                items[b].set_id.unwrap_or(0),
            ));
        }
        if n_bad > MAX_ERRORS {
            errors.push(format!("GAP_VIOLATION: ... and {} more", n_bad - MAX_ERRORS));
        }
    }
    // kit completeness (over every dict item with an int set_id)
    let mut cnt: BTreeMap<i64, HashMap<&str, u32>> = BTreeMap::new();
    for it in &items {
        if let Some(s) = it.set_id {
            *cnt.entry(s).or_default().entry(it.pid.as_str()).or_insert(0) += 1;
        }
    }
    let known: Vec<(String, u32)> = inst.pieces.iter().map(|t| (Value::String(t.id.clone()).to_string(), t.quantity)).collect();
    for (sid, c) in &cnt {
        let mut bad = vec![];
        for (key, q) in &known {
            let have = c.get(key.as_str()).copied().unwrap_or(0);
            if have != *q {
                bad.push(format!("{key}:{have}/{q}"));
            }
        }
        for (key, v) in c {
            if !known.iter().any(|(k2, _)| k2.as_str() == *key) {
                bad.push(format!("{key}:{v}/0"));
            }
        }
        if !bad.is_empty() {
            errors.push(format!("INCOMPLETE_KIT: set {sid}: {}", bad.join(", ")));
        }
    }
    let mut codes: BTreeMap<String, usize> = BTreeMap::new();
    for e in &errors {
        *codes.entry(e.split(':').next().unwrap_or("").to_string()).or_insert(0) += 1;
    }
    let valid = errors.is_empty();
    let n_errors = errors.len();
    errors.truncate(MAX_ERRORS);
    Report {
        valid,
        n: if valid { cnt.len() as u32 } else { 0 },
        min_gap,
        n_errors,
        codes,
        errors,
        n_pairs_checked: npairs,
        n_placements: items.len(),
    }
}
