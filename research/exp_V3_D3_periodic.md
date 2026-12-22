# Exp V3-D3 — chi phí "tường" (wall cost) bằng hồi quy + kill test periodic cell (P1 chạy lại)

Issue #7. Code: `experiments/v3_d3/{stepA.sh,fitA.py,stepB.py,stepB_drive.py,runB.sh,aggB.py}` (tái dùng `experiments/periodic/periodic.py`: `one_iter`, `exact_ok`, `rigid_period`). Dữ liệu: `results/bench/v3_d3/` (`stepA_results.jsonl`, `stepA_fit.json`, `stepB_main.jsonl`, `stepB_plainw.jsonl`, `stepB_summary.txt`).
Kết luận: **KILL** (median P/w 1.0063 early, 1.0012 warm; ngưỡng GO là <= 0.985).

## Điều kiện chạy (giới hạn quan trọng)
- Máy dùng chung, load trung bình 9-20 suốt quá trình (agent khác chạy song song); mỗi lần chạy 2 worker. Không chờ máy rảnh. Số đo độ rộng bị nhiễu do thiếu CPU thực; so sánh plain/periodic xen kẽ trong cùng một set nên cùng điều kiện tải, nhưng không xen kẽ từng giây.
- 8 set dev50 (không phải cả 50): 583 (util .735, UB10), 287 (.77), 408 (.789, UB20), 021 (.81, UB24), 084 (.833, UB20), 196 (.838, UB42), 801 (.86, UB39), 295 (.881, UB36). Chỉ 2 seed, không có khoảng tin cậy.

## Step A — hồi quy width(k) = c*k + b [M]
Lệnh (mỗi set; chạy tuần tự bằng `experiments/v3_d3/stepA.sh`):
`kas/target/release/blk batch --sets S --k K --seeds 0,1 --t T --workers 2 --jobs 1 --out results/bench/v3_d3/stepA` với (K,T) = (1,30), (2,60), (4,120). Fit least squares trên (1,w1),(2,w2),(4,w4) (`fitA.py`); w = min của 2 seed ("best") và trung bình 2 seed ("mean"). gain_periodic = 1 - c/(w2/2).

| set | w1 | w2 | w4 | c | b (mm) | b/c | gain_periodic (best) | b (mean) | gain (mean) |
|---|---|---|---|---|---|---|---|---|---|
| 000583 | 675.3 | 1353.7 | 2710.8 | 678.5 | -3.3 | -0.005 | -0.2% | 1.2 | 0.0% |
| 000287 | 523.3 | 1013.0 | 2050.4 | 510.4 | 4.6 | 0.009 | -0.8% | 5.3 | -0.3% |
| 000408 | 354.5 | 706.2 | 1435.6 | 361.0 | -10.2 | -0.028 | -2.2% | -4.5 | -2.0% |
| 000021 | 305.8 | 590.6 | 1189.2 | 295.2 | 6.4 | 0.022 | 0.0% | 7.9 | 0.2% |
| 000084 | 350.6 | 689.1 | 1413.8 | 355.5 | -11.7 | -0.033 | -3.2% | -4.7 | -1.0% |
| 000196 | 192.3 | 332.9 | 673.6 | 161.8 | 22.0 | 0.136 | 2.8% | 21.6 | 2.6% |
| 000801 | 185.3 | 359.8 | 696.1 | 170.0 | 17.2 | 0.101 | 5.5% | 17.9 | 6.0% |
| 000295 | 209.2 | 368.9 | 731.6 | 175.2 | 27.8 | 0.159 | 5.0% | 27.7 | 5.0% |

Median b = 5.5 mm (best) / 6.6 mm (mean); median b/c = 0.016 / 0.019; median gain_periodic = -0.1% / +0.1%.
- [M] Median gần 0: giả thuyết "tường tốn nhiều" không được hỗ trợ trên set rộng (w1 > 300 mm, 5/8 set): b âm hoặc <= 8 mm.
- [M] 3 set hẹp (w1 185-210 mm, UB 36-42) cho b 17-28 mm, gain 3-5.5%.
- [H] Phần lớn gain đó đến từ điểm k=1 (dẫn dắt bởi w1 -> w2). Độ dốc thật giữa k=2 và k=4 (w4/4 vs w2/2): xấu hơn ở 6/8 set (vd 084: 353.5 vs 344.6; 408: 358.9 vs 353.1), chỉ tốt hơn ở 801 (174.0 vs 179.9) và 295 (182.9 vs 184.5). Tức k=4 không hội tụ bằng k=2 dù compute tỉ lệ -> ước lượng c bằng hồi quy bị lệch/nhiễu, không phải bằng chứng chắc chắn về chi phí tường. Caveat đã nêu: k lớn khó hội tụ hơn.

## Step B — kill test P1 (periodic hai phía, pinned fixed-point) [M]
Tổng compute T_tot: k=1 60 s, k=2 120 s. Với mỗi (set,k) (`stepB_drive.py`, `stepB.py`, 2 worker):
- plain: `blk batch --t T_tot --seeds 0,1`, w = block hẹp nhất (cũng báo theo trung bình 2 seed).
- early: `blk --t T_tot/4` (2 seed, lấy tốt nhất) rồi 0.75*T_tot vòng periodic (`one_iter`: copy pinned B-P, B+P, `-c tit`, tit 5 s cho k=1, 8 s cho k=2), nhận B' chỉ khi `exact_ok` (gap >= 1.0003 giữa B' và B'+-P, cao <= 1500) và period cứng giảm. Đây là so sánh ĐÚNG compute.
- warm: lấy block plain T_tot rồi chạy thêm 0.75*T_tot vòng periodic (compute nhiều hơn plain 75%: ưu ái periodic).
P = period đã validate; P/w = P chia w của plain cùng T_tot (best of 2 seeds). Tất cả 32 kết quả valid (final_fits, không cặp nào vi phạm gap).

Median P/w: k=1 early 1.0063, warm 1.0029; k=2 early 1.0082, warm 0.9992; gộp 16 set-k: early 1.0063, warm 1.0012. (Chi tiết từng set: `results/bench/v3_d3/stepB_summary.txt`.)
Best case: 583 k=1 warm 0.9918 (early 0.9979), 021 k=1 warm 0.9833, 287 k=2 warm 0.9954, 801 k=2 warm 0.9968. Warm đạt <0.995 ở 2/16 trường hợp, early 1/16 (408 k=1: 0.9933). Với trung bình 2 seed làm w thì nhỉnh hơn khoảng 0.5-1 pt (warm gộp xấp xỉ 0.995) nhưng warm có thêm 75% compute nên không công bằng.

## Quyết định
Quy tắc: GO nếu median P/w <= 0.985; KILL nếu >= 0.995 cho cả hai biến thể. Cả hai median >= 1.00 (early 1.0063, warm 1.0012) => **KILL**. Step C (thiết kế tích hợp vào kas) không thực hiện.

## Vì sao không có lợi [H]
- Số vòng accepted thấp (0 ở nhiều set, đặc biệt các set hẹp UB cao: 0/7 hầu hết). Engine với copy pinned hai phía không tách được block đã bị kẹt; đã thấy ở H3d và P1 target-mode (loss không về 0).
- Ở set hẹp, Step A gợi ý còn 3-5% nhưng ước lượng bị nhiễu; kiểm tra trực tiếp (Step B) cho P/w ~ 1.00-1.01, không khớp -> phần lớn "chi phí tường" ở set hẹp có thể là hiệu ứng hội tụ của k (k lớn khó hơn), không phải biên có thể lấy lại bằng nén periodic.
- Chưa thử: chạy dài hơn (nhiều phút/vòng), nhiều seed, tit dài hơn, hoặc engine tách chuyên dụng (không phải sparrow pinned). Kết luận chỉ áp dụng cho cách làm hiện tại ở ngân sách trên.

## Giới hạn
8 set, 2 seed, máy tải cao, w nhiễu vài mm; ngưỡng GO/KILL cách xa nên kết luận KILL đủ vững cho phương pháp này nhưng không loại trừ hướng wall-free bằng engine khác.
