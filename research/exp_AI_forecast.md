# exp_AI_forecast — Dự báo lượng vải / kit trước khi chạy optimiser

Scripts: `experiments/ai_forecast/feats.py` (feature từ input), `experiments/ai_forecast/run.py` (train/CV/eval/importance/planning).
Output: `results/bench/ai_forecast/{features_all.json, results.json, model_params.json}`. Mọi số dưới đây lấy từ `results.json`.

## 1. Bối cảnh nghiệp vụ
Trước khi chạy phần mềm marker, xưởng may cần (1) ước lượng nhanh vải/kit để báo giá và mua vải; (2) biết đặc điểm rập nào gây hao vải (feedback cho pattern designer); (3) lên kế hoạch lay/order: đơn Q kit cần bao nhiêu tấm 6000x1500 / bao nhiêu mét vải.

## 2. Phương pháp
- **Dữ liệu**: nhãn = `n` (số kit/tấm, `rust_validate.n`) của kas (cfg mặc định "new", --time 100, seed 0). dev-200 (train + CV) và eval-200 (held-out, không dùng để fit hay chọn model). Tất cả 400 kết quả valid, rc=0. Mọi tấm đều 6000x1500.
- **Feature (21, chỉ từ input, không dùng output)**: UB, pieces/kit, số types, kit_frac (diện tích kit / diện tích tấm), concav (area/convex hull), bbox_fill (area/bbox), maxshare, top3share, aspect ratio (trọng số theo diện tích, max), kích thước piece lớn nhất / chiều rộng tấm, tỉ lệ piece nhỏ, số đỉnh mean/max, circle_frac, qty mean/max, CV diện tích theo type. `big_share` và `circle_frac` hằng số trên cả 2 tập (không mang thông tin).
- **Target**: n/UB (UB = floor(diện tích tấm / diện tích kit)). Dự báo n = clip(round(pred*UB), 1, UB). Fabric/kit = 9.0e6 mm² / n.
- **Models**: (i) baseline = trung bình n/UB của dev (0.8438); (ii) Ridge (z-score); (iii) GradientBoosting nhỏ của scikit-learn 1.10 (depth 1-3, 100/300 cây, lr 0.03/0.1). Chọn hyperparameter chỉ bằng 5-fold x3 repeat CV trên dev (MAE của n/UB): mean 0.0241; ridge alpha=100 0.0210; GBT depth-1, 300 cây, lr 0.03 0.0212. Chọn cuối theo CV dev: **Ridge alpha=100** (GBT báo cáo kèm, không chọn).
- Bootstrap CI 95%: 2000 lần resample 200 set eval (paired khi so với baseline).

## 3. Kết quả trên eval-200 (held-out)
Phân bố nhãn: n/UB trung bình dev 0.844, eval 0.842; n trong 5-40 (dev), 5-38 (eval).

| Model | MAE n/UB | RMSE n/UB | exact-n | MAE (kit/tấm) | MAE % vải/kit |
|---|---|---|---|---|---|
| Baseline mean(n/UB)·UB | 0.0230 [0.0204, 0.0259] | 0.0306 [0.0268, 0.0347] | 61.5% [54.5, 68.0] | 0.400 [0.33, 0.47] | 2.39% [1.94, 2.91] |
| **Ridge a=100 (chọn theo CV)** | **0.0199 [0.0176, 0.0224]** | **0.0264 [0.0230, 0.0300]** | **71.0% [64.5, 77.5]** | **0.290 [0.225, 0.355]** | **1.89% [1.44, 2.39]** |
| GBT depth1 (CV-best GBT) | 0.0213 [0.0188, 0.0239] | 0.0284 [0.0246, 0.0325] | 67.5% [60.5, 74.0] | 0.325 [0.26, 0.395] | 2.07% [1.62, 2.57] |
| Ngây thơ n = UB | 0.158 | 0.161 | 0% | 3.39 | 15.8% |

Hiệu (paired bootstrap) Ridge − baseline: MAE n/UB −0.0032 [−0.0047, −0.0016]; exact-n +9.5 pts [+3.5, +15.5]; MAE kit/tấm −0.11 [−0.175, −0.045]; MAE % vải −0.50 pts [−0.86, −0.15]. CI không chứa 0, nên cải thiện của Ridge so với baseline có ý nghĩa thống kê trên eval. GBT − baseline: MAE n/UB −0.0017 [−0.0036, +0.0003]; exact-n +6.0 pts [−1.0, +13.0], CI chứa 0 nên chưa kết luận được là tốt hơn baseline.

Thời gian suy luận: Ridge 0.003 ms, GBT 0.17 ms (không tính feature extraction ~0.8 ms/instance, đo trên 50 set, 1 luồng). So với 100 s của kas: nhanh hơn ~5 bậc độ lớn.

**Lưu ý trung thực**: baseline "0.84 x UB" đã rất mạnh (sai ~2.4% vải/kit, đúng 61.5% số kit) vì n/UB nằm trong khoảng hẹp (độ lệch chuẩn nhỏ). Phần lớn thông tin nằm ở UB (tính từ diện tích). AI chỉ thêm cải thiện khiêm tốn nhưng có ý nghĩa thống kê: ~0.5 điểm % sai số vải/kit, ~+9.5 điểm exact-n.

## 4. Explainability (association, KHÔNG phải causation)
Permutation importance trên eval (tăng MAE n/UB khi xáo trộn feature, x1e-3, trung bình 30 lần):

| Feature | Ridge | GBT |
|---|---|---|
| small_frac (tỉ lệ piece nhỏ) | 1.19 ± 0.26 | 0.77 ± 0.22 |
| concav (area/hull) | 1.14 ± 0.28 | 0.67 ± 0.34 |
| bbox_fill (area/bbox) | 0.63 ± 0.31 | 0.73 ± 0.53 |
| maxdim_rel | 0.50 ± 0.26 | ~0 |
| vert_mean | 0.37 ± 0.15 | 0.50 ± 0.22 |

Các feature còn lại đóng góp ≈ 0. Tổng mức đóng góp rất nhỏ (cùng bậc 1e-3 so với MAE 2e-2), phù hợp với việc mô hình chỉ cải thiện nhẹ.

Hệ số tương quan Spearman và hồi quy đơn biến (dev+eval gộp, 400 set; CI bootstrap 500 lần) của n/UB theo feature:
- **concav (area/hull)**: rho dev +0.44 / eval +0.37; slope +0.415 [0.31, 0.52] => +0.05 concavity ratio ↔ khoảng +2.1 pts n/UB (CI 1.5-2.6). Trong Ridge (đa biến, bị shrink mạnh alpha=100) hệ số là +0.19 => +0.05 ↔ +1.0 pts. Hai con số khác nhau vì các feature tương quan với nhau; chỉ nên đọc là "rập lồi hơn ↔ n/UB cao hơn".
- **bbox_fill**: rho +0.41/+0.30; +0.05 ↔ +1.5 pts (đơn biến).
- **vert_mean (số đỉnh trung bình)**: rho −0.35/−0.44; +10 đỉnh ↔ −1.4 pts [−1.7, −1.1] (rập nhiều đỉnh/đường cong ↔ nhiều hao hơn; có thể là proxy cho độ phức tạp hình dạng).
- **small_frac**: rho +0.27/+0.37; +0.10 ↔ +0.64 pts [0.46, 0.83] (nhiều piece nhỏ dễ lấp khoảng trống).
- **kit_frac**: rho −0.23/−0.17; +0.01 ↔ −0.28 pts (kit chiếm tỉ lệ tấm lớn hơn thì UB nhỏ, hao do làm tròn/ghép khó hơn).
- types, Q (pieces/kit), maxminside_rel, qty: không có tương quan đáng kể (CI slope chứa 0).
- Partial dependence của GBT (trung bình trên 400 set) cho concav: n/UB dự báo từ 0.838 (P10, 0.853) lên 0.851 (P90, 0.911), tức chỉ ~1.3 pts trên phần P10-P90; bbox_fill: 0.832 -> 0.850; vert_mean: 0.848 -> 0.840. Cùng chiều với tương quan nhưng biên độ nhỏ.

Gợi ý feedback cho pattern designer (giả thuyết cần kiểm chứng bằng thí nghiệm có kiểm soát, không phải kết luận nhân quả): rập lồi hơn (area/hull cao), ít đỉnh/đường cong hơn, bbox chặt hơn đi cùng với tỉ lệ sử dụng vải cao hơn.

## 5. Lập kế hoạch lay/order (eval-200, kit/tấm dự báo vs kas)
sheets_pred = ceil(Q / n_pred) so với sheets_actual = ceil(Q / n_kas); 1 tấm = 6 m.

| Model | Q | exact | lệch ±1 tấm | lệch >1 | thiếu vải (pred < actual) | thừa | tổng tấm thực / dự báo | sai số tuyệt đối tổng (m) | sai số ròng (m, %) |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 100 | 86.0% | 11.5% | 2.5% | 7.0% | 7.0% | 1401 / 1397 | 204 | −24 (−0.29%) |
| Ridge | 100 | 85.5% | 12.5% | 2.0% | 7.5% | 7.0% | 1401 / 1397 | 204 | −24 (−0.29%) |
| GBT | 100 | 87.5% | 10.5% | 2.0% | 4.5% | 8.0% | 1401 / 1405 | 180 | +24 (+0.29%) |
| Baseline | 1000 | 62.0% | 7.5% | 30.5% | 20.5% | 17.5% | 13150 / 13051 | 2154 | −594 (−0.75%) |
| Ridge | 1000 | 71.0% | 6.5% | 22.5% | 16.0% | 13.0% | 13150 / 13085 | 1842 | −390 (−0.49%) |
| GBT | 1000 | 67.5% | 7.0% | 25.5% | 14.0% | 18.5% | 13150 / 13165 | 1902 | +90 (+0.11%) |

Nhận xét: với Q=100 đơn giản baseline đã đủ tốt (Ridge không tốt hơn, khác biệt trong nhiễu). Với Q=1000 sai số n thành sai số cộng dồn lớn hơn (một kit/tấm lệch ≈ vài chục tấm), Ridge giảm sai số tuyệt đối tổng 14% so với baseline (1842 so với 2154 m) và tăng exact từ 62% lên 71%; chưa tính CI bootstrap riêng cho phần này (chỉ là số điểm trên 200 set). Sai số ròng cộng dồn trên cả danh mục nhỏ (<1%) nhưng từng đơn lẻ có thể thiếu vải (16-20% đơn Q=1000 bị thiếu). Chiến lược an toàn "n_pred − 1" làm thiếu = 0% nhưng thừa vải ròng +7.6% đến +8.7% (không hiệu quả); nên dùng dự báo cho báo giá/mua vải sơ bộ cộng buffer nhỏ (vài %) thay vì thay thế marker thật.

## 6. Verdict
- AI forecaster (Ridge, 21 feature từ input) **hoạt động được và có cải thiện có ý nghĩa thống kê nhưng nhỏ** so với baseline 0.84·UB: sai số vải/kit 1.89% so với 2.39%; exact-n 71% so với 61.5%.
- Giá trị nghiệp vụ chủ yếu nằm ở **tốc độ** (~1 ms thay vì 100 s) và ước lượng đủ cho báo giá/mua vải sơ bộ, không thay được optimiser. Phần lớn độ chính xác đến từ UB, không phải từ mô hình ML.
- GBT không vượt Ridge (CV và eval); với 200 mẫu, mô hình tuyến tính tính đơn giản hơn và đủ.
- Insight thiết kế là association: concav, bbox_fill, số đỉnh, tỉ lệ piece nhỏ.

## 7. Giới hạn
- Nhãn từ **một solver (kas), một seed (0), một máy**, time limit 100 s; nhiễu giữa các lần chạy không được đo ở đây nên một phần sai số dự báo có thể là nhiễu nhãn.
- Phân phối train = bộ train công khai (1000 set, ta dùng 200+200); hidden test có thể khác (không đảm bảo phân phối giống), và model chỉ thấy tấm 6000x1500.
- 200 mẫu train: CI rộng (exact-n CI ±6 điểm). Hyperparameter chỉ chọn bằng CV dev. Eval được dùng một lần để báo cáo (và permutation importance; association gộp dev+eval chỉ để mô tả, không để chọn model).
- Không có causation; feature tương quan với nhau nên hệ số riêng lẻ không ổn định. Số liệu planning chưa có CI.
- Hai feature hằng số (big_share, circle_frac) trên bộ dữ liệu này.
- Model params: `results/bench/ai_forecast/model_params.json` (ridge: mu, sd, w, b; GBT: cây dạng mảng; đã kiểm tra tái hiện GBT bằng numpy thuần có sai khác tối đa 0.0).

## 8. Ước lượng hai giai đoạn (hybrid AI + solver, dừng sớm)
Script: `experiments/ai_forecast/run2.py`; số liệu: `results/bench/ai_forecast/results_two_stage.json`; hình: `results/bench/ai_forecast/fig_forecast_vs_time.png` (đã copy sang `docs/proposal/fig_v2/`).

**Cách làm.** Phát biểu đúng: "dừng sớm một lượt chạy 100 s tại t giây", KHÔNG phải chạy kas với --time t (phase A kết thúc ở 0.8·T nên một lượt `--time 2` khác với 2 s đầu của lượt 100 s; tôi không kiểm tra sched.rs, chỉ nêu phiên bản diễn giải an toàn). Từ log của chính lượt chạy 100 s, n_t = max(n fallback, n lớn nhất đã commit tại thời điểm ≤ t) với t ∈ {0.5, 1, 2, 5, 10} s. Kiểm tra: n cuối trong log == n trong summary ở cả 400 set (0 sai khác). Thời điểm commit DP đầu tiên: trung vị 0.10 s (dev), 0.11 s (eval), p90 0.16-0.17 s. Không có commit nào trong khoảng (0.5, 1] s ở các set này nên kết quả t=0.5 và t=1 trùng nhau.
Model: Ridge dự báo phần dư (n/UB − n_t/UB) từ 21 đặc trưng + n_t/UB + thời điểm commit đầu; alpha chọn bằng CV dev (5-fold x3). Test một lần trên eval-200, bootstrap 2000 lần, so sánh paired với baseline hằng số và Ridge chỉ-đặc-trưng (mục 3, "t=0"). Cũng báo cáo: dùng thẳng n_t; n_t + mức tăng trung bình dev; GBT hybrid.

**Kết quả eval-200** (giá trị điểm; CI 95% trong ngoặc cho Ridge hybrid):

| t (s) | Dùng thẳng n_t: exact / %vải | Ridge hybrid: exact-n | MAE kit/tấm | MAE % vải/kit | Plan Q=1000 exact | Tổng sai số (m) |
|---|---|---|---|---|---|---|
| (baseline hằng số) | 61.5% / 2.39% | 61.5% | 0.400 | 2.39% | 62.0% | 2154 |
| 0 (Ridge đặc trưng) | n/a | 71.0% | 0.290 | 1.89% | 71.0% | 1842 |
| 0.5 và 1 | 0% / 27.3% | 75.0% [68.5, 81.0] | 0.250 | 1.59% [1.17, 2.04] | 75.0% | 1530 |
| 2 | 18.0% / 5.88% | **78.0% [72.0, 83.5]** | 0.220 | **1.37% [0.98, 1.81]** | 78.0% | **1326** |
| 5 | 36.5% / 3.88% | 73.0% [66.5, 79.0] | 0.270 | 1.73% [1.30, 2.20] | 73.0% | 1590 |
| 10 | 51.0% / 2.84% | 75.5% [69.0, 81.0] | 0.245 | 1.41% [1.05, 1.81] | 75.5% | 1122 |

Ghi chú: "Plan Q=1000 exact" bằng exact-n ở mọi t trong mẫu này (n ≤ 40 nên ceil(1000/n) phân biệt từng giá trị n); sai số tổng tính bằng mét, 6 m/tấm. "Dùng thẳng n_t" tại t=0.5/1 chỉ là nước đi DP đầu tiên (n_t/n cuối ≈ 0.79); tại t=10 vẫn chỉ trùng n cuối ở 51% set. Mức tăng trung bình dev cộng vào n_t ("raw+inc") đạt exact 48% (t=0.5), 68% (t=2), 64.5% (t=5), 63.5% (t=10); đều thấp hơn Ridge hybrid.

**So sánh paired (bootstrap 95%, hiệu Ridge hybrid − tham chiếu):**
- vs baseline hằng số: exact-n tăng +6 đến +20 điểm ở mọi t (ví dụ t=2: [+9.5, +23.0]), sai số %vải giảm (t=2: [−1.42, −0.61]). Có ý nghĩa thống kê ở mọi t.
- vs Ridge chỉ-đặc-trưng: chỉ t=2 có CI không chứa 0 trên cả hai chỉ số (exact +7 điểm, CI [+0.5, +13]; %vải −0.52 điểm, CI [−0.88, −0.17]). t=10: %vải CI [−0.96, −0.04] nhưng exact CI [−2, +11] chứa 0. t=0.5/1/5: CI chứa 0 (t=0.5: %vải [−0.66, +0.03]).
- vs dùng thẳng n_t: lợi thế rất lớn ở mọi t (t=10: exact +16 đến +33 điểm), tức mô hình thêm nhiều so với giá trị anytime thô.

**Chọn t.** CV dev (MAE của phần dư) thấp nhất ở t=2 (0.0188); eval cũng tốt nhất ở t=2. Tuy vậy đường cong theo t không đơn điệu (t=5 kém hơn t=2 và t=10), trong khi CI rộng, nên không nên kết luận "chạy lâu hơn thì dự báo tốt hơn". Ở t=5 CV chọn GBT (0.0195 so với ridge 0.0197) cho exact 73.5%, %vải 1.65%; phần còn lại chọn Ridge. Tham số Ridge hybrid cho từng t lưu trong `model_params.json` (khoá `two_stage_ridge`); mô hình khuyến nghị: Ridge hybrid tại t=2 s.

**Kết luận.** Dừng sớm ở 2 s (2% ngân sách thời gian 100 s) rồi dùng Ridge cho độ chính xác cao hơn rõ rệt so với baseline và so với n_t thô; so với Ridge chỉ-đặc-trưng cải thiện nhỏ (≈ +7 điểm exact, −0.5 điểm %vải), chỉ ở t=2 đủ chắc theo bootstrap. Giới hạn: n_t lấy từ cùng lượt chạy 100 s (lấy log của một seed, một máy, tải CPU lúc đó); t tính theo wall-clock của máy đó; bản chạy thật phải chạy kas rồi ngắt tại t.

## 9. Công cụ tính lợi ích kinh doanh (giả định minh họa)
**Công thức**: tiết kiệm/tháng (đ) = V (m vải/tháng) × s (tỉ lệ vải tiết kiệm) × P (đ/m).
Toàn bộ V, P và việc áp dụng s lên toàn bộ lượng vải đều là **giả định minh họa**, không phải thống kê ngành. Các giá trị s lấy từ kết quả đo của nhóm: 4.7%, 6.3%, 7.7% (so với phương pháp truyền thống), 5.5% (so với sparrow), 2.9% (trường hợp có grain constraint); ở đây chúng được coi là tỉ lệ giảm vải, cần đối chiếu với định nghĩa ở tài liệu nguồn của từng con số trước khi dùng. Bảng dưới là triệu đồng/tháng:

**Giá 30 000 đ/m**

| Giảm vải | 50 000 m/tháng | 100 000 m/tháng | 500 000 m/tháng |
|---|---|---|---|
| 2.9% | 43.5 | 87.0 | 435.0 |
| 4.7% | 70.5 | 141.0 | 705.0 |
| 5.5% | 82.5 | 165.0 | 825.0 |
| 6.3% | 94.5 | 189.0 | 945.0 |
| 7.7% | 115.5 | 231.0 | 1 155.0 |

**Giá 40 000 đ/m**

| Giảm vải | 50 000 m/tháng | 100 000 m/tháng | 500 000 m/tháng |
|---|---|---|---|
| 2.9% | 58.0 | 116.0 | 580.0 |
| 4.7% | 94.0 | 188.0 | 940.0 |
| 5.5% | 110.0 | 220.0 | 1 100.0 |
| 6.3% | 126.0 | 252.0 | 1 260.0 |
| 7.7% | 154.0 | 308.0 | 1 540.0 |

**Giá 60 000 đ/m**

| Giảm vải | 50 000 m/tháng | 100 000 m/tháng | 500 000 m/tháng |
|---|---|---|---|
| 2.9% | 87.0 | 174.0 | 870.0 |
| 4.7% | 141.0 | 282.0 | 1 410.0 |
| 5.5% | 165.0 | 330.0 | 1 650.0 |
| 6.3% | 189.0 | 378.0 | 1 890.0 |
| 7.7% | 231.0 | 462.0 | 2 310.0 |

Ví dụ: V = 100 000 m/tháng, P = 40 000 đ/m, s = 5.5% cho 220 triệu đồng/tháng (100 000 × 0.055 × 40 000). Kết quả tuyến tính theo cả ba tham số; chưa tính chi phí vận hành phần mềm, phần vải loại bỏ ngoài layout, hay chênh lệch giữa chiều dài tấm 6 m và marker thật.
**Giá trị của báo giá nhanh (forecaster)**: chỉ mô tả định tính, vì chưa có dữ liệu đo: báo giá/ước mua vải gần như tức thời (~1 ms, hoặc ~2 s với hybrid) thay vì chờ chạy marker 100 s cho mỗi mã hàng; sai số vải/kit khoảng 1.4-1.9% trên eval nên dùng được cho báo giá sơ bộ kèm buffer, chưa dùng thay thế marker khi chốt lệnh cắt.

## 10. Giao thức mới (v3): đẩy exact-n lên, KHÔNG gian lận
Do eval-200 đã được xem ở các mục 3-9 nên **không còn là tập test**. Giao thức mới:
- TRAIN/CHỌN model chỉ bằng CV lặp (5-fold x 4 lần, mỗi bộ rập là một nhóm, không chia tách) trên **400 bộ có nhãn = dev-200 + eval-200**, kas mặc định, --time 100, seed 0.
- TEST mới: **fresh150** (`results/dataset_analysis/fresh150.json`, 150 bộ lấy từ 600 bộ eval chưa từng chạy, đã đóng băng trước mọi lần chạy). Model được đóng băng (`results/bench/ai_forecast/frozen_model.json`) TRƯỚC khi đọc bất kỳ output nào của fresh150; đánh giá đúng một lần bằng `experiments/ai_forecast/eval_fresh.py`.
- **SHA256 của frozen_model.json (v1): `7e2b230a292be8335741bb8c04dbf2ffe188a450cf237824844eb9969b2a67e1`** (v2 với ngưỡng gating: xem mục 13b) (cũng ghi ở `frozen_model.sha256`; script từ chối chạy nếu file bị sửa).
- Lưu ý trung thực: script `eval_fresh.py` có mở file summary.jsonl của fresh150 để kiểm tra dòng ALLDONE; tôi không in/đọc nội dung nhãn. Smoke test chạy trên eval-200 (đã nằm trong train, số liệu vô nghĩa, chỉ kiểm tra đường code); chạy bản thật bị dừng bởi assert vì chưa có ALLDONE.

### 10.1 Các ý tưởng đã thử (chỉ CV trên 400 bộ)
Đặc trưng quỹ đạo từ log tại t giây (chỉ dùng thông tin ≤ t): n fallback/UB, n_t/UB, UB−n_t, số commit, thời điểm commit DP đầu và cuối, n tại các mốc 0.1/0.25/0.5/1/2/3/5 s, mức tăng từ commit đầu; cộng 21 đặc trưng rập; thêm đặc trưng "gap" = dự báo cuối từ riêng đặc trưng rập (Ridge, tính out-of-fold trong train) trừ n_t. Dự báo Δ = n_cuối − n_t (nguyên, 0..3) bằng: Ridge, GBT hồi quy, logistic đa lớp (kỳ vọng hoặc argmax), GBT phân loại, và ensemble trung bình kỳ vọng. t ∈ {1, 2, 3, 5}.

Exact-n CV tốt nhất (trung bình CV 5-fold x 4; baseline hằng số 60.9%, n_t thô 18% tại t=2, 40.8% tại t=5):

| t (s) | Tốt nhất, không có gap | Tốt nhất, có gap |
|---|---|---|
| 1 (= 0.5) | 68.7% (ridge_3) | chưa thử |
| 2 (= 3: không có commit trong (2, 3]) | 76.6% (ensemble ridge+GBT+logistic) | 77.5% (ridge_10) |
| 5 | 79.4% (logistic, chỉ quỹ đạo) | 79.8% (ridge_30, quỹ đạo+gap) |

Các biến thể trong cùng một t chênh nhau ≲1 điểm, nhỏ hơn nhiễu CV (CI bootstrap ±4 điểm ở n=200 mẫu; độ lệch chuẩn của CV tại n=400 cỡ ±2 điểm), nên không có kiến trúc nào "thắng" thật sự. Chọn kiến trúc đơn giản, ổn định: **t=5 s, đặc trưng quỹ đạo + gap, trung bình kỳ vọng Δ của Ridge (alpha=30) và logistic đa lớp (C=0.3)**; thêm đặc trưng rập thô vào logistic/ridge cuối làm giảm CV (78.5%).
Việc chọn này đã dùng nhiều cấu hình trên cùng 400 mẫu nên có thiên lệch lạc quan nhỏ; fresh150 là phép thử không thiên lệch.

### 10.2 CV của model đóng băng (t=5 s; 5-fold x 4 lần, 400 bộ)
| Model | exact-n | trong ±1 kit/tấm | sai vải ≤ 2% | sai vải ≤ 5% | MAPE vải/kit | MAE kit/tấm |
|---|---|---|---|---|---|---|
| **Hai giai đoạn (đóng băng)** | **79.1%** | 100% | 79.1% | 88.6% | **1.31%** | 0.209 |
| Ridge chỉ đặc trưng rập | 69.4% | 99.7% | 69.4% | 82.4% | 1.88% | 0.309 |
| Baseline hằng số 0.84·UB | 60.9% | 97.7% | 60.9% | 77.8% | 2.29% | 0.416 |
| Dùng thẳng n_5s | 40.8% | 96.8% | 40.8% | 67.0% | 3.54% | 0.625 |

Định nghĩa các chỉ số dung sai (bổ sung, không thay exact-n): "trong ±1" = |n_dự báo − n_thật| ≤ 1 kit/tấm; "sai vải ≤ 2% / 5%" = |9e6/n_dự báo − 9e6/n_thật| / (9e6/n_thật) ≤ 2% / 5%. Vì n ≤ 40, một kit chênh nhau luôn ≥ 2.5% vải, nên "≤ 2%" trùng exact-n (không mang thông tin mới), và "±1" gần như luôn đúng (100%) nên không phân biệt được model; chỉ số "≤ 5%" mới có tính phân biệt (88.6% so với 82.4% và 77.8%).

**Kết luận về mục tiêu 80-90%: CV khoảng 79%, CHƯA đạt 80%, chưa tới 90%.** Mức 80% nằm trong sai số CV; 90% không đạt. Lý do (chẩn đoán): (a) với t ≤ 5 s, Δ ∈ {0,1,2} và việc kas có tìm thêm 1 kit trong 95 s còn lại gần như là sự kiện ngẫu nhiên khó đoán từ đặc trưng; (b) đường cong học (mục 11) đã phẳng, thêm dữ liệu cùng loại không giúp nhiều; (c) nhiễu nhãn: trên mini-30 (mục 13) hai seed của cùng cấu hình cho n khác nhau ở 13% bộ rập (4/30, CI rộng), nên ngay cả một dự báo hoàn hảo của "n của lần chạy seed 0" chỉ trùng tối đa ~87% với lần chạy seed khác. Muốn vượt hẳn 80% cần thông tin thêm, ví dụ t lớn hơn (ngoài ràng buộc t ≤ 5 s), chứ không phải mô hình phức tạp hơn.

## 11. Đường cong học (CV, 400 bộ)
Script `learning_curve.py`; số liệu `results/bench/ai_forecast/learning_curve.json`; hình `results/bench/ai_forecast/fig_learning_curve.png` (đã copy sang `docs/proposal/fig_v2/`). Mô hình hai giai đoạn (t=5 s) và Ridge chỉ đặc trưng; CV 10-fold x 3 lần với fold test cố định, train con ngẫu nhiên kích thước m (m=360 là toàn bộ train fold); CI bootstrap 95% theo bộ rập.

| m (bộ train) | Hai giai đoạn: exact-n [CI] | MAPE vải | Chỉ đặc trưng: exact-n [CI] | MAPE vải |
|---|---|---|---|---|
| 25 | 70.8% [67.4, 74.0] | 1.94% | 65.2% [61.1, 69.1] | 2.06% |
| 50 | 74.7% [71.5, 77.9] | 1.67% | 66.1% [62.1, 69.9] | 2.06% |
| 100 | 77.8% [74.1, 81.0] | 1.43% | 67.5% [63.2, 71.4] | 1.95% |
| 200 | 78.7% [74.8, 82.3] | 1.37% | 68.1% [64.3, 72.1] | 1.93% |
| 300 | 79.2% [75.3, 82.7] | 1.29% | 69.3% [65.0, 73.7] | 1.88% |
| 360 | 78.8% [74.9, 82.3] | 1.33% | 69.2% [64.9, 73.4] | 1.90% |

Hai giai đoạn tăng nhanh đến ~100 bộ rồi **gần phẳng** (200→360: +0.1 điểm). Chỉ đặc trưng tăng chậm (~+4 điểm từ 25 đến 360) nhưng không phẳng hẳn.
**Ngoại suy (nhãn: chỉ là ngoại suy từ 6 điểm, rất không chắc chắn):** fit sai số = a + b·m^(−c) cho hai giai đoạn cho sàn a ≈ 20% (exact-n tiệm cận ≈ 79.6% tại 1000 và 79.8% tại 5000 bộ); fit luật lũy thừa thuần b·m^(−c) (không sàn) cho 82.3% (1000) và 85.6% (5000), là cận lạc quan vì nó giả định đường cong không bao giờ phẳng, trái với dữ liệu. Với chỉ đặc trưng: luật lũy thừa thuần cho 70.7% (1000) và 72.9% (5000). Kết luận có căn cứ: việc tích lũy thêm đơn hàng đã gán nhãn cải thiện mô hình hai giai đoạn không đáng kể sau ~200 mẫu (với cùng họ mô hình và đặc trưng), trừ khi có thông tin mới; vòng lặp AI sau triển khai hữu ích hơn ở việc hiệu chuẩn lại (phân phối đổi) hơn là nâng trần.

## 12. Kế hoạch mua vải an toàn (conformal), CV
Cách làm: forecast liên tục n_c = n_t + Δ̂. Mua theo n_safe = round(n_c + q), q ≤ 0 hiệu chuẩn trên các dự báo out-of-fold của train (5 lần lặp): q lớn nhất sao cho tỉ lệ "thiếu" (n_thật < n_safe) trên tập hiệu chuẩn ≤ α. q đóng băng: α=5% → q = −0.175; α=10% → q = −0.025. "Thiếu" = số tấm mua < số tấm cần với Q=1000 (trùng với thiếu mức kit ở mẫu này). Over-buy = (tổng tấm mua − tổng tấm cần) / tổng tấm cần. CV lồng (q hiệu chuẩn lại trong từng fold train, test ở fold ngoài; 4 lần lặp):

| Quy tắc | Tỉ lệ thiếu (đạt) | Over-buy % | Q=1000 plan exact | Sai số ròng (m / 200 đơn) |
|---|---|---|---|---|
| Điểm (round) | 10.6% | +0.10% | 79.2% | +31 |
| Conformal α=10% | 9.6% | +0.24% | 79.2% | +76 |
| Conformal α=5% | 5.3% | +1.06% | 76.4% | +333 |
| Ngây thơ "n_pred − 1" | 0% | +8.9% | 11.1% | +2814 |

Conformal α=5% đạt thiếu 5.3% (gần mục tiêu 5%) với over-buy chỉ +1.1%, so với +8.9% của "n−1" (thiếu 0%). Đánh đổi đo được: chấp nhận 5% đơn bị thiếu thì giảm over-buy ~8 điểm % so với quy tắc không-thiếu-gì. Hiệu chuẩn rời rạc (n nguyên) nên đạt xấp xỉ, không chính xác α. Mô hình đóng băng chứa q cho α=5%, 10%; `eval_fresh.py` báo tỉ lệ thiếu và over-buy trên fresh150 (kèm CI).

## 13. Trần oracle phía optimiser (bandit/oracle, dữ liệu có sẵn)
Script `oracle.py`; số liệu `results/bench/ai_forecast/oracle.json`. Đây là **cận trên** của những gì một bộ chọn học được (contextual bandit) có thể thu hồi, vì oracle biết kết quả trước:
- dev-200, hai cấu hình (new, base), cùng seed 0: oracle max(new, base) − new = **+0.217 điểm n/UB** (CI [+0.075, +0.411]); new − base = +0.020 điểm (CI [−0.20, +0.24], không khác biệt). Chỉ 10% bộ rập hai cấu hình khác nhau (new tốt hơn 6%, base tốt hơn 4%); oracle thêm trung bình 0.04 kit/tấm. Một bandit thực tế (không biết trước) sẽ thu được một phần nhỏ của +0.22 điểm này.
- mini-30 (30 bộ, hai seed, new/base; mini-30 là tập chọn riêng nên không đại diện): nhiễu seed |s0 − s1| trên n/UB trung bình 0.55 điểm (new) và 0.68 điểm (base); chọn tốt nhất trong 2 seed (new) = **+0.38 điểm n/UB** (CI [0.0, 0.88]; +0.10 kit/tấm, CI [0, 0.23]); cùng seed 0, oracle new/base +0.10 điểm; oracle best-of-4 (2 cấu hình x 2 seed) +0.46 điểm (CI [0.08, 0.99]). Giá trị của tính toán thêm (chạy thêm 1 seed) vì vậy là cỡ +0.4 điểm n/UB, đắt gấp đôi tính toán, và best-of-2 cũng là cận trên nhỏ vì phải biết seed nào tốt hơn sau khi chạy (chọn sau khi chạy là hợp lệ nếu chạy cả hai và giữ kết quả tốt hơn).
- Cỡ mẫu nhỏ (n=30) nên CI rộng; kết quả cho thấy nhiễu seed (~0.5 điểm) cùng cỡ với chênh lệch cấu hình, nên khó học bộ chọn từ đặc trưng.

## 13b. Quy tắc báo cáo đăng ký trước (pre-registration), model v2
**Thời điểm đăng ký: 2026-12-16 17:35 (UTC+7), trước khi fresh150 kết thúc** (kiểm tra: summary.jsonl của fresh150 chưa có ALLDONE; không đọc nhãn fresh150). Mô hình điểm KHÔNG đổi. `frozen_model.json` (v1) giữ nguyên:
- **SHA256 v1: `7e2b230a292be8335741bb8c04dbf2ffe188a450cf237824844eb9969b2a67e1`**
- **SHA256 v2 (`frozen_model_v2.json`, = v1 + ngưỡng gating): `e4491ef247f25f6a7440ea015acb293a004ddeb6e75fe91ad2632776ff975a7b`** (`frozen_model_v2.sha256`; `eval_fresh.py` kiểm tra cả hai hash).

**Quy tắc 1, dự đoán có chọn lọc (confidence gating).** Độ tin cậy = xác suất lớp lớn nhất (pmax) của logistic đa lớp trên Δ. Chấp nhận đơn nếu pmax ≥ ngưỡng, ngược lại gắn nhãn "chờ kết quả đầy đủ 100 s". Ngưỡng chọn trên dự báo out-of-fold (5-fold x 5 lần lặp, 2 000 dự báo gộp từ 400 bộ): ngưỡng cho độ chính xác đã chấp nhận ≥ mục tiêu với coverage lớn nhất. Đã so 4 độ tin cậy (pmax, xác suất của lớp trùng dự báo điểm, độ đồng thuận Ridge-logistic, tổ hợp); pmax được giữ vì đơn giản và tương đương tốt nhất; độ đồng thuận riêng lẻ không dùng được (coverage < 1%).

| Mục tiêu | Ngưỡng pmax đóng băng | Coverage CV | Accuracy trên đơn được chấp nhận (CV) | Kiểm chứng chia đôi theo bộ rập (ngưỡng từ nửa A, đo ở nửa B; TB 20 lần) |
|---|---|---|---|---|
| ≥ 90% | **0.774** | 58.4% | 90.1% | coverage 58.6%, accuracy 89.2% (min 83%) |
| ≥ 85% | **0.669** | 75.7% | 85.0% | coverage 74.7%, accuracy 85.9% (min 81%) |

Ghi chú trung thực: ngưỡng được tinh chỉnh để accuracy CV chạm đúng mục tiêu nên nằm sát mức đó; trên dữ liệu mới accuracy của đơn được chấp nhận có thể dao động quanh 85%/90% (kiểm chứng chia đôi cho thấy giá trị tối thiểu 81-83%). Các dự báo OOF lặp lại trên cùng 400 bộ nên cỡ mẫu hiệu dụng là 400. Cách trình bày: "Với ~58% đơn (độ tin cậy cao) dự báo đúng chính xác số kit/tấm ở ~90% trường hợp; ~42% đơn còn lại chờ kết quả đầy đủ 100 s". Đây là báo cáo bổ sung trên cùng mô hình điểm, không thay exact-n toàn bộ (79.1% CV).

**Quy tắc 2, chỉ số an toàn mua vải.** Headline đăng ký: "tỉ lệ đơn KHÔNG thiếu vải" (Q=1000) cho conformal α=5%, CV 94.7% (thiếu 5.3%), over-buy +1.06% (so với +8.9% của quy tắc n−1). Cũng báo cáo α=10% (CV 90.4%, over-buy +0.24%) trên fresh150.
`eval_fresh.py` (đã test `--smoke` trên eval-200, in-sample) báo trên fresh150 kèm CI bootstrap: coverage và accuracy của cả hai ngưỡng, tỉ lệ không thiếu và over-buy của conformal α=5%/10%, cùng toàn bộ kết quả đã định trước.

## 14. Kết quả trên fresh150 (một lần, sau khi kas chạy xong)
Nguồn: `results/bench/ai_forecast/fresh150_eval.log`, `fresh150_result.json`; kas: `results/bench/fresh150/s0/summary.jsonl`. Giao thức: 150 bộ lấy từ 600 bộ eval chưa từng chạy (seed lấy mẫu 20261216, danh sách đóng băng trước mọi lượt chạy); mô hình đóng băng (SHA256 v2 e4491ef247f2...) trước khi chạy, đánh giá đúng một lần (t = 5 s). kas trên fresh150 (tập giữ lại thứ ba): n/UB trung bình 0.8451, CI95 [0.841, 0.849], Σn = 2969, 0 nghiệm lỗi trên cả validator chính xác và checker demo, wall tối đa (log solver) 97.4 s (eval-200: 0.8422).

| Phương pháp | exact-n [CI95] | MAPE % vải/kit [CI95] | sai vải ≤ 5% | ±1 kit |
|---|---|---|---|---|
| **Hai giai đoạn (đóng băng, t=5 s)** | **82.0% [76.0, 88.0]** | **1.06% [0.66, 1.52]** | 91.3% | 100% |
| Ridge chỉ đặc trưng | 74.7% [68.0, 81.3] | 1.33% [0.94, 1.75] | 87.3% | 100% |
| Baseline hằng số 0.84·UB | 66.0% [58.7, 73.3] | 1.91% [1.47, 2.38] | 80.7% | 96.7% |
| Dùng thẳng n_5s | 36.0% [28.7, 43.3] | 3.72% [3.19, 4.30] | 64.7% | 96.7% |

Hiệu paired (hai giai đoạn trừ): so với baseline hằng số exact-n +16.0 điểm [+8.0, +24.0], MAPE −0.85 [−1.36, −0.30]; so với Ridge chỉ đặc trưng exact-n +7.3 điểm [+0.7, +14.7] (có ý nghĩa), MAPE −0.27 [−0.71, +0.20] (chưa có ý nghĩa); so với dùng thẳng n_5s exact-n +46.0 điểm [+36, +56].

Confidence gating (ngưỡng đóng băng từ trước): ngưỡng 0.774 trả lời ngay 56.7% đơn [49.3, 64.7] với độ chính xác 90.6% [84.0, 96.2]; ngưỡng 0.669 trả lời 76.0% đơn [68.7, 82.7] với 88.6% [82.5, 93.9]; các đơn còn lại chờ kết quả đầy đủ 100 s.

Mua vải an toàn (Q = 1000, đóng băng): conformal α = 5%: 96.0% đơn không thiếu vải [92.7, 98.7], mua dư +0.99% [+0.26, +1.82]; α = 10%: 91.3% không thiếu, dư +0.19%; quy tắc "n − 1": 0% thiếu, dư +7.9%; dự báo điểm: thiếu 9.3%, dư +0.07%. Kế hoạch số tấm (Q = 1000) đúng 82.0% (hai giai đoạn) so với 75.3% (chỉ đặc trưng) và 66.0% (hằng số); tổng sai số tuyệt đối 744 m, 738 m, 1032 m.

Nhận xét trung thực: mục tiêu 80% exact-n đạt trên tập kiểm tra mới (82.0%, CV 79.1%), 90% chưa đạt; so với Ridge chỉ đặc trưng cải thiện exact-n nhỏ nhưng có ý nghĩa ở mức 95%, còn cải thiện sai số vải chưa có ý nghĩa; cỡ mẫu 150 nên CI rộng.

## 15. Tóm tắt cho proposal (tiếng Việt, cập nhật)
Chúng tôi huấn luyện bộ dự báo lượng vải từ 400 bộ rập có nhãn (kas, một seed) và đóng băng mô hình trước khi chạm vào tập kiểm tra mới fresh150. Dự báo hai giai đoạn dùng kết quả của kas sau 5 giây đầu của lượt chạy 100 s (n_t) cùng đặc trưng rập (độ lồi, bbox, số đỉnh, UB...), cho exact-n trong CV 79.1% (baseline hằng số 60.9%; Ridge chỉ đặc trưng 69.4%; dùng thẳng n_5s 40.8%) và sai số vải/kit trung bình 1.31% (88.6% bộ rập sai vải ≤ 5%), tức chưa đạt mốc 80% (nằm trong sai số CV) và chưa tới 90%. Đường cong học đã gần phẳng sau ~200 bộ, nên thêm dữ liệu cùng loại ít giúp; nhiễu nhãn giữa hai seed (khoảng 13% bộ rập khác n, mẫu nhỏ) cho thấy trần của bài toán nằm quanh 85-87%. Quy tắc mua vải conformal (α=5%) đạt tỉ lệ thiếu 5.3% với over-buy +1.1%, so với +8.9% của quy tắc "n−1" an toàn tuyệt đối. Kết quả trên fresh150 sẽ được bổ sung sau khi kas chạy xong. Hạn chế: nhãn từ một solver, một seed, một máy; train là bộ công khai và tập hidden có thể khác.
