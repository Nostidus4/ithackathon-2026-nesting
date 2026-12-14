import { useEffect, useMemo, useState } from "react";
import { Card, Kpi, Note } from "../components/ui";
import { LayoutView, HOME, type View } from "../components/LayoutView";
import type { Drawable } from "../types";
import { fmt } from "../data";

interface Report {
  dr: Drawable; nKits: number; complete: number; incomplete: string[]; ub: number; areaKit: number; xmax: number; placements: number;
  oob: string[]; unknown: string[]; errors: string[];
}

function area(v: number[][]) { let a = 0; for (let i = 0; i < v.length; i++) { const [x1, y1] = v[i], [x2, y2] = v[(i + 1) % v.length]; a += x1 * y2 - x2 * y1; } return Math.abs(a) / 2; }
const isPt = (p: any) => Array.isArray(p) && p.length === 2 && p.every((x) => typeof x === "number" && Number.isFinite(x));

export function analyse(inp: any, out: any): Report {
  const errors: string[] = [];
  if (!inp || !Array.isArray(inp.pieces)) errors.push("Input thiếu mảng 'pieces'.");
  if (!out || !Array.isArray(out.placements)) errors.push("Output thiếu mảng 'placements'.");
  const L = Number(inp?.L) || 6000, W = Number(inp?.W) || 1500;
  const types = new Map<string, { q: number; a: number }>();
  let areaKit = 0;
  for (const p of inp?.pieces ?? []) {
    const a = p.radius != null ? Math.PI * p.radius * p.radius : Array.isArray(p.vertices) ? area(p.vertices) : 0;
    types.set(String(p.id), { q: Number(p.quantity) || 0, a }); areaKit += (Number(p.quantity) || 0) * a;
  }
  const ub = areaKit > 0 ? Math.floor((L * W) / areaKit + 1e-9) : 0;
  const kits = new Map<number, Map<string, number>>();
  const oob: string[] = [], unknown: string[] = [];
  const defs: Drawable["defs"] = []; const items: Drawable["items"] = [];
  let xmax = 0;
  const kitIdx = new Map<number, number>();
  for (const [k, pl] of (out?.placements ?? []).entries()) {
    const pid = String(pl.piece_id), kit = Number(pl.set_id);
    if (!types.has(pid)) { if (unknown.length < 5) unknown.push(`placement #${k}: piece_id "${pid}" không có trong input`); continue; }
    if (!kitIdx.has(kit)) kitIdx.set(kit, kitIdx.size + 1);
    const m = kits.get(kit) ?? new Map(); m.set(pid, (m.get(pid) ?? 0) + 1); kits.set(kit, m);
    const spec = (inp.pieces as any[]).find((p) => String(p.id) === pid);
    if (spec.radius != null && isPt(pl.center)) {
      const [cx, cy] = pl.center, r = spec.radius;
      if (cx - r < -1e-6 || cx + r > L + 1e-6 || cy - r < -1e-6 || cy + r > W + 1e-6) { if (oob.length < 5) oob.push(`${pid} (bộ ${kit}) vượt tấm vải`); }
      xmax = Math.max(xmax, cx + r);
      defs.push({ id: pid, r, area: Math.PI * r * r }); items.push({ kit: kitIdx.get(kit)!, type: defs.length - 1, x: cx, y: cy, deg: 0, label: pid });
    } else if (Array.isArray(pl.vertices) && pl.vertices.every(isPt)) {
      const v: number[][] = pl.vertices; let bad = false;
      for (const [x, y] of v) { xmax = Math.max(xmax, x); if (x < -1e-6 || x > L + 1e-6 || y < -1e-6 || y > W + 1e-6) bad = true; }
      if (bad && oob.length < 5) oob.push(`${pid} (bộ ${kit}) có đỉnh ngoài [0,${L}]×[0,${W}]`);
      defs.push({ id: pid, d: "M" + v.map((p) => p[0].toFixed(2) + " " + p[1].toFixed(2)).join("L") + "Z", area: area(v) });
      items.push({ kit: kitIdx.get(kit)!, type: defs.length - 1, x: 0, y: 0, deg: 0, label: pid });
    } else if (errors.length < 5) errors.push(`placement #${k}: thiếu 'vertices'/'center' hợp lệ`);
  }
  const incomplete: string[] = []; let complete = 0;
  for (const [kit, m] of kits) {
    const ok = [...types].every(([id, t]) => (m.get(id) ?? 0) === t.q) && [...m.keys()].every((id) => types.has(id));
    if (ok) complete++; else if (incomplete.length < 5) incomplete.push(`bộ ${kit}: số lượng mảnh không khớp input`);
  }
  return { dr: { L, W, defs, items, xmax }, nKits: kits.size, complete, incomplete, ub, areaKit, xmax, placements: items.length, oob, unknown, errors };
}

export default function Upload() {
  const [inp, setInp] = useState<any>(null), [out, setOut] = useState<any>(null);
  const [names, setNames] = useState<[string, string]>(["", ""]);
  const [msg, setMsg] = useState<string | null>(null);
  const [view, setView] = useState<View>(HOME);
  const [colorBy, setColorBy] = useState<"kit" | "type">("kit");
  const rep = useMemo(() => (inp && out ? analyse(inp, out) : null), [inp, out]);

  const readFile = (f: File | undefined, which: 0 | 1) => {
    if (!f) return;
    f.text().then((t) => {
      try { const j = JSON.parse(t); (which === 0 ? setInp : setOut)(j); setNames((n) => (which === 0 ? [f.name, n[1]] : [n[0], f.name])); setMsg(null); setView(HOME); }
      catch (e) { setMsg(`${f.name}: không phải JSON hợp lệ (${String(e)})`); }
    });
  };
  const sample = async () => {
    const b = import.meta.env.BASE_URL;
    const [a, c] = await Promise.all([fetch(`${b}samples/input_set_000278.json`).then((r) => r.json()), fetch(`${b}samples/output_set_000278_kas.json`).then((r) => r.json())]);
    setInp(a); setOut(c); setNames(["input_set_000278.json (ví dụ)", "output_set_000278_kas.json (ví dụ)"]); setMsg(null); setView(HOME);
  };
  useEffect(() => { if (window.location.hash.includes("sample=1")) sample(); }, []);
  const valid = rep && !rep.errors.length;

  return (
    <div className="page">
      <Note kind="warn"><b>Chỉ là kiểm tra cơ bản phía trình duyệt.</b> Trang này đếm số bộ, kiểm tra số lượng mảnh từng bộ và đỉnh nằm trong tấm vải. Nó <b>không</b> kiểm tra chồng lấn, khe ≥ 1 mm hay tính cứng thể của từng mảnh. Kết quả hợp lệ chính thức chỉ do <b>checker của ban tổ chức</b> quyết định. Dữ liệu không rời khỏi trình duyệt của bạn.</Note>
      <Card title="Tải lên input và output" right={<button className="btn" onClick={sample}>Nạp ví dụ set_000278</button>}>
        <div className="row">
          <label className="drop">Input JSON (đề bài)<input type="file" accept=".json,application/json" onChange={(e) => readFile(e.target.files?.[0], 0)} /><small>{names[0] || "chưa chọn"}</small></label>
          <label className="drop">Output JSON (nghiệm)<input type="file" accept=".json,application/json" onChange={(e) => readFile(e.target.files?.[0], 1)} /><small>{names[1] || "chưa chọn"}</small></label>
        </div>
        {msg && <Note kind="warn">{msg}</Note>}
      </Card>
      {rep && (
        <>
          {rep.errors.map((e, i) => <Note key={i} kind="warn">{e}</Note>)}
          {valid && (
            <>
              <div className="kpis small">
                <Kpi label="Số bộ (set_id)" value={String(rep.nKits)} sub={`${rep.complete} bộ đủ mảnh`} color={rep.complete === rep.nKits ? "var(--ok)" : "var(--bad)"} />
                <Kpi label="UB (diện tích)" value={String(rep.ub)} sub={`n/UB = ${fmt(rep.nKits / Math.max(1, rep.ub))}`} />
                <Kpi label="Số mảnh đã đặt" value={String(rep.placements)} />
                <Kpi label="xmax" value={`${rep.xmax.toFixed(0)} mm`} sub={`đuôi ${(rep.dr.L - rep.xmax).toFixed(0)} mm`} />
                <Kpi label="Mật độ" value={fmt((rep.complete * rep.areaKit) / (rep.xmax * rep.dr.W))} sub="n·A/(xmax·W)" />
                <Kpi label="Ngoài tấm vải" value={String(rep.oob.length)} color={rep.oob.length ? "var(--bad)" : "var(--ok)"} sub={rep.oob.length ? "xem danh sách bên dưới" : "mọi đỉnh trong biên"} />
              </div>
              {[...rep.oob, ...rep.incomplete, ...rep.unknown].map((e, i) => <Note key={i} kind="warn">{e}</Note>)}
              <Card title="Bố cục" right={<div className="seg" role="group" aria-label="Tô màu">{(["kit", "type"] as const).map((c) => <button key={c} className={colorBy === c ? "on" : ""} onClick={() => setColorBy(c)}>{c === "kit" ? "Theo bộ" : "Theo mảnh"}</button>)}</div>}>
                <LayoutView dr={rep.dr} colorBy={colorBy} showBlocks={false} uid={9} view={view} setView={setView} title="Bố cục tải lên" />
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}
