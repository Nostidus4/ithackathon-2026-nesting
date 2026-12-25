# V5-P1: tắt `narrow_concavity_cutoff_ratio` (KAS_NO_NARROW) -- falsification probe

## Giả thuyết H1
Import của sparrow lấp các concavity hẹp (<=1% diameter và <=1% area, `config.rs:98`) bằng cạnh thẳng (superset ngoài) => cấm interlock vào notch, hại nhất các piece concave. `KAS_NO_NARROW=1` tắt bước này (config.rs:153; lưu ý chỉ cần biến *tồn tại*, nên arm control phải không set biến).

## Thiết kế
- Arms: `control` (production env) vs `nonarrow` (+`KAS_NO_NARROW=1`). Env chung: `KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9`; schedule orient qua CLI `--orient 0.7:0,0.3:free` (blk không đọc KAS_ORIENT, dùng cờ tương đương).
- 12 set concave + 4 set convex, k=2, T=60 s, 2 workers, 1 job, seeds 0,1 => 64 runs, xen kẽ control/nonarrow theo (seed, set). Load máy ~7-9 suốt lượt chạy.
- Lệnh: `caffeinate -is nohup experiments/v5_p1_narrow/run.sh > results/bench/v5_p1_narrow/run.log &` (blk batch --sets set_X --k 2 --seeds S --t 60 --workers 2 --jobs 1 --orient 0.7:0,0.3:free). Phân tích: `.venv/bin/python experiments/v5_p1_narrow/analyze.py` (output: `results/bench/v5_p1_narrow/analysis.txt`). Số thô: `results/bench/v5_p1_narrow/{control,nonarrow}/results.jsonl`.
- Validation: `experiments/v3_d16/vr.py validate` (shapely, polygon THẬT từ train json): min distance >= 1 mm, đủ số copy mỗi kit, nằm trong strip. 64/64 layout pass (min dist nhỏ nhất 1.005 mm cả hai arm). Không có width gain nào đến từ vi phạm hình học thật.

## Kết quả (ratio = width nonarrow / control, ghép theo (set, seed); conv = mean(area/convex_hull area) mỗi piece)
| set | nhóm | conv | ratio s0 | ratio s1 | mean |
|---|---|---|---|---|---|
| 000339 | conc | 0.776 | 1.0013 | 0.9940 | 0.9976 |
| 000043 | conc | 0.770 | 0.9956 | 1.0115 | 1.0035 |
| 000890 | conc | 0.831 | 0.9932 | 0.9980 | 0.9956 |
| 000450 | conc | 0.816 | 0.9984 | 0.9846 | 0.9915 |
| 000444 | conc | 0.844 | 1.0010 | 1.0048 | 1.0029 |
| 000832 | conc | 0.815 | 1.0027 | 0.9937 | 0.9982 |
| 000547 | conc | 0.829 | 1.0219 | 1.0124 | 1.0172 |
| 000768 | conc | 0.797 | 0.9829 | 0.9733 | 0.9781 |
| 000902 | conc | 0.817 | 0.9938 | 0.9878 | 0.9908 |
| 000422 | conc | 0.827 | 0.9895 | 1.0105 | 1.0000 |
| 000290 | conc | 0.848 | 1.0087 | 1.0064 | 1.0075 |
| 000200 | conc | 0.852 | 1.0118 | 0.9812 | 0.9965 |
| 000882 | conv | 0.968 | 1.0075 | 0.9993 | 1.0034 |
| 000589 | conv | 0.980 | 0.9993 | 1.0002 | 0.9998 |
| 000874 | conv | 0.979 | 1.0064 | 0.9922 | 0.9993 |
| 000266 | conv | 0.971 | 1.0000 | 1.0001 | 1.0000 |

- Concave (n=24 cặp): median 0.9982, mean 0.9982, bootstrap CI95 (mean) [0.9935, 1.0027], W/L 13/11.
- Convex (n=8): median 1.0000, CI [0.9977, 1.0036].
- corr(log ratio per set, mean convexity) = +0.198 (n=16; yếu, dấu đúng giả thuyết nhưng không đáng kể).
- evals ratio nonarrow/control = 1.06 (không đáng kể).

## Verdict theo gate
GO cần median concave <= 0.990 và CI upper < 1.000: không đạt (0.9982, CI chứa 1). KILL nếu >= 0.997: 0.9982 < 0.997? Không, 0.9982 >= 0.997 => **KILL**. Hiệu ứng trung bình -0.2% nằm trong noise (0.7-1%/run). Một set (000768) thấp hơn ~2.2% ở cả 2 seed, nhưng 000547 xấu +1.7% ngược chiều; với 12 set không đủ để tách khỏi noise, không giải thích được hiệu ứng convexity.

## Chưa làm / không chắc
- Cutoff nhỏ hơn (cần sửa code) không chạy. Chỉ k=2, T=60, 2 seeds; hiệu ứng < ~0.5% không phát hiện được. 000768 có thể đáng chạy lại nhiều seed nếu cần, nhưng không đủ để cứu H1.
- Convexity ở đây là mean(area/hull) không area-weighted, có thể khác định nghĩa của full run 902 set.
