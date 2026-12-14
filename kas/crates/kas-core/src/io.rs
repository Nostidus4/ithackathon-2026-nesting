//! Official input parsing and output writing.

use crate::geom::{bbox, poly_area_centroid};
use crate::model::*;
use anyhow::{Context, Result, bail};
use serde_json::Value;
use std::io::Write;
use std::path::Path;

fn num(v: &Value, what: &str) -> Result<f64> {
    let x = v.as_f64().with_context(|| format!("{what}: not a number"))?;
    if !x.is_finite() {
        bail!("{what}: not finite");
    }
    Ok(x)
}

fn id_string(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        other => other.to_string(),
    }
}

/// Parse the official input JSON `{"L","W","pieces":[{"id","quantity","vertices"|"radius"}]}`.
/// Never panics on malformed input (returns an error).
pub fn parse_instance(json: &[u8], name: &str) -> Result<Instance> {
    let d: Value = serde_json::from_slice(json).context("input is not valid JSON")?;
    let l = num(d.get("L").context("missing L")?, "L")?;
    let w = num(d.get("W").context("missing W")?, "W")?;
    if !(l > 0.0 && w > 0.0) {
        bail!("L and W must be positive");
    }
    let arr = d.get("pieces").and_then(|p| p.as_array()).context("missing 'pieces' array")?;
    if arr.is_empty() {
        bail!("no pieces");
    }
    let mut pieces = Vec::with_capacity(arr.len());
    for (i, p) in arr.iter().enumerate() {
        let id = id_string(p.get("id").with_context(|| format!("piece #{i}: missing id"))?);
        let q = p
            .get("quantity")
            .and_then(|q| q.as_u64().or_else(|| q.as_f64().filter(|f| f.fract() == 0.0 && *f >= 0.0).map(|f| f as u64)))
            .with_context(|| format!("piece {id}: bad quantity"))?;
        if q == 0 || q > 1_000_000 {
            bail!("piece {id}: quantity out of range");
        }
        if let Some(r) = p.get("radius") {
            let r = num(r, "radius")?;
            if r <= 0.0 {
                bail!("piece {id}: radius must be positive");
            }
            pieces.push(PieceType {
                index: i,
                id,
                quantity: q as u32,
                shape: Shape::Circle { r },
                area: std::f64::consts::PI * r * r,
                centroid: P2::new(0.0, 0.0),
                rmax: r,
                bbox: [-r, -r, r, r],
            });
        } else {
            let va = p
                .get("vertices")
                .and_then(|v| v.as_array())
                .with_context(|| format!("piece {id}: missing vertices/radius"))?;
            if va.len() < 3 || va.len() > 100_000 {
                bail!("piece {id}: needs 3..100000 vertices");
            }
            let mut v = Vec::with_capacity(va.len());
            for pt in va {
                let a = pt.as_array().filter(|a| a.len() == 2).with_context(|| format!("piece {id}: bad vertex"))?;
                v.push(P2::new(num(&a[0], "vertex x")?, num(&a[1], "vertex y")?));
            }
            let (area, g) = poly_area_centroid(&v);
            if !(area > 0.0) {
                bail!("piece {id}: zero area");
            }
            let rmax = v.iter().map(|p| (p.x - g.x).hypot(p.y - g.y)).fold(0.0, f64::max);
            let bb = bbox(&v);
            pieces.push(PieceType { index: i, id, quantity: q as u32, shape: Shape::Poly(v), area, centroid: g, rmax, bbox: bb });
        }
    }
    let a_set: f64 = pieces.iter().map(|p| p.quantity as f64 * p.area).sum();
    let ub = ((l * w) / a_set + 1e-9).floor().max(0.0) as u32;
    Ok(Instance { name: name.to_string(), l, w, pieces, a_set, ub })
}

pub fn load_instance(path: &Path) -> Result<Instance> {
    let b = std::fs::read(path).with_context(|| format!("reading {}", path.display()))?;
    let name = path.file_stem().map(|s| s.to_string_lossy().into_owned()).unwrap_or_default();
    parse_instance(&b, &name)
}

/// Circumscribed regular m-gon (area >= circle), radius r/cos(pi/m).
pub fn circle_to_polygon(c: P2, r: f64, m: usize) -> Vec<P2> {
    let rr = r / (std::f64::consts::PI / m as f64).cos();
    (0..m)
        .map(|k| {
            let a = 2.0 * std::f64::consts::PI * k as f64 / m as f64;
            P2::new(c.x + rr * a.cos(), c.y + rr * a.sin())
        })
        .collect()
}

/// Python `json.dumps(str)` (ensure_ascii).
fn json_str(s: &str) -> String {
    let mut o = String::with_capacity(s.len() + 2);
    o.push('"');
    for ch in s.chars() {
        match ch {
            '"' => o.push_str("\\\""),
            '\\' => o.push_str("\\\\"),
            '\n' => o.push_str("\\n"),
            '\r' => o.push_str("\\r"),
            '\t' => o.push_str("\\t"),
            '\u{8}' => o.push_str("\\b"),
            '\u{c}' => o.push_str("\\f"),
            c if (c as u32) < 0x20 || (c as u32) > 0x7f => {
                let mut buf = [0u16; 2];
                for u in c.encode_utf16(&mut buf) {
                    o.push_str(&format!("\\u{:04x}", u));
                }
            }
            c => o.push(c),
        }
    }
    o.push('"');
    o
}

/// Byte-identical to Python `solution.format_output(to_json_dict(inst, decimals))`.
pub fn write_output<W: Write>(inst: &Instance, lay: &Layout, w: &mut W, decimals: usize) -> std::io::Result<()> {
    let mut ids: std::collections::HashMap<u32, u32> = std::collections::HashMap::new();
    let mut s = String::with_capacity(lay.placements.len() * 700 + 32);
    s.push_str("{\"placements\":[\n");
    for (k, p) in lay.placements.iter().enumerate() {
        let next = ids.len() as u32 + 1;
        let sid = *ids.entry(p.set_id).or_insert(next);
        let t = &inst.pieces[p.type_index as usize];
        if k > 0 {
            s.push_str(",\n");
        }
        s.push_str(&format!("{{\"set_id\":{},\"piece_id\":{},", sid, json_str(&t.id)));
        if t.is_circle() {
            s.push_str(&format!("\"center\":[{:.d$},{:.d$}]}}", p.tx, p.ty, d = decimals));
        } else {
            s.push_str("\"vertices\":[");
            for (i, v) in materialise(inst, p).iter().enumerate() {
                if i > 0 {
                    s.push(',');
                }
                s.push_str(&format!("[{:.d$},{:.d$}]", v.x, v.y, d = decimals));
            }
            s.push_str("]}");
        }
    }
    s.push_str("\n]}\n");
    w.write_all(s.as_bytes())
}

pub fn output_to_string(inst: &Instance, lay: &Layout, decimals: usize) -> String {
    let mut v = Vec::new();
    write_output(inst, lay, &mut v, decimals).expect("vec write");
    String::from_utf8(v).expect("utf8")
}

/// Write to `path.tmp.<pid>`, fsync, rename (atomic replace).
pub fn write_atomic(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(format!(".tmp{}", std::process::id()));
    let tmp = std::path::PathBuf::from(tmp);
    {
        let mut f = std::fs::File::create(&tmp)?;
        f.write_all(bytes)?;
        f.sync_all()?;
    }
    std::fs::rename(&tmp, path)
}

/// Parse an output document like Python's `json.load`: bare `NaN` / `Infinity` / `-Infinity` tokens
/// are accepted (they become `null`, which the validator reports as a bad vertex).
pub fn parse_output_json(bytes: &[u8]) -> Result<Value> {
    if let Ok(v) = serde_json::from_slice::<Value>(bytes) {
        return Ok(v);
    }
    let text = std::str::from_utf8(bytes).context("output is not UTF-8")?;
    let mut out = String::with_capacity(text.len());
    let (mut in_str, mut esc) = (false, false);
    let b = text.as_bytes();
    let mut i = 0;
    while i < b.len() {
        let c = b[i] as char;
        if in_str {
            out.push(c);
            if esc {
                esc = false;
            } else if c == '\\' {
                esc = true;
            } else if c == '"' {
                in_str = false;
            }
            i += 1;
            continue;
        }
        if c == '"' {
            in_str = true;
            out.push(c);
            i += 1;
            continue;
        }
        let rest = &text[i..];
        if let Some(r) = ["-Infinity", "Infinity", "NaN"].iter().find(|t| rest.starts_with(**t)) {
            out.push_str("null");
            i += r.len();
            continue;
        }
        out.push(c);
        i += 1;
    }
    serde_json::from_str(&out).context("output is not valid JSON")
}
