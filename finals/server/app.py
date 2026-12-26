"""HTTP API (see API.md) + static web app. Run: python -m uvicorn server.app:app --port 8700"""
import json, threading
from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from .core import ROOT
from .jobs import JOBS, Job
from .validate import validate
from .assistant import router as assistant_router

app = FastAPI(title="Cutting Plan"); app.add_middleware(GZipMiddleware, minimum_size=2000)
DATA = {p.stem: p for p in sorted((ROOT / "data").glob("*.json"))}


@app.get("/api/samples")
def samples():
    out = []
    for n, p in DATA.items():
        d = json.loads(p.read_text()); out.append({"name": n, "W": d["W"], "order": d["order"]})
    return out


@app.get("/api/samples/{name}")
def sample(name: str):
    if name not in DATA: raise HTTPException(404, "Không có bộ dữ liệu này")
    return json.loads(DATA[name].read_text())


@app.post("/api/validate")
def check(b: dict = Body(...)):
    if not isinstance(b.get("input"), dict) or not isinstance(b.get("result"), dict): raise HTTPException(400, "Thiếu dữ liệu đầu vào (input) hoặc file kết quả (result)")
    if b.get("mode", "free") not in ("one_way", "per_set", "free"): raise HTTPException(400, "Chế độ chiều hướng không hợp lệ")
    try: return validate(b.get("input"), b.get("result"), b.get("mode", "free"), b.get("limits"), b.get("piece_rot"))
    except Exception as e: raise HTTPException(400, f"Không kiểm tra được, dữ liệu sai cấu trúc: {type(e).__name__}: {e}")


@app.post("/api/jobs")
def create(b: dict = Body(...)):
    if b.get("kind") not in ("plan", "marker", "renest"): raise HTTPException(400, "kind không hợp lệ")
    try: j = Job(b)
    except Exception as e: raise HTTPException(400, f"Dữ liệu không hợp lệ: {e}")
    if len(JOBS) > 60:
        for k in [k for k, v in JOBS.items() if v.t1][:20]: JOBS.pop(k, None)
    threading.Thread(target=j.run, daemon=True).start()
    return {"job_id": j.id}


def job(i):
    if i not in JOBS: raise HTTPException(404, "Không tìm thấy lượt tính (máy chủ có thể đã khởi động lại)")
    return JOBS[i]


@app.get("/api/jobs/{i}")
def get(i: str): return job(i).state()


@app.post("/api/jobs/{i}/stop")
def stop(i: str): j = job(i); j.stop(); return j.state()


app.include_router(assistant_router)        # /api/assistant/*: settings from a sentence, questions about the result (basic mode works without a key)


if (ROOT / "web/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="web")
