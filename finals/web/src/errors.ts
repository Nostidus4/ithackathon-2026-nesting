/** One error type for every call to the server. `message` is always plain Vietnamese, ready to show. */
export class ApiError extends Error {
  status: number; // HTTP status; 0 = the server could not be reached
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}
export const NO_CONNECTION = "Không kết nối được máy chủ. Hãy kiểm tra máy chủ đã chạy chưa.";
/** Build the error for a failed response. A 4xx carries the server's own Vietnamese sentence; anything else gets a neutral one (never English or a status line). */
export async function errorOf(r: Response): Promise<ApiError> {
  let detail: string | null = null;
  try {
    const b = await r.json();
    if (typeof b?.detail === "string") detail = b.detail;
  } catch {
    /* no body */
  }
  if (r.status >= 400 && r.status < 500 && detail && /[À-ỹ]/.test(detail)) return new ApiError(detail, r.status);
  if (r.status === 404) return new ApiError("Không tìm thấy mục này. Có thể nó đã bị xóa, kể cả từ một tab khác.", 404);
  if (r.status === 429)
    return new ApiError("Bạn thao tác quá nhanh hoặc máy chủ đang bận. Hãy đợi một lúc rồi thử lại.", 429);
  if (r.status === 413) return new ApiError("Dữ liệu gửi lên quá lớn.", 413);
  return new ApiError(
    r.status >= 500 ? "Máy chủ đang gặp sự cố. Hãy thử lại sau ít phút." : "Yêu cầu không hợp lệ.",
    r.status,
  );
}
/** For joining a message into a longer sentence without a doubled full stop. */
export const noDot = (m: string) => m.replace(/[.\s]+$/, "");
/** Errors worth retrying (server busy, restarting, or unreachable) as opposed to answers that will not change (404, 400...). */
export const transient = (e: unknown) =>
  !(e instanceof ApiError) || e.status === 0 || e.status >= 500 || e.status === 429 || e.status === 408;
