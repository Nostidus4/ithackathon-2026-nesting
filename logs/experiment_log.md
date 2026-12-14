# Experiment Log
| ID | Ngày | Mục đích | Lệnh / cấu hình | Seed | Kết quả | Ghi chú |
|---|---|---|---|---|---|---|
| E001 | 2026-12-13 | Thống kê dataset | `.venv/bin/python experiments/dataset_analysis/analyze_dataset.py` | 42 | UB_area 6/21/44; 0 polygon invalid | Opus đã kiểm lại độc lập set area/UB/convexity |
| E002 | 2026-12-13 | Probe checker demo bằng node | `node experiments/checker_probe/probe.js` | – | ngưỡng khe 0.999999; biên ±1e-6; flip bị từ chối | Worker gốc không chỉnh sửa |

## 2026-12-14 09:40 — Cổng 2 + ACC-2 (Opus xác minh)
- Cổng 2 (replay khối H3e bằng Rust DP): 600/600 (S2), 601/601 (rot180), 30/30 khớp n với Python [agent T2c].
- ACC-2 `kas --time 100` mini_30 seed 0: tổng 601 bộ, n/UB 0.8502 (H3e 0.8471); wall max 80.43 s.
  Opus tự kiểm: Python exact validator 30/30 hợp lệ, tổng n=601; node oracle 0 invalid. `cargo test --release --offline --workspace` pass toàn bộ (gồm e2e 5/5).
- ⇒ Qua kill criterion 15/12: đường chính thức = Rust `kas`.
- Hạn chế: 1 seed; mảnh tròn hiện chỉ có nghiệm shelf (guard); chưa dùng 20 s cuối ngân sách.
- Q4 (T1): thư viện +k3+k4+hier+rot180 offline 606 bộ, 0.8545, 30/30 qua 2 checker sau repair — tốn thêm 25–75% compute, chưa so cùng ngân sách.
