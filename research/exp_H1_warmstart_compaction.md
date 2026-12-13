# exp_H1 — Warm-start compaction (H1) + threshold-aware time allocation (H4)

Code: `baselines/hybrid_h1/` (`solver.py`, `ovlcore.py`, `ovl.c` = bản copy của `overlap_min` + 3 hàm mới `compact_left`, `set_len`, `scale_x`; biên dịch `clang -O2 -shared -fPIC`). Không sửa bản gốc, `src/nesting`, tests, harness.
Kết quả bench: `results/bench/hybrid_h1_*.csv`, log từng instance: `results/bench/hybrid_h1_*_info/*.json`, PNG: `results/bench/hybrid_h1_fail_set_000486.png`.

## 0. Điều kiện đo (quan trọng)
Máy dùng chung với sparrow, H2, H3. Load average khi chạy: run `shrink` ~16–22 (3 workers), 3 variant subset ~20–33, run `best` ~7–12 (2 workers, sau yêu cầu của Opus). Mọi con số là **dưới tải CPU cao, thay đổi theo lần chạy**; B bên trong cũng bị ảnh hưởng (B có hành vi phụ thuộc thời gian: cùng seed vẫn cho n_B khác nhau giữa các lần chạy, vd. set_000693: 31 / 31 / 32). Bench harness bị crash một lần (`PermissionError` ở `os.killpg` sau khi một worker chạm 125 s dù solver báo 112 s) nên run `best` được chạy thành 2 phần (16 set + 15 set, set_000293 chạy lại); 16 set phần 1 được validate bằng `nesting.validate` trên JSON output, 15 set còn lại do bench validate.

## 1. Phương pháp
```
solve(inst, T, seed):
  solB = module_tiling.solve(inst, fracB*T)             # fallback hợp lệ, n_B kit  (fracB = 0.3 hoặc 0.5)
  x_max, dens = ... ; gap_pts = ((n_B+1)*A/(L*W) - n_B*A/(x_max*W))*100     # H4
  load solB vào lõi C (theta là bội 90 độ -> lưới 720 góc), tol=0.03, R_off=0.5+1e-5
  target = n_B+1
  while còn thời gian và target <= UB:
      MODE shrink:
        CL0 = L + A/(0.75*W)                 # dải kéo dài
        insert kit target (từng mảnh, 1500 mẫu/mảnh, chọn vị trí overlap nhỏ nhất) vào đuôi
        separate() trong CL0; rồi lặp: CL <- CL - d (d giảm một nửa khi thất bại, *1.3 khi thành công);
            scale_x(CL_new/CL_old) toàn bộ mảnh -> separate() (GLS, trọng số ghép cặp)
        đến CL = 6000
      MODE direct:  insert kit vào hộp 6000x1500 cố định -> separate() hết ngân sách
      nếu overlap = 0: verify shapely (offset shapes) -> to_solution -> nesting.validate (exact) -> chấp nhận, target++
      ngược lại: dừng, trả best (B hoặc layout hợp lệ tốt nhất)
  cuối: validate lại lần nữa, nếu lỗi trả solB
```
Ghi chú thiết kế: (i) lõi C `overlap_min` đã có `load_state`, không cần entry point nạp layout mới. (ii) Dùng `tol=0.03` (thay 0.2 của bản gốc): với 0.2 chính layout B nạp vào đã có ~25 cặp chồng lấn trong mô hình C (shape của C bảo thủ hơn B); với 0.03 thì overlap nạp = 0. (iii) Mọi layout được nhận đều qua exact validator; **0 invalid** trong mọi run.

## 2. Biến thể và kết quả
Mean n/UB trên mini_30, 120 s, seed 0. Mốc: B@120 s = **0.7944**, sparrow ≈ 0.810 (13 set).

| Biến thể | Phạm vi | mean n/UB | n_B (giai đoạn B) | +1 so với chính n_B | Invalid |
|---|---|---|---|---|---|
| `shrink`, d4, fracB=0.3 | 30 set | 0.7874 | 0.7854* | 2 (set_000037, set_000041) | 0 |
| `best` = shrink, d4 + xoay mịn (cont), fracB=0.5 | 30 set | **0.7970** | 0.7957 | 1 (set_000412) | 0 |
| B@120 (baseline) | 30 set | 0.7944 | — | — | 0 |

*B chỉ có 36 s nên mất 1 kit ở 7 set so với B@120; H1 "cứu" lại đúng 2 set (037, 041) về bằng B@120.

Subset 6 set có gap nhỏ nhất (693, 412, 486, 041, 837, 037), 120 s, tải rất cao (nên chỉ mang tính định hướng):

| Biến thể | mean n/UB (6 set) | set được +1 so với n_B stage |
|---|---|---|
| shrink d4 fracB=0.3 (từ run 30 set) | 0.7829 | 041, 037 |
| shrink + cont, fracB=0.3 | 0.7909 | 037 |
| direct (chèn vào hộp 6000 cố định), fracB=0.3 | 0.7856 | 037 |
| shrink, fracB=0.5 | 0.7952 | 0 |

Dev ban đầu (direct, tol 0.1, 120 s) trên set_000249/041/278: 0/3 thành công (overlap cuối 26–124). Biến thể "compaction trái trước" (`compact_left`): `ov_insert` lớn hơn, không có thành công, bỏ. Biến thể "chèn nguyên kit ngẫu nhiên" (`ins_ng=1`) và `chunks>1` đã code nhưng **chưa chạy** (hết ngân sách theo chỉ đạo của Opus).

**Kết luận số liệu:**
- Run `best` (30 set): 0.7970 vs B@120 0.7944 (+0.0026). Nhưng giai đoạn B@60 s của chính run này đã đạt 0.7957 (nhiễu B giữa các lần chạy, vd. set_000824, 278, 693 cao hơn B@120 do B, không do H1). Phần **do H1 thực sự**: +1 trên 1/30 set (set_000412: 19→20), tức ≈ +0.0013 n/UB. Ở run `shrink`: 2/30 thành công nhưng cả hai chỉ đưa n về bằng B@120 (net gain so với B@120 = 0).
- Tổng 59 lần thử (hai run, trừ set không chạy được shrink): **3 thành công**; không lần nào vượt B tốt nhất đã biết ngoài set_000412.
- Thời gian: B 36–60 s, H1 phần còn lại (~50–80 s). Không instance nào tới timeout solver (runtime ≤ 113 s).

## 3. H4 — khoảng cách mật độ dự đoán vs thành công
`gap_pts = ((n_B+1)*A/(L*W) − n_B*A/(x_max*W))*100`; `gap_mm = (n_B+1)*A/(W*dens_B) − L` (chiều dài dải thừa cần ở mật độ của B). Dữ liệu: 59 lần thử.

| gap_pts | số lần thử | thành công | median (CL đạt được − 6000), mm |
|---|---|---|---|
| < 1.5 | 7 | 1 | 173 |
| 1.5–2.5 | 16 | 0 | 175 |
| 2.5–3.5 | 8 | 2 | 132 |
| 3.5–5 | 10 | 0 | 233 |
| 5–8 | 14 | 0 | 394 |
| ≥ 8 | 4 | 0 | 725 |

- Correlation(gap_pts, độ dài còn thiếu CL−6000) = **0.73**: gap dự đoán tốt *mức độ khó*, nhưng thành công **không đơn điệu** theo gap (3 thành công ở gap 1.17, 2.86, 3.35) vì chỉ 3 mẫu và vì x_max của B nhiễu (B lệch/đuôi thưa khiến gap ước lượng sai, vd. set_000412 gap_mm=265 nhưng thành công sau 52 s).
- **Nén thực tế quá nhỏ:** mật độ trung bình tại layout n_B+1 tốt nhất mà GLS đạt được là 0.7855 so với 0.7778 của B (+0.8 điểm, trung vị +0.4), trong khi cần trung vị ~3.4 điểm. Median CL còn thiếu 205 mm (≈ 3.4% chiều dài).
- Cận thành công: gần như chỉ khi CL_thiếu ≲ 100 mm đã lọt qua; **các lần suýt**: set_000459 (6022), 572 (6038), 037 (6040 ở run best), 853 (6059), 486 (6086), 590 (6088). Gap_pts của nhóm suýt: 0.95–5.5, không tách bạch với nhóm thất bại.
- Khuyến nghị H4 (chưa kiểm chứng thực nghiệm bằng chính sách động, chỉ phân tích hậu nghiệm): không chuyển ngân sách sang "B với setting khác" vì B bão hòa/nhiễu; nên đặt ngưỡng **gap_pts < ~3.5** (≈ 60% set) để dành toàn bộ thời gian còn lại cho H1, gap lớn hơn ≥ 5 (18/59 lần thử, 0 thành công, thiếu ≥ 390 mm) có thể dừng sớm hoặc dùng thời gian vào B với seed khác. Cần thêm dữ liệu để khẳng định ngưỡng.

## 4. Phân tích thất bại
Hình `results/bench/hybrid_h1_fail_set_000486.png`: trên là layout hợp lệ tốt nhất cho 19 kit ở chiều dài 6179 mm (mục tiêu 6000, vạch đỏ), dưới là layout B (18 kit, đuôi trống ~400 mm). Quan sát:
1. Kit thêm vào **không hòa nhập vào cấu trúc tuần hoàn của B**: các mảnh lớn của kit mới nằm thành cụm lộn xộn ở đuôi; phần thân B gần như không đổi. GLS chỉ dịch từng mảnh cục bộ (~1000 moves/s) nên không mở được các "hốc" đều đặn.
2. Mỗi lần thất bại chỉ còn 1–3 cặp chồng lấn (overlap 2–6 trong đơn vị EPS_C=2) nhưng không gỡ được: kẹt cực trị cục bộ "cặp cuối", không có chiến lược phá cấu trúc (swap/disrupt) đủ mạnh trong 3–25 s/bước.
3. Xoay mịn (cont) không giúp rõ ràng (0.7909 vs 0.7874–0.7956 trong nhiễu); direct kém shrink (shrink có đường đi dần nên gỡ overlap nhẹ hơn).
4. Mô hình C bảo thủ (offset 0.5 + simplify) làm mất một ít không gian so với B/validator thật (không đo cụ thể).

## 5. Ý tưởng cải tiến tiếp
- Đẩy x-scaling thành **nén có cấu trúc**: co theo pitch của module (giữ tính tuần hoàn) thay vì tỉ lệ đều; chèn kit mới thành một module cuối rồi chỉ nén đuôi + vài module liền kề.
- Thay GLS random-sampling bằng lõi sparrow/jagua-rs (collision quality-aware, 10–100x moves/s) khởi tạo từ layout B (ý tưởng H3).
- Cho phép move "kit-level" (di chuyển/tráo cả cụm mảnh nhỏ vào hốc) và mảnh nhỏ được ưu tiên lấp hốc.
- Dùng nhiều ứng viên B (m=1,2,3 khác nhau) và chọn ứng viên có gap_mm nhỏ nhất làm warm-start thay vì chỉ ứng viên n lớn nhất; kết hợp H4 để chọn.
- Chạy lại có kiểm soát tải (load < 4) và nhiều seed; hiện nhiễu B ±1 kit/set làm các chênh lệch +0.001–0.003 không có ý nghĩa thống kê.
