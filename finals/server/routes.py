"""HTTP endpoints. Thin: validate, call the job service, shape the answer."""
from __future__ import annotations
import math
from typing import Any
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from .http_utils import client_key
from .jobs import BudgetError, QueueFull
from .schemas import Health, JobCreated, JobRequest, JobState, JobSummary, ValidateRequest
from .validate import validate

router = APIRouter(prefix="/api")
NOT_FOUND = "Không tìm thấy lượt tính (mã sai, hoặc đã bị xóa khỏi lịch sử)."
STATE_DOC = {200: {"model": JobState}}


def _service(request: Request): return request.app.state.cutplan.service()


def _job_or_404(request: Request, job_id: str):
    job = _service(request).get(job_id)
    if job is None: raise HTTPException(404, NOT_FOUND)
    return job


# ---------------------------------------------------------------- samples
@router.get("/samples", tags=["Dữ liệu mẫu"], summary="Danh sách bộ dữ liệu mẫu")
def samples(request: Request) -> list[dict[str, Any]]:
    return request.app.state.cutplan.samples.listing()


@router.get("/samples/{name}", tags=["Dữ liệu mẫu"], summary="Một bộ dữ liệu mẫu (đúng định dạng file đề thi)", responses={404: {"description": "Không có bộ dữ liệu này"}})
def sample(name: str, request: Request) -> dict[str, Any]:
    data = request.app.state.cutplan.samples.get(name)
    if data is None: raise HTTPException(404, "Không có bộ dữ liệu này")
    return data


# ---------------------------------------------------------------- validation
@router.post("/validate", tags=["Kiểm tra"], summary="Kiểm tra độc lập một file kết quả với đầu vào",
             description="Chạy bộ kiểm tra riêng, không dùng thuật toán giác: đủ số lượng từng cỡ, đủ chi tiết mỗi bộ, không chồng, nằm trong khổ vải, đúng chiều hướng.")
def check(body: ValidateRequest) -> dict[str, Any]:
    out = validate(body.input, body.result, body.mode, body.limits, body.piece_rot)
    for key in ("max_overlap_mm", "max_outside_mm"):
        if not math.isfinite(out[key]): out[key] = 1e9          # JSON has no infinity
    return out


# ---------------------------------------------------------------- jobs
@router.post("/jobs", tags=["Lượt tính"], summary="Bắt đầu một lượt tính (xếp hàng nếu máy đang bận)", response_model=JobCreated,
             responses={400: {"description": "Dữ liệu không hợp lệ (thông báo tiếng Việt)"}, 413: {"description": "Dữ liệu quá lớn"}, 429: {"description": "Hàng đợi đầy hoặc quá số lượt cho phép của một người dùng"}})
def create_job(body: JobRequest, request: Request) -> dict[str, str]:
    try: job = _service(request).submit(body, client_key(request))
    except (ValueError, BudgetError) as e: raise HTTPException(400, f"Dữ liệu không hợp lệ: {e}")
    except QueueFull as e: raise HTTPException(429, str(e))
    return {"job_id": job.id}


@router.get("/jobs", tags=["Lượt tính"], summary="Lịch sử các lượt tính gần đây (không kèm hình học)", response_model=list[JobSummary])
def recent_jobs(request: Request, limit: int = Query(20, ge=1, le=100)) -> list[dict]:
    service = _service(request)
    if not service.settings.public_history: raise HTTPException(403, "Lịch sử chung đang tắt trên máy chủ này.")   # orders of other users are private
    return service.recent(limit)


@router.get("/jobs/{job_id}", tags=["Lượt tính"], summary="Trạng thái và kết quả một lượt tính (hỏi lại mỗi ~1 giây)", responses={**STATE_DOC, 404: {"description": NOT_FOUND}})
def job_state(job_id: str, request: Request) -> JSONResponse:
    return JSONResponse(_job_or_404(request, job_id).state())


@router.post("/jobs/{job_id}/stop", tags=["Lượt tính"], summary="Dừng: hủy ngay nếu đang chờ; nếu đang chạy thì giữ kết quả tốt nhất",
             responses={**STATE_DOC, 404: {"description": NOT_FOUND}})
def stop_job(job_id: str, request: Request) -> JSONResponse:
    service = _service(request)
    return JSONResponse(service.stop(_job_or_404(request, job_id)))


@router.get("/jobs/{job_id}/export", tags=["Lượt tính"], summary="File kết quả của một phương án, đúng định dạng nộp (mục 3.2 đề thi)",
            responses={404: {"description": "Không có lượt tính hoặc phương án này"}})
def export_plan(job_id: str, request: Request, plan: str | None = Query(None, description="Mã phương án (P1, M1, R1...). Mặc định: phương án đề xuất")) -> JSONResponse:
    plans = _job_or_404(request, job_id).state()["plans"]
    chosen = next((p for p in plans if p["id"] == plan), None) if plan else (plans[0] if plans else None)
    if chosen is None: raise HTTPException(404, "Lượt tính này chưa có phương án nào" if not plan else f"Không có phương án {plan}")
    result = {"markers": [{"marker_id": m["marker_id"], "spreads": m["spreads"]} for m in chosen["markers"]],
              "placements": [{k: q[k] for k in ("marker_id", "set_id", "size", "piece_id", "vertices")} for m in chosen["markers"] for q in m["placements"]]}
    return JSONResponse(result, headers={"Content-Disposition": f'attachment; filename="cutting-plan-{job_id}-{chosen["id"]}.json"'})


# ---------------------------------------------------------------- operations
@router.get("/health", tags=["Vận hành"], summary="Tình trạng máy chủ (dùng cho giám sát / Docker)", response_model=Health)
def health(request: Request) -> dict:
    return _service(request).health()
