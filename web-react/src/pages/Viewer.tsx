import { useEffect, useMemo, useState } from "react";
import type { LayoutDoc, Summary } from "../types";
import { Card, Field, Note, Seg } from "../components/ui";
import { LayoutView, HOME, type View } from "../components/LayoutView";
import { drawableFromDoc, fmt, loadLayout } from "../data";
import { setQuery } from "../route";

export default function Viewer({ s, q }: { s: Summary; q: URLSearchParams }) {
  const [ds, setDs] = useState(q.get("ds") ?? "mini_30");
  const dset = s.datasets.find((d) => d.key === ds) ?? s.datasets[0];
  const [set, setSet] = useState(q.get("set") ?? "");
  const cur = dset.instances.includes(set) ? set : (dset.instances.includes("set_000278") ? "set_000278" : dset.instances[0]);
  const [doc, setDoc] = useState<LayoutDoc | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ka, setKa] = useState(q.get("a") ?? "");
  const [kb, setKb] = useState(q.get("b") ?? "none");
  const [colorBy, setColorBy] = useState<"kit" | "type">("kit");
  const [blocks, setBlocks] = useState(false);
  const [view, setView] = useState<View>(HOME);
  const label = (k: string) => s.methods.find((m) => m.key === k)?.label ?? k;

  useEffect(() => {
    let alive = true; setDoc(null); setErr(null); setView(HOME);
    loadLayout(cur).then((d) => { if (alive) setDoc(d); }).catch((e) => { if (alive) setErr(String(e)); });
    return () => { alive = false; };
  }, [cur]);

  const keys = useMemo(() => (doc ? s.methods.map((m) => m.key).filter((k) => doc.runs[k]) : []), [doc, s]);
  const A = keys.includes(ka) ? ka : (keys.find((k) => /^kas_(new_s0|dev200_new|q0|circles)$/.test(k)) ?? keys[0]);
  const B = kb === "none" ? null : keys.includes(kb) ? kb : null;
  useEffect(() => { setQuery("viewer", { ds, set: cur, a: A ?? "", b: B ?? "none" }); }, [ds, cur, A, B]);

  const drA = useMemo(() => (doc && A ? drawableFromDoc(doc, A) : null), [doc, A]);
  const drB = useMemo(() => (doc && B ? drawableFromDoc(doc, B) : null), [doc, B]);
  const info = s.instances[cur];

  return (
    <div className="page">
      <Card>
        <div className="toolbar wrap">
          <Seg label="Bộ dữ liệu" value={ds} onChange={(v) => { setDs(v); setSet(""); }} options={s.datasets.map((d) => ({ v: d.key, l: d.label.split(" (")[0] }))} />
          <Field label="Instance">
            <select value={cur} onChange={(e) => setSet(e.target.value)}>
              {dset.instances.map((i) => <option key={i} value={i}>{i} · UB {s.instances[i].UB}</option>)}
            </select>
          </Field>
          <Field label="Lần chạy A">
            <select value={A ?? ""} onChange={(e) => setKa(e.target.value)}>{keys.map((k) => <option key={k} value={k}>{label(k)}</option>)}</select>
          </Field>
          <Field label="Lần chạy B (so sánh cạnh nhau)">
            <select value={B ?? "none"} onChange={(e) => setKb(e.target.value)}>
              <option value="none">— không —</option>{keys.map((k) => <option key={k} value={k}>{label(k)}</option>)}
            </select>
          </Field>
          <Seg label="Tô màu" value={colorBy} onChange={setColorBy} options={[{ v: "kit", l: "Theo bộ (kit)" }, { v: "type", l: "Theo loại mảnh" }]} />
          <label className="check"><input type="checkbox" checked={blocks} onChange={(e) => setBlocks(e.target.checked)} /> Ranh giới khối</label>
        </div>
        {info && <p className="sub">{info.n_types} loại mảnh, {info.per_kit} mảnh/kit{info.circles ? `, ${info.circles} loại hình tròn` : ""} · diện tích một kit {Math.round(info.A_set).toLocaleString("vi-VN")} mm² · UB = {info.UB}
          {info.desc ? ` · ${info.desc}` : ""}</p>}
      </Card>

      {err && <Note kind="warn">Không có dữ liệu bố cục cho instance này ({err}).</Note>}
      {!doc && !err && <div className="loading">Đang tải bố cục…</div>}
      {doc && (
        <div className="viewer-stack">
          {A && drA && <Panel s={s} doc={doc} runKey={A} dr={drA} colorBy={colorBy} blocks={blocks} view={view} setView={setView} uid={1} tag="A" />}
          {B && drB && <Panel s={s} doc={doc} runKey={B} dr={drB} colorBy={colorBy} blocks={blocks} view={view} setView={setView} uid={2} tag="B" />}
        </div>
      )}
      <Note>Cuộn chuột để phóng to, kéo để di chuyển (hai khung dùng chung góc nhìn). Rê chuột lên mảnh để xem thông tin. Ranh giới khối chỉ có cho run ACC-2 (30 instance mini_30), suy ra từ <code>results/bench/loss_anatomy/per_set.jsonl</code>. Bố cục lấy trực tiếp từ file output của solver; kiểm tra hợp lệ chính thức thuộc checker của ban tổ chức.</Note>
    </div>
  );
}

function Panel({ s, doc, runKey, dr, colorBy, blocks, view, setView, uid, tag }: any) {
  const run = doc.runs[runKey];
  const lab = s.methods.find((m: any) => m.key === runKey)?.label ?? runKey;
  const dens = (run.n * doc.A_set) / (dr.xmax * doc.W);
  const tail = doc.L - dr.xmax;
  const hasBlocks = !!run.blocks;
  return (
    <Card title={<><span className="tag">{tag}</span> {lab}</>} sub={`n = ${run.n} / UB ${doc.UB}`}
      right={<span className={`badge ${run.valid ? "ok" : "bad"}`}>{run.valid ? "hợp lệ (validator của solver)" : "KHÔNG hợp lệ"}</span>}>
      <div className="stats">
        <div><b>{run.n}</b><span>n kit</span></div>
        <div><b>{fmt(run.n / doc.UB)}</b><span>n/UB</span></div>
        <div><b>{fmt(dens)}</b><span>mật độ (n·A/(xmax·W))</span></div>
        <div><b>{dr.xmax.toFixed(0)}</b><span>xmax (mm)</span></div>
        <div><b>{tail.toFixed(0)}</b><span>đuôi 6000 − xmax (mm)</span></div>
        <div title={run.sleep ? "Wall ngoài (đồng hồ hệ thống) lệch do hệ thống ngủ" : undefined}><b>{run.wall != null ? run.wall.toFixed(1) + " s" : "–"}</b><span>wall (solver){run.sleep ? ` · ngoài ${run.wall_ext} s (máy ngủ)` : ""}</span></div>
      </div>
      <LayoutView dr={hasBlocks && blocks ? dr : { ...dr, blocks: undefined }} colorBy={colorBy} showBlocks={blocks && hasBlocks} uid={uid} view={view} setView={setView}
        title={`Bố cục ${lab} trên ${doc.set}: ${run.n} kit`} />
      {blocks && !hasBlocks && <p className="sub">Chưa suy ra được ranh giới khối cho run này.</p>}
      {run.kits_in_file !== run.n && <p className="sub" style={{ color: "var(--bad)" }}>Cảnh báo: file output có {run.kits_in_file} set_id khác nhau, khác n={run.n}.</p>}
    </Card>
  );
}
