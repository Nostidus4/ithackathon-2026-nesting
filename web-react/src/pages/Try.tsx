import { useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, FileJson, TriangleAlert, Upload, XCircle } from "lucide-react";
import { useApp } from "../lib/app";
import { analyse } from "../lib/analyse";
import { dataUrl, fmt } from "../lib/data";
import { LayoutCanvas, type LayoutCanvasHandle } from "../viewer/LayoutCanvas";
import { useViewStore } from "../viewer/viewStore";
import { Callout, Seg } from "../components/ui/misc";
import { cn } from "../lib/utils";

export default function Try() {
  const { theme, reduceMotion } = useApp();
  const [inp, setInp] = useState<any>(null), [out, setOut] = useState<any>(null);
  const [names, setNames] = useState<[string, string]>(["", ""]);
  const [msg, setMsg] = useState<string | null>(null);
  const [colorBy, setColorBy] = useState<"kit" | "type">("kit");
  const rep = useMemo(() => (inp && out ? analyse(inp, out) : null), [inp, out]);
  const store = useViewStore(rep?.dr.L ?? 6000, rep?.dr.W ?? 1500);
  const handle = useRef<LayoutCanvasHandle>(null);
  const [sel, setSel] = useState<number | null>(null);

  const readFile = (f: File | undefined, which: 0 | 1) => {
    if (!f) return;
    f.text().then((t) => {
      try { const j = JSON.parse(t); (which === 0 ? setInp : setOut)(j); setNames((n) => (which === 0 ? [f.name, n[1]] : [n[0], f.name])); setMsg(null); store.home(); }
      catch (e) { setMsg(`${f.name}: không phải JSON hợp lệ (${String(e)})`); }
    });
  };
  const sample = async () => {
    const b = import.meta.env.BASE_URL;
    try {
      const [a, c] = await Promise.all([fetch(`${b}samples/input_set_000278.json`).then((r) => r.json()), fetch(`${b}samples/output_set_000278_kas.json`).then((r) => r.json())]);
      setInp(a); setOut(c); setNames(["input_set_000278.json (ví dụ)", "output_set_000278_kas.json (ví dụ)"]); setMsg(null); store.home();
    } catch (e) { setMsg(`Không nạp được ví dụ: ${String(e)}`); }
  };
  useEffect(() => { if (window.location.hash.includes("sample=1")) sample(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  void dataUrl;
  const fatal = rep && rep.errors.length > 0;
  const checks = rep && !fatal ? [
    { ok: rep.complete === rep.nKits && rep.nKits > 0, l: "Mỗi kit đủ số lượng mảnh", d: `${rep.complete} / ${rep.nKits} kit đủ mảnh`, list: rep.incomplete },
    { ok: rep.oob.length === 0, l: "Mọi mảnh nằm trong tấm vải", d: rep.oob.length ? `${rep.oob.length}+ mảnh ngoài biên` : "mọi đỉnh trong biên", list: rep.oob },
    { ok: rep.unknown.length === 0, l: "Mọi piece_id có trong input", d: rep.unknown.length ? "có piece_id lạ" : "khớp", list: rep.unknown },
  ] : [];
  const drop = (which: 0 | 1, label: string) => (
    <label className="group flex min-h-[140px] cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-line bg-surface p-6 text-center transition-colors hover:border-kas focus-within:border-kas"
      onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); readFile(e.dataTransfer.files?.[0], which); }}>
      <FileJson className="h-7 w-7 text-muted group-hover:text-kas" aria-hidden />
      <span className="text-[15px] font-medium">{label}</span>
      <span className="text-xs text-muted">{names[which] || "Kéo thả hoặc bấm để chọn file .json"}</span>
      <input type="file" accept=".json,application/json" className="sr-only" onChange={(e) => readFile(e.target.files?.[0], which)} />
    </label>
  );
  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 md:px-6 md:py-12">
      <div><p className="label-xs mb-2">Tự kiểm tra</p><h1 className="text-[28px] font-semibold tracking-tight sm:text-[34px]">Tải input và output để xem bố cục</h1></div>
      <Callout kind="warn"><b>Chỉ là kiểm tra cơ bản trong trình duyệt.</b> Trang đếm số kit, kiểm tra số lượng mảnh từng kit và các đỉnh nằm trong tấm vải. Nó <b>không</b> kiểm tra chồng lấn, khe ≥ 1 mm hay tính cứng thể của mảnh; kết quả hợp lệ chính thức chỉ do <b>checker của ban tổ chức</b> quyết định. Dữ liệu không rời khỏi trình duyệt của bạn.</Callout>
      <div className="grid gap-4 sm:grid-cols-2">{drop(0, "Input JSON (đề bài)")}{drop(1, "Output JSON (nghiệm)")}</div>
      <div className="flex flex-wrap items-center gap-3"><button className="btn btn-primary" onClick={sample}><Upload className="h-4 w-4" />Dùng ví dụ set_000278</button>
        <span className="text-sm text-muted">Nạp sẵn đề bài và nghiệm KAS của set_000278 để xem kết quả mẫu.</span></div>
      {msg && <Callout kind="warn">{msg}</Callout>}
      {rep?.errors.map((e, i) => <Callout key={i} kind="bad">{e}</Callout>)}
      {rep && !fatal && (
        <>
          <section className="card overflow-hidden" aria-label="Bố cục tải lên">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5"><p className="tnum text-sm"><b>{rep.nKits}</b> kit · UB {rep.ub} · n/UB <b>{fmt(rep.nKits / Math.max(1, rep.ub))}</b> · xmax {rep.xmax.toFixed(0)} mm · mật độ {fmt((rep.complete * rep.areaKit) / (rep.xmax * rep.dr.W))}</p>
              <Seg label="Tô màu" value={colorBy} onChange={setColorBy} options={[{ v: "kit", l: "Theo kit" }, { v: "type", l: "Theo loại" }]} /></div>
            <div className="grid-bg h-[300px] sm:h-[380px]"><LayoutCanvas ref={handle} drawable={rep.dr} store={store} theme={theme} colorBy={colorBy} highlightKit={sel} onSelect={setSel} reduceMotion={reduceMotion} label={`Bố cục tải lên: ${rep.nKits} kit`} /></div>
          </section>
          <section aria-label="Kết quả kiểm tra"><h2 className="label-xs mb-3">Danh sách kiểm tra</h2>
            <ul className="divide-y divide-line rounded-2xl border border-line bg-surface">
              {checks.map((c) => (
                <li key={c.l} className="flex gap-3 p-4">{c.ok ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-good" aria-hidden /> : <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-bad" aria-hidden />}
                  <div><p className={cn("font-medium", !c.ok && "text-bad")}>{c.l}<span className="sr-only">{c.ok ? ": đạt" : ": không đạt"}</span></p><p className="text-sm text-muted">{c.d}</p>
                    {c.list.map((x) => <p key={x} className="mt-1 flex items-center gap-1.5 text-sm text-bad"><TriangleAlert className="h-3.5 w-3.5" aria-hidden />{x}</p>)}</div></li>))}
              <li className="flex gap-3 p-4"><TriangleAlert className="mt-0.5 h-5 w-5 shrink-0 text-warn" aria-hidden /><div><p className="font-medium">Chồng lấn, khe ≥ 1 mm, tính cứng thể</p><p className="text-sm text-muted">Chưa kiểm tra ở đây. Dùng checker chính thức.</p></div></li>
            </ul></section>
        </>
      )}
    </div>
  );
}
