/** Fabric cost: money from the plan's own metres. Pure arithmetic, no React, no invented price. */
import { parseNum } from "./numParse";

export type Parsed =
  { empty: true } | { value: number; error?: undefined; empty?: false } | { error: string; empty?: false };

/** Price per metre in dong: "60000", "60.000", "60 000", "60k", "60,5k" (= 60.500). Empty, zero, negative and text are refused. */
export function parsePrice(text: string): Parsed {
  const t = text.trim().replace(/\s*(đ|vnđ|vnd|d)(\s*\/\s*m)?$/i, "");
  if (t === "") return { empty: true };
  const k = /^(.+?)\s*k$/i.exec(t);
  const r = parseNum(k ? k[1] : t);
  if ("empty" in r && r.empty) return { empty: true };
  if (!("value" in r))
    return {
      error: /âm|-/.test(r.error) || /^-/.test(t) ? "Giá vải phải lớn hơn 0." : "Nhập số, ví dụ 60.000 hoặc 60k.",
    };
  const v = k ? Math.round(r.value * 1000) : r.value;
  if (!(v > 0)) return { error: "Giá vải phải lớn hơn 0." };
  if (v > 100_000_000) return { error: "Giá vải mỗi mét quá lớn, kiểm tra lại số." };
  return { value: v };
}

/** Efficiency the workshop reaches today, in percent: 40 to 99,9. */
export function parseEff(text: string): Parsed {
  const r = parseNum(text);
  if ("empty" in r && r.empty) return { empty: true };
  if (!("value" in r)) return { error: "Nhập số từ 40 đến 99,9, ví dụ 78." };
  if (r.value < 40 || r.value > 99.9) return { error: "Hiệu suất phải từ 40 đến 99,9." };
  return { value: r.value };
}

export interface PlanMetrics {
  total_fabric_m: number;
  waste_m: number;
}
export interface PlanMoney {
  fabric: number;
  perProduct: number | null;
  waste: number;
  vsCheapest: number;
}

/** Money for each plan from its own metres. `vsCheapest` is the extra money against the plan with the least fabric (0 for that plan). */
export function planMoney(plans: PlanMetrics[], price: number, products: number): PlanMoney[] {
  const cost = plans.map((p) => p.total_fabric_m * price);
  const low = cost.length ? Math.min(...cost) : 0;
  return plans.map((p, i) => ({
    fabric: cost[i],
    perProduct: products > 0 ? cost[i] / products : null,
    waste: p.waste_m * price,
    vsCheapest: cost[i] - low,
  }));
}

/** Fabric the workshop would use at its own efficiency: total piece area (mm2) / (cloth width mm x efficiency), in metres. */
export const fabricAtEfficiency = (areaMm2: number, widthMm: number, effPct: number) =>
  areaMm2 / (widthMm * (effPct / 100)) / 1000;

/** Saving of a plan against the workshop's efficiency: positive means this plan uses less fabric. */
export function savingAt(areaMm2: number, widthMm: number, effPct: number, planMetres: number, price: number) {
  const metres = fabricAtEfficiency(areaMm2, widthMm, effPct) - planMetres;
  return { metres, money: metres * price, worse: metres < 0 };
}

/** 1.234.567 đ (rounded to a whole dong). */
export const dong = (v: number) => Math.round(v).toLocaleString("vi-VN") + " đ";
/** Compact only above one billion; the exact value stays in the title. */
export function dongShort(v: number): string {
  const a = Math.abs(Math.round(v));
  if (a < 1e9) return dong(v);
  return (v / 1e9).toLocaleString("vi-VN", { maximumFractionDigits: 2 }) + " tỷ đ";
}
export const signedDong = (v: number) => (Math.round(v) > 0 ? "+" : Math.round(v) < 0 ? "−" : "") + dong(Math.abs(v));

const KEY = "nep.cost.v1";
export interface SavedCost {
  price: string;
  eff: string;
}
export function loadCost(): SavedCost {
  try {
    const o = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return { price: typeof o?.price === "string" ? o.price : "", eff: typeof o?.eff === "string" ? o.eff : "" };
  } catch {
    return { price: "", eff: "" };
  }
}
export function saveCost(c: SavedCost) {
  try {
    localStorage.setItem(KEY, JSON.stringify(c));
  } catch {
    /* private mode */
  }
}
