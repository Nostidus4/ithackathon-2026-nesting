import type { Input, InPiece, Pt } from "./types";
import { sizesOf, area } from "./geometry";

export interface ParseResult { input?: Input; errors: string[] }

/** Parse and validate exam-format input. Never throws. */
export function parseInput(text: string): ParseResult {
  let raw: unknown;
  try { raw = JSON.parse(text); } catch (e) {
    const m = String((e as Error).message || e);
    return { errors: ["Không đọc được JSON: " + m.replace(/^JSON\.parse: /, "") + ". Hãy kiểm tra dấu ngoặc, dấu phẩy và dấu nháy."] };
  }
  return checkInput(raw);
}
export function checkInput(raw: unknown): ParseResult {
  const errors: string[] = [];
  const o = raw as Record<string, unknown> | null;
  if (!o || typeof o !== "object" || Array.isArray(o)) return { errors: ["Gốc của file phải là một đối tượng JSON có các khóa W, order, pieces."] };
  const W = o.W;
  if (typeof W !== "number" || !isFinite(W) || W <= 0) errors.push("W (khổ vải) phải là số dương (mm).");
  const order = o.order as Record<string, unknown> | undefined;
  const ord: Record<string, number> = {};
  if (!order || typeof order !== "object" || Array.isArray(order)) errors.push("order phải là đối tượng dạng {\"S\": 100, \"M\": 200, ...}.");
  else {
    for (const [k, v] of Object.entries(order)) {
      if (typeof v !== "number" || !Number.isInteger(v) || v < 0) errors.push(`order.${k} phải là số nguyên không âm (hiện là ${JSON.stringify(v)}).`);
      else ord[k] = v;
    }
    if (Object.keys(ord).length === 0 && errors.length === 0) errors.push("order không có cỡ nào.");
    else if (Object.values(ord).every((v) => v === 0) && errors.length === 0) errors.push("order: tất cả số lượng đều bằng 0, không có gì để cắt.");
  }
  const pcs: InPiece[] = [];
  if (!Array.isArray(o.pieces)) errors.push("pieces phải là danh sách các chi tiết rập.");
  else {
    if (o.pieces.length === 0) errors.push("pieces đang rỗng.");
    o.pieces.forEach((p, i) => {
      const w = `pieces[${i}]`;
      if (!p || typeof p !== "object") { errors.push(`${w} không phải đối tượng.`); return; }
      const q = p as Record<string, unknown>;
      let ok = true;
      if (typeof q.id !== "string" || !q.id) { errors.push(`${w}: thiếu id (tên chi tiết).`); ok = false; }
      if (typeof q.size !== "string" || !q.size) { errors.push(`${w}: thiếu size (cỡ).`); ok = false; }
      if (typeof q.quantity !== "number" || !Number.isInteger(q.quantity) || q.quantity < 1) { errors.push(`${w} (${String(q.id)}): quantity phải là số nguyên từ 1 trở lên.`); ok = false; }
      const vs = q.vertices;
      if (!Array.isArray(vs) || vs.length < 3) { errors.push(`${w} (${String(q.id)} ${String(q.size)}): vertices cần ít nhất 3 đỉnh.`); ok = false; }
      else if (!vs.every((v) => Array.isArray(v) && v.length === 2 && typeof v[0] === "number" && typeof v[1] === "number" && isFinite(v[0]) && isFinite(v[1]))) {
        errors.push(`${w} (${String(q.id)} ${String(q.size)}): mỗi đỉnh phải là cặp số [x, y].`); ok = false;
      }
      if (ok) {
        const v = vs as Pt[];
        if (area(v) < 1e-6) { errors.push(`${w} (${String(q.id)} ${String(q.size)}): diện tích bằng 0, hình dạng suy biến.`); }
        else pcs.push({ id: q.id as string, size: q.size as string, quantity: q.quantity as number, vertices: v });
      }
    });
  }
  if (errors.length) return { errors: errors.length > 12 ? [...errors.slice(0, 12), `... và ${errors.length - 12} lỗi khác.`] : errors };
  const input: Input = { W: W as number, order: ord, pieces: pcs };
  for (const s of Object.keys(ord)) if (ord[s] > 0 && !pcs.some((p) => p.size === s)) errors.push(`Cỡ ${s} có trong đơn hàng nhưng không có chi tiết rập nào.`);
  return { input, errors };
}

export interface SetCheck { size: string; missing: { id: string; quantity: number }[]; qtyDiff: { id: string; have: number; ref: number }[]; none: boolean }
/** "Kiểm tra đủ bộ" at input level: sizes in the order that lack pieces other sizes have. */
export function checkSets(input: Input): SetCheck[] {
  const sizes = sizesOf(input).filter((s) => (input.order[s] || 0) > 0);
  const per = new Map<string, Map<string, number>>();
  for (const s of sizes) per.set(s, new Map());
  for (const p of input.pieces) per.get(p.size)?.set(p.id, (per.get(p.size)?.get(p.id) || 0) + p.quantity);
  const all = new Map<string, number>();
  for (const m of per.values()) for (const [id, q] of m) all.set(id, Math.max(all.get(id) || 0, q));
  return sizes.map((s) => {
    const m = per.get(s)!;
    const missing: SetCheck["missing"] = [], qtyDiff: SetCheck["qtyDiff"] = [];
    for (const [id, q] of all) { if (!m.has(id)) missing.push({ id, quantity: q }); else if (m.get(id)! !== q) qtyDiff.push({ id, have: m.get(id)!, ref: q }); }
    return { size: s, missing, qtyDiff, none: m.size === 0 };
  }).filter((c) => c.missing.length || c.qtyDiff.length || c.none);
}
