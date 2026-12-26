import { useEffect, useState } from "react";
import { ArrowUpRight, Search, ClipboardPaste, Upload, Shapes } from "lucide-react";
import type { InPiece, SampleInfo } from "../types";
import { area, bbox } from "../geometry";
import { api } from "../api";
import { fmtInt } from "./ui";
import { sum } from "../metrics";

function Swatch({ name }: {name: string}) {
  const [pieces, setPieces] = useState<InPiece[]>([]);
  useEffect(() => {
    let active = true;
    api.sample(name).then(({pieces}) => {
      if (active) setPieces(pieces.filter(p => p.size === pieces[0]?.size)
        .sort((a,b) => area(b.vertices) - area(a.vertices)).slice(0, 3));
    }).catch(() => { /* A failed thumbnail should not block selection. */ });
    return () => { active = false; };
  }, [name]);
  return <div className="swatch" aria-hidden>
    {!pieces.length ? <Shapes size={40}/> : pieces.map((piece,i) => {
      const b = bbox(piece.vertices);
      const w = b.x1 - b.x0, h = b.y1 - b.y0;
      return <svg key={i} viewBox={`${b.x0-2} ${b.y0-2} ${w+4} ${h+4}`}>
        <polygon points={piece.vertices.join(" ")} fill="currentColor" fillOpacity={0.6-i*.15} stroke="currentColor" vectorEffect="non-scaling-stroke" strokeWidth="1.2"/>
      </svg>;
    })}
  </div>;
}

interface Props {
  samples: SampleInfo[]; loading: boolean; over: boolean; error: string;
  onFile: () => void; onPaste: () => void; onPick: (name: string) => void;
  onDrop: (file: File) => void; setOver: (over: boolean) => void;
}
export function Landing({ samples, loading, over, error, onFile, onPaste, onPick, onDrop, setOver }: Props) {
  const [query, setQuery] = useState("");
  const filtered = samples.filter(s => s.name.toLowerCase().includes(query.trim().toLowerCase()));
  return <div data-testid="empty" className="landing">
    <div className={'cover' + (over ? ' dropping' : '')}
      onDragOver={e => {e.preventDefault(); setOver(true);}}
      onDragLeave={() => setOver(false)}
      onDrop={e => {e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) onDrop(f);}}>
      <div className="cover-copy">
      <h1>{over ? "Thả file tại đây" : <>Lập kế hoạch<br/><em>cắt vải.</em></>}</h1>
      <div className="actions">
        <button onClick={onFile} disabled={loading}><Upload size={18}/>Mở đơn hàng</button>
        <button onClick={onPaste}><ClipboardPaste size={17}/>Dán JSON</button>
      </div>
      </div>
      <div className="fabric-photo" aria-hidden />
    </div>
    {error && <p role="alert" className="mt-4 text-bad">{error}</p>}
    <div className="catalog">
      <h2>Đơn hàng mẫu <span>{filtered.length}</span></h2>
      <label><Search size={16}/><input type="search" placeholder="Tìm mã đơn" value={query}
        aria-label="Tìm mã đơn" onChange={e => setQuery(e.target.value)} /></label>
    </div>
    {!samples.length && !error && "Đang tải…"}
    {samples.length > 0 && !filtered.length && <p role="status">Không tìm thấy đơn hàng.</p>}
    <div className="orders">{filtered.map(s =>
      <button key={s.name} disabled={loading} onClick={() => onPick(s.name)}>
        <Swatch name={s.name}/>
        <strong>{s.name}</strong>
        <span className="order-sizes">{Object.keys(s.order).filter(k => s.order[k]).join("  /  ")}</span>
        <span>{fmtInt(sum(Object.values(s.order)))} sp</span>
        <span>{fmtInt(s.W)} mm</span>
        <ArrowUpRight size={18}/>
      </button>)}</div>
  </div>;
}
