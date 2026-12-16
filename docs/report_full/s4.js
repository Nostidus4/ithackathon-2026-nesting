// Sections 7-10
module.exports = function (c) {
  const { P, B, NUM, H1, H2, H3, table, box, fig, SRC, gap } = c;
  // ------------------------------------------------------------------ 7
  H1("Giá trị kinh doanh và chi phí vận hành");
  P("{{GĐ}} **Mọi đơn giá, sản lượng vải, giá máy, công suất và nhân công trong mục này là giả định minh họa của nhóm, không phải thống kê ngành.** Các số đo (tỉ lệ tiết kiệm s, thông lượng, n/UB) lấy từ mục 4–5; xưởng thay V, P, nhân sự của mình vào công thức. Mức tiết kiệm đo so với cài đặt truyền thống do nhóm tự viết, chưa so với phần mềm CAD thương mại.");
  H2("Thông lượng và đánh đổi chất lượng–thời gian");
  P("KAS chạy tuần tự một marker tại một thời điểm với 8 luồng trên máy 8 nhân; thời gian thực không vượt ngân sách đáng kể (tối đa 97.1 s khi đặt 100 s). Chạy song song nhiều marker trên cùng máy chia sẻ cùng các nhân nên thông lượng không tăng tuyến tính; muốn tăng cần thêm máy.");
  table("thr", "Thông lượng theo ngân sách mỗi marker (một máy 8 nhân, chạy tuần tự) và chất lượng tương ứng trên mini_30.", [1500, 1400, 1700, 1700, 1500, 1554], [
    ["Ngân sách", "Marker/giờ", "Marker/ngày (8 giờ)", "Marker/ngày (24 giờ)", "n/UB (mini_30)", "Mất so với 100 s"],
    ["10 s", "360", "2880", "8640", "0.8361", "−1.5% bộ/tấm"],
    ["30 s", "120", "960", "2880", "0.8434", "−0.7%"],
    ["60 s", "60", "480", "1440", "0.8490", "0"],
    ["100 s", "36", "288", "864", "0.8490", "tham chiếu"],
  ], { center: [0, 1, 2, 3, 4, 5], size: 18 });
  SRC("docs/business/KAS-AI_chi_phi_van_hanh.pdf mục 1; docs/business/summary_for_proposal.md; n/UB: mục 4.4. Trên eval-200 ở 100 s: 0.8422.");
  P("Đường cong chất lượng gần như phẳng sau 60 s. Xưởng cần phản hồi tức thời (báo giá, thử nhiều phương án) có thể dùng 10 s với chi phí khoảng 1.5% bộ/tấm so với mức tốt nhất đo được; marker chốt lệnh cắt nên chạy 60–100 s. Số marker thực tế của xưởng chưa được khảo sát.");

  H2("Mô hình chi phí vận hành");
  table("cost", "Chi phí vận hành mỗi tháng (một máy, giả định minh họa).", [2200, 3500, 3654], [
    ["Hạng mục", "Giá trị dùng", "Cơ sở"],
    ["Phần cứng", "25 triệu đồng, khấu hao 48 tháng = 520 833 đồng/tháng", "{{GĐ}} PC/laptop 8 nhân tầm trung"],
    ["Điện", "30–65 W; 1 987 đồng/kWh (sản xuất < 6 kV, giờ bình thường; chưa VAT); chạy 24/7: 42 919–147 514 đồng/tháng", "Công suất {{GĐ}}; biểu giá theo Quyết định 1279/QĐ-BCT (hiệu lực 10/5/2025), có thể đã đổi"],
    ["Phần mềm", "0 đồng phí bản quyền", "sparrow (MIT), jagua-rs (MPL-2.0)"],
    ["Nhân sự vận hành", "10 giờ/tháng × 60 000 đồng/giờ = 600 000 đồng", "{{GĐ}} nạp dữ liệu, kiểm tra kết quả; chưa trừ thời gian tiết kiệm của planner"],
    ["Triển khai ban đầu", "30 triệu đồng quy đổi 24 tháng = 1 250 000 đồng/tháng", "{{GĐ}} tích hợp, đào tạo, pilot"],
    ["**Tổng vận hành/tháng**", "**≈ 2 518 000 đồng**", "520 833 + 147 514 + 600 000 + 1 250 000"],
    ["Đầu tư ban đầu (tiền mặt)", "55 triệu đồng", "25 triệu phần cứng + 30 triệu triển khai"],
  ], { size: 17 });
  SRC("docs/business/KAS-AI_chi_phi_van_hanh.pdf mục 2 (script experiments/business/cost_model.py); nguồn ngoài [S1]–[S3] trong tài liệu đó (Bộ Công Thương, luatvietnam.vn, Azure Retail Prices API, truy cập 16/12/2026).");
  P("Chi phí tính riêng máy và điện, chạy 24/7 đầy tải: (520 833 + 147 514) / (30 × 24 × 36) ≈ 26 đồng/marker ở 100 s (≈ 2.6 đồng ở 10 s). **Phương án đám mây (tùy chọn):** máy ảo Azure Standard_F8s_v2 (8 vCPU, Linux, Southeast Asia) giá niêm yết 0.392 USD/giờ (Azure Retail Prices API, 16/12/2026): 24/7 ≈ 282 USD/tháng (≈ 7.3 triệu đồng với tỉ giá giả định 26 000 đồng/USD); chỉ bật khi cần 176 giờ/tháng ≈ 69 USD. Hiệu năng của máy ảo này **chưa được đo** với KAS nên thông lượng ở bảng trên không áp dụng trực tiếp.");

  H2("Mô hình tiết kiệm, hoàn vốn và điểm hòa vốn");
  P("Công thức: tiết kiệm/tháng = V × s × P (V mét vải/tháng, P đồng/mét là {{GĐ}}; s đo được). Ngầm định rằng s trên mỗi bộ áp dụng cho toàn bộ lượng vải đi qua marker và chuyển hết thành vải mua ít đi; giả định này lạc quan nên có kịch bản stress. Giá trị s dùng: 2.9% (canh sợi, so với sparrow cùng 100 s); 4.7% (kas 10 s so với truyền thống, cận dưới); 5.5% (kas 100 s so với sparrow cùng 100 s, cận bảo thủ); 6.3–7.7% (kas 100 s so với truyền thống; 7.7% cũng là cận trên so với sparrow). Tất cả đo trên mini_30, một seed {{ĐO}}.");
  table("roi", "Kịch bản tiết kiệm và hoàn vốn (đầu tư ban đầu giả định 55 triệu đồng; chi phí vận hành 2.518 triệu đồng/tháng).", [3900, 1500, 1500, 1500, 954], [
    ["Kịch bản (V, P, s)", "Tiết kiệm/tháng", "ROI/tháng", "Hoàn vốn", "Nhãn"],
    ["Thận trọng: 50 000 m, 30 000 đồng/m, 2.9%", "43.5 triệu", "16×", "≈ 39 ngày", "{{GĐ}}"],
    ["Trung bình: 100 000 m, 30 000 đồng/m, 2.9%", "87.0 triệu", "34×", "≈ 19 ngày", "{{GĐ}}"],
    ["Cơ sở: 50 000 m, 40 000 đồng/m, 5.5%", "110 triệu", "43×", "≈ 15 ngày", "{{GĐ}}"],
    ["Cơ sở: 100 000 m, 40 000 đồng/m, 5.5%", "220 triệu", "86×", "≈ 8 ngày", "{{GĐ}}"],
    ["Lớn: 500 000 m, 40 000 đồng/m, 5.5%", "1 100 triệu", "436×", "≈ 1.5 ngày", "{{GĐ}}"],
    ["Stress: cơ sở 100 000 m chỉ hiện thực hóa 20%", "44 triệu", "16×", "≈ 38 ngày", "{{GĐ}}"],
    ["Stress nặng: thận trọng chỉ hiện thực hóa 20%", "8.7 triệu", "2.5×", "≈ 7 tháng", "{{GĐ}}"],
  ], { center: [1, 2, 3, 4], size: 17 });
  SRC("docs/business/KAS-AI_chi_phi_van_hanh.pdf mục 3–4; docs/business/summary_for_proposal.md.");
  P("**Điểm hòa vốn** V* = chi phí vận hành / (s × P): từ ≈ 545 m/tháng (s = 7.7%, P = 60 000) đến ≈ 2 895 m/tháng (s = 2.9%, P = 30 000); tức xưởng cắt từ khoảng 550–2 900 m vải/tháng là tiết kiệm đã bù chi phí vận hành, ở các giả định trên. ROI rất lớn vì chi phí vận hành nhỏ so với giá trị vải; con số chỉ đáng tin nếu s thực sự đạt được ở xưởng. Ví dụ ở P = 40 000 đồng/m và V = 100 000 m: s = 2.9% → 116, 4.7% → 188, 5.5% → 220, 6.3% → 252, 7.7% → 308 triệu đồng/tháng.");
  box("Cảnh báo bắt buộc khi trích dẫn các con số trên", [
    "(1) “Truyền thống” là cài đặt do nhóm tự viết, không phải CAD thương mại; tiết kiệm so với CAD thương mại có thể thấp hơn. (2) Mẫu đo nhỏ: 30 bộ rập, một seed, một máy; nhiễu giữa các seed ≈ 0.5 điểm n/UB. (3) Ràng buộc canh sợi đã đo, nhưng trộn cỡ, vải họa tiết/sọc và quy tắc nội bộ của xưởng (lề, hướng vải) chưa được kiểm tra. (4) Tiết kiệm mỗi bộ nhân với toàn bộ lượng vải là lạc quan: một phần vải hao nằm ngoài layout (đầu cây, đầu bàn, chênh lệch chiều dài tấm 6 m và marker thật). (5) Phần mềm mã nguồn mở, không có SLA; cần người phụ trách vận hành và quy trình xuất DXF vào máy cắt.",
  ], "FFF2CC");

  H2("Thiết kế pilot 2–4 tuần");
  P("{{TK}} Mục tiêu: kiểm chứng s và các giả định vận hành trên dữ liệu thật trước khi cam kết. Lấy 30–100 mã hàng thực của xưởng; mỗi mã chạy song song hai đường (quy trình hiện tại của planner và KAS), cùng tập rập, cùng vải, cùng ràng buộc. Planner chốt marker như thường lệ; KAS chạy bóng (shadow mode) tuần 1–2, rồi dùng thật một phần đơn ở tuần 3–4.");
  table("kpi", "KPI của pilot (ngưỡng đề xuất, cần xưởng đồng ý).", [1900, 3700, 3754], [
    ["KPI", "Cách đo", "Ngưỡng thành công đề xuất"],
    ["Vải/bộ", "Chiều dài marker / số bộ, so cặp từng mã", "Giảm có ý nghĩa so với quy trình hiện tại; mục tiêu đo là s ≈ 2.9–5.5%"],
    ["Tỉ lệ thiếu vải", "Số đơn phải bù vải / tổng đơn khi dùng dự báo", "≤ 5% với quy tắc conformal; không cao hơn hiện trạng"],
    ["Sai số dự báo", "|vải dự báo − vải marker thật| / thật", "≤ 2% trung bình"],
    ["Thời gian planner", "Phút/marker, phút lập kế hoạch/đơn", "Giảm; ghi lại thời gian chuẩn bị dữ liệu"],
    ["Tính hợp lệ", "Marker xuất DXF cắt được, không chồng lấn, đúng canh sợi", "100% marker hợp lệ"],
  ], { size: 17 });
  SRC("docs/business/KAS-AI_chi_phi_van_hanh.pdf mục 6. Sau pilot, thay s, V, P và thời gian nhân sự bằng số đo thật.");

  // ------------------------------------------------------------------ 8
  H1("Vòng lặp AI sau vận hành (AI-loop)");
  P("{{TK}} **Đây là thiết kế và hướng phát triển, chưa triển khai.** Sau khi hệ thống chạy ở xưởng, mỗi đơn hàng sinh dữ liệu thật: số bộ thật, vải dùng thật, thiếu/thừa vải, thời gian. {fig:loop} mô tả cách dữ liệu này quay lại cải thiện hệ thống; mọi ước lượng dưới đây lấy từ các số đo hiện có của nhóm (mục 5).");
  fig("loop", "fig_ai_loop.png", 7400, "Vòng lặp AI sau vận hành (thiết kế, chưa triển khai): kết quả thật của mỗi đơn đi vào kho dữ liệu của xưởng và nuôi ba thành phần học; mọi nghiệm vẫn qua validator chính xác.", "docs/proposal/fig_v2/fig_ai_loop.png (docs/proposal/btc_build/make_loop_fig.py).");
  table("loop", "Ba thành phần của AI-loop: thiết kế và trần đã đo.", [1900, 3500, 3954], [
    ["Thành phần", "Thiết kế {{TK}}", "Trần / bằng chứng đã đo {{ĐO}}"],
    ["(a) Huấn luyện lại bộ dự báo", "Học có giám sát (hồi quy hoặc phân loại có thứ tự); đơn thiếu vải trọng số cao hơn; mua vải bằng dự đoán phù hợp (conformal) với tỉ lệ thiếu đặt trước", "Đường cong học: 70.8% (25 bộ) → 77.8% (100) → 78.7% (200) → 78.8% (360); phẳng sau ≈ 200; ngoại suy rất không chắc (≈ 79.6% ở 1000; cận lạc quan 82.3%)"],
    ["(b) Chọn cấu hình/seed cho KAS bằng contextual bandit", "Mỗi đơn là quyết định một bước, phần thưởng tức thì (bộ/tấm); Thompson sampling hoặc LinUCB; RL đầy đủ chưa cần", "Oracle giữa hai cấu hình +0.217 điểm [+0.075, +0.411] trên dev-200; C1 cho thấy nhãn là nhiễu seed"],
    ["(c) Gợi ý thiết kế rập", "Dùng quan hệ độ lồi/số đỉnh với hiệu suất", "Chỉ là tương quan (+0.05 area/hull ≈ +1–2 điểm); cần thí nghiệm có kiểm soát trước khi khuyến nghị"],
  ], { size: 17 });
  SRC("research/exp_AI_forecast.md §11, §13; research/exp_C1_ai_select.md; docs/proposal/btc_build/content_b.js (B2.9).");
  P("**Có thể lên bao nhiêu?** Theo số đo, tối ưu cải thiện chủ yếu nhờ tính toán chứ không nhờ vòng lặp: chọn tốt nhất trong 2 seed cho +0.38 điểm n/UB [0.0, 0.88] trên mini_30 (gấp đôi tính toán); best-of-8 làm khối hẹp hơn 0.9–1.25%, tương đương ≈ +1 điểm n/UB (1% khối hẹp hơn ≈ +0.87 điểm). Vì vậy vòng lặp chủ yếu cải thiện dự báo và mua vải, và có giá trị lớn nhất ở **hiệu chuẩn lại khi phân phối đơn hàng đổi** (loại vải, mẫu rập mới). **Quyền riêng tư:** dữ liệu xưởng ở lại tại chỗ; chỉ đặc trưng tổng hợp được dùng để huấn luyện. Mọi nghiệm vẫn qua validator chính xác nên vòng lặp học không thể làm giảm tính hợp lệ.");

  // ------------------------------------------------------------------ 9
  H1("Giới hạn, mối đe dọa đến tính hợp lệ và hướng phát triển");
  H2("Điểm mạnh và giới hạn nhìn nhanh");
  table("sl", "Điểm mạnh và giới hạn của KAS-AI; mỗi ô kèm số đo.", [4677, 4677], [
    ["Điểm mạnh", "Giới hạn / điều kiện áp dụng"],
    ["Cùng máy, 8 luồng, cùng thời gian, kas hơn sparrow +5.3…+9.8 điểm, 0 thua trên mini_30; 87/25/1 trên 113 instance (mục 4.4–4.5).", "Một seed; giao thức tìm n của sparrow do nhóm thiết kế; sparrow chưa chạy trên eval-200."],
    ["Chỉ 10 s, kas dùng ít hơn 4.7–8.0% vải/bộ so với truyền thống chạy 120 s (mục 4.6).", "Truyền thống là bản tự cài, không phải CAD thương mại, và chạy ở phiên khác."],
    ["0 nghiệm không hợp lệ ở mọi lượt kas báo cáo; có nghiệm hợp lệ sau < 1 s; wall ≤ 97.5 s; RAM ≈ 108 MB (mục 4.13).", "Phụ thuộc máy: đo trên 8 lõi; chất lượng theo số lõi chưa đo; cấu hình máy chấm chưa biết."],
    ["Tròn 20/20, robustness 18/18 hợp lệ (mục 4.9).", "Chỉ bộ tổng hợp; không có tròn thật; m = 48 chưa tinh chỉnh."],
    ["Canh sợi {0°, 180°}: vẫn hơn sparrow (13/16/1, −2.9% vải) và hơn truyền thống 7.9–8.7% (mục 4.10).", "Mất 3.0% bộ; lợi thế thu hẹp; trộn cỡ và lỗi vải chưa thử."],
    ["Lợi thế tăng theo quy mô: UB ≥ 30 hơn sparrow +2.36 bộ/instance (11/0/0).", "Đơn nhỏ (UB < 15) chỉ +0.71 bộ, nhiều hòa; UB nhỏ bị lượng tử hóa (n kẹt ≈ 0.8·UB)."],
    ["Dự báo vải/bộ ≈ 1 ms, sai số 1.89%; 1.31% sau 5 s (mục 5).", "Lợi thế nhỏ so với 0.84·UB; trần nhãn ≈ 85–87%; fresh150 chưa có (mục 4.12)."],
    ["DP ghép tối ưu chính xác trong mô hình (mục 3.3); đóng góp cấu trúc đo trực tiếp bằng A0.", "Trần do lõi nén: 12.0/17.6 điểm mất nằm trong khối; 0.90 không đạt."],
  ], { size: 17, });
  SRC("Tổng hợp từ các mục 3–5; research/13_proposal_audit.md (kiểm lại số liệu).");
  H2("Mối đe dọa đến tính hợp lệ (threats to validity)");
  table("threat", "Mối đe dọa đến tính hợp lệ và cách nhóm xử lý.", [1800, 3900, 3654], [
    ["Loại", "Mối đe dọa", "Biện pháp / trạng thái"],
    ["Nội tại", "Một seed cho mọi kết quả tối ưu; nhiễu seed ≈ 0.5 điểm trên mini_30", "Kết luận quan trọng dùng dev-200/eval-200 (n = 200 chỉ phát hiện ≳ 0.3 điểm); không tuyên bố chênh nhỏ hơn"],
    ["Nội tại", "mini_30 ⊂ dev-200: hai tập không độc lập; kas được tinh chỉnh trên dev", "eval-200 khoá trước; mức tuyệt đối kas 0.842 so với 0.844; sparrow chưa chạy ở eval-200 nên so sánh có thể thiên lợi kas"],
    ["Nội tại", "“Winner’s curse” khi chọn thư viện khối sau khi xem bảng; nhóm con đặt sau khi thấy dữ liệu (UB ≥ 25)", "Báo cáo cả hai, gắn nhãn gợi ý, không dùng làm kết luận"],
    ["Nội tại", "CI bootstrap lấy trên instance, không trên seed", "Đo riêng nhiễu seed; không gộp thành CI seed"],
    ["Nội tại", "Thời gian đo ngoài bị phóng đại do máy ngủ (3 lượt dev-200; 7 lượt E-A; một số lượt C2)", "Dùng wall của log; thêm watchdog, caffeinate; không loại instance"],
    ["Nội tại", "Giao thức tìm n của sparrow do nhóm thiết kế; có 6 instance sparrow ít bộ hơn ở 100 s so với 60 s", "Kiểm tra đường bao 4 ngân sách (+4.2 điểm)"],
    ["Nội tại", "Hậu quả của đa so sánh trong C1 và gating", "Bonferroni, kiểm định hoán vị; ngưỡng gating chia đôi theo bộ rập"],
    ["Ngoại", "Bộ test ẩn có thể khác phân phối (tròn, 256 đỉnh, 30 loại)", "Bộ tổng hợp chỉ chứng minh hợp lệ, không chứng minh chất lượng"],
    ["Ngoại", "Máy chấm khác (số lõi, hiệu năng, cách đo thời gian)", "Thích ứng số job/luồng; dự trữ 3 s; chưa đo đường cong theo số lõi"],
    ["Ngoại", "Checker chấm thật có thể khác checker demo", "Lớp an toàn; sẽ hỏi ban tổ chức (chưa trả lời)"],
    ["Ngoại", "Điều kiện sản xuất thật: trộn cỡ, lỗi vải, họa tiết, lề", "Chưa thử; canh sợi đã đo; đưa vào pilot"],
    ["Cấu trúc", "UB theo diện tích là cận lỏng (đặc biệt với tròn); n/UB lượng tử hóa ở UB nhỏ", "Báo cáo cả Σn và quy đổi vải/bộ; nêu rõ n/UB không so được giữa bộ dữ liệu"],
    ["Cấu trúc", "Tiết kiệm so với bản tự cài, không phải CAD thương mại; s nhân cho toàn bộ vải", "Gắn nhãn {{GĐ}}; kịch bản stress 20%; pilot"],
    ["AI", "Nhãn từ một bộ giải, một seed, một máy; eval-200 đã bị nhìn; ngưỡng gating tinh chỉnh sát mục tiêu", "CV lồng, đóng băng + SHA256, fresh150 một lần; báo cáo cả kết quả xấu"],
  ], { size: 16 });
  SRC("Tổng hợp từ research/13_proposal_audit.md, exp_dev200_analysis.md, exp_AI_forecast.md §7, 10.");
  H2("Hướng phát triển");
  B("**Thêm tính toán là đòn bẩy đã đo.** Best-of-n seed và thêm lõi (lịch cho phép tới 8 job khi có ≥ 16 luồng); ≈ +1 điểm n/UB tương ứng khối hẹp hơn ≈ 1% là **ước lượng**, chưa kiểm chứng trong kas {{GT}}.");
  B("**Chạy các ablation riêng lẻ** (`--no-k34`, `--no-tail`, `--no-rot180`) và đường cong theo `--threads` trên dev-200; nhiều seed trên eval-200; chạy sparrow trên eval-200.");
  B("**Trộn cỡ và vùng lỗi vải.** DP ghép khối có thể mở rộng sang nhiều cỡ (nhu cầu nhiều chiều) {{TK}}; vùng cấm và căn chỉnh họa tiết cần mô hình hóa riêng, chưa nghiên cứu.");
  B("**Mở rộng phạm vi bài toán** {{GT}}: khối + DP chỉ cần một lõi xếp dải và nhu cầu nhiều bản sao giống hệt; về nguyên tắc áp dụng cho mũ giày theo đôi, bộ chi tiết nội thất hoặc tấm kim loại; chưa thử nghiệm.");
  B("**Đóng gói thành thư viện/API** tích hợp CAD hoặc máy cắt (JSON và DXF đã có); thử trên phần mềm CAD thương mại và máy cắt thật.");
  B("**Pilot tại xưởng** để thay giả định kinh doanh bằng số đo thật (mục 7).");
  B("**Lai AI–heuristic** ở mức học điều phối (chọn vùng lân cận như GeoNest); chỉ khi có dữ liệu đủ sạch (C1 cần ≥ 5 seed mỗi cấu hình).");

  // ------------------------------------------------------------------ 10
  H1("Tái lập");
  P("Mọi số trong báo cáo lấy từ tệp trong kho mã (mã, dữ liệu kết quả, kịch bản). Dữ liệu huấn luyện chính thức không được phân phối lại (`data/official_repo/`, bị `.gitignore`); bộ tổng hợp `synthetic_q0/` và `synthetic_circles/` có trong kho kèm `generate.py`. Đường dẫn trong script là tuyệt đối theo máy phát triển (biến `R=`).");
  H2("Dựng và chạy");
  table("cmd", "Các lệnh chính.", [2400, 6954], [
    ["Việc", "Lệnh"],
    ["Build kas", "`cd kas && cargo build --release --offline` (toolchain stable; binary `kas/target/release/kas`, 1 521 232 byte)"],
    ["Chạy một instance", "`kas --input X.json --output Y.json --time 100 [--threads N] [--seed S]`; cờ ablation `--no-k34 --no-tail --no-rot180`; canh sợi `--rotations 0,180`; chụp nghiệm `--snapshots`"],
    ["Kiểm nghiệm", "`kas validate --instance X.json --output Y.json --json`; Python: `PYTHONPATH=src .venv/bin/python -m pytest tests -q`; `kas/scripts/check.sh --parity`"],
    ["Môi trường Python", "`python3 -m venv .venv && .venv/bin/pip install numpy \"shapely>=2\" pandas matplotlib scipy pyclipper psutil pytest`"],
    ["Kiểm thử Rust", "`cargo test --release --offline --workspace` (gồm e2e)"],
    ["Xuất DXF", "`python3 experiments/export/to_dxf.py --instance inst.json --layout out.json --dxf out.dxf --check`"],
  ], { size: 17 });
  SRC("kas/README.md; README.md §3.");
  H2("Bảng và hình – kịch bản – dữ liệu");
  table("map", "Bản đồ tái lập các kết quả chính.", [2300, 3700, 3354], [
    ["Kết quả", "Kịch bản", "Dữ liệu / tài liệu"],
    ["dev-200 (M9 so với cơ sở)", "`experiments/overnight/run_dev200.sh OUT [seed]`; `experiments/dev200/analyze{,2,3}.py`", "results/bench/dev200/s0/summary.jsonl; research/exp_dev200_analysis.md"],
    ["eval-200", "`experiments/overnight/run_eval200.sh`", "results/dataset_analysis/eval200.json; results/bench/eval200/s0/"],
    ["A0 và E-A (kas so với sparrow)", "`experiments/compare/go.sh` (runner.py plan/run; postcheck.py; analyze.py)", "results/bench/compare/{runs,postcheck}.jsonl"],
    ["Canh sợi", "`experiments/grain/analyze.py`", "results/bench/grain/{runs,postcheck}.jsonl"],
    ["Tập góc xoay", "`experiments/rot/go.sh`", "results/bench/rot/runs.jsonl; research/exp_rotation.md"],
    ["C2", "`experiments/c2/`", "results/bench/c2/runs.jsonl"],
    ["Hình tròn, q0", "`experiments/circles/run.py --tag t100 --time 100`; `bounds.py`", "data/synthetic_circles/; results/bench/circles/; results/bench/kas_m9/"],
    ["Loss anatomy", "`experiments/analysis/loss_anatomy*.py`", "research/10_loss_anatomy_and_next_ideas.md"],
    ["Phân tích dataset", "`experiments/dataset_analysis/analyze_dataset.py`", "results/dataset_analysis/"],
    ["AI: dự báo, CV, đường cong học, gating, oracle", "`experiments/ai_forecast/{run,run2,cv_final,learning_curve,gating_cv,oracle}.py`", "results/bench/ai_forecast/; research/exp_AI_forecast.md"],
    ["AI: fresh150 (một lần)", "`PYTHONPATH=src .venv/bin/python experiments/ai_forecast/eval_fresh.py` sau khi có ALLDONE", "results/bench/fresh150/s0/summary.jsonl; results/bench/ai_forecast/fresh150_result.json"],
    ["C1", "`experiments/ai_select/select.py`", "results/bench/ai_select/result.json"],
    ["Chi phí vận hành", "`experiments/business/cost_model.py`", "docs/business/"],
    ["Báo cáo này", "`node docs/report_full/build.js` (cần node, soffice, pdftotext)", "docs/report_full/"],
  ], { size: 16 });
  SRC("README.md §4.");
  H2("Seed, phiên bản và băm");
  B("**Seed:** mọi lượt kas dùng seed 0 (mini_30 M9 thêm seed 1); chia tập `split.json` seed 42; lấy mẫu eval-200 seed 20261214; fresh150 seed 20261216.");
  B("**Binary dev-200:** `results/bench/dev200/bin_m9_81c0773` (commit 81c0773, đóng băng trước khi chạy); các lượt khác dùng bản build ghi trong thư mục `bin` của từng thí nghiệm.");
  B("**Mô hình AI đóng băng:** SHA256 v1 `7e2b230a292be8335741bb8c04dbf2ffe188a450cf237824844eb9969b2a67e1`; v2 `e4491ef247f25f6a7440ea015acb293a004ddeb6e75fe91ad2632776ff975a7b` (`results/bench/ai_forecast/frozen_model_v2.sha256`).", 0, true);
  B("**Thư viện ngoài:** sparrow 0.3.0 (MIT, © 2025 Jeroen Gardeyn, KU Leuven; fork có `PATCHES.md`), jagua-rs 2.0.0 (MPL-2.0, nguyên bản); danh sách thư viện Python trong `logs/third_party.md`. Checker demo của ban tổ chức chỉ chạy cục bộ làm oracle, không phân phối lại.");
  B("**Sử dụng AI:** nhóm dùng Claude Code (các mô hình Opus, Sonnet, Haiku dưới dạng tác tử phân công) để điều phối, phân tích và viết mã; mọi lần sử dụng được ghi trong `logs/ai_usage.md`; kết quả quan trọng được kiểm lại độc lập bằng validator chính xác, checker demo và chạy lại bộ kiểm thử, không chỉ dựa vào báo cáo của tác tử. Báo cáo này khi dựng cũng tính lại một số số liệu trực tiếp từ tệp thô (đã ghi ở các dòng Nguồn).");
};
