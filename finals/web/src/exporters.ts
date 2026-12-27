import type { MarkerT, Plan, Input, Placement } from "./types";
import { bbox, centroid, sizesOf } from "./geometry";
import { TINT, sizeInk, setInk } from "./colors";
import { produced, sum, toResultFile } from "./metrics";
import { sortSizes } from "./sizes";

export const download = (name: string, text: string, mime: string) =>
  saveBlob(name, new Blob([text], { type: mime + ";charset=utf-8" }));
export function saveBlob(name: string, blob: Blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
/** A file name from a Vietnamese title: "Đơn hàng" -> "Don_hang". Marks are removed (đ and Đ do not decompose, so they are mapped by hand). */
export const safeName = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .replace(/[^\w.-]+/g, "_")
    .replace(/^_+|_+$/g, "") || "ket_qua";

export function resultJson(plan: Plan): string {
  return JSON.stringify(toResultFile(plan.markers));
}

const esc = (s: string) =>
  s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] as string);
const f1 = (n: number) => (Math.round(n * 100) / 100).toString();

export function niceStep(span: number, target: number): number {
  const raw = span / target;
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  const m = raw / p;
  return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
}

export interface SvgOpts {
  colorBy?: "size" | "set";
  labels?: boolean;
  x0?: number;
  x1?: number;
  ruler?: boolean;
  width?: string;
}
/** SVG of one marker, mm units, y axis flipped so y=0 is at the bottom. */
export function markerSvg(m: MarkerT, W: number, o: SvgOpts = {}): string {
  const L = Math.max(m.length_mm, 1);
  const x0 = o.x0 ?? 0,
    x1 = o.x1 ?? L;
  const pad = o.ruler === false ? 0 : Math.max(W * 0.08, 60);
  const rulerH = pad;
  const sp = W * 0.012;
  const vbW = x1 - x0,
    vbH = W + rulerH;
  const body: string[] = [];
  body.push(
    `<rect x="${x0}" y="${rulerH}" width="${vbW}" height="${W}" fill="#fff" stroke="#222" stroke-width="${W / 400}"/>`,
  );
  const fs = W / 40;
  for (const p of m.placements) {
    const b = bbox(p.vertices);
    if (b.x1 < x0 || b.x0 > x1) continue;
    const pts = p.vertices.map(([x, y]) => `${f1(x)},${f1(rulerH + W - y)}`).join(" ");
    const col = o.colorBy === "set" ? setInk(p.set_id) : sizeInk(p.size);
    body.push(
      `<polygon points="${pts}" fill="${col}" fill-opacity="${TINT}" stroke="${col}" stroke-width="${W / 600}" stroke-linejoin="round"/>`,
    );
    if (o.labels !== false && b.x1 - b.x0 > fs * 3.2 && b.y1 - b.y0 > fs * 1.6) {
      const c = centroid(p.vertices);
      body.push(
        `<text x="${f1(c[0])}" y="${f1(rulerH + W - c[1] + fs * 0.35)}" font-size="${fs}" text-anchor="middle" fill="#111" font-family="Inter Variable, Arial, sans-serif">${esc(p.piece_id)}</text>`,
      );
    }
  }
  if (o.ruler !== false) {
    const step = niceStep(vbW, 10);
    const sw = W / 500;
    body.push(`<line x1="${x0}" y1="${rulerH - 2}" x2="${x1}" y2="${rulerH - 2}" stroke="#444" stroke-width="${sw}"/>`);
    for (let x = Math.ceil(x0 / step) * step; x <= x1 + 1e-6; x += step) {
      body.push(
        `<line x1="${x}" y1="${rulerH - 2 - fs * 0.8}" x2="${x}" y2="${rulerH - 2}" stroke="#444" stroke-width="${sw}"/>`,
      );
      body.push(
        `<text x="${x}" y="${rulerH - 2 - fs * 1.1}" font-size="${fs}" text-anchor="middle" fill="#333" font-family="Inter Variable, Arial, sans-serif">${Math.round(x)}</text>`,
      );
    }
    body.push(
      `<text x="${x1 - 2}" y="${rulerH - 2 - fs * 1.1 - fs}" font-size="${fs}" text-anchor="end" fill="#555" font-family="Inter Variable, Arial, sans-serif">mm</text>`,
    );
  }
  const w = o.width ? ` width="${o.width}"` : "";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${x0 - sp} ${-sp} ${vbW + 2 * sp} ${vbH + 2 * sp}"${w} preserveAspectRatio="xMidYMid meet">${body.join("")}</svg>`;
}

/** DXF R12 layer names allow only A-Z, 0-9, _, - and $ (31 characters at most): one layer per size, and two sizes never share one. */
export function dxfLayers(sizes: Iterable<string>): Map<string, string> {
  const out = new Map<string, string>();
  const used = new Set<string>(["CLOTH"]);
  for (const s of sortSizes(new Set(sizes))) {
    const base = (
      "SIZE_" +
      s
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/gi, "D")
        .toUpperCase()
        .replace(/[^A-Z0-9_$-]/g, "_")
    ).slice(0, 28);
    let n = base,
      k = 1;
    while (used.has(n)) n = base + "_" + ++k;
    used.add(n);
    out.set(s, n);
  }
  return out;
}
const ACI: Record<string, number> = { S: 5, M: 2, L: 3, XL: 6 }; // blue, yellow, green, magenta like the screen colours
const ACI_MORE = [1, 4, 30, 150, 210, 52, 240, 96, 12, 170, 40, 190]; // for the other sizes: red, cyan and further distinct AutoCAD colours
/** DXF R12 with closed POLYLINEs (mm): the most widely accepted dialect for CAD/cutter software. One layer per size. */
export function markerDxf(m: MarkerT, W: number): string {
  const out: string[] = [];
  const add = (c: number, v: number | string) => out.push(String(c), String(v));
  const lay = dxfLayers(m.placements.map((p) => p.size));
  const layers = ["CLOTH", ...lay.values()];
  const f = (v: number) => v.toFixed(4);
  const aci = (l: string, i: number) =>
    l === "CLOTH" ? 8 : (ACI[[...lay.keys()][i - 1]] ?? ACI_MORE[(i - 1) % ACI_MORE.length]);
  add(0, "SECTION");
  add(2, "HEADER");
  add(9, "$ACADVER");
  add(1, "AC1009");
  add(0, "ENDSEC");
  add(0, "SECTION");
  add(2, "TABLES");
  add(0, "TABLE");
  add(2, "LAYER");
  add(70, layers.length);
  layers.forEach((l, i) => {
    add(0, "LAYER");
    add(2, l);
    add(70, 0);
    add(62, aci(l, i));
    add(6, "CONTINUOUS");
  });
  add(0, "ENDTAB");
  add(0, "ENDSEC");
  add(0, "SECTION");
  add(2, "ENTITIES");
  const poly = (layer: string, pts: [number, number][]) => {
    add(0, "POLYLINE");
    add(8, layer);
    add(66, 1);
    add(10, 0);
    add(20, 0);
    add(30, 0);
    add(70, 1);
    for (const [x, y] of pts) {
      add(0, "VERTEX");
      add(8, layer);
      add(10, f(x));
      add(20, f(y));
      add(30, 0);
    }
    add(0, "SEQEND");
    add(8, layer);
  };
  poly("CLOTH", [
    [0, 0],
    [m.length_mm, 0],
    [m.length_mm, W],
    [0, W],
  ]);
  for (const p of m.placements) poly(lay.get(p.size)!, p.vertices);
  add(0, "ENDSEC");
  add(0, "EOF");
  return out.join("\n") + "\n";
}

const csvCell = (v: string | number) => {
  const s = String(v);
  return /[",\n;]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
export function planCsv(plan: Plan, input: Input): string {
  const sizes = sizesOf(input);
  const rows: (string | number)[][] = [];
  rows.push(["Sơ đồ", ...sizes, "Số bàn trải", "Số lớp từng bàn", "Tổng số lớp", "Dài sơ đồ (m)", "Hiệu suất (%)"]);
  for (const m of plan.markers)
    rows.push([
      m.marker_id,
      ...sizes.map((s) => m.counts[s] || 0),
      m.spreads.length,
      m.spreads.join(" + "),
      sum(m.spreads),
      f1(m.length_mm / 1000),
      f1(m.efficiency),
    ]);
  const pr = produced(plan.markers, sizes);
  rows.push(["Sản xuất", ...sizes.map((s) => pr[s]), "", "", "", "", ""]);
  rows.push(["Đơn hàng", ...sizes.map((s) => input.order[s] || 0), "", "", "", "", ""]);
  rows.push([]);
  const mt = plan.metrics;
  rows.push(["Chỉ tiêu", "Giá trị", "Đơn vị"]);
  rows.push(["Số lượng sơ đồ", mt.n_markers, "sơ đồ"], ["Số bàn trải", mt.n_spreads, "bàn"]);
  for (const m of plan.markers) rows.push([`Chiều dài sơ đồ ${m.marker_id}`, f1(m.length_mm / 1000), "m"]);
  rows.push(
    ["Hiệu suất giác sơ đồ (toàn đơn)", f1(mt.efficiency), "%"],
    ["Tổng lượng vải sử dụng", f1(mt.total_fabric_m), "m"],
    ["Định mức bình quân", (Math.round(mt.consumption_avg_m * 10000) / 10000).toString(), "m/sản phẩm"],
  );
  for (const s of sizes)
    if (mt.consumption_by_size[s] !== undefined)
      rows.push([`Định mức cỡ ${s}`, (Math.round(mt.consumption_by_size[s] * 10000) / 10000).toString(), "m/sản phẩm"]);
  rows.push(["Lượng vải thừa", f1(mt.waste_m), "m"], ["Thời gian xử lý", f1(mt.time_min), "phút"]);
  const src = (v: string) => (v === "user" ? "người dùng nhập" : "phần mềm đề xuất");
  rows.push(
    ["Số lớp tối đa", plan.suggested.max_layers ?? "", src(plan.suggested_source.max_layers)],
    ["Số bộ tối đa", plan.suggested.max_sets ?? "", src(plan.suggested_source.max_sets)],
    ["Chiều dài bàn cắt (mm)", plan.suggested.max_length ?? "", src(plan.suggested_source.max_length)],
  );
  return "\ufeff" + rows.map((r) => r.map(csvCell).join(",")).join("\r\n") + "\r\n";
}
export type { Placement };
