# Experiment Log
| ID | Ngày | Mục đích | Lệnh / cấu hình | Seed | Kết quả | Ghi chú |
|---|---|---|---|---|---|---|
| E001 | 2026-12-13 | Thống kê dataset | `.venv/bin/python experiments/dataset_analysis/analyze_dataset.py` | 42 | UB_area 6/21/44; 0 polygon invalid | Opus đã kiểm lại độc lập set area/UB/convexity |
| E002 | 2026-12-13 | Probe checker demo bằng node | `node experiments/checker_probe/probe.js` | – | ngưỡng khe 0.999999; biên ±1e-6; flip bị từ chối | Worker gốc không chỉnh sửa |
