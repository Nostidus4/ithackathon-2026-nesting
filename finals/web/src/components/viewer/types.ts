import type { Placement } from "../../types";

export interface ViewerProps {
  placements: Placement[];
  W: number;
  length: number;
  colorBy: "size" | "set";
  labels: boolean;
  locked?: Set<number>;
  selected?: Set<number>;
  overlap?: Set<number>;
  outside?: Set<number>;
  /** pairs of piece indexes that overlap; the shared area is painted red */
  overlapPairs?: [number, number][];
  /** snap/contact guides while dragging: world x (along the cloth) or y (across) */
  guides?: { x?: number; y?: number }[];
  /** pieces glide to their new positions when the placements change under the same fitKey */
  animateChanges?: boolean;
  sideTools?: React.ReactNode;
  presentation?: boolean;
  patterns?: boolean;
  highlightSize?: string;
  editable?: boolean;
  compact?: boolean;
  limitLength?: number | null;
  limitKind?: "user" | "auto";
  live?: boolean;
  dragOffset?: [number, number] | null;
  onSelect?: (idx: number | null, additive: boolean) => void;
  onDragMove?: (dx: number, dy: number, scale: number) => void;
  onDragEnd?: (moved: boolean) => void;
  canDrag?: (idx: number) => boolean;
  onHover?: (idx: number | null) => void;
  /** piece index to flash (e.g. "go to the offending piece") */
  focusIdx?: number | null;
  focusKey?: number;
  className?: string;
  fitKey?: string | number;
  /** a long marker starts zoomed in (up to this many times the width fit) so the pieces use the height; pan to see the rest */
  fillHeight?: number;
}
export interface View {
  s: number;
  tx: number;
  ty: number;
}
/** piece animation (settling in, gliding between layouts) */
export interface PieceAnim {
  t0: number;
  dur: number;
  kind: "appear" | "glide";
  from?: Map<string, [number, number]>;
  keys: string[];
}
