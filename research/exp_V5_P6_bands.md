# V5-P6: y-decomposition (band blocks H=749) — KILL

Giả thuyết: block k=1 trong strip cao 749 (xếp chồng 2 band) hẹp hơn block k=2 full-height 1500. Đo R1 = width(k=1,H=749) / width(k=2,H=1500), T=60, seed 0, 8 set (6 concave + 2 convex).
Lệnh: `experiments/v5_p6_bands/run.sh <orient> <arm>` (instance W=749, `mk.py`), phân tích `an.py`. Control: `results/bench/v5_p1_narrow/control`.

Kết quả (ratio, S3 production orient):
339 1.032 | 043 1.001 | 890 1.006 | 444 1.005 | 768 1.013 | 422 1.002 | 882 1.027 | 589 1.015 → median 1.009, mean 1.013. Không set nào < 1. Free-orient arm xem cuối file.
Validate 2 layout (339, 043) bằng shapely: min_dist 1.015/1.034, 0 vi phạm, trong band, count đúng.
Kết luận: KILL (median ≥ 0.995). Nửa chiều cao không làm GLS rẻ hơn đủ để bù mất ghép hình dọc.

Free-orient arm (`--orient 1.0:free`; "free" literal không parse được): 339 1.048 | 043 0.983 | 890 1.004 | 444 1.003 | 768 0.990 | 422 1.018 | 882 0.998 | 589 0.985 → median 1.0005, mean 1.0036 (nhiễu quanh 1.0, seed 0, n=8). Cũng KILL.
