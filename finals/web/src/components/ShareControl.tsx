import { useState } from "react";
import { Link2, Copy, Check, Ban } from "lucide-react";
import { dbApi } from "../dbApi";
import { Button, useToast } from "./ui";

/** Read-only link to ONE plan. Works only against this server (local for now): say so, and let the owner revoke it. */
export default function ShareControl({
  jobId,
  code,
  shared,
  onChange,
}: {
  jobId: string;
  code: string;
  shared: boolean;
  onChange?: (shared: boolean) => void;
}) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [isShared, setShared] = useState(shared);
  const create = async () => {
    setBusy(true);
    setErr(null);
    try {
      const r = await dbApi.share(jobId, code);
      setLink(`${location.origin}/#/xem/${r.token}`);
      setShared(true);
      onChange?.(true);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const revoke = async () => {
    setBusy(true);
    setErr(null);
    try {
      await dbApi.unshare(jobId, code);
      setLink(null);
      setShared(false);
      onChange?.(false);
      toast("Đã thu hồi đường dẫn, người có link không mở được nữa.", "good");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const copy = async () => {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setErr("Không sao chép được, hãy chọn và sao chép tay.");
    }
  };
  return (
    <div className="space-y-1.5 text-[12.5px]" data-testid="share-control">
      <div className="flex flex-wrap items-center gap-1.5">
        <Button
          size="sm"
          onClick={create}
          loading={busy && !link}
          icon={<Link2 size={13} />}
          data-testid="share-create"
        >
          {isShared ? "Tạo link mới" : "Tạo link chỉ xem"}
        </Button>
        {isShared && (
          <Button
            size="sm"
            variant="ghost"
            onClick={revoke}
            disabled={busy}
            icon={<Ban size={13} />}
            data-testid="share-revoke"
          >
            Thu hồi
          </Button>
        )}
        {isShared && !link && (
          <span className="text-muted">Đang chia sẻ. Link cũ chỉ hiện lúc tạo; tạo link mới sẽ thay link cũ.</span>
        )}
      </div>
      {link && (
        <div className="flex items-center gap-1.5">
          <input
            className="field !py-1 font-mono text-[12px]"
            readOnly
            value={link}
            onFocus={(e) => e.currentTarget.select()}
            aria-label="Đường dẫn chia sẻ"
            data-testid="share-link"
          />
          <Button size="sm" onClick={copy} icon={copied ? <Check size={13} /> : <Copy size={13} />}>
            {copied ? "Đã chép" : "Chép"}
          </Button>
        </div>
      )}
      <p className="text-muted">
        Chỉ xem một phương án này, không sửa được. Hiện link chỉ mở được trên máy chủ này (chạy cục bộ), chưa đưa ra
        Internet.
      </p>
      {err && (
        <p className="text-bad" role="alert">
          {err}
        </p>
      )}
    </div>
  );
}
