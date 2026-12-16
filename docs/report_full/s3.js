// Sections 5 (AI experiments) and 6 (negative results & lessons)
module.exports = function (c) {
  const { P, B, H1, H2, H3, table, box, fig, SRC, gap } = c;
  H1("Thực nghiệm AI");
  P("Lớp AI của KAS-AI trả lời một câu hỏi nghiệp vụ khác với bộ tối ưu: *trước khi có sơ đồ cắt*, xưởng cần ước lượng nhanh số bộ trên mỗi tấm và vải cho mỗi bộ chỉ từ bộ rập, để báo giá, mua vải và lập kế hoạch đơn hàng. Nhóm đo hai thứ: (a) dự báo từ đặc trưng đầu vào (≈ 1 ms), (b) dự báo hai giai đoạn thêm số bộ n_t mà kas đã ghi sau t giây của chính lượt chạy bình thường (kas là anytime nên không cần chạy riêng). Cả hai là học có giám sát đơn giản; nhóm không tuyên bố đây là học sâu.");
  H2("Dữ liệu, đặc trưng và mô hình");
  P("**Nhãn:** n (số bộ trên mỗi tấm, `rust_validate.n`) của kas mặc định, `--time 100`, seed 0; vải/bộ = 9.0·10⁶ mm² / n. **Dữ liệu:** dev-200 (huấn luyện và CV) và eval-200 (giữ lại); cả 400 kết quả đều hợp lệ. **21 đặc trưng chỉ tính từ đầu vào:** UB, số mảnh/bộ, số loại, tỉ lệ diện tích bộ trên diện tích tấm, độ lồi (area/hull), độ lấp bbox (area/bbox), tỉ lệ mảnh lớn nhất và top-3, tỉ lệ khung hình, kích thước mảnh lớn nhất so với bề rộng tấm, tỉ lệ mảnh nhỏ, số đỉnh trung bình/lớn nhất, số lượng trung bình/lớn nhất, hệ số biến thiên diện tích theo loại, … (hai đặc trưng `big_share` và `circle_frac` là hằng số trên cả hai tập nên không mang thông tin). **Mô hình:** Ridge (z-score), GradientBoosting nhỏ (độ sâu 1–3), và đối chứng hằng số 0.8438·UB. Siêu tham số chọn chỉ bằng CV 5-fold × 3 trên dev: Ridge α = 100 (MAE n/UB 0.0210) so với GBT độ sâu 1 (0.0212) và hằng số (0.0241); Ridge được chọn, GBT báo cáo kèm. **Thời gian suy luận:** trích đặc trưng ≈ 0.8 ms/instance, Ridge 0.003 ms, GBT 0.17 ms (50 instance, 1 luồng), nhanh hơn kas khoảng 5 bậc độ lớn.");
  SRC("research/exp_AI_forecast.md §2–3; experiments/ai_forecast/{feats,run}.py; results/bench/ai_forecast/{features_all,results}.json.");

  H2("Dự báo chỉ từ đặc trưng bộ rập (eval-200)");
  table("fc0", "Dự báo số bộ trên mỗi tấm chỉ từ bộ rập; huấn luyện trên dev-200, kiểm tra một lần trên eval-200 (CI 95% bootstrap 2000 lần).", [2000, 1900, 1500, 1700, 2254], [
    ["Mô hình", "MAE n/UB", "Đúng số bộ", "MAE bộ/tấm", "MAE % vải/bộ"],
    ["Hằng số 0.8438·UB", "0.0230 [0.0204, 0.0259]", "61.5% [54.5, 68.0]", "0.400 [0.33, 0.47]", "2.39% [1.94, 2.91]"],
    ["**Ridge α = 100**", "**0.0199 [0.0176, 0.0224]**", "**71.0% [64.5, 77.5]**", "**0.290 [0.225, 0.355]**", "**1.89% [1.44, 2.39]**"],
    ["GBT độ sâu 1", "0.0213 [0.0188, 0.0239]", "67.5% [60.5, 74.0]", "0.325 [0.26, 0.395]", "2.07% [1.62, 2.57]"],
    ["Ngây thơ n = UB", "0.158", "0%", "3.39", "15.8%"],
  ], { center: [1, 2, 3, 4], size: 17 });
  SRC("research/exp_AI_forecast.md §3; results/bench/ai_forecast/results.json.");
  P("{{ĐO}} Hiệu cặp Ridge − hằng số: MAE n/UB −0.0032 [−0.0047, −0.0016]; đúng số bộ +9.5 điểm [+3.5, +15.5]; MAE vải/bộ −0.50 điểm [−0.86, −0.15]: cải thiện có ý nghĩa thống kê. GBT − hằng số: đúng số bộ +6.0 điểm [−1.0, +13.0], CI chứa 0 nên chưa kết luận được. **Lưu ý trung thực:** baseline 0.84·UB đã rất mạnh vì n/UB nằm trong khoảng hẹp và phần lớn thông tin nằm ở UB (tính từ diện tích); AI chỉ thêm cải thiện khiêm tốn. Rập lồi hơn và ít đỉnh hơn đi cùng tỉ lệ dùng vải cao hơn (+0.05 area/hull ≈ +2 điểm n/UB đơn biến, ≈ +1 đa biến); đây là **tương quan, không phải nhân quả** {{GT}}. Về lập kế hoạch đơn hàng với Q = 1000 bộ, số tấm đúng ở 71% đơn (62% với hằng số; 78% với hai giai đoạn ở 2 s) và tổng sai số 1842 m vải (2154 m; 1326 m).");

  H2("Dự báo hai giai đoạn từ quỹ đạo anytime");
  P("**Phát biểu đúng của thí nghiệm:** “dừng sớm một lượt chạy 100 s tại t giây”, không phải chạy `kas --time t` (pha A kết thúc ở 0.8·T nên hai thứ khác nhau). Từ log của chính lượt 100 s: n_t = max(n dự phòng, n lớn nhất đã commit tại thời điểm ≤ t) với t ∈ {0.5, 1, 2, 5, 10}. Ridge dự báo phần dư (n/UB − n_t/UB) từ 21 đặc trưng cùng n_t/UB và thời điểm commit đầu; α chọn bằng CV trên dev.");
  table("fc2", "Dự báo hai giai đoạn trên eval-200 theo thời điểm dừng t (một lần kiểm tra; CI 95% cho Ridge hybrid).", [1500, 1700, 1700, 1500, 1500, 1454], [
    ["t (s)", "Dùng thẳng n_t: đúng / %vải", "Ridge hybrid: đúng số bộ [CI]", "MAE bộ/tấm", "MAE % vải/bộ", "Tổng sai số Q = 1000 (m)"],
    ["hằng số", "61.5% / 2.39%", "61.5%", "0.400", "2.39%", "2154"],
    ["0 (chỉ đặc trưng)", "–", "71.0%", "0.290", "1.89%", "1842"],
    ["0.5 và 1", "0% / 27.3%", "75.0% [68.5, 81.0]", "0.250", "1.59% [1.17, 2.04]", "1530"],
    ["**2**", "18.0% / 5.88%", "**78.0% [72.0, 83.5]**", "0.220", "**1.37% [0.98, 1.81]**", "**1326**"],
    ["5", "36.5% / 3.88%", "73.0% [66.5, 79.0]", "0.270", "1.73% [1.30, 2.20]", "1590"],
    ["10", "51.0% / 2.84%", "75.5% [69.0, 81.0]", "0.245", "1.41% [1.05, 1.81]", "1122"],
  ], { center: [0, 1, 2, 3, 4, 5], size: 17 });
  SRC("research/exp_AI_forecast.md §8; results/bench/ai_forecast/results_two_stage.json.");
  P("{{ĐO}} So với hằng số, hai giai đoạn tăng đúng số bộ +6 đến +20 điểm ở mọi t (ví dụ t = 2: [+9.5, +23.0]), có ý nghĩa thống kê. So với Ridge chỉ đặc trưng, chỉ t = 2 có CI không chứa 0 trên cả hai chỉ số (đúng +7 điểm [+0.5, +13]; %vải −0.52 điểm [−0.88, −0.17]). Độ chính xác **không đơn điệu theo t** (t = 5 kém hơn t = 2 và t = 10) và CI rộng, nên không kết luận “chạy lâu hơn thì dự báo tốt hơn”. Dùng thẳng n_t chỉ đúng 18% ở t = 2, nên mô hình thêm nhiều so với giá trị anytime thô. Dừng sớm ở 2 s tương ứng 2% ngân sách.");
  fig("fcvt", "fig_forecast_vs_time.png", 7600, "Sai số dự báo theo thời điểm dừng t (eval-200); đường tham chiếu là hằng số và Ridge chỉ đặc trưng.", "docs/proposal/fig_v2/fig_forecast_vs_time.png; results/bench/ai_forecast/fig_forecast_vs_time.png.");

  H2("Giao thức: từ eval-200 tới CV 400 bộ và đăng ký trước");
  P("Vì eval-200 đã được xem ở các mục trên nên **không còn là tập kiểm tra không thiên lệch**. Nhóm chuyển sang giao thức mới (v3) nhằm đẩy độ chính xác lên mà không gian lận:");
  table("proto_ai", "Các giao thức đánh giá AI và trạng thái.", [2000, 3600, 3754], [
    ["Giai đoạn", "Nội dung", "Trạng thái / bằng chứng"],
    ["(A) eval-200", "Huấn luyện trên dev-200; kiểm tra đúng một lần trên eval-200", "Đã xong; mục 5.2 và 5.3"],
    ["(B) CV 400 bộ", "Chọn và huấn luyện chỉ bằng CV lặp 5-fold × 4 (mỗi bộ rập là một nhóm) trên dev-200 + eval-200", "Đã xong; một số cấu hình thử trên cùng 400 mẫu nên có thiên lệch lạc quan nhỏ"],
    ["Đóng băng", "Mô hình đóng băng (t = 5 s: đặc trưng quỹ đạo + “gap”, trung bình kỳ vọng Δ của Ridge α = 30 và logistic đa lớp C = 0.3) trước khi đọc bất kỳ đầu ra nào của fresh150", "SHA256 v1: 7e2b230a…2a67e1; v2 (v1 + ngưỡng gating): e4491ef2…975a7b; `eval_fresh.py` từ chối chạy nếu tệp bị sửa"],
    ["(C) fresh150", "150 bộ chưa từng chạy; đánh giá đúng một lần", "Đăng ký 2026-12-16 17:35 (UTC+7) khi tệp summary của fresh150 chưa có ALLDONE; kết quả ở mục 4.12"],
  ], { size: 17 });
  SRC("research/exp_AI_forecast.md §10, §13b; results/bench/ai_forecast/frozen_model_v2.sha256 (e4491ef247f25f6a7440ea015acb293a004ddeb6e75fe91ad2632776ff975a7b).");
  P("Trong CV, nhóm đã thử các biến thể: đặc trưng quỹ đạo (n dự phòng/UB, n_t/UB, UB − n_t, số commit, thời điểm commit đầu/cuối, n tại các mốc 0.1…5 s, mức tăng từ commit đầu) cộng 21 đặc trưng rập, thêm đặc trưng “gap” (dự báo cuối từ riêng đặc trưng rập, tính out-of-fold, trừ n_t); mục tiêu Δ = n_cuối − n_t ∈ {0, …, 3} bằng Ridge, GBT hồi quy, logistic đa lớp, GBT phân loại và ensemble. Các biến thể cùng t chênh nhau ≲ 1 điểm, nhỏ hơn nhiễu CV (CI ±4 điểm ở n = 200; độ lệch chuẩn CV ≈ ±2 điểm ở n = 400), nên **không kiến trúc nào “thắng” thật sự**; nhóm chọn kiến trúc đơn giản, ổn định. Thêm đặc trưng rập thô vào bước cuối làm giảm CV (78.5%).");
  table("fc3", "Mô hình đóng băng (t = 5 s): kiểm định chéo 5-fold × 4 lần trên 400 bộ.", [3000, 1100, 1250, 1250, 1250, 1504], [
    ["Mô hình", "Đúng số bộ", "Trong ±1 bộ/tấm", "Sai vải ≤ 5%", "MAPE vải/bộ", "MAE bộ/tấm"],
    ["**Hai giai đoạn (đóng băng)**", "**79.1%**", "100%", "88.6%", "**1.31%**", "0.209"],
    ["Ridge chỉ đặc trưng rập", "69.4%", "99.7%", "82.4%", "1.88%", "0.309"],
    ["Hằng số 0.84·UB", "60.9%", "97.7%", "77.8%", "2.29%", "0.416"],
    ["Dùng thẳng n tại 5 s", "40.8%", "96.8%", "67.0%", "3.54%", "0.625"],
  ], { center: [1, 2, 3, 4, 5], size: 18 });
  SRC("research/exp_AI_forecast.md §10.2; results/bench/ai_forecast/cv_final.json, cv_two_stage_v3.json.");
  P("Vì n ≤ 40, một bộ chênh nhau luôn ≥ 2.5% vải nên chỉ số “sai vải ≤ 2%” trùng đúng số bộ và “±1” gần như luôn đúng (100%); chỉ số “≤ 5%” mới có tính phân biệt. **Kết luận về mục tiêu 80–90%:** CV khoảng 79.1%, **chưa đạt 80%** (nằm trong sai số CV) và chưa tới 90%. Chẩn đoán: (a) với t ≤ 5 s, việc kas tìm thêm 1 bộ trong 95 s còn lại gần như là sự kiện ngẫu nhiên khó đoán từ đặc trưng; (b) đường cong học đã phẳng; (c) nhiễu nhãn: trên mini_30, hai seed của cùng cấu hình cho n khác nhau ở 13% bộ rập, nên ngay cả dự báo hoàn hảo của “n của lượt seed 0” chỉ trùng tối đa ≈ 87% với lượt seed khác. Muốn vượt hẳn 80% cần thông tin thêm (t lớn hơn), không phải mô hình phức tạp hơn {{ĐO}}.");

  H2("Đường cong học");
  P("**Câu hỏi.** Tích lũy thêm đơn hàng đã gán nhãn cải thiện mô hình đến đâu? **Thiết lập.** CV 10-fold × 3 lần với fold test cố định, huấn luyện trên tập con ngẫu nhiên m bộ rập (m = 360 là toàn bộ train fold), CI bootstrap 95% theo bộ rập.");
  table("lc", "Đường cong học: đúng số bộ theo số bộ rập huấn luyện m (CV, 400 bộ).", [1100, 2800, 1500, 2800, 1154], [
    ["m", "Hai giai đoạn: đúng [CI 95%]", "MAPE vải", "Chỉ đặc trưng: đúng [CI 95%]", "MAPE vải"],
    ["25", "70.8% [67.4, 74.0]", "1.94%", "65.2% [61.1, 69.1]", "2.06%"],
    ["50", "74.7% [71.5, 77.9]", "1.67%", "66.1% [62.1, 69.9]", "2.06%"],
    ["100", "77.8% [74.1, 81.0]", "1.43%", "67.5% [63.2, 71.4]", "1.95%"],
    ["200", "78.7% [74.8, 82.3]", "1.37%", "68.1% [64.3, 72.1]", "1.93%"],
    ["300", "79.2% [75.3, 82.7]", "1.29%", "69.3% [65.0, 73.7]", "1.88%"],
    ["360", "78.8% [74.9, 82.3]", "1.33%", "69.2% [64.9, 73.4]", "1.90%"],
  ], { center: [0, 1, 2, 3, 4], size: 18 });
  SRC("research/exp_AI_forecast.md §11; results/bench/ai_forecast/learning_curve.json.");
  fig("lcurve", "fig_learning_curve.png", 7600, "Đường cong học của mô hình hai giai đoạn và mô hình chỉ đặc trưng (CV; vùng tô là CI 95% theo bộ rập).", "docs/proposal/fig_v2/fig_learning_curve.png; experiments/ai_forecast/learning_curve.py.");
  P("{{ĐO}} Hai giai đoạn tăng nhanh đến ≈ 100 bộ rồi gần phẳng (200 → 360: +0.1 điểm); mô hình chỉ đặc trưng tăng chậm hơn (+4 điểm từ 25 đến 360) nhưng không phẳng hẳn. {{GT}} **Ngoại suy từ 6 điểm, rất không chắc chắn:** fit sai số = a + b·m^(−c) cho sàn a ≈ 20% (đúng ≈ 79.6% tại 1000 và 79.8% tại 5000 bộ); fit luật lũy thừa thuần (không sàn) cho 82.3% (1000) và 85.6% (5000), là cận lạc quan trái với xu hướng phẳng. Kết luận có căn cứ: tích lũy thêm đơn cùng loại cải thiện mô hình không đáng kể sau ≈ 200 mẫu; vòng lặp sau vận hành hữu ích hơn ở việc **hiệu chuẩn lại khi phân phối đổi** hơn là nâng trần.");

  H2("Dự đoán có chọn lọc (gating) và mua vải an toàn (conformal)");
  P("**Dự phòng nhiều tầng cho dự báo.** Độ tin cậy = xác suất lớp lớn nhất (pmax) của logistic đa lớp trên Δ. Chấp nhận đơn nếu pmax ≥ ngưỡng, ngược lại gắn nhãn “chờ kết quả đầy đủ 100 s”. Ngưỡng chọn trên dự báo out-of-fold (5-fold × 5 lần lặp, 2000 dự báo gộp từ 400 bộ): ngưỡng cho độ chính xác đã chấp nhận ≥ mục tiêu với độ phủ (coverage) lớn nhất. Nhóm so 4 thước đo độ tin cậy (pmax, xác suất của lớp trùng dự báo điểm, độ đồng thuận Ridge–logistic, tổ hợp); pmax được giữ vì đơn giản và tương đương tốt nhất; độ đồng thuận riêng lẻ không dùng được (coverage < 1%).");
  table("gate", "Gating: ngưỡng đóng băng, độ phủ và độ chính xác trên đơn được chấp nhận (CV) và kiểm chứng chia đôi theo bộ rập.", [1300, 1300, 1400, 1700, 3654], [
    ["Mục tiêu", "Ngưỡng pmax", "Độ phủ CV", "Độ chính xác (CV)", "Kiểm chứng chia đôi (ngưỡng từ nửa A, đo ở nửa B; TB 20 lần)"],
    ["≥ 90%", "0.774", "58.4%", "90.1%", "phủ 58.6%, chính xác 89.2% (nhỏ nhất 83%)"],
    ["≥ 85%", "0.669", "75.7%", "85.0%", "phủ 74.7%, chính xác 85.9% (nhỏ nhất 81%)"],
  ], { center: [0, 1, 2, 3], size: 18 });
  SRC("research/exp_AI_forecast.md §13b; results/bench/ai_forecast/gating_cv.json.");
  P("{{ĐO}} Với ≈ 58% đơn (độ tin cậy cao) dự báo đúng chính xác số bộ/tấm ở ≈ 90% trường hợp; ≈ 42% còn lại chờ kết quả đầy đủ. **Ghi chú trung thực:** ngưỡng được tinh chỉnh để độ chính xác CV chạm đúng mục tiêu nên nằm sát mức đó; trên dữ liệu mới độ chính xác có thể dao động quanh 85%/90% (chia đôi cho thấy tối thiểu 81–83%); các dự báo OOF lặp trên cùng 400 bộ nên cỡ mẫu hiệu dụng là 400.");
  P("**Mua vải an toàn (conformal).** Dự báo liên tục n_c = n_t + Δ̂; mua theo n_safe = round(n_c + q), q ≤ 0 hiệu chuẩn trên dự báo out-of-fold (5 lần lặp): q lớn nhất sao cho tỉ lệ “thiếu” (n thật < n_safe) trên tập hiệu chuẩn ≤ α. q đóng băng: α = 5% → −0.175; α = 10% → −0.025. “Thiếu” = số tấm mua < số tấm cần với Q = 1000. CV lồng (q hiệu chuẩn lại trong từng fold train; 4 lần lặp):");
  table("conf", "Kế hoạch mua vải (Q = 1000 bộ): tỉ lệ thiếu và mua dư, CV lồng 400 bộ.", [3000, 1600, 1400, 1600, 1754], [
    ["Quy tắc", "Tỉ lệ thiếu vải", "Mua dư (over-buy)", "Kế hoạch tấm đúng", "Sai số ròng (m / 200 đơn)"],
    ["Điểm (làm tròn)", "10.6%", "+0.10%", "79.2%", "+31"],
    ["Conformal α = 10%", "9.6%", "+0.24%", "79.2%", "+76"],
    ["**Conformal α = 5%**", "**5.3%**", "**+1.06%**", "76.4%", "+333"],
    ["Ngây thơ “n_dự báo − 1”", "0%", "+8.9%", "11.1%", "+2814"],
  ], { center: [1, 2, 3, 4], size: 18 });
  SRC("research/exp_AI_forecast.md §12; results/bench/ai_forecast/cv_final.json.");
  P("{{ĐO}} Conformal α = 5% đạt thiếu 5.3% (gần mục tiêu 5%; CV 94.7% đơn không thiếu) với mua dư chỉ +1.06%, so với +8.9% của quy tắc “n − 1” (thiếu 0%): nới 5% rủi ro thiếu giảm ≈ 8 điểm % vải mua dư. Hiệu chuẩn trên n nguyên nên đạt xấp xỉ, không chính xác α. Dự báo **không thay** marker thật khi chốt lệnh cắt.");

  H2("Trần oracle phía bộ tối ưu (bandit)");
  P("Một contextual bandit chọn cấu hình hoặc seed cho kas bị chặn trên bởi oracle (biết trước kết quả). Số đo sẵn có: trên dev-200, hai cấu hình (M9, cơ sở), cùng seed 0: oracle max(M9, cơ sở) − M9 = **+0.217 điểm n/UB** [+0.075, +0.411]; M9 − cơ sở = +0.020 điểm [−0.20, +0.24] (không khác biệt); chỉ 10% bộ rập hai cấu hình khác nhau (M9 tốt hơn 6%, cơ sở 4%). Trên mini_30 (hai seed, tập chọn riêng nên không đại diện): nhiễu seed |s0 − s1| trung bình 0.55 điểm (M9) và 0.68 điểm (cơ sở); chọn tốt nhất trong 2 seed (M9) = **+0.38 điểm** [0.0, 0.88] (≈ +0.10 bộ/tấm); oracle best-of-4 (2 cấu hình × 2 seed) +0.46 điểm [0.08, 0.99]. Nhiễu seed (≈ 0.5 điểm) cùng cỡ chênh lệch giữa cấu hình nên khó học bộ chọn từ đặc trưng. Một bandit thực tế chỉ thu được một phần nhỏ của +0.22 điểm {{ĐO}} (cận trên), còn lợi ích của chạy thêm seed là ≈ +0.4 điểm với gấp đôi tính toán.");
  SRC("research/exp_AI_forecast.md §13; results/bench/ai_forecast/oracle.json.");

  H2("C1: học máy chọn cấu hình theo instance (kết quả âm)");
  P("**Câu hỏi.** Một mô hình học máy có chọn được cấu hình (M9 hay cơ sở) theo đặc trưng đầu vào, thu hồi phần oracle? **Thiết lập.** 200 set dev-200, seed 0, nhãn = cấu hình có n cao hơn; **180/200 hòa không dùng để huấn luyện** (chỉ 20 nhãn: M9 thắng 12, cơ sở 8). Đặc trưng chỉ từ đầu vào (UB, Q mảnh/bộ, số loại, kit_frac, maxdim_rel, concav, big_share, Q/UB, …). Ba mô hình tự cài bằng numpy (sklearn không có trong môi trường): logistic L2, cây độ sâu 2, boosting 30 gốc quyết định; CV 5-fold phân tầng lặp 10 lần; kiểm định hoán vị 100 lần.");
  table("c1", "C1: chọn cấu hình bằng ML trên dev-200 (cơ sở “luôn M9” = 0.8438; oracle = 0.8460).", [2000, 2000, 2400, 1300, 1654], [
    ["Mô hình", "n/UB thực hiện", "Lợi so với luôn-M9, CI 95%", "Chính xác (20 nhãn)", "p hoán vị"],
    ["logistic", "0.8444 ± 0.0006", "[−0.0015, +0.0016]", "0.45", "0.17"],
    ["cây độ sâu 2", "0.8450 ± 0.0005", "[+0.0001, +0.0033]", "0.80", "0.04"],
    ["boosting gốc quyết định", "0.8447 ± 0.0003", "[−0.00002, +0.0034]", "0.75", "0.11"],
  ], { center: [1, 2, 3, 4], size: 18 });
  SRC("research/exp_C1_ai_select.md; results/bench/ai_select/result.json; experiments/ai_select/{select,extra}.py.");
  P("{{ÂM}} Trần (oracle) chỉ cao hơn luôn-M9 +0.0022; cây thu hồi tối đa ≈ 0.0012 (≈ 55% khoảng cách tới oracle) nhưng p = 0.04 không sống sót hiệu chỉnh đa so sánh (Bonferroni ≈ 0.12) và logistic không hơn ngẫu nhiên. Cây chọn nhánh gốc Q ≤ 29 (M9 thắng 12/15) so với Q > 29 (cơ sở thắng 5/5), hợp lý về cơ học nhưng chỉ là giả thuyết với 5 instance. Nhãn chủ yếu là **nhiễu seed**: xác suất hai seed cho n khác nhau là 13.3% (M9), 16.7% (cơ sở), 16.7% giữa hai cấu hình; để gán nhãn đủ sạch cần ≥ 5 seed mỗi cấu hình trên 200 instance (≈ 50 giờ CPU đơn luồng). Kết luận: chọn cấu hình bằng ML **không khai thác được** ở thang dữ liệu hiện có; nhóm không dùng.");

  H2("Vì sao không học sâu hay học tăng cường");
  P("Giải pháp thuộc nhánh AI cổ điển về tìm kiếm và tối ưu: nesting là tìm kiếm cục bộ trên không gian bố trí, hàm mục tiêu là mức chồng lấn {cite:russell2021aima}. Theo tìm kiếm tài liệu của nhóm (không phải khảo sát có hệ thống; “chưa có công bố” nghĩa là nhóm chưa tìm thấy), chưa có công bố cho thấy học sâu hay RL ngang metaheuristic hàng đầu ở quy mô vài trăm mảnh ({tab:aipos}). Số liệu các công trình dưới đây theo công bố của tác giả, trên dữ liệu và quy mô của họ; nhóm không chạy lại vì khác bài toán.");
  table("aipos", "Hướng AI/học máy so với heuristic cho bài toán này (≈ 480 mảnh, 120 s, khe 1 mm).", [1500, 1900, 1550, 2500, 1904], [
    ["Hướng", "Công trình", "Quy mô đã thử", "Kết quả so với heuristic hàng đầu", "Ý nghĩa cho bài này"],
    ["RL + Transformer", "Lehuger, Henon-Just 2026 {cite:lehuger2026}", "4 và 8 mảnh", "4 mảnh: 81.18 so với sparrow 81.07 (ngang); 8 mảnh: 81.79 so với 85.19 (thua 3.4 điểm)", "Chưa áp dụng được cho ≈ 480 mảnh"],
    ["DRL dựa trên ảnh", "Abdou và cộng sự 2025 {cite:abdou2025}", "Kim loại tấm", "Hơn phần mềm nesting mã nguồn mở; không so với sparrow", "Không đủ bằng chứng"],
    ["RL chọn vùng lân cận cho LNS", "GeoNest {cite:du2026geonest}", "Knapsack trong thùng tròn", "Mô hình lai, +0.6–1.0% mật độ", "AI điều phối bộ giải hình học (như KAS)"],
    ["Chọn thuật toán bằng ML", "Alissa và cộng sự 2023 {cite:alissa2023}", "Bin packing 1D", "Trong 5% oracle ở 80.88–97.63% instance", "Chưa có cho nesting tự do"],
    ["LLM tiến hóa heuristic", "FunSearch {cite:romera2023funsearch}, EoH {cite:liu2024eoh}", "Bin packing 1D", "Tốt hơn heuristic cổ điển (bài toán khác)", "Hướng khám phá"],
    ["**Nhóm: chọn cấu hình bằng ML (C1)**", "theo instance", "dev-200 (đo)", "Trần +0.0022; 0.8450 so với 0.8438, không có ý nghĩa", "Không khai thác được"],
    ["**Nhóm: dự báo vải**", "Ridge, 21 đặc trưng", "dev-200 → eval-200 (đo)", "1.89% so với 2.39% vải/bộ; nhỏ, có ý nghĩa", "Hữu ích cho báo giá nhanh"],
    ["**KAS (heuristic + DP)**", "Nhóm", "dev-200; mini_30 cùng điều kiện (đo)", "0.844; hơn sparrow +5.3…+9.8 điểm", "Hướng được chọn"],
  ], { size: 16 });
  SRC("research/12_ai_positioning.md; research/references_c.bib; docs/proposal/btc_build/content_b.js (bảng ai). Nội dung các bài chưa đọc toàn văn (ReEvo, chi tiết bảng GeoNest/Abdou) không được trích số liệu.");
  P("**Ba lý do kỹ thuật** (đã nêu ở B2.6 của thuyết minh và được báo cáo này kiểm bằng số đo): (1) **Ràng buộc cứng.** Khe 1 mm và không chồng lấn: sai một cặp mảnh thì n = 0; cần bộ giải hình học chính xác, mô hình học chỉ cho xấp xỉ. (2) **Thiếu dữ liệu nghiệm tối ưu để học.** Mỗi đề là một bộ mảnh mới, và chính sparrow chạy 20 phút còn chưa cho nghiệm tối ưu (mục 4.4). (3) **Quy mô và thời gian.** ≈ 480 mảnh trong 120 s, vượt xa quy mô các mô hình học đã công bố (4–8 mảnh). Lập luận này không phủ nhận lai học–heuristic ở quy mô khác: GeoNest cho thấy AI điều phối bộ giải hình học là hướng hợp lý, và đó cũng là cách KAS dùng sparrow.");

  // ------------------------------------------------------------------ 6
  H1("Kết quả âm tính và bài học");
  P("Kết quả âm tính là bằng chứng cho các lựa chọn thiết kế, không phải thất bại cần giấu. {tab:neg} liệt kê mọi hướng đã thử và loại bỏ, kèm số đo và lý do.");
  table("neg", "Các hướng đã thử và loại bỏ.", [900, 2150, 2900, 2200, 1204], [
    ["Mã", "Giả thuyết", "Số đo", "Vì sao không hiệu quả", "Nguồn"],
    ["H1", "Khởi tạo nóng (n+1 bộ) rồi nén lại để vượt module tiling", "0.7970 so với 0.7944; +1 bộ ở 1–2 instance", "Bộ thêm vào không hòa nhập cấu trúc tuần hoàn; kẹt cực trị cục bộ “cặp chồng lấn cuối”", "exp_H1"],
    ["H2", "Mảnh lớn trước, mảnh nhỏ lấp lỗ", "0.7927; 1/3/26 so với B", "Module tiling đã ngầm “lớn trước”; pha thuần túy chỉ nhét được 55–90% mảnh nhỏ (≈ 20% diện tích)", "exp_H2"],
    ["H3b", "Layout H3a n bộ + 1 khối, co về 6000 mm rồi nén nóng để lấy n+1", "0/23 instance tăng n", "n+1 bộ cần mật độ cao hơn 2–3% mà sparrow không đạt trong ≈ 65 s; layout chồng lấn không tách được", "exp_H3"],
    ["H3 p4", "Khối lớn hơn (k ≤ 6)", "0.8364 so với 0.8380 (k ≤ 4)", "Khối lớn hơn không hẹp hơn trên mỗi bộ", "exp_H3"],
    ["H3d", "Khối ăn khớp ở ranh giới", "0/6 instance +1 bộ; b = −4.7 mm; gain/ranh giới 3.5–12.7 mm", "Premise “ranh giới tốn 50–190 mm” sai với sparrow 20 s: giới hạn là chất lượng tìm kiếm khối", "exp_H3d"],
    ["LNS, GHFI", "Nén cục bộ cửa sổ gần khe; dời mảnh nhỏ vào lỗ", "LNS 35 s: 0/8; 300 s: 1/8 (set_000412); GHFI 0/30; tái giải khối: 13/13 cửa sổ tệ hơn 70–125 mm", "Khối mới có biên phẳng, mất ăn khớp 100–190 mm với hàng xóm", "exp_LNS"],
    ["Lấp lỗ, ghép cặp", "Lấp lỗ rồi nén lại; ghép cặp bằng trượt thẳng", "Cận trên ≤ +0.5 n/UB (ước lượng); diện tích/bao lồi 0.886 so với 0.879", "Chỉ bác bỏ dạng đơn giản, không bác bỏ mọi dạng phân cụm", "exp_Q4 / 10"],
    ["P1", "Khối tuần hoàn (biên chu kỳ)", "Chu kỳ/chiều rộng khối trung vị 1.0009 (0.998–1.004), ngưỡng go ≤ 0.985; 1/8 instance +1 bộ (set_000070)", "Khối đã kẹt; sparrow không hấp thụ nổi chồng lấn 0.15% trong 8 s", "exp_P1; log 14/12"],
    ["S", "Đua seed ngắn rồi tiếp tục seed tốt (successive halving)", "Spearman (độ rộng ở t0 với ở 80 s): 0.08–0.36 ở 10–15 s, 0.46–0.73 ở 20–30 s; lợi cùng compute ≤ 0.2% độ rộng (ngưỡng 0.3%)", "Tương quan yếu ở t < 20 s; thêm seed đầy đủ có lợi (best-of-8: 0.9–1.25%)", "exp_S_race"],
    ["M9", "Khối 3–4 bộ + pha B cải thiện n/UB", "dev-200: 12/180/8; +0.0002 [−0.0021, +0.0024]; p = 0.50", "Khối k3/k4 chiếm chỗ seed thứ hai của k1/k2", "exp_dev200"],
    ["C2", "Nén có mục tiêu cho instance gần n+1", "63 instance thiếu 30–120 mm: Σn 1289 so với 1288 (1/62/0; +0.0004 [0, +0.0012]); kích hoạt 49/63, chuyển 1 (set_000871); đối chứng 20: 2/16/2; 0 không hợp lệ (3 checker)", "Khối chủ đạo gần như không hẹp thêm 0.5–2% trong ngân sách; trần là chất lượng nén khối", "log 13:10 16/12; results/bench/c2"],
    ["C1", "ML chọn cấu hình theo instance", "Trần +0.0022; 0.8450 so với 0.8438; p = 0.04 thô, ≈ 0.12 sau Bonferroni", "Nhãn là nhiễu seed; 20 nhãn", "exp_C1"],
    ["Rot", "Tập góc rời rạc 4/8/16 thắng liên tục", "238 / 233 / 232 / 231 / 230; 0 instance hơn", "Mất 2–3% bộ; chi phí hình học vốn có", "exp_rotation"],
  ], { size: 15 });
  SRC("research/exp_*.md; logs/experiment_log.md; results/bench/{c2,periodic,race,ai_select,rot}/; docs/proposal/computed_v2.json (P1: 1.0009, 0.9981–1.0036). Tệp exp_P1_periodic.md ghi “kill test chưa chạy” (cũ hơn nhật ký 14/12 và computed_v2.json); số P1 trong bảng lấy từ computed_v2.json/nhật ký.");
  H2("Bài học rút ra");
  B("**Nút thắt là chất lượng (chiều rộng) khối lặp.** 12.0 trong 17.6 điểm mật độ mất nằm bên trong khối; mọi cách thu hồi bằng cấu trúc (H3d, P1, lấp lỗ, ghép cặp, C2) âm tính. Đòn bẩy còn lại là tính toán: khối hẹp hơn ≈ 0.46% mỗi lần nhân đôi thời gian (T20 → T80 giảm 0.92% độ rộng) và best-of-n seed.");
  B("**Nhiễu seed lớn bằng hiệu ứng ta tìm.** Hai seed của cùng cấu hình lệch ±1 bộ ở 13–17% instance; chênh lệch dưới ≈ 0.3 điểm trên 200 instance là nhiễu. Hệ quả: mọi kết luận quan trọng cần dev-200, không dừng ở mini_30.");
  B("**“Winner’s curse”.** Thư viện khối chọn sau khi xem bảng offline (+4 bộ) chỉ tái hiện +0.0002 trên dev-200. Nhóm vì thế công bố 0.844 thay vì 0.852.");
  B("**Kiểm tra độc lập cứu được nghiệm.** Checker demo báo sai làm A 30/30, C 22/30 nghiệm bị loại dù hợp lệ về hình học; lớp an toàn đưa về 0 mà không đổi n.");
  B("**Quy trình đo và đăng ký trước.** Sự cố máy ngủ cho thấy thời gian đo ngoài và đồng hồ bộ giải khác nhau; nhóm sửa quy trình thay vì sửa số. Mô hình AI được đóng băng và quy tắc báo cáo ghi sẵn trước khi fresh150 xong, để kết quả xấu cũng được báo cáo.");
};
