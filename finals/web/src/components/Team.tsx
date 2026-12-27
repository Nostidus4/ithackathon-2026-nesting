import { useEffect, useState } from "react";
import { Users } from "lucide-react";
import { Modal } from "./ui";

interface TeamData {
  team_name?: string;
  members?: { name?: string; student_id?: string }[];
}

/** "Nhóm thực hiện": reads /team.json (finals/web/public/team.json), which the team fills in. Nothing is invented here. */
export function TeamButton() {
  const [open, setOpen] = useState(false);
  const [d, setD] = useState<TeamData | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch("/team.json")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setD)
      .catch(() => setErr(true));
  }, []);
  const members = (d?.members ?? []).filter((m) => (m.name || "").trim() || (m.student_id || "").trim());
  return (
    <>
      <button
        title="Nhóm thực hiện"
        aria-label="Nhóm thực hiện"
        className="btn btn-sm hdr-lbl"
        onClick={() => setOpen(true)}
        data-testid="team"
      >
        <Users size={18} />
        <span className="hidden whitespace-nowrap lg:inline">Nhóm</span>
      </button>
      {open && (
        <Modal
          title="Nhóm thực hiện"
          onClose={() => setOpen(false)}
          footer={
            <button className="btn btn-primary" onClick={() => setOpen(false)}>
              Đóng
            </button>
          }
        >
          {d?.team_name?.trim() && <div className="mb-2 text-[14px] font-semibold">{d.team_name}</div>}
          {members.length === 0 ? (
            <p className="text-[13px] text-muted">
              {err
                ? "Không đọc được file team.json."
                : "Nhóm chưa điền thông tin. Điền họ tên và mã số sinh viên vào file finals/web/public/team.json rồi build lại."}
            </p>
          ) : (
            <table className="tbl">
              <thead>
                <tr>
                  <th>STT</th>
                  <th>Họ và tên</th>
                  <th>Mã số sinh viên</th>
                </tr>
              </thead>
              <tbody>
                {members.map((m, i) => (
                  <tr key={i}>
                    <td className="num">{i + 1}</td>
                    <td>{m.name}</td>
                    <td className="num">{m.student_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Modal>
      )}
    </>
  );
}
