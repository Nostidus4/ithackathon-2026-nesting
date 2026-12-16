# WP1 — Quy luật compute × seed (TRẠNG THÁI: đang chờ chạy, chưa có số liệu mới)

## Thiết lập đã kiểm tra (16/12)
- Binary đóng băng `results/bench/quality/bin/kas` sha256 715a2c49… = `dev200/bin_m9_81c0773/kas` (đã so sha). `run_cfg.sh` đúng: resumable, validate mọi output bằng `kas validate`, ghi `summary.jsonl` (kèm load, wall), mini_30 một instance/lượt. Không truyền `--threads` nhưng mặc định auto = `available_parallelism` = 8 trên Mac này (log t100_s0 cũ ghi `threads=8`) ⇒ tương đương `--threads 8`.
- **t100_s0 tái dùng** `results/bench/kas_m9/mini_new_s0` (Σn 602, n/UB 0.8510, 0 invalid): kết quả sinh lúc 14/12 11:20, **trước** khi đóng băng binary (13:57); không có file `.rs` nào trong `kas/crates` bị sửa giữa 11:20 14/12 và 21:29 15/12 ⇒ cùng mã nguồn m9 (không chứng minh được byte-identical vì thư mục không có git; sparrow vốn không tất định nên không thể kiểm bằng so output). Vì vậy coi là cùng cấu hình; nếu muốn chắc, chạy lại `run_cfg.sh t100_s0b 100 0` (0.83 h).
- Ghi chú: `kas_m9/mini_new_s1` (seed 1, cùng m9) có thể là proxy t100_s1 nếu cần kết quả sớm.

## Hàng đợi
`experiments/quality/wp1_queue.sh` (nohup + caffeinate): chờ `fresh150/s0/summary.jsonl` có ALLDONE **và** `ai_forecast/fresh150_result.json` tồn tại **và** không còn tiến trình `kas`, rồi chạy tuần tự t300_s0, t100_s1, t600_s0, t100_s2, t300_s1 (ước ≈ 11.7 h wall). Log: `results/bench/quality/wp1_queue.log`. Phân tích: `python3 experiments/quality/wp1_analyze.py` (dùng các cấu hình đã xong; in Σn, n/UB, invalid, W/T/L, bootstrap CI, phân bố thời điểm commit cuối).

## Kết quả
(chưa có — điền sau khi hàng đợi chạy; áp dụng luật: t600−t100 < +0.003 ⇒ bão hòa; best-of-3(t100) ≥ t300_s0 ⇒ ưu tiên nhiều lượt ngắn.)
