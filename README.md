# Nếp: giác sơ đồ và lập kế hoạch cắt vải

Sản phẩm IT Hackathon 2026. Từ đơn hàng, khổ vải và bộ rập, Nếp tự chọn sơ đồ, số lớp và vị trí từng chi tiết sao cho **đúng số lượng, tốn ít vải nhất**.

**Dùng thử:** https://nep-giacsodo.koreacentral.cloudapp.azure.com

## Chạy trên máy (macOS, Linux, WSL)

Cần Python 3.10+, Node.js 20+ và [Rust](https://rustup.rs).

```bash
git clone https://github.com/Nostidus4/ithackathon-2026-nesting.git
cd ithackathon-2026-nesting/finals
./run.sh                    # rồi mở http://localhost:8700
```

Không cần key nào. Muốn trợ lý dùng Gemini thì `cp .env.example .env` rồi điền `GEMINI_API_KEY`. Hướng dẫn đầy đủ (Docker, cấu hình, kiểm thử, lỗi hay gặp): [`finals/README.md`](finals/README.md).

## Trong repo có gì

- [`finals/`](finals/README.md): sản phẩm chung kết (web, máy chủ, engine giác sơ đồ).
- Các thư mục còn lại (`kas/`, `src/`, `baselines/`, `experiments/`, `research/`, `results/`): vòng loại, mô tả ở [`docs/VONG_LOAI.md`](docs/VONG_LOAI.md).
