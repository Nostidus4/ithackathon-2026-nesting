import type { Input, InPiece, Pt } from "./types";
import { sizesOf, area } from "./geometry";
import { SizeError, sizeName, unify } from "./sizes";

/** The server refuses anything outside these bounds (server/schemas.py); checking here gives a clear message before sending. */
export const BOUNDS = {
  maxCloth: 20_000,
  maxOrder: 1_000_000,
  maxQuantity: 200,
  maxPieces: 400,
  maxVertices: 2000,
  maxIdLen: 64,
} as const;
/** `notes`: quiet information for the user, for example which spellings of one size were joined. */
export interface ParseResult {
  input?: Input;
  errors: string[];
  notes?: string[];
}
const sizeMsg = (e: unknown) => (e instanceof SizeError ? e.message : String(e));

/** Parse and validate exam-format input. Never throws. */
export const stripBom = (t: string) => (t.charCodeAt(0) === 0xfeff ? t.slice(1) : t);
export function parseInput(text: string): ParseResult {
  let raw: unknown;
  try {
    raw = JSON.parse(stripBom(text));
  } catch (e) {
    if (!stripBom(text).trim()) return { errors: ["File rỗng, chưa có dữ liệu đơn hàng."] };
    const m = String((e as Error).message || e);
    const at = /line (\d+) column (\d+)/.exec(m);
    return {
      errors: [
        `File JSON bị lỗi${at ? ` ở dòng ${at[1]}, cột ${at[2]}` : /end of/i.test(m) ? ", nội dung bị cắt giữa chừng" : ""}. Hãy kiểm tra dấu ngoặc, dấu phẩy và dấu nháy.`,
      ],
    };
  }
  return checkInput(raw);
}
export function checkInput(raw: unknown): ParseResult {
  const errors: string[] = [];
  const o = raw as Record<string, unknown> | null;
  if (!o || typeof o !== "object" || Array.isArray(o))
    return { errors: ["Gốc của file phải là một đối tượng JSON có các khóa W, order, pieces."] };
  const W = o.W;
  if (typeof W !== "number" || !isFinite(W) || W <= 0) errors.push("W (khổ vải) phải là số dương (mm).");
  else if (W > BOUNDS.maxCloth) errors.push(`W (khổ vải) là ${W} mm, lớn quá. Tối đa ${BOUNDS.maxCloth} mm.`);
  const order = o.order as Record<string, unknown> | undefined;
  const ord: Record<string, number> = {};
  if (!order || typeof order !== "object" || Array.isArray(order))
    errors.push('order phải là đối tượng dạng {"S": 100, "M": 200, ...}.');
  else {
    for (const [k, v] of Object.entries(order)) {
      let nk: string;
      try {
        nk = sizeName(k);
      } catch (e) {
        errors.push(`order: ${sizeMsg(e)}`);
        continue;
      }
      if (typeof v === "number" && Number.isInteger(v) && v > BOUNDS.maxOrder) {
        errors.push(`order.${nk} là ${v}, lớn quá. Tối đa ${BOUNDS.maxOrder.toLocaleString("vi-VN")} sản phẩm mỗi cỡ.`);
        continue;
      }
      if (typeof v !== "number" || !Number.isInteger(v) || v < 0)
        errors.push(`order.${nk} phải là số nguyên không âm (hiện là ${JSON.stringify(v)}).`);
      else ord[nk] = v;
    }
    if (Object.keys(ord).length === 0 && errors.length === 0) errors.push("order không có cỡ nào.");
    else if (Object.values(ord).every((v) => v === 0) && errors.length === 0)
      errors.push("order: tất cả số lượng đều bằng 0, không có gì để cắt.");
  }
  const pcs: InPiece[] = [];
  if (!Array.isArray(o.pieces)) errors.push("pieces phải là danh sách các chi tiết rập.");
  else {
    if (o.pieces.length === 0) errors.push("pieces đang rỗng.");
    if (o.pieces.length > BOUNDS.maxPieces)
      errors.push(
        `pieces có ${o.pieces.length} dòng, nhiều quá. Tối đa ${BOUNDS.maxPieces} chi tiết rập (cộng mọi cỡ).`,
      );
    o.pieces.forEach((p, i) => {
      const w = `pieces[${i}]`;
      if (!p || typeof p !== "object") {
        errors.push(`${w} không phải đối tượng.`);
        return;
      }
      const q = p as Record<string, unknown>;
      let ok = true;
      if (typeof q.id !== "string" || !q.id) {
        errors.push(`${w}: thiếu id (tên chi tiết).`);
        ok = false;
      }
      if (typeof q.id === "string" && q.id.length > BOUNDS.maxIdLen) {
        errors.push(`${w}: id dài quá ${BOUNDS.maxIdLen} ký tự.`);
        ok = false;
      }
      let sz = "";
      if (q.size === undefined || q.size === null || q.size === "") {
        errors.push(`${w}: thiếu size (cỡ).`);
        ok = false;
      } else {
        try {
          sz = sizeName(q.size);
        } catch (e) {
          errors.push(`${w} (${String(q.id)}): ${sizeMsg(e)}`);
          ok = false;
        }
      }
      if (typeof q.quantity !== "number" || !Number.isInteger(q.quantity) || q.quantity < 1) {
        errors.push(`${w} (${String(q.id)}): quantity phải là số nguyên từ 1 trở lên.`);
        ok = false;
      } else if (q.quantity > BOUNDS.maxQuantity) {
        errors.push(
          `${w} (${String(q.id)}): quantity là ${q.quantity}, lớn quá. Tối đa ${BOUNDS.maxQuantity} cái mỗi bộ.`,
        );
        ok = false;
      }
      const vs = q.vertices;
      if (!Array.isArray(vs) || vs.length < 3) {
        errors.push(`${w} (${String(q.id)} ${String(q.size)}): vertices cần ít nhất 3 đỉnh.`);
        ok = false;
      } else if (vs.length > BOUNDS.maxVertices) {
        errors.push(
          `${w} (${String(q.id)} ${String(q.size)}): có ${vs.length} đỉnh, nhiều quá. Tối đa ${BOUNDS.maxVertices}.`,
        );
        ok = false;
      } else if (
        !vs.every(
          (v) =>
            Array.isArray(v) &&
            v.length === 2 &&
            typeof v[0] === "number" &&
            typeof v[1] === "number" &&
            isFinite(v[0]) &&
            isFinite(v[1]),
        )
      ) {
        errors.push(`${w} (${String(q.id)} ${String(q.size)}): mỗi đỉnh phải là cặp số [x, y].`);
        ok = false;
      }
      if (ok) {
        const v = vs as Pt[];
        if (area(v) < 1e-6) {
          errors.push(
            `${w} (${String(q.id)} ${String(q.size)}): diện tích bằng 0. Các đỉnh thẳng hàng hoặc đường viền tự cắt chéo nhau.`,
          );
        } else pcs.push({ id: q.id as string, size: sz, quantity: q.quantity as number, vertices: v });
      }
    });
  }
  if (errors.length)
    return { errors: errors.length > 12 ? [...errors.slice(0, 12), `... và ${errors.length - 12} lỗi khác.`] : errors };
  let input: Input;
  const before = pcs.map((p) => p.size);
  try {
    input = unify({ W: W as number, order: ord, pieces: pcs });
  } catch (e) {
    return { errors: [sizeMsg(e)] };
  }
  const notes: string[] = [];
  const said = new Set<string>();
  input.pieces.forEach((p, i) => {
    if (p.size !== before[i] && !said.has(before[i])) {
      said.add(before[i]);
      notes.push(`Đã hiểu «${before[i]}» trong bộ rập là cỡ ${p.size} của đơn hàng.`);
    }
  });
  for (const s of Object.keys(input.order))
    if (input.order[s] > 0 && !input.pieces.some((p) => p.size === s))
      errors.push(`Cỡ ${s} có trong đơn hàng nhưng không có chi tiết rập nào.`);
  return { input, errors, notes };
}

export interface SetCheck {
  size: string;
  missing: { id: string; quantity: number }[];
  qtyDiff: { id: string; have: number; ref: number }[];
  none: boolean;
}
/** "Kiểm tra đủ bộ" at input level: sizes in the order that lack pieces other sizes have. */
export function checkSets(input: Input): SetCheck[] {
  const sizes = sizesOf(input).filter((s) => (input.order[s] || 0) > 0);
  const per = new Map<string, Map<string, number>>();
  for (const s of sizes) per.set(s, new Map());
  for (const p of input.pieces) per.get(p.size)?.set(p.id, (per.get(p.size)?.get(p.id) || 0) + p.quantity);
  const all = new Map<string, number>();
  for (const m of per.values()) for (const [id, q] of m) all.set(id, Math.max(all.get(id) || 0, q));
  return sizes
    .map((s) => {
      const m = per.get(s)!;
      const missing: SetCheck["missing"] = [],
        qtyDiff: SetCheck["qtyDiff"] = [];
      for (const [id, q] of all) {
        if (!m.has(id)) missing.push({ id, quantity: q });
        else if (m.get(id)! !== q) qtyDiff.push({ id, have: m.get(id)!, ref: q });
      }
      return { size: s, missing, qtyDiff, none: m.size === 0 };
    })
    .filter((c) => c.missing.length || c.qtyDiff.length || c.none);
}
