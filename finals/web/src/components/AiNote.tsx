import { useEffect, useState } from "react";
import { Info } from "lucide-react";
import { Modal } from "./ui";

export const AI_NOTE =
  "Phần mềm dùng thuật toán tối ưu hóa kết hợp một mô hình thống kê học trực tuyến để quyết định nên thử những tỷ lệ phối cỡ nào. Mọi kết quả đều được tính lại và kiểm tra độc lập (vị trí, hình dạng, chiều hướng, đủ bộ, đúng đơn hàng) trước khi hiển thị. Phép tính xếp rập và kiểm tra chạy hoàn toàn trên máy chủ của phần mềm.";

/** What happens to the data of the assistant, depending on whether a Gemini key is configured on the server. */
function useAiAvailable(open: boolean) {
  const [on, setOn] = useState<boolean | null>(null);
  useEffect(() => {
    if (!open) return;
    let live = true;
    fetch("/api/assistant/status")
      .then((r) => (r.ok ? r.json() : null))
      .then((x) => live && setOn(!!x?.ai_available))
      .catch(() => live && setOn(false));
    return () => {
      live = false;
    };
  }, [open]);
  return on;
}

export function AiNoteButton({ open, setOpen }: { open: boolean; setOpen: (b: boolean) => void }) {
  const ai = useAiAvailable(open);
  return (
    <>
      <button
        title="Minh bạch AI"
        aria-label="Minh bạch AI"
        className="btn btn-sm hdr-lbl"
        onClick={() => setOpen(true)}
        data-testid="ai-note"
      >
        <Info size={18} />
        <span className="hidden whitespace-nowrap lg:inline">Minh bạch AI</span>
      </button>
      {open && (
        <Modal
          title="Minh bạch AI"
          onClose={() => setOpen(false)}
          footer={
            <button className="btn btn-primary" onClick={() => setOpen(false)}>
              Đã hiểu
            </button>
          }
        >
          <div className="space-y-3 text-[13.5px] leading-relaxed">
            <p>{AI_NOTE}</p>
            <ul className="list-disc space-y-1 pl-5 text-muted">
              <li data-testid="ai-data-note">
                {ai
                  ? "Trợ lý hỏi đáp: khi bật công tắc AI, câu bạn gõ và số liệu kế hoạch (hiệu suất, số mét vải, số sơ đồ, số lớp) được gửi tới Google Gemini. Hình dạng rập và tên file không được gửi. Tắt công tắc thì không có gì rời khỏi máy chủ."
                  : "Trợ lý hỏi đáp đang ở chế độ cơ bản: câu hỏi được đọc bằng quy tắc có sẵn trên máy chủ, không có dữ liệu nào gửi ra ngoài."}
              </li>
              <li>
                Mô hình đoán gì và thực tế ra sao: sau mỗi lượt tính có thẻ «AI đã học gì?» ngay dưới các phương án, với
                số đoán, số thật và nhật ký tải về được.
              </li>
              <li>Thuật toán tối ưu xếp chi tiết lên khổ vải; mô hình thống kê chỉ gợi ý thứ tự thử các tỷ lệ cỡ.</li>
              <li>Bảng chỉ tiêu và hình vẽ được tính từ tọa độ đỉnh của từng chi tiết, không dùng số cài sẵn.</li>
              <li>
                Khi chỉnh tay, phần mềm tính lại chiều dài và chỉ tiêu ngay tại máy, rồi nhờ máy chủ kiểm tra lại toàn
                bộ phương án.
              </li>
            </ul>
          </div>
        </Modal>
      )}
    </>
  );
}
