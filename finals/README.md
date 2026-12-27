# Nếp: giác sơ đồ và lập kế hoạch cắt vải

Sản phẩm chung kết IT Hackathon 2026. Từ đơn hàng (số lượng từng cỡ), khổ vải và bộ rập, Nếp tự lập kế hoạch cắt: chọn các sơ đồ, số lớp vải và vị trí từng chi tiết sao cho **đúng số lượng, tốn ít vải nhất**.

- **Bản chạy sẵn:** https://nep-giacsodo.koreacentral.cloudapp.azure.com
- **Nhóm:** xem mục "Nhóm" trong web hoặc `web/public/team.json`

## 1. Chạy nhanh

### Cách A: Docker (dùng được trên Windows, macOS, Linux)

Cần [Docker](https://docs.docker.com/get-docker/). Chạy trong thư mục chứa file README này:

```bash
docker build -t nep .
docker run --rm -p 8700:8700 -v nep-data:/data nep
```

Mở **http://localhost:8700**. Lần build đầu mất vài phút.

### Cách B: chạy trực tiếp (macOS, Linux, WSL)

| Cần có | Phiên bản | Cài đặt |
|---|---|---|
| Python | 3.10 trở lên | https://www.python.org/downloads |
| Node.js | 20 trở lên | https://nodejs.org |
| Rust | bản stable | https://rustup.rs |

```bash
./run.sh
```

Lệnh này tự cài thư viện Python, build engine Rust, build giao diện (chỉ phần còn thiếu), rồi mở máy chủ tại **http://localhost:8700**. Nhấn `Ctrl+C` để dừng.

<details><summary>Chạy từng bước bằng tay</summary>

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
(cd engine && cargo build --release --locked -p marker)
(cd web && npm ci && npm run build)
.venv/bin/python -m server
```
</details>

## 2. Dùng thử trong 1 phút

1. Mở web, chọn một đơn mẫu (ví dụ **44720**), hoặc tải lên file JSON của bạn.
2. Chọn chiều hướng giác: *Tất cả 1 chiều*, *Mỗi bộ 1 chiều* hoặc *Tự do*.
3. Để trống các giới hạn thì phần mềm tự đề xuất số lớp, số bộ và chiều dài bàn cắt.
4. Chọn thời gian (**10 phút** cho kết quả tốt nhất) rồi bấm **Lập kế hoạch cắt**. Có thể bấm Dừng bất cứ lúc nào để giữ kết quả tốt nhất.
5. Xem sơ đồ, so sánh phương án, nhập giá vải ở "Quy ra tiền", xuất sơ đồ hoặc in báo cáo.

Máy chủ tính **một đơn mỗi lúc**, đơn sau xếp hàng. Càng nhiều nhân CPU thì kết quả càng tốt; không cần GPU.

## 3. Cách hoạt động

1. **Đoán:** hồi quy Bayes học ngay trong lúc chạy, đoán hiệu suất của các tỷ lệ cỡ chưa giác.
2. **Chọn:** Thompson sampling cùng quy hoạch tuyến tính chọn tỷ lệ đáng giác tiếp.
3. **Giác:** engine Rust xếp chi tiết vào sơ đồ ngắn nhất, chỉ ở 0° hoặc 180°.
4. **Ghép và nén:** ghép các sơ đồ tốt, rồi dồn thời gian cuối để nén tiếp.
5. **Chốt:** quy hoạch nguyên chọn số lớp để đủ đúng số lượng với ít vải nhất.
6. **Kiểm tra:** bộ kiểm tra độc lập, không dùng chung code với thuật toán, tính lại mọi điều kiện của đề.

Chi tiết: `docs/GIAI_THICH_THUAT_TOAN.pdf` và `CO_SO_TOAN.md`.

## 4. Cấu trúc mã nguồn

| Thư mục / file | Nội dung |
|---|---|
| `engine/marker/` | Engine giác một sơ đồ (Rust) |
| `engine/crates/sparrow/` | Bản fork của thư viện sparrow (MIT) mà engine dùng |
| `server/planner.py`, `pool.py`, `endgame.py` | Thuật toán lập kế hoạch cắt |
| `server/validate.py` | Bộ kiểm tra độc lập |
| `server/app.py`, `routes.py`, `schemas.py` | API; tài liệu ở `API.md` và `/api/docs` |
| `server/scheduler.py`, `jobs.py`, `kinds/` | Hàng đợi và các loại việc |
| `server/db/` | Lịch sử bằng SQLite; xem `DATABASE.md` |
| `server/assistant.py` | Trợ lý tiếng Việt |
| `web/src/` | Giao diện React và TypeScript |
| `data/` | Đơn mẫu |
| `tests/`, `web/scripts/` | Kiểm thử máy chủ và giao diện |

## 5. Cấu hình (không bắt buộc)

Đặt bằng biến môi trường, danh sách đầy đủ ở `server/settings.py`.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `CUTPLAN_PORT` | 8700 | Cổng web |
| `CUTPLAN_CORES` | tất cả | Số luồng dùng để tính |
| `CUTPLAN_DATA_DIR` | `var/` | Nơi lưu lịch sử |
| `CUTPLAN_MAX_QUEUED` | 12 | Số đơn chờ tối đa |
| `CUTPLAN_TRUSTED_PROXIES` | trống | Địa chỉ reverse proxy, **cần đặt khi chạy sau proxy** |
| `GEMINI_API_KEY` | trống | Bật trợ lý dùng Gemini |

### Key cho trợ lý AI

Web chạy đầy đủ **không cần key nào**; trợ lý khi đó dùng chế độ cơ bản. Muốn trợ lý dùng Gemini:

1. Tạo key tại https://aistudio.google.com/apikey
2. `cp .env.example .env`, mở `.env` và điền vào `GEMINI_API_KEY=`
3. Chạy lại `./run.sh` (với Docker: thêm `--env-file .env` vào lệnh `docker run`)

File `.env` đã nằm trong `.gitignore` nên git không đẩy nó lên. Đừng dán key vào code, issue hay ảnh chụp màn hình. `.env` chỉ đọc bốn biến có trong `.env.example`; các biến `CUTPLAN_*` đặt trên dòng lệnh, ví dụ `CUTPLAN_PORT=8701 ./run.sh`.

## 6. Kiểm thử

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests                       # khoảng 6 phút
ENGINE_BIN=$PWD/engine/target/release/marker .venv/bin/python -m pytest tests   # thêm các test cần engine thật
```

Kiểm tra một file kết quả bằng dòng lệnh: `.venv/bin/python -m server.validate DON.json KET_QUA.json --mode free`

## 7. Lỗi hay gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `Missing the nesting engine and cargo` | Cài Rust, mở terminal mới, chạy lại `./run.sh` |
| Mở web thấy trống hoặc 404 | Chưa build giao diện: `cd web && npm ci && npm run build` |
| Cổng 8700 đang bận | `CUTPLAN_PORT=8701 ./run.sh` |
| `./run.sh: Permission denied` | `chmod +x run.sh` hoặc `bash run.sh` |
| Windows không chạy được `run.sh` | Dùng Docker hoặc WSL |

## 8. Thư viện bên thứ ba và AI

- **sparrow** (MIT, © 2025 Jeroen Gardeyn, KU Leuven): thuật toán giác nền, đã fork và sửa; giấy phép ở `engine/crates/sparrow/LICENSE`.
- **jagua-rs** (MPL-2.0): phát hiện va chạm, dùng nguyên bản.
- FastAPI, NumPy, SciPy, Shapely, React, Vite, Tailwind CSS, Lucide.
- Nhóm có dùng công cụ AI (Claude Code) khi lập trình. Trong sản phẩm, AI chỉ gợi ý; mọi con số hiệu suất do bộ kiểm tra độc lập tính.
