/** Read a number typed by a person writing Vietnamese. One helper for every number field.
 *  "8000", "8.000", "8,000", "8 000" all mean 8000 (a separator followed by exactly three digits is a thousands separator);
 *  "8,5" and "8.5" mean 8.5; "1.234,5" means 1234.5. Letters, exponents ("1e3"), hex ("0x10"), signs are refused. */
export type NumResult = { empty: true } | { empty?: false; value: number } | { empty?: false; error: string };

const GROUP = /^[1-9]\d{0,2}([.,\u00a0\u202f ]\d{3})+$/;               // 8.000  1,234,567  1 234
const GROUP_DEC_COMMA = /^[1-9]\d{0,2}(\.\d{3})+,\d+$/;                // 1.234,5
const GROUP_DEC_POINT = /^[1-9]\d{0,2}(,\d{3})+\.\d+$/;                // 1,234.5
const PLAIN = /^\d+([.,]\d+)?$/;                                       // 8000  8,5  0,500

export function parseNum(text: string, opt: { integer?: boolean; min?: number; max?: number } = {}): NumResult {
  const t = text.trim();
  if (t === "") return { empty: true };
  let v: number;
  if (GROUP.test(t)) v = Number(t.replace(/[.,\u00a0\u202f ]/g, ""));
  else if (GROUP_DEC_COMMA.test(t)) v = Number(t.replace(/\./g, "").replace(",", "."));
  else if (GROUP_DEC_POINT.test(t)) v = Number(t.replace(/,/g, ""));
  else if (PLAIN.test(t)) v = Number(t.replace(",", "."));
  else if (/^-/.test(t)) return { error: "Số không được âm." };
  else return { error: "Chỉ nhập chữ số, ví dụ 8000 hoặc 8.000 (dấu chấm hoặc phẩy tách hàng nghìn)." };
  if (!Number.isFinite(v)) return { error: "Số quá lớn." };
  if (opt.integer && !Number.isInteger(v)) return { error: "Phải là số nguyên." };
  if (opt.min != null && v < opt.min) return { error: opt.min > 0 ? `Phải từ ${opt.min} trở lên.` : "Số không được âm." };
  if (opt.max != null && v > opt.max) return { error: `Không được vượt quá ${opt.max.toLocaleString("vi-VN")}.` };
  return { value: v };
}
/** Number or null (empty or not understood). */
export const numOrNull = (text: string, opt?: Parameters<typeof parseNum>[1]): number | null => { const r = parseNum(text, opt); return "value" in r ? r.value : null; };

/** The validator writes numbers with a point ("50.2 mm"); the app writes a decimal comma like the rest of the screen. */
export const viDecimals = (s: string) => s.replace(/(\d)\.(\d)/g, "$1,$2");
/** Apply it to every validation message inside a server answer (a job state, a plan, a check result). */
export function localizeValidation<T>(x: T): T {
  const fix = (v: { errors?: { message?: string }[] } | null | undefined) => { for (const e of v?.errors ?? []) if (typeof e.message === "string") e.message = viDecimals(e.message); };
  const o = x as unknown as { errors?: { message?: string }[]; plans?: { validation?: { errors?: { message?: string }[] } }[]; plan?: { validation?: { errors?: { message?: string }[] } }; validation?: { errors?: { message?: string }[] } };
  if (o && typeof o === "object") { fix(o); fix(o.validation); fix(o.plan?.validation); for (const p of o.plans ?? []) fix(p.validation); }
  return x;
}
