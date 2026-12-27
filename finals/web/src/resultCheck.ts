import type { ResultFile } from "./types";

export interface ResultParse {
  file?: ResultFile;
  errors: string[];
}
const isObj = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);
const isInt = (x: unknown): x is number => typeof x === "number" && Number.isInteger(x);
const isPt = (v: unknown) =>
  Array.isArray(v) &&
  v.length === 2 &&
  typeof v[0] === "number" &&
  typeof v[1] === "number" &&
  isFinite(v[0]) &&
  isFinite(v[1]);

/** Check the shape of a result file before it is drawn or sent. Never throws; every message names the wrong field. */
export function checkResult(raw: unknown): ResultParse {
  const errors: string[] = [];
  const add = (m: string) => {
    if (errors.length < 12) errors.push(m);
    else if (errors.length === 12) errors.push("... và còn lỗi khác.");
  };
  if (!isObj(raw))
    return { errors: ["Gốc của file kết quả phải là một đối tượng JSON có hai khóa markers và placements."] };
  const { markers, placements } = raw;
  if (!Array.isArray(markers)) add("markers phải là một danh sách các sơ đồ, mỗi sơ đồ có marker_id và spreads.");
  else
    markers.forEach((m, i) => {
      if (!isObj(m))
        return add(
          `markers[${i}] phải là một đối tượng có marker_id và spreads (hiện là ${m === null ? "null" : typeof m}).`,
        );
      if (!isInt(m.marker_id)) add(`markers[${i}].marker_id phải là số nguyên.`);
      if (!Array.isArray(m.spreads)) add(`markers[${i}].spreads phải là một danh sách số nguyên, ví dụ [3, 2].`);
      else if (!m.spreads.every((s) => isInt(s) && s > 0)) add(`markers[${i}].spreads chỉ được chứa số nguyên dương.`);
    });
  if (!Array.isArray(placements)) add("placements phải là một danh sách các chi tiết đã xếp.");
  else
    placements.forEach((p, i) => {
      const w = `placements[${i}]`;
      if (!isObj(p)) return add(`${w} phải là một đối tượng (hiện là ${p === null ? "null" : typeof p}).`);
      if (!isInt(p.marker_id)) add(`${w}.marker_id thiếu hoặc không phải số nguyên.`);
      if (!isInt(p.set_id)) add(`${w}.set_id thiếu hoặc không phải số nguyên.`);
      if (typeof p.size !== "string" || !p.size.trim())
        add(`${w}.size thiếu hoặc sai (phải là tên cỡ, ví dụ "M" hoặc "41").`);
      if (typeof p.piece_id !== "string" || !p.piece_id) add(`${w}.piece_id thiếu hoặc không phải chuỗi.`);
      if (!Array.isArray(p.vertices) || p.vertices.length < 3)
        add(`${w}.vertices cần là danh sách ít nhất 3 đỉnh dạng [x, y].`);
      else if (!p.vertices.every(isPt))
        add(`${w}.vertices: mỗi đỉnh phải là một cặp số [x, y] (không được null hay chuỗi).`);
    });
  return errors.length ? { errors } : { file: raw as unknown as ResultFile, errors };
}
