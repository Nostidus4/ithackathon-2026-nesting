# Exp C – Overlap minimisation / separation local search (GLS)

Code: `baselines/overlap_min/{solver.py, ovl.c}` (C core qua ctypes, biên dịch bằng `clang -O3`, tự build lần đầu import).
Kết quả: `results/bench/overlap_min_*.csv`, `overlap_min_summary.csv`, log từng instance `results/bench/overlap_min_logs/`, ảnh `results/bench/overlap_min_set_0008{24}.png`, `..._000537.png`, `..._000412.png`.

**LƯU Ý ĐO ĐẠC:** toàn bộ số liệu đo dưới ~3x CPU contention (load average ~170-196 trên máy 8 core, nhiều bench + sparrow chạy song song). Phương pháp này nhạy với time budget, nên n/UB ở điều kiện sạch có thể cao hơn; moves/s dưới đây cũng bị ảnh hưởng. Chỉ chạy 1 seed (0).

## 1. Phương pháp

Bài toán quyết định "n bộ có nằm vừa 6000x1500?" được giải bằng tối thiểu hoá overlap (kiểu Egeblad/Imamichi/sparrow), tăng n dần.

Quyết định thiết kế:
- **Hình dạng**: mỗi piece -> đa giác offset bảo thủ (`outer_offset(r=0.5+1e-4, quad_segs=2)`, rồi Douglas-Peucker tol 0.2 mm + `outer_offset` ngoài 0.2 mm, kiểm tra contain bằng shapely; vertex giảm 4-114 -> 13-56). Hai đa giác offset rời nhau => khoảng cách gốc >= 1.0002. quad_segs=2 an toàn vì `outer_offset` tự bù cos. Chi phí: diện tích +2-20% (chủ yếu từ offset), không đáng kể so với bài toán.
- **Container**: không phạt; tịnh tiến luôn bị kẹp (clamp) sao cho bbox của polygon GỐC (đã xoay) nằm trong [0,L]x[0,W] -> ràng buộc biên thoả theo cấu trúc.
- **Góc**: bảng 720 góc (0.5 độ) tính sẵn trong C (đỉnh, bbox, pole đã xoay). "Liên tục" = lưới 0.5 độ.
- **Đo overlap** (kiểu sparrow): mỗi piece có tối đa 12 "pole" (đường tròn nội tiếp, chọn tham lam trên lưới điểm). Overlap cặp = EPS_C + sum_{cặp pole} pen_depth * min(r1,r2). Nếu proxy = 0 thì kiểm tra chính xác: giao cạnh đóng (chỉ xét cạnh trong bbox giao), và bao hàm. Chạm (touching) = va chạm (cần thiết: hai piece cùng loại cùng bị kẹp biên có cạnh thẳng hàng; bản đầu coi chạm là không va chạm -> verify shapely phát hiện lỗi 2023 mm^2, đã sửa).
- **Hash lưới** (cell ~ median kích thước piece) cho láng giềng; early-cutoff khi tổng overlap có trọng số vượt ngưỡng.
- **GLS**: trọng số cặp w_ij nhân (1.2 + 0.8*o/omax) cho cặp đang va chạm, decay 0.95 cho cặp còn lại (sàn 1). Khi không cải thiện U (tổng overlap không trọng số) trong 25 vòng -> khôi phục snapshot tốt nhất (trọng số giữ nguyên).
- **Move** cho piece đang va chạm: 40 mẫu toàn cục (vị trí + góc ngẫu nhiên) + 40 mẫu quanh vị trí hiện tại (gauss, góc +-8 độ), giữ 3 ứng viên tốt nhất, tinh chỉnh bằng coordinate descent (x,y,góc; bước nửa dần tới 0.05 mm), nhận nếu tốt hơn hiện tại.
- **Swap** (xác suất 6%/piece va chạm): hoán đổi với piece khác loại (căn tâm bbox), refine cả hai, nhận nếu tổng giảm >2%.
- **Vòng quyết định (Python)**: n0 = 0.5*UB; chèn bộ mới bằng sampling-min-overlap theo thứ tự diện tích giảm; tách (separate) tới U=0; verify độc lập bằng shapely (STRtree + diện tích giao <= 1e-6); thành công thì n += max(1,8%n), lưu snapshot; thất bại với step>1 -> nạp lại snapshot, step/=2; step=1 thất bại -> chạy hết thời gian còn lại (reserve 4 s). Bộ (set_id) gán tuỳ ý theo chỉ số trong từng loại vì mọi bộ giống nhau.

Pseudocode:
```
n=0.5*UB; add n kits (sample-insert)
loop until deadline:
   U = separate(n, budget)            # GLS: for piece in colliding(shuffled): best of sample+refine (+swap)
   if U==0 and shapely_verify: best=snapshot; n+=step; insert kit
   else: if step>1: reload best, step//=2, n=best+step else: stop
```

## 2. Kết quả (mini_30, seed 0, workers 2, tất cả 0 invalid, 0 timeout)

| config | time | mean n/UB | mean util | mean n | #invalid | runtime TB |
|---|---|---|---|---|---|---|
| **d4 {0,90,180,270}** | 120 | **0.7548** | 0.7306 | 17.77 | 0 | 116.0 s |
| d4 | 30 | 0.7434 | 0.7195 | 17.47 | 0 | 26.0 s |
| liên tục 0.5° | 120 | 0.7188 | 0.6957 | 16.87 | 0 | 116.0 s |
| liên tục | 60 | 0.7152 | 0.6922 | 16.77 | 0 | 56.0 s |
| liên tục | 30 | 0.7069 | 0.6840 | 16.53 | 0 | 26.0 s |
| d2 {0,180} | 30 | 0.7277 | 0.7043 | 17.07 | 0 | 26.0 s |
| liên tục, không swap | 30 | 0.7171 | 0.6940 | 16.80 | 0 | 26.0 s |

(Runtime = time_limit - 4 s reserve; solver luôn trả đúng hạn.)

Per-instance n (UB): 
`set:UB  d4@120 | cont@120 | cont@30 | d4@30 | d2@30 | noswap@30`
000033:9 7|7|7|7|7|7; 000037:34 25|23|23|24|23|23; 000041:32 23|24|23|23|23|23; 000048:10 7|7|7|7|7|7; 000070:41 32|31|30|31|29|30; 000096:7 5|5|5|5|5|5; 000101:35 26|25|23|26|23|24; 000136:35 27|26|26|26|26|26; 000249:17 12|11|10|12|11|11; 000264:11 9|8|8|8|8|8; 000270:13 10|9|9|10|10|9; 000278:21 16|15|14|16|14|15; 000293:15 11|11|11|11|11|11; 000400:36 27|25|25|27|26|25; 000412:25 19|19|18|19|19|19; 000459:16 12|12|12|12|12|12; 000486:23 18|17|17|18|18|17; 000537:9 7|7|7|7|7|7; 000572:30 22|20|20|22|21|21; 000590:17 13|12|12|13|13|12; 000688:33 24|22|22|23|23|22; 000693:38 30|29|28|30|29|29; 000787:20 16|15|15|15|15|15; 000824:42 30|27|26|29|29|27; 000837:21 16|16|15|16|15|16; 000853:41 30|28|28|29|30|28; 000863:19 14|13|13|14|14|13; 000903:14 11|10|10|11|10|10; 000925:20 16|15|15|16|16|15; 000979:24 18|17|17|17|17|17.
(Cột d4@120 lấy từ CSV `overlap_min_d4_t120.csv`; các cột còn lại từ CSV tương ứng.)

### Ablation
- **Góc**: tại 30 s, d4 0.743 > d2 0.728 > liên tục 0.707. Không gian tìm kiếm nhỏ hơn hội tụ nhanh hơn trong ngân sách ngắn; chi tiết quần áo có nhiều cạnh gần song song với trục vải nên góc trực giao hợp lý. d4 @30 s đã vượt liên tục @120 s. KHÔNG kết luận "xoay liên tục kém" nói chung: với budget lớn hơn/engine nhanh hơn liên tục có thể thắng. Ở 120 s d4 vẫn hơn (0.7548 vs 0.7188), 1 seed.
- **Swap**: có swap 0.7069 vs không 0.7171 (30 s, liên tục): swap không giúp (khác biệt nằm trong nhiễu 1 seed; ~6% swap thử được nhận, đo trên 1 run dev). Dev 6 instance (không thuộc mini_30) tương tự: 113 vs 113 tổng n.
- **Time budget** (liên tục): 30/60/120 s -> 0.7069/0.7152/0.7188. Hầu hết instance đạt n cuối trong <40 s (đọc log), phần thời gian còn lại gần như không cải thiện -> search bị kẹt, không phải thiếu thời gian.
- Tham số khác (dev, 30 s, 6 instance không thuộc mini_30): ng/nf, stagnation 10/25/60, cell size 0.6x: tổng n 107-114, khác biệt trong nhiễu, trừ stagn=10 kém (107). Ghi chú: `disrupt` (hoán đổi cưỡng bức khi khôi phục) thử trên 4 dev instance 60 s: 80/79 vs 81 base -> không giúp, giữ tắt.

### Profiling (~500 piece, 1 tiến trình, ít contention hơn bench)
- ~1000 moves/s, ~420k đánh giá vị trí (eval) mỗi giây, ~3.3 pair_ov/eval, ~400 eval/move, ~2.4 µs/eval. Trong bench (contention 3x, instance lớn hơn): 350-1580 moves/s, 150-650k eval/s (d4 trung bình 1580 moves/s, 654k eval/s).
- `sample` macOS: ~94% thời gian trong `pair_ov` (vòng pole + test cạnh), eval_at 4%, compute_all 1%. Python (verify shapely, chèn) < vài %. Vì vậy chuyển hot loop sang C là đủ; bước tiếp theo là tối ưu pair_ov (SIMD pole, ngưỡng sớm, cây pole phân cấp).
- Peak RSS ~55-65 MB.

## 3. Ưu / nhược
Ưu: bài toán quyết định trực tiếp trên container cố định; mọi output đều hợp lệ (0 invalid trong 6 run x 30 instance, validator exact); xoay tự do; anytime; vừa tới ~900 piece. Nhược: tăng trưởng n kẹt sớm (cải thiện ~0.5%/gấp đôi thời gian); layout còn khoảng trống lớn (util 0.73 so với UB_area, trong khi UB không tính tới hình học nên không đạt được 1.0); proxy pole không phản ánh diện tích giao thật; piece mảnh/cong (dải, cung) rất khó nhồi; không có chiến lược xử lý thất bại ở n+1 ngoài tiếp tục GLS.

## 4. Phân tích thất bại
- Instance n/UB thấp nhất (000824 0.71 d4, 000572 0.73): nhiều piece dài-mảnh và cung; các piece lớn (thân quần) bị xoay xiên khi liên tục -> khoảng trống hình nêm. 
- Instance nhỏ (UB<=11, n 5-9): thang rời rạc của n làm n/UB nhảy bậc (7/9, 5/7 ...) -> hạ biên tại 0.7-0.78.
- Lỗi đã gặp: touching vs va chạm (đã sửa, xem trên). Verify shapely không còn fail sau sửa (verify_fail=0 trong mọi log).

## 5. Cải thiện đề xuất
1. Thêm n+1 "compaction": co container theo x (strip-packing kiểu sparrow) thay vì kit-count; ép gom về một đầu rồi chèn bộ mới vào khoảng trống cuối.
2. Tối ưu pair_ov (pole phân cấp, cache theo cặp loại/góc/offset) -> x3-5 moves/s.
3. Xoay liên tục chỉ sau khi d4 hội tụ (hybrid: d4 để tìm n, liên tục để polish/mở rộng n+1).
4. Khởi tạo bằng tiling/BLF thay vì sampling ngẫu nhiên (kết hợp với họ module tiling).
5. Nhiều seed/restart song song (hiện 1 seed, nhiễu ~±1 n mỗi instance).
6. Overlap theo penetration-depth chính xác thay vì pole.

## 6. Lưu ý trung thực
- 1 seed, contention ~3x; `solver_hash` trong CSV khác nhau giữa các run do tôi sửa `ovl.c/solver.py` (thêm `set_disrupt` mặc định tắt, log) khi chuỗi run đang chạy; hành vi mặc định không đổi (cùng thứ tự RNG).
- Không ablation swap ở d4; không ablation góc ở 120 s ngoài d4 vs liên tục.
