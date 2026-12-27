import { useCallback, useEffect, useState } from "react";
import { Check, Download, Pencil, Trash2, X as XI, Share2 } from "lucide-react";
import clsx from "clsx";
import { useApp } from "../store";
import { dbApi, fmtDate, type PlanRow } from "../dbApi";
import { Badge, Button, Disclosure, fmt, useToast } from "./ui";
import ShareControl from "./ShareControl";

/** Manual edits saved on the server as versions of a plan, listed beside the software's plans. The server validated each one itself. */
export default function SavedVersions() {
  const { planJob } = useApp();
  const toast = useToast();
  const st = planJob.state;
  const jobId = st && st.status === "done" ? st.job_id : null;
  const [rows, setRows] = useState<PlanRow[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [edit, setEdit] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const [share, setShare] = useState<string | null>(null);
  const [open, setOpen] = useState(true);
  const load = useCallback(() => {
    if (!jobId) {
      setRows(null);
      return;
    }
    dbApi
      .jobPlans(jobId)
      .then((r) => {
        setRows(r.filter((p) => p.source === "edited"));
        setErr(null);
      })
      .catch((e) => setErr((e as Error).message));
  }, [jobId]);
  useEffect(() => {
    setRows(null);
    setEdit(null);
    setShare(null);
    load();
  }, [load]);
  useEffect(() => {
    const h = () => {
      load();
    };
    window.addEventListener("versions:changed", h);
    return () => window.removeEventListener("versions:changed", h);
  }, [load]);
  if (!jobId || err || !rows || rows.length === 0) return null;
  const saveMeta = async (r: PlanRow) => {
    try {
      await dbApi.editPlan(r.job_id, r.code, { name: name.trim() || undefined, note });
      setEdit(null);
      load();
    } catch (e) {
      toast((e as Error).message, "bad");
    }
  };
  const del = async (r: PlanRow) => {
    try {
      await dbApi.deletePlan(r.job_id, r.code);
      toast(`Đã xóa bản ${r.code}.`, "good");
      load();
    } catch (e) {
      toast((e as Error).message, "bad");
    }
  };
  return (
    <Disclosure
      open={open}
      onToggle={setOpen}
      testid="saved-versions"
      className="card px-4 py-2"
      title={
        <span className="flex items-center gap-2">
          Bản chỉnh tay đã lưu <Badge kind="info">{rows.length}</Badge>
        </span>
      }
    >
      <ul className="space-y-2 pb-2 pt-1">
        {rows.map((r) => (
          <li key={r.code} className="rounded border border-line p-2.5 text-[13px]" data-testid="version-row">
            <div className="flex flex-wrap items-center gap-2">
              <b className="font-mono">{r.code}</b>
              {edit === r.code ? (
                <input
                  className="field !w-auto !py-0.5"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  aria-label="Tên bản lưu"
                  placeholder="Tên bản lưu"
                />
              ) : (
                <span className="font-medium">{r.name}</span>
              )}
              {r.valid ? (
                <Badge kind="good">
                  <Check size={11} />
                  Hợp lệ theo máy chủ
                </Badge>
              ) : (
                <Badge kind="bad">
                  <XI size={11} />
                  Chưa hợp lệ
                </Badge>
              )}
              <span className="text-muted">
                từ {r.parent_code ?? "?"} · {fmtDate(r.created_at)}
              </span>
            </div>
            <div className="num mt-1 text-muted">
              {fmt(r.total_fabric_m)} m vải · hiệu suất {fmt(r.efficiency)}% · {r.n_markers} sơ đồ · {r.n_spreads} bàn
              trải
            </div>
            {edit === r.code ? (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                <input
                  className="field !w-auto min-w-[220px] flex-1 !py-0.5"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  aria-label="Ghi chú"
                  placeholder="Ghi chú"
                />
                <Button size="sm" variant="primary" onClick={() => void saveMeta(r)}>
                  Lưu
                </Button>
                <Button size="sm" onClick={() => setEdit(null)}>
                  Hủy
                </Button>
              </div>
            ) : r.note ? (
              <p className="mt-1">{r.note}</p>
            ) : null}
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              <Button
                size="sm"
                variant="ghost"
                icon={<Pencil size={13} />}
                onClick={() => {
                  setEdit(r.code);
                  setName(r.name);
                  setNote(r.note ?? "");
                }}
              >
                Đổi tên, ghi chú
              </Button>
              <a className="btn btn-sm" href={`/api/jobs/${r.job_id}/export?plan=${r.code}`} download>
                <Download size={13} />
                File kết quả
              </a>
              <Button
                size="sm"
                variant="ghost"
                icon={<Share2 size={13} />}
                onClick={() => setShare(share === r.code ? null : r.code)}
                aria-expanded={share === r.code}
              >
                Chia sẻ
              </Button>
              <Button
                size="sm"
                variant="ghost"
                className={clsx("!text-bad")}
                icon={<Trash2 size={13} />}
                onClick={() => void del(r)}
              >
                Xóa
              </Button>
            </div>
            {share === r.code && (
              <div className="mt-2 border-t border-line pt-2">
                <ShareControl jobId={r.job_id} code={r.code} shared={r.shared} onChange={load} />
              </div>
            )}
          </li>
        ))}
      </ul>
    </Disclosure>
  );
}
