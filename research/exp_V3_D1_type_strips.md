# V3-D1: homogeneous type strips (probe)

Issue #6. Kết luận: **KILL** [M] — dải thuần một loại pack kém hơn khối kit hỗn hợp trung bình 3.9 điểm rho.

## Giả thuyết và phương pháp
- [H] Kit chỉ là nhãn; gom mảnh cùng loại (kiểu marker may mặc) có thể dày hơn khối kit hỗn hợp (~0.83).
- 10 set dev50 (sắp theo baseline util, lấy index 2,7,...; `experiments/v3_d1/prep.py`), 122 type tổng cộng (không có circle).
- Mỗi type: instance chỉ chứa c = min(150, ceil(450*1500*0.85/area_t)) bản sao, `blk batch --k 1 --t 20 --workers 2 --jobs 2`; seed 0 cho mọi type, thêm seed 1 cho type có share >= 8% (41 type); lấy width nhỏ nhất. rho_t = c*area_t/(1500*width).
- Tham chiếu: `blk batch --k 2 --t 40 --workers 2 --jobs 2` (seed 0) trên instance thật, rho_mix = 2*A_kit/(1500*width).
- rho_homog = 1/sum_t(share_t/rho_t), share_t = q_t*area_t/A_kit (bỏ qua integrality và loss biên giữa các cột, nên là cận trên cho layout theo cột).
- Lệnh: `prep.py`, rồi `blk batch` 3 lần (mix, s0, s1) như trên, rồi `analyze.py RUNDIR`, `plot.py RUNDIR`. Raw: `results/bench/v3_d1/{plan,results}.json`, `table.md`, `strips.png`.

## Kết quả [M]
| set | base util | #types | rho_mix(k=2) | rho_homog | delta |
|---|---|---|---|---|---|
| set_000041 | 0.840 | 10 | 0.834 | 0.784 | -0.050 |
| set_000159 | 0.850 | 13 | 0.851 | 0.798 | -0.052 |
| set_000278 | 0.864 | 13 | 0.857 | 0.821 | -0.036 |
| set_000408 | 0.789 | 14 | 0.834 | 0.792 | -0.042 |
| set_000513 | 0.814 | 7 | 0.805 | 0.790 | -0.015 |
| set_000595 | 0.834 | 11 | 0.838 | 0.805 | -0.033 |
| set_000621 | 0.803 | 11 | 0.839 | 0.794 | -0.045 |
| set_000705 | 0.821 | 14 | 0.820 | 0.800 | -0.021 |
| set_000720 | 0.765 | 14 | 0.830 | 0.803 | -0.027 |
| set_000883 | 0.827 | 15 | 0.865 | 0.793 | -0.071 |
| **median** | | | 0.836 | 0.796 | **-0.039** |
| mean | | | 0.837 | 0.798 | -0.039 |

| size class (area share of kit) | #types | median rho_t | min | max | median c |
|---|---|---|---|---|---|
| <1% | 44 | 0.817 | 0.570 | 0.919 | 150 |
| 1-3% | 16 | 0.840 | 0.633 | 0.905 | 150 |
| 3-8% | 21 | 0.824 | 0.658 | 0.880 | 42 |
| 8-15% | 15 | 0.819 | 0.762 | 0.898 | 22 |
| >=15% | 26 | 0.787 | 0.742 | 0.854 | 12 |

Seed spread of strip width (types with 2 seeds, n=41): median 0.6%, max 6.4%

Quyết định: median(rho_homog - rho_mix) = -0.039 <= +0.015 => **KILL**. 10/10 set đều âm (từ -0.015 đến -0.071).

## Nhận xét
- Hầu hết loại pack đơn lẻ chỉ ~0.82 (cùng mức kit hỗn hợp, 0.836); loại lớn (>=15% diện tích) còn thấp hơn (0.787, 12 bản/dải). Không có hiệu ứng "xếp chồng cùng loại" đáng kể cho hình dạng polygon tự do trong data này; ngoại lệ: một số mảnh gần chữ nhật (rho 0.90-0.92) nhưng chúng là thiểu số và share nhỏ.
- Dải thuần loại còn chịu thêm integrality (cột dở dang) và loss biên giữa các cột, nên chênh lệch thực tế còn tệ hơn -0.039.
- Hàm ý: bottleneck không phải do ép trộn kit; phần dư nằm ở hình học từng mảnh (mảnh cong/lõm) chứ không ở việc trộn.

## Hạn chế
- 1 seed/20 s (2 seed cho type lớn; chênh width median 0.6%, max 6.4%); dải ~300-600 mm nên loss biên trái/phải của dải tương tự khối kit (công bằng) nhưng c bị chặn 150 với type nhỏ (dải hẹp hơn, rho_t của <1% có thể bị đánh thấp hoặc cao nhẹ).
- 10 set, không chạy biến thể two-type (mục tuỳ chọn); với KILL rõ ràng (-0.039 vs ngưỡng +0.015, 10/10 âm) không cần thiết.
- rho_mix k=2 40 s (0.836) hơi cao hơn rho dùng thực tế sau DP của baseline; nếu so với rho thực tế thấp hơn thì khoảng cách vẫn không đóng.
