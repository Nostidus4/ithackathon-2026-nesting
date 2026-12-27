import { useRef, useState } from "react";
import { LayoutGrid, Scan, Ruler } from "lucide-react";
import { area, bbox, sizesOf } from "../geometry";
import { useApp } from "../store";
import type { InPiece } from "../types";
import { AnimatedNumber, fmt, fmtInt } from "./ui";
import { sum } from "../metrics";

function Drawing({ piece }: { piece: InPiece }) {
  const b = bbox(piece.vertices);
  const w = b.x1 - b.x0,
    h = b.y1 - b.y0;
  const k = Math.min(480 / w, 260 / h);
  const left = 300 - (k * w) / 2,
    top = 165 - (k * h) / 2;
  const right = left + k * w,
    bottom = top + k * h;
  const points = piece.vertices.map(([x, y]) => [left + (x - b.x0) * k, top + (b.y1 - y) * k].join(",")).join(" ");
  return (
    <div className="drawing vt-thumb-target">
      <svg viewBox="0 0 640 370" role="img" aria-label={`${piece.id}, rộng ${fmt(w)} mm, cao ${fmt(h)} mm`}>
        <g key={piece.id + points.length + Math.round(w)} className="draw-in">
          <path
            className="draw-frame"
            stroke="currentColor"
            strokeDasharray="4 5"
            opacity=".5"
            fill="none"
            d={`M${left} ${bottom + 25}V${top}H${right + 25}M${right + 25} ${bottom}H${left}M${right} ${top}V${bottom + 25}`}
          />
          <polygon className="draw-fill" fill="var(--accent)" fillOpacity=".13" points={points} />
          <polygon
            className="draw-shape"
            pathLength={1}
            stroke="currentColor"
            strokeWidth="2"
            strokeLinejoin="round"
            fill="none"
            points={points}
          />
          <path
            className="draw-dim"
            pathLength={1}
            stroke="currentColor"
            fill="none"
            d={`M${left} ${bottom + 20}H${right} M${left} ${bottom + 15}v10 M${right} ${bottom + 15}v10
          M${right + 20} ${top}V${bottom} M${right + 15} ${top}h10 M${right + 15} ${bottom}h10`}
          />
          <g className="draw-text" textAnchor="middle" fill="currentColor" fontSize="15">
            <text x="300" y={bottom + 44}>
              {fmt(w, 1)} mm
            </text>
            <text transform={`translate(${right + 43} 165) rotate(-90)`}>{fmt(h, 1)} mm</text>
          </g>
        </g>
      </svg>
      <footer>
        <strong>{piece.id}</strong>
        <span>{piece.quantity} chi tiết/bộ</span>
        <span>
          <AnimatedNumber value={area(piece.vertices) / 100} decimals={1} duration={400} /> cm²
        </span>
      </footer>
    </div>
  );
}

export function PatternDesk() {
  const { input, inputName } = useApp();
  const [chosen, choose] = useState("");
  const [index, select] = useState(0);
  const [grid, setGrid] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  if (!input) return null;
  const sizes = sizesOf(input);
  const size = sizes.includes(chosen) ? chosen : sizes[0];
  const pieces = input.pieces.filter((p) => p.size === size);
  const active = pieces[index] ?? pieces[0];
  return (
    <section data-testid="ready" className="desk">
      <div className="order-heading">
        <h1 title={inputName}>{inputName}</h1>
        <p>
          <Ruler size={17} /> Khổ {fmtInt(input.W)} mm <span>·</span> {fmtInt(sum(Object.values(input.order)))} sản phẩm
        </p>
      </div>
      <div className="desk-nav">
        {sizes.map((s) => (
          <button
            key={s}
            aria-pressed={s === size}
            onClick={() => {
              choose(s);
              select(0);
            }}
          >
            {s}
            <span>{fmtInt(input.order[s] || 0)}</span>
          </button>
        ))}
        <button className="ml-auto" onClick={() => setGrid(!grid)}>
          {grid ? <Scan size={18} /> : <LayoutGrid size={17} />}
          {grid ? "Chi tiết" : "Toàn bộ"}
        </button>
      </div>
      {!active ? (
        <p>Chưa có rập cho cỡ này.</p>
      ) : (
        <div className={grid ? "desk-grid" : "desk-split"}>
          {!grid && <Drawing piece={active} />}
          <div
            className="pieces"
            ref={list}
            aria-label="Bộ rập (phím mũi tên để chuyển chi tiết)"
            onKeyDown={(e) => {
              const k = e.key;
              const next = k === "ArrowDown" || k === "ArrowRight" ? 1 : k === "ArrowUp" || k === "ArrowLeft" ? -1 : 0;
              if (!next && k !== "Home" && k !== "End") return;
              e.preventDefault();
              const i =
                k === "Home"
                  ? 0
                  : k === "End"
                    ? pieces.length - 1
                    : Math.max(0, Math.min(pieces.length - 1, pieces.indexOf(active) + next));
              select(i);
              setGrid(false);
              requestAnimationFrame(() => {
                const b = list.current?.querySelectorAll<HTMLElement>("button")[i];
                b?.focus({ preventScroll: true });
                b?.scrollIntoView({ block: "nearest", behavior: "smooth" });
              });
            }}
          >
            {pieces.map((piece, i) => {
              const b = bbox(piece.vertices);
              return (
                <button
                  key={i}
                  aria-pressed={!grid && active === piece}
                  onClick={() => {
                    select(i);
                    setGrid(false);
                  }}
                >
                  <svg viewBox={`${b.x0} ${-b.y1} ${b.x1 - b.x0} ${b.y1 - b.y0}`} aria-hidden>
                    <polygon
                      transform="scale(1,-1)"
                      points={piece.vertices.join(" ")}
                      fill="currentColor"
                      fillOpacity=".13"
                      stroke="currentColor"
                      strokeLinejoin="round"
                      vectorEffect="non-scaling-stroke"
                    />
                  </svg>
                  <b>{piece.id}</b>
                  <span>× {piece.quantity}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
