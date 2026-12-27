import { useEffect, useState } from "react";
import { ArrowUpRight, Search, ClipboardPaste, Upload, Shapes } from "lucide-react";
import type { InPiece, SampleInfo } from "../types";
import { area, bbox } from "../geometry";
import { api } from "../api";
import { EmptyState, Skeleton, fmtInt } from "./ui";
import { sum } from "../metrics";
import { sortSizes } from "../sizes";

const PLACEHOLDER = "url(data:image/webp;base64,)";
const IMG = (ext: string) => [720, 1200, 1800].map((w) => `/images/cutting-studio-${w}.${ext} ${w}w`).join(", ");

function Swatch({ name, thumbs }: { name: string; thumbs?: SampleInfo["thumbs"] }) {
  // the list endpoint ships rough outlines; only an older server makes us fetch the whole sample
  const [fetched, setPieces] = useState<InPiece[]>([]);
  useEffect(() => {
    if (thumbs?.length) return;
    let active = true;
    api
      .sample(name)
      .then(({ pieces }) => {
        if (active)
          setPieces(
            pieces
              .filter((p) => p.size === pieces[0]?.size)
              .sort((a, b) => area(b.vertices) - area(a.vertices))
              .slice(0, 3),
          );
      })
      .catch(() => {
        /* A failed thumbnail should not block selection. */
      });
    return () => {
      active = false;
    };
  }, [name, thumbs]);
  const pieces = thumbs?.length ? thumbs : fetched;
  return (
    <div className="swatch" aria-hidden>
      {!pieces.length ? (
        <Shapes size={40} />
      ) : (
        pieces.map((piece, i) => {
          const b = bbox(piece.vertices);
          const w = b.x1 - b.x0,
            h = b.y1 - b.y0;
          return (
            <svg key={i} viewBox={`${b.x0 - 2} ${b.y0 - 2} ${w + 4} ${h + 4}`}>
              <polygon
                points={piece.vertices.join(" ")}
                fill="currentColor"
                fillOpacity={0.16}
                stroke="currentColor"
                strokeLinejoin="round"
                vectorEffect="non-scaling-stroke"
                strokeWidth="1.3"
              />
            </svg>
          );
        })
      )}
    </div>
  );
}

interface Props {
  compact?: boolean;
  samples: SampleInfo[];
  loading: boolean;
  over: boolean;
  error: string;
  onFile: () => void;
  onPaste: () => void;
  onPick: (name: string) => void;
  onDrop: (file: File) => void;
  setOver: (over: boolean) => void;
}
export function Landing({ compact, samples, loading, over, error, onFile, onPaste, onPick, onDrop, setOver }: Props) {
  const [query, setQuery] = useState("");
  const filtered = samples.filter((s) => s.name.toLowerCase().includes(query.trim().toLowerCase()));
  // the whole page accepts a dropped file, not only the cover
  useEffect(() => {
    let depth = 0;
    const hasFiles = (e: DragEvent) => !!e.dataTransfer && [...e.dataTransfer.types].includes("Files");
    const enter = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      depth++;
      setOver(true);
    };
    const leave = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      depth = Math.max(0, depth - 1);
      if (!depth) setOver(false);
    };
    const overE = (e: DragEvent) => {
      if (hasFiles(e)) e.preventDefault();
    };
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth = 0;
      setOver(false);
      const f = e.dataTransfer?.files[0];
      if (f) onDrop(f);
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragleave", leave);
    window.addEventListener("dragover", overE);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("dragover", overE);
      window.removeEventListener("drop", drop);
    };
  }, [onDrop, setOver]);
  return (
    <div data-testid="empty" className={"landing" + (compact ? " compact" : "")}>
      <div className={"drop-veil" + (over ? " on" : "")} aria-hidden={!over}>
        <div>
          <Upload size={30} />
          <b>Thả file đơn hàng vào đây</b>
          <span>File JSON gồm khổ vải, số lượng và bộ rập</span>
        </div>
      </div>
      {compact && (
        <header className="compact-head">
          <h2>Chọn đơn hàng để giác theo cỡ</h2>
          <p>
            Mở một đơn hàng mẫu bên dưới hoặc nạp file JSON của bạn. Sau đó bạn nhập số bộ từng cỡ và giác một sơ đồ.
          </p>
          <div className="actions">
            <button onClick={onFile} disabled={loading}>
              <Upload size={18} />
              Mở đơn hàng
            </button>
            <button onClick={onPaste}>
              <ClipboardPaste size={17} />
              Dán JSON
            </button>
          </div>
        </header>
      )}
      <div className={"cover" + (over ? " dropping" : "")}>
        <div className="cover-copy nep-rise">
          <h1>
            {over ? (
              "Thả file tại đây"
            ) : (
              <>
                Lập kế hoạch
                <br />
                <em>cắt vải.</em>
              </>
            )}
          </h1>
          <p className="cover-sub">
            Nếp xếp rập lên khổ vải, lập kế hoạch cắt tốn ít vải nhất và kiểm tra từng sơ đồ trước khi bạn dùng.
          </p>
          <div className="actions">
            <button onClick={onFile} disabled={loading}>
              <Upload size={18} />
              Mở đơn hàng
            </button>
            <button onClick={onPaste}>
              <ClipboardPaste size={17} />
              Dán JSON
            </button>
          </div>
        </div>
        <div
          className="fabric-photo"
          style={{ backgroundImage: PLACEHOLDER, backgroundSize: "cover", backgroundPosition: "right center" }}
          aria-hidden
        >
          <picture>
            <source type="image/avif" srcSet={IMG("avif")} sizes="(min-width: 900px) 1100px, 100vw" />
            <img
              src="/images/cutting-studio-1200.webp"
              srcSet={IMG("webp")}
              sizes="(min-width: 900px) 1100px, 100vw"
              width="1200"
              height="400"
              alt=""
              decoding="async"
            />
          </picture>
        </div>
      </div>
      {error && (
        <p role="alert" className="mt-4 text-bad">
          {error}
        </p>
      )}
      <div className="catalog">
        <h2>
          Đơn hàng mẫu <span>{filtered.length}</span>
        </h2>
        <label>
          <Search size={16} />
          <input
            type="search"
            placeholder="Tìm mã đơn"
            value={query}
            aria-label="Tìm mã đơn"
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
      </div>
      {!samples.length && !error && (
        <div className="orders" aria-busy aria-label="Đang tải danh sách đơn hàng">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="orders-skel">
              <Skeleton className="h-8 w-28" />
              <Skeleton className="h-4 w-16" />
              <Skeleton className="ml-auto h-4 w-20" />
            </div>
          ))}
        </div>
      )}
      {samples.length > 0 && !filtered.length && (
        <EmptyState
          icon={<Search size={20} />}
          title="Không tìm thấy đơn hàng"
          action={
            <button className="text-accent underline" onClick={() => setQuery("")}>
              Xóa tìm kiếm
            </button>
          }
        >
          Thử mã đơn khác.
        </EmptyState>
      )}
      <div className="orders">
        {filtered.map((s, i) => (
          <button
            key={s.name}
            className="nep-rise"
            style={{ "--i": Math.min(i, 10) + 3 } as React.CSSProperties}
            disabled={loading}
            onClick={(e) => {
              e.currentTarget.dataset.picked = "1";
              onPick(s.name);
            }}
          >
            <Swatch name={s.name} thumbs={s.thumbs} />
            <strong>{s.name}</strong>
            <span className="order-sizes">
              {sortSizes(Object.keys(s.order))
                .filter((k) => s.order[k])
                .join("  /  ")}
            </span>
            <span>{fmtInt(sum(Object.values(s.order)))} sp</span>
            <span>{fmtInt(s.W)} mm</span>
            <ArrowUpRight size={18} />
          </button>
        ))}
      </div>
    </div>
  );
}
