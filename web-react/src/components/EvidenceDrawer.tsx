import * as D from "@radix-ui/react-dialog";
import { useEffect } from "react";
import { X, ShieldCheck, Scale, Database, ListTree, Film } from "lucide-react";
import { useApp } from "../lib/app";
import { fmt } from "../lib/data";
import { Callout } from "./ui/misc";

export function EvidenceDrawer({ open, onOpenChange, anchor }: { open: boolean; onOpenChange: (o: boolean) => void; anchor?: string }) {
  const { s } = useApp();
  const st = s.story, fc = s.fair_compare;
  useEffect(() => {
    if (open && anchor) setTimeout(() => document.getElementById(`ev-${anchor}`)?.scrollIntoView({ block: "start" }), 120);
  }, [open, anchor]);
  const replayN = Object.keys(s.replay ?? {}).length;
  const Sec = ({ id, icon, title, children }: { id: string; icon: React.ReactNode; title: string; children: React.ReactNode }) => (
    <section id={`ev-${id}`} className="scroll-mt-4 border-t-2 border-[var(--ink)] pt-4">
      <h3 className="mb-3 flex items-center gap-2 text-[15px] font-semibold">{icon}{title}</h3>
      <div className="space-y-3 text-[13.5px] leading-relaxed text-fg">{children}</div>
    </section>
  );
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="ov fixed inset-0 z-[60] bg-black/40" />
        <D.Content aria-describedby={undefined} className="drawer fixed right-0 top-0 z-[70] flex h-dvh w-full max-w-[480px] flex-col border-l-2 border-[var(--ink)] bg-[var(--bg)]">
          <div className="flex items-center justify-between border-b border-[var(--ink)] border-t-[5px] border-t-[var(--ink)] px-5 py-3.5">
            <D.Title className="serif text-[22px] font-medium">Bằng chứng và nguồn dữ liệu</D.Title>
            <D.Close className="btn btn-ghost btn-icon btn-sm" aria-label="Đóng"><X className="h-4 w-4" /></D.Close>
          </div>
          <div className="scroll-thin flex-1 space-y-5 overflow-y-auto px-5 py-5">
            <Callout kind="warn">
              <b>Cách đọc con số so sánh với sparrow.</b> {st.fairness_note}
              {!fc && <> Một phép so sánh cùng ngân sách đang chạy ở <code className="mono text-xs">results/bench/compare/</code>; khi có kết quả nó sẽ tự xuất hiện ở đây.</>}
            </Callout>

            <Sec id="fair" icon={<Scale className="h-4 w-4 text-kas" />} title="So sánh cùng ngân sách (kas vs sparrow 8 luồng)">
              {fc ? (
                <>
                  <p className="text-muted">{fc.protocol}. Nguồn: <code className="mono text-xs">{fc.source}</code>{fc.postcheck && " (đã có postcheck)"}.</p>
                  <div className="overflow-x-auto"><table className="tbl">
                    <thead><tr><th>T (s)</th><th>Cặp</th><th>KAS</th><th>sparrow</th><th>T / H / B</th><th>Δn TB</th></tr></thead>
                    <tbody>{fc.by_T.map((r) => (
                      <tr key={r.T} className="tnum"><td>{r.T}</td><td>{r.paired}/{r.of}{r.complete ? "" : " (dở)"}</td><td>{fmt(r.kas_nub)}</td><td>{fmt(r.sparrow_nub)}</td>
                        <td>{r.wins} / {r.ties} / {r.losses}</td><td>{r.mean_dn >= 0 ? "+" : ""}{fmt(r.mean_dn, 2)}</td></tr>))}</tbody></table></div>
                  <p className="text-xs text-muted">T = thắng, H = hòa, B = bại của KAS trên các instance đã có cả hai kết quả. Số bộ n lấy từ validator Python chính xác; chưa gồm bước postcheck oracle trừ khi ghi chú trên.</p>
                </>
              ) : <p className="text-muted">Chưa có <code className="mono text-xs">results/bench/compare/runs.jsonl</code>. Trong lúc chờ, mọi con số KAS vs sparrow trong trang đều đi kèm chip "chưa cùng ngân sách".</p>}
            </Sec>

            <Sec id="validity" icon={<ShieldCheck className="h-4 w-4 text-good" />} title="Độ tin cậy của phép đo">
              <ul className="list-disc space-y-1.5 pl-5">
                <li><b className="tnum">{st.invalid_total} / {st.runs_total}</b> nghiệm KAS không hợp lệ theo validator của solver (xem <code className="mono text-xs">{st.sources.invalid}</code>). Kiểm tra chính thức vẫn thuộc checker của ban tổ chức.</li>
                <li>Wall lấy từ đồng hồ trong log của solver (<code className="mono text-xs">done … wall=</code>), không dùng đồng hồ ngoài.{st.sleep_affected_runs > 0 && <> Có <b className="tnum">{st.sleep_affected_runs}</b> lượt chạy dev-200 mà đồng hồ ngoài bị lệch do máy macOS ngủ; wall trong trang đã dùng số của solver, số ngoài vẫn được lưu để đối chiếu.</>}</li>
                <li>Wall tối đa của KAS trên mini_30: <b className="tnum">{fmt(st.wall_max_mini, 1)} s</b> (ngân sách <code className="mono text-xs">--time 100</code>).</li>
                <li>n/UB dùng UB = ⌊diện tích tấm / diện tích một bộ⌋, là cận trên theo diện tích, không phải tối ưu thật.</li>
              </ul>
            </Sec>

            <Sec id="provenance" icon={<ListTree className="h-4 w-4 text-kas" />} title="Truy vết số liệu">
              <p className="text-muted">Mọi số trong trang được tính khi build từ file kết quả (không gõ tay). Khóa trong <code className="mono text-xs">summary.json</code>:</p>
              <dl className="space-y-2">
                <div><dt className="font-medium">n/UB trung bình (KAS, sparrow, baseline)</dt><dd className="text-muted">{st.sources.headline}</dd></div>
                <div><dt className="font-medium">Thắng / hòa / thua</dt><dd className="text-muted">{st.sources.vs_rival}</dd></div>
                <div><dt className="font-medium">Nghiệm không hợp lệ</dt><dd className="text-muted">{st.sources.invalid}</dd></div>
                {Object.entries(st.sources.files).map(([k, v]) => <div key={k}><dt className="font-medium">{k}</dt><dd className="mono text-xs text-muted">{v}</dd></div>)}
              </dl>
            </Sec>

            <Sec id="data" icon={<Database className="h-4 w-4 text-kas" />} title="Dữ liệu">
              <ul className="list-disc space-y-1.5 pl-5">
                <li>Sinh lúc <b className="tnum">{s.generated}</b> bằng <code className="mono text-xs">experiments/dashboard/build_data_v2.py</code> từ <code className="mono text-xs">results/bench/**</code>.</li>
                <li><b className="tnum">{st.n_instances_total}</b> instance: {s.datasets.map((d) => `${d.key} ${d.instances.length}`).join(" · ")}.</li>
              </ul>
              <details className="rounded-xl border border-line px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Nguồn từng phương pháp ({s.methods.length})</summary>
                <ul className="mt-2 space-y-1.5 text-xs">{s.methods.map((m) => <li key={m.key}><b>{m.short_label}</b> <span className="mono text-muted">{m.source}</span></li>)}</ul></details>
              {s.warnings.length > 0 && <details className="rounded-xl border border-line px-3 py-2"><summary className="cursor-pointer text-sm font-medium">Cảnh báo khi build ({s.warnings.length})</summary>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted">{s.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul></details>}
            </Sec>

            <Sec id="replay" icon={<Film className="h-4 w-4 text-kas" />} title="Replay của solver">
              {replayN > 0
                ? <p>Có snapshot thật cho {replayN} instance ({Object.keys(s.replay).join(", ")}): thanh replay trong Bố cục phát lại đúng các bước solver đã ghi.</p>
                : <p className="text-muted">Chưa có snapshot thật (<code className="mono text-xs">results/bench/snapshots/</code>). Thanh replay hiện chỉ vẽ đường (thời gian, n) từ các dòng commit trong log, và ghi rõ "chưa có snapshot thật". Thứ tự bộ hiển thị theo vị trí x, không phải thứ tự solver.</p>}
            </Sec>
          </div>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
