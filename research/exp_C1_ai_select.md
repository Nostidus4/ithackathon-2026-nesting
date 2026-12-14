# C1 — Per-instance algorithm selection (new vs base) bằng ML

Code: `experiments/ai_select/select.py`, `experiments/ai_select/extra.py`; kết quả thô: `results/bench/ai_select/result.json`. Không chạy solver; chỉ dùng `numpy` (sklearn không có trong `.venv`, nên logistic regression / decision tree / gradient boosting được tự cài đặt: Newton-IRLS L2=1, tree depth 2 minleaf 3, boosting stumps 30 vòng).

## 1. Dataset
- 200 set dev-200, seed s0, mỗi config 1 run. Label = config nào có `rust_validate.n` cao hơn; **tie (180/200) không dùng để train** (chỉ 20 set có nhãn: new thắng 12, base thắng 8). Khi đánh giá, tie cho kết quả như nhau dù chọn gì.
- Feature (chỉ từ input, từ `features.json`): UB, Q (số mảnh/kit), types, kitA, kit_frac, maxdim_rel, minside_max_rel, concav, big_share, maxpiece_area_share, + Q/UB, types/Q. Không có feature nào lấy từ output.
- Baseline: new 0.8438, base 0.8436, oracle 0.8460 (n/UB trung bình).

## 2. Kết quả CV (5-fold stratified, lặp 10 lần seed; permutation = 100 lần xáo nhãn của các set không-tie)
| Model | realized n/UB (mean±sd) | gain vs always-new, 95% bootstrap CI | acc trên 20 set non-tie | perm mean | perm p |
|---|---|---|---|---|---|
| logreg | 0.8444 ± 0.0006 | [-0.0015, +0.0016] | 0.45 | 0.8439 | 0.17 |
| tree depth 2 | 0.8450 ± 0.0005 | [+0.0001, +0.0033] | 0.80 | 0.8438 | 0.04 |
| GBM stumps | 0.8447 ± 0.0003 | [-0.00002, +0.0034] | 0.75 | 0.8439 | 0.11 |

- Trần (oracle) chỉ cao hơn always-new 0.0022. Tree thu hồi tối đa ~0.0012 (≈55% của khoảng cách tới oracle), nhưng:
  - 3 model được thử; p=0.04 của tree không sống sót hiệu chỉnh đa so sánh (Bonferroni ≈ 0.12); logreg (mô hình thường robust nhất) không thắng chance.
  - Chỉ 20 nhãn, CI của gain vừa chạm 0 → **không có bằng chứng thuyết phục**.
- Tín hiệu mà tree bắt được: split gốc là **Q ≤ 29** → new thắng 12/15; Q > 29 → base thắng 5/5 (ở non-tie). Trung bình Q/UB: set new-thắng 0.84, base-thắng 1.55; UB: 28.4 vs 22.9. Hướng hợp lý về mặt cơ học (kit nhiều mảnh/UB thấp → khác biệt giữa 2 config), nhưng cỡ mẫu 5 set bên "base" là quá nhỏ; **chỉ là giả thuyết cần kiểm chứng trên dữ liệu mới**, không phải kết luận.

## 3. Nhiễu seed (mini_30, 2 seed mỗi config, 30 set)
| Đại lượng | Giá trị |
|---|---|
| P(khác nhau) new_s0 vs new_s1 | 4/30 = 13.3% |
| P(khác nhau) base_s0 vs base_s1 | 5/30 = 16.7% |
| P(khác nhau) cross-config (4 cặp) | 16.7%, 13.3%, 23.3%, 13.3% → TB 16.7% |
| mean abs diff (số kit) cùng config / cross | 0.150 / 0.167 |
| Oracle gain (max − mean của run đầu) new_s0 vs new_s1 | +0.0038 |
| idem base_s0 vs base_s1 | +0.0051 |
| idem new vs base (s0 / s1) | +0.0010 / +0.0008 |
| Winner mỗi seed: s0 new>base 4, base>new 1; s1 3 và 1 | không set nào đổi dấu giữa 2 seed (nhưng chỉ 4–5 set có dấu) |
| Tương quan (new−base) giữa s0 và s1 | 0.19 |
| Mean n/UB: new_s0/s1 0.8510/0.8531, base_s0/s1 0.8468/0.8503 | chênh seed (0.002–0.0035) ≥ chênh config |

**Kết luận phần nhiễu**: xác suất hai run của CÙNG config khác nhau (13–17%) ≈ (không thấp hơn) xác suất new vs base khác nhau (17% mini, 10% dev-200). "Oracle gain" chỉ từ nhiễu seed (+0.004–0.005) còn lớn hơn oracle gain new-vs-base (+0.001 mini, +0.0022 dev-200). Vậy **nhãn chủ yếu là nhiễu**, phần lớn khoảng oracle 0.0022 không phải tín hiệu có thể học. Chênh trung bình new−base có thật nhưng rất nhỏ (~+0.0002 dev-200; mini ~+0.002–0.004 nhưng cùng cỡ chênh giữa 2 seed). Lưu ý: mini 30 set nhỏ, ước lượng tỉ lệ có CI rộng (±~12 điểm %).

## 4. Verdict
- **Với dữ liệu hiện tại, không có headroom khai thác được một cách đáng tin cậy.** Trần lý thuyết ≈ +0.0022 n/UB (dev-200), thực tế do nhiễu nên phần học được có thể ≈ 0 đến vài × 0.0001; CV tốt nhất (+0.0012, tree) không qua được kiểm định đa mô hình và có 20 nhãn. Mức này nhỏ hơn nhiều so với nhiễu seed (±0.002–0.0035) trên một benchmark.
- Cần dữ liệu: ≥ 5 seed × mỗi config × 200 set (n̄ theo seed làm nhãn, hoặc nhãn "mean diff có ý nghĩa" qua paired test), để ước lượng oracle thật (E[max] trên mean-over-seeds, không bị inflate bởi nhiễu). Chi phí: 200 set × 2 config × 5 seed × ~90 s ≈ 50 giờ CPU đơn luồng.
- Upper bound kỳ vọng: nếu oracle trên mean-seed vẫn ≲ +0.001, thì selector thực tế chỉ thu hồi ≲ +0.0005–0.001 n/UB, không đáng so với rủi ro/độ phức tạp. Chỉ đáng theo đuổi nếu 2 config khác biệt có cấu trúc hơn (ví dụ thêm config chuyên cho Q lớn) hoặc nếu dữ liệu mới xác nhận quy tắc Q>29 → base.
- Ghi chú: seed-averaging/best-of-2-seeds trên mini cho +0.0028 (new) và +0.0034 (base) so với trung bình 1 run (`bo2_*` trong result.json) — tức là **dùng nhiều seed/restart trong thời gian cho phép** có kỳ vọng thu lợi lớn hơn chọn config bằng ML.
