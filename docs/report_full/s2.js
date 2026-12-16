// Section 4: optimisation experiments
module.exports = function (c) {
  const { P, B, H1, H2, H3, table, box, fig, SRC, gap } = c;
  H1("Thực nghiệm tối ưu");
  P("Mục này trình bày mọi thí nghiệm tối ưu nhóm đã chạy, mỗi thí nghiệm theo thứ tự: câu hỏi, thiết lập, dữ liệu, chỉ số, kết quả (kèm khoảng tin cậy hoặc thắng/hòa/thua), kết luận và tệp nguồn. Các tiểu mục (a)–(m) của đề cương tương ứng với 4.2–4.14.");

  H2("Giao thức chung");
  table("proto", "Giao thức chung của các thí nghiệm tối ưu.", [2150, 7204], [
    ["Hạng mục", "Quy định"],
    ["Máy", "Apple M1 Pro, 8 lõi (6 hiệu năng + 2 tiết kiệm điện); chạy tuần tự từng instance; chờ tải máy thấp trước mỗi lượt (ghi `load`)."],
    ["Ngân sách", "`kas --time 100`, 8 luồng, seed 0 (một seed) trừ khi ghi khác; sparrow dùng cùng máy, cùng 8 luồng, cùng T."],
    ["Chỉ số", "n/UB trung bình theo instance; Σn; thắng/hòa/thua so cặp theo instance."],
    ["Thống kê", "Bootstrap 95% lấy trên các instance (không phải trên các seed); kiểm định dấu hai phía khi nêu p. Nhiễu seed đo riêng: cùng cấu hình, hai seed lệch ±1 bộ ở 13–17% instance của mini_30, nên chênh lệch dưới ≈ 0.3 điểm n/UB trên 200 instance coi là nhiễu."],
    ["Kiểm tra hợp lệ", "Validator chính xác (Rust, Python) cho mọi nghiệm; oracle node (checker demo) ở các thí nghiệm có tệp postcheck; kiểm tra sau lớp an toàn."],
    ["Thời gian", "Dùng `wall=` trong log của solver khi thời gian đo ngoài bị phóng đại do máy ngủ (mục 3.8)."],
  ], { size: 18 });
  SRC("docs/proposal/btc_build/content_b.js (B3.1); research/exp_C1_ai_select.md §3; logs/experiment_log.md.");

  // ---------------------------------------------------------------- 4.2
  H2("Từ Python H3e tới kas Rust (mini_30)");
  P("**Câu hỏi.** Bản Rust có tái hiện và vượt bản Python H3e, và cải tiến M9 có giúp trên mini_30 không? **Kết quả** ở {tab:rust}.");
  table("rust", "n/UB và tổng số bộ trên mini_30 (30 instance, một lượt mỗi dòng).", [3000, 900, 900, 1550, 1550, 1454], [
    ["Cấu hình", "Σn", "n/UB", "Không hợp lệ", "wall tối đa", "Ghi chú"],
    ["KAS-H3a (Python, 20 s/khối)", "–", "0.8380", "0", "85.5 s", "18/12/0 so với sparrow 0.8032"],
    ["KAS-H3e (Python)", "600", "0.8471", "0", "–", "dồn tính toán vào khối"],
    ["H3f: H3e + rot180 (offline)", "601", "0.8479", "0", "–", "+1 bộ (set_000070)"],
    ["kas ACC-2 (Rust, k = 1, 2)", "601", "0.8502", "0/0/0", "80.43 s", "3 checker"],
    ["kas cơ sở s0 / s1 (M9, --no-k34 --no-tail)", "599 / 602", "0.8468 / 0.8503", "0/0/0", "80.4 / 80.7 s", "nhiễu giữa seed 3 bộ"],
    ["**kas M9 mặc định s0 / s1**", "**602 / 604**", "**0.8510 / 0.8531**", "0/0/0", "97.34 / 97.33 s", "+3, +2 bộ so với cơ sở cùng seed"],
    ["kas ở A0 (T = 100)", "601", "0.8490", "0", "–", "lượt độc lập, cùng nhiễu"],
  ], { center: [1, 2, 3, 4], size: 18 });
  SRC("research/exp_kas_gate2.md §3; research/exp_kas_m9.md §3; research/exp_H3_kit_aware_sparrow.md; research/exp_H3e_invest_in_unit.md; research/exp_H3f_tail_slack.md; results/bench/kas_m9/compare_all.txt.");
  P("**Kết luận.** Trung bình hai lượt, M9 hơn cơ sở +2.5 bộ (+0.0035 n/UB) nhưng nằm trong nhiễu: riêng hai lượt cơ sở đã chênh nhau 3 bộ và dự báo offline +4 bộ không tái hiện đầy đủ (“winner’s curse”: thư viện khối được chọn sau khi xem bảng). Khối 3–4 bộ được chọn thay cho hai job seed thứ hai (cùng ngân sách tính toán) dựa trên bảng so sánh offline cùng compute (thư viện {k1, k2, k3, k4}: 605 bộ so với ACC-2 601, +4/−0 trên 30 instance), nhưng lưu ý rằng một lần chạy k3/k4 (seed 0, tải 11–19) và thư viện được chọn sau khi xem bảng. Kết luận cuối cùng chỉ có thể dựa trên dev-200 (mục 4.3). {{ĐO}} Thận trọng: mini_30 là tập đã dùng để tinh chỉnh nên số 0.85 ở đây lạc quan hơn số trên dev-200.");

  // ---------------------------------------------------------------- 4.3
  H2("dev-200 và eval-200: xác nhận trên tập lớn và tập giữ lại");
  H3("dev-200: kas mặc định (M9) so với cơ sở");
  P("**Thiết lập.** 200 instance (toàn bộ tập dev), seed 0, `--time 100`, cùng binary (commit 81c0773, đóng băng), hai cấu hình chạy cặp: mặc định M9 và cơ sở (`--no-k34 --no-tail`), tổng 400 lượt.");
  table("dev", "dev-200: kết quả cặp M9 so với cơ sở (seed 0, 100 s).", [3000, 1500, 1500, 3354], [
    ["Cấu hình", "Σn (ΣUB = 4485)", "n/UB trung bình", "Ghi chú"],
    ["**M9 mặc định**", "**3797**", "**0.8438**", "wall tối đa 97.1 s; 0 không hợp lệ"],
    ["Cơ sở (--no-k34 --no-tail)", "3793", "0.8436", "wall tối đa 80.25 s; 0 không hợp lệ"],
    ["Danh mục max(M9, cơ sở)", "3805", "0.8460", "cận “2× tài nguyên” ≈ +0.2 điểm"],
    ["Hiệu M9 − cơ sở (cặp)", "+4", "+0.0002 [−0.0021, +0.0024]", "thắng/hòa/thua 12/180/8; dấu p = 0.50; Wilcoxon p = 0.84"],
  ], { center: [1, 2], size: 18 });
  SRC("results/bench/dev200/s0/summary.jsonl (đã tính lại khi viết báo cáo: Σn 3797/3793; n/UB 0.84381/0.84360); research/exp_dev200_analysis.md.");
  P("{{ĐO}} **Kết luận: M9 không tốt hơn cơ sở một cách có ý nghĩa thống kê.** Độ lệch chuẩn của hiệu cặp là 0.0162 (se 0.00114), nên với 200 instance chỉ phát hiện được chênh lệch ≳ 0.0032 (≈ 0.3 điểm, power 80%). Số chính thức của nhóm là **0.844** cho cấu hình mặc định; 0.850–0.853 trên mini_30 chỉ là số phát triển.");
  P("**Cơ chế.** Các job k = 3, 4 thắng 7 instance (khối hẹp hơn k = 2 từ 2.0% đến 5.4% mỗi bộ) nhưng chiếm chỗ seed thứ hai của k = 1, 2 nên thua 8 instance (khối k = 1, 2 rộng hơn 2.5–6.3%): trước pha B, M9 kém cơ sở 2 bộ (3791 so với 3793). Pha B chỉ cộng được ở các instance có phần thiếu e ≤ 60 mm: +6 bộ ở 6 instance (chuyển 5/18 ở e ≤ 30 mm; 1/19 ở 30–60 mm; 0/163 ở e > 60 mm). Phân loại 20 instance khác biệt: 12 thắng = 7 (khối k3/k4 quyết định) + 2 (pha B) + 3 (nhiễu seed); 8 thua = 8 (thiếu seed thứ hai). Nhóm hòa chiếm 90% (180/200).");
  table("devub", "dev-200: hiệu n/UB (M9 − cơ sở) theo quy mô UB (nhóm con đặt sau khi thấy dữ liệu, chỉ mang tính gợi ý).", [1700, 1300, 1500, 1500, 1500, 1854], [
    ["UB", "Số instance", "M9", "Cơ sở", "Hiệu", "Thắng/hòa/thua"],
    ["< 15", "44", "0.8371", "0.8383", "−0.0012", "1/42/1"],
    ["15–24", "86", "0.8406", "0.8417", "−0.0012", "2/80/4"],
    ["25–39", "58", "0.8515", "0.8485", "+0.0030", "8/47/3"],
    ["≥ 40", "12", "0.8545", "0.8526", "+0.0019", "1/11/0"],
  ], { center: [1, 2, 3, 4, 5], size: 18 });
  SRC("research/exp_dev200_analysis.md §1. Với UB ≥ 25 (70 instance): +0.0028, CI [−0.0001, +0.0058], dấu p = 0.146: không kết luận được.");
  H3("eval-200: tập giữ lại");
  P("**Thiết lập.** 200 instance lấy mẫu từ 800 instance giữ lại (seed lấy mẫu 20261214), khoá trước khi xem kết quả, chỉ chạy kas mặc định, một seed, `--time 100`. **Kết quả.** n/UB trung bình **0.8422** (CI bootstrap 95% [0.838, 0.846], trung vị 0.844), Σn = 3680, **0/200 không hợp lệ** theo validator chính xác và oracle node, wall tối đa 97.13 s (log của solver). So với 0.8438 trên dev-200, tập giữ lại thấp hơn 0.2 điểm, nên chưa thấy dấu hiệu quá khớp với tập tinh chỉnh {{ĐO}}. Giới hạn: một seed; chỉ cấu hình mặc định; sparrow chưa chạy trên eval-200.");
  SRC("results/bench/eval200/s0/summary.jsonl (tính lại khi viết báo cáo: 200 lượt, Σn = 3680, 0 không hợp lệ, n/UB 0.84224); logs/experiment_log.md (03:10 16/12).");
  table("final", "Tóm tắt xác nhận (một seed).", [3100, 2000, 2000, 2254], [
    ["Tập", "n/UB", "Σn", "Không hợp lệ"],
    ["mini_30 (M9, 2 lượt)", "0.8510 / 0.8531", "602 / 604", "0/60"],
    ["dev-200 (M9)", "0.8438", "3797", "0/200"],
    ["eval-200 (M9)", "0.8422 [0.838, 0.846]", "3680", "0/200"],
    ["fresh150 (M9)", "xem mục 4.12", "–", "–"],
  ], { center: [1, 2, 3], size: 18 });
  SRC("Các mục 4.2, 4.3 và 4.12.");

  // ---------------------------------------------------------------- 4.4
  H2("So sánh cùng ngân sách với sparrow (A0)");
  P("**Câu hỏi.** Khi kas và sparrow dùng cùng máy, cùng 8 luồng, cùng thời gian T, cấu trúc KAS (phân rã theo bộ + DP) có hơn việc chạy sparrow trực tiếp? Vì kas dùng chính sparrow làm lõi nén khối, phép so sánh này cô lập đóng góp của cấu trúc KAS: cùng lõi, cùng tài nguyên, chỉ khác cấu trúc.");
  P("**Thiết lập.** 30 instance mini_30, T = 10, 30, 60, 100 s, một instance mỗi lần, seed 0. Giao thức sparrow: sparrow là bộ giải strip packing nên nhóm tìm n bằng tối đa 3 lượt chia nhỏ ngân sách (bắt đầu từ ⌊0.8·UB⌋, rồi tăng n theo chiều dài đạt được). Giao thức này do nhóm thiết kế.");
  table("a0", "A0: kas so với sparrow cùng điều kiện trên mini_30 (30 instance); CI bootstrap 95% của hiệu n/UB (kas − sparrow).", [800, 1050, 1250, 2200, 1750, 2304], [
    ["T", "kas n/UB", "sparrow n/UB", "Chênh [CI 95%]", "kas thắng/hòa/thua", "Σn kas / sparrow"],
    ["10 s", "0.8361", "0.7377", "+0.0984 [+0.090, +0.107]", "30/0/0", "591 / 521"],
    ["30 s", "0.8434", "0.7749", "+0.0685 [+0.055, +0.082]", "26/4/0", "597 / 546"],
    ["60 s", "0.8490", "0.7958", "+0.0532 [+0.039, +0.069]", "23/7/0", "601 / 561"],
    ["100 s", "0.8490", "0.7827", "+0.0664 [+0.044, +0.093]", "24/6/0", "601 / 555"],
  ], { center: [0, 1, 2, 3, 4, 5], size: 18 });
  SRC("results/bench/compare/runs.jsonl (tính lại khi viết báo cáo: các Σn, n/UB, thắng/hòa/thua trùng khớp); results/bench/compare/postcheck.jsonl; experiments/compare/{runner,analyze}.py.");
  fig("sweep", "fig_time_sweep.png", 6600, "Chất lượng theo ngân sách thời gian (cùng máy, cùng 8 luồng, cùng T) trên mini_30; các đường chấm là các baseline tự cài ở 120 s.", "docs/proposal/fig_v2/fig_time_sweep.png (results/bench/compare/fig_time_sweep.png).");
  P("**Phát hiện.** kas hơn sparrow ở mọi ngân sách và không thua instance nào; ở 10 s kas (0.8361) đã vượt cả baseline nhanh nhất của nhóm (NFP-BLF, < 11 s, 0.7626). Giá trị không đơn điệu của sparrow ở 100 s (6 instance có ít bộ hơn ở 100 s so với 60 s, ví dụ vì một lượt bắt đầu từ n không khả thi) phản ánh giao thức tìm n do nhóm thiết kế. Vì vậy nhóm kiểm tra thận trọng hơn bằng **đường bao** (envelope): lấy kết quả tốt nhất của sparrow từng instance trên cả bốn ngân sách (tổng ≈ 200 s tính toán). So với đường bao này, kas ở 100 s vẫn thắng/hòa/thua 22/8/0, n/UB 0.8490 so với 0.8072 (+4.2 điểm) {{ĐO}}.");
  table("a0size", "A0 ở 100 s: số bộ hơn trung bình mỗi instance theo quy mô UB (mini_30).", [2100, 1500, 2900, 2854], [
    ["Nhóm UB", "Số instance", "kas hơn sparrow 100 s (bộ/instance; thắng/hòa/thua)", "kas hơn đường bao 4 ngân sách"],
    ["< 15", "7", "+0.71 (3/4/0)", "+0.29 (2/5/0)"],
    ["15–29", "12", "+1.25 (10/2/0)", "+0.83 (9/3/0)"],
    ["≥ 30", "11", "+2.36 (11/0/0)", "+1.91 (11/0/0)"],
  ], { center: [1, 2, 3], size: 18 });
  SRC("results/bench/compare/runs.jsonl (nhóm theo UB, tính lại khi viết báo cáo).");
  P("Lợi thế tăng theo quy mô instance: đơn nhỏ (UB < 15) chỉ hơn +0.71 bộ và nhiều hòa, còn UB ≥ 30 hơn +2.36 bộ ở 11/11 instance, phù hợp với nhận định rằng cấu trúc lặp phát huy khi số mảnh lớn. {{GT}} (giải thích cơ chế chưa được thí nghiệm riêng).");
  fig("ab", "fig_ab_set_000278_T30.png", 7800, "So sánh bố cục cùng điều kiện (cùng máy, 8 luồng, 30 s) trên set_000278: kas 18 bộ, phần dư cuối tấm 17 mm (khối 2 bộ lặp lại); sparrow 17 bộ, phần dư 244 mm.", "docs/proposal/make_fig_ab.py; dữ liệu results/bench/compare/out/{kas,sparrow}/ (T = 30).");
  P("**Trần của sparrow khi tăng tính toán.** Nhóm chạy sparrow lâu hơn trên 8 instance (6 luồng): mật độ trung bình 79.9% ở 30 s, 81.3% ở 120 s, 84.8% ở 1200 s; khoảng +0.7 điểm mỗi lần nhân đôi thời gian từ 30 đến 120 s và ≈ +1.05 điểm mỗi lần nhân đôi từ 120 đến 1200 s ({fig:ceil}). Không lần chạy nào đạt ⌈0.9·UB⌉, nên mục tiêu thực tế đặt thấp hơn 0.90. Để so sánh thô, kas (ACC-2) đạt mật độ trung bình 0.829 trên mini_30 trong 100 s, cao hơn 0.813 của sparrow ở 120 s trên tập con 8 instance; hai phép đo dùng tập instance và số luồng khác nhau nên chỉ mang tính chỉ báo.");
  fig("ceil", "figE_ceiling.png", 6600, "Mật độ tốt nhất khả thi của sparrow khi tăng thời gian chạy (8 instance, 6 luồng, đến 1200 s); đường nét đứt đỏ là mật độ 90%.", "docs/proposal/fig_v2/figE_ceiling.png; research/exp_S1_sparrow_compute_ceiling.md; docs/proposal/numbers_v2.json (sparrow_ceiling).");
  box("Điểm cần nói thẳng về phép so sánh với sparrow", [
    "(1) Một seed, một máy. (2) Giao thức tìm n của sparrow do nhóm thiết kế; đường bao là kiểm tra thận trọng nhưng không phải giao thức tối ưu của sparrow. (3) kas được tinh chỉnh trên dữ liệu dev, sparrow thì không; sparrow chưa chạy trên eval-200. (4) Lượt tham chiếu sparrow cũ (2 luồng, 120 s, 0.803) dùng giao thức khác nên không so trực tiếp với 0.7827 ở trên.",
  ], "FFF2CC");

  // ---------------------------------------------------------------- 4.5
  H2("Mở rộng ra 113 instance (E-A, 100 s)");
  P("**Thiết lập.** Cùng máy, cùng 8 luồng, T = 100 s, seed 0, trên 113 instance (100 instance đầu của dev và mini_30). **Kết quả:** kas 0.8398 so với sparrow 0.7801, chênh +0.0597 (CI bootstrap 95% [+0.047, +0.076]), thắng/hòa/thua 87/25/1, Σn 2190 so với 2016. Riêng 100 instance đầu của dev: 0.8382 so với 0.7833, +0.0549 [+0.042, +0.072], 74/25/1.");
  table("ea", "E-A: kas so với sparrow ở T = 100 s trên 113 instance.", [3400, 1500, 1500, 1354, 1600], [
    ["Tập", "kas n/UB", "sparrow n/UB", "Σn kas / sparrow", "thắng/hòa/thua"],
    ["113 instance", "0.8398", "0.7801", "2190 / 2016", "87/25/1"],
    ["100 instance đầu của dev", "0.8382", "0.7833", "–", "74/25/1"],
    ["112 instance (bỏ set_000409)", "–", "–", "2160 / 2016", "+7.1% bộ/tấm; −6.7% vải/bộ"],
  ], { center: [1, 2, 3, 4], size: 18 });
  SRC("results/bench/compare/runs.jsonl (113 dòng T = 100, tính lại khi viết báo cáo: 2190/2016, 87/25/1, 0.8398/0.7801); results/bench/compare/postcheck.jsonl; research/13_proposal_audit.md.");
  P("Một lượt sparrow không tìm được n khả thi trong ngân sách (set_000409, tính là 0). Instance duy nhất kas thua là set_000443 (13 so với 14 bộ). Tính hợp lệ: kas 0 nghiệm không hợp lệ và 0 cảnh báo của checker demo; sparrow có 14 cảnh báo giả của checker demo (lỗi khe cắt báo sai), đều được sửa, còn 0 nghiệm không hợp lệ sau khi sửa. **Lưu ý về thời gian đo.** 7 trong 113 lượt kas ở 100 s có thời gian đo ngoài 115.7–1080 s (set_000402, 408, 409, 433, 436, 443, 445) do máy ngủ; đồng hồ của bộ giải dừng khi máy ngủ nên ngân sách tính toán không đổi, và nhóm không dùng thời gian đo ngoài của đợt này. set_000443, instance kas thua, nằm trong nhóm lượt bị ảnh hưởng (115.7 s); nhóm không chạy lại hay loại nó khỏi bảng.");

  // ---------------------------------------------------------------- 4.6
  H2("Baseline truyền thống và tiết kiệm vải");
  P("Các “phương pháp truyền thống” là bản tự cài của nhóm (NFP/BLF, module tiling, tối thiểu hóa chồng lấn), **không phải** phần mềm CAD thương mại như Lectra hay Gerber (không công bố hiệu suất nên không so được). Chúng được chạy trước đó trong một phiên riêng với ngân sách 120 s; vì thế các dòng kas so với chúng không hoàn toàn cùng điều kiện, còn các dòng kas so với sparrow thì cùng điều kiện.");
  table("base", "n/UB trung bình của các baseline tự cài trên mini_30 (một seed, 0 nghiệm không hợp lệ sau lớp an toàn).", [3600, 1000, 4754], [
    ["Phương pháp", "n/UB", "Ghi chú"],
    ["Xếp kệ (shelf) thường", "0.351", "tham chiếu của harness"],
    ["A: NFP + BLF, 4 góc, tiêu chí diện tích", "0.7626", "xây dựng, ≈ 5.3 s; 8 góc 0.7643; 16 góc 0.7636 (44.7 s)"],
    ["A + tìm kiếm cục bộ (R4, area_ls)", "0.7789", "117 s; n trung bình 18.50 bộ/instance"],
    ["B: module tiling (m = 1, 2, 3)", "0.7944", "120 s; m = 4 ở 40 s: 0.7973; không module: 0.7910"],
    ["C: tối thiểu hóa chồng lấn (4 góc)", "0.7548", "120 s; góc liên tục 0.7188"],
    ["H1: khởi tạo nóng + nén lại", "0.7970", "so với B@120 0.7944"],
    ["H2: mảnh lớn trước, lấp lỗ sau", "0.7927", "thắng/hòa/thua so với B: 1/3/26"],
    ["sparrow nguyên bản (tham chiếu cũ)", "0.803", "2 luồng, 120 s; giao thức khác, cận dưới"],
    ["kas (M9, 100 s)", "0.8510 / 0.8531", "hai lượt; mục 4.2"],
  ], { center: [1], size: 18 });
  SRC("research/exp_A_nfp_blf.md; exp_B_module_tiling.md; exp_C_overlap_min.md; exp_D_sparrow_reference.md; exp_H1_warmstart_compaction.md; exp_H2_big_then_fill.md; docs/proposal/numbers_v2.json.");
  P("**Quy đổi sang lượng vải.** Với nhu cầu cố định, số bộ trên mỗi tấm tỉ lệ với n. Nhóm định nghĩa, gộp trên mini_30 (cùng số tấm vải): *số bộ/tấm tăng* = Σn_kas/Σn_ref − 1 và *vải cho mỗi bộ giảm* = 1 − Σn_ref/Σn_kas. {tab:save} là kết quả.");
  table("save", "Tiết kiệm vải của kas so với các phương pháp khác trên mini_30 (gộp 30 instance, một seed; dòng 112 instance gộp 112; hai dòng canh sợi: xoay {0°, 180°}).", [1100, 3500, 1550, 1500, 1704], [
    ["kas", "So với", "Thời gian phương pháp so sánh", "Số bộ/tấm", "Vải/bộ"],
    ["10 s", "NFP-BLF nhanh (truyền thống)", "≤ 11 s", "+8.6%", "−8.0%"],
    ["10 s", "NFP-BLF + tìm kiếm cục bộ", "120 s", "+6.5%", "−6.1%"],
    ["10 s", "Module tiling", "120 s", "+5.0%", "−4.7%"],
    ["10 s", "sparrow, cùng 10 s", "10 s", "+13.4%", "−11.8%"],
    ["100 s", "NFP-BLF + tìm kiếm cục bộ", "120 s", "+8.3%", "−7.7%"],
    ["100 s", "Module tiling", "120 s", "+6.7%", "−6.3%"],
    ["100 s", "sparrow, cùng 100 s", "100 s", "+8.3%", "−7.7%"],
    ["100 s", "sparrow, tốt nhất trên bốn ngân sách (≈ 200 s)", "–", "+5.8%", "−5.5%"],
    ["100 s", "sparrow, cùng 100 s (112 instance)", "100 s", "+7.1%", "−6.7%"],
    ["100 s, canh sợi", "sparrow cùng 100 s, cả hai xoay {0°, 180°}", "100 s", "+3.0%", "−2.9%"],
    ["100 s, canh sợi", "NFP-BLF R2, module tiling {0°, 180°}", "≈ 5 s và 30 s", "+8.6% đến +9.6%", "−7.9% đến −8.7%"],
  ], { center: [0, 2, 3, 4], size: 18 });
  SRC("docs/proposal/btc_build/content_b.js (B2.5, bảng save); results/bench/compare/runs.jsonl; results/bench/grain/runs.jsonl. Các dòng sparrow và canh sợi đã tính lại ở mục 4.4, 4.5, 4.10; các dòng baseline truyền thống lấy từ bảng trong thuyết minh.");
  P("{{GĐ}} Máy tính lợi ích: tiết kiệm mỗi tháng = V × s × P (V lượng vải dùng cho cắt, s tỉ lệ vải tiết kiệm đo được, P đơn giá). Ví dụ với P = 40 000 đồng/m, V = 100 000 m và s = 6.3% cho ≈ 252 triệu đồng/tháng; các kịch bản đầy đủ ở mục 7. **Lưu ý trung thực:** s đo trên 30 instance, một seed; s nhân cho toàn bộ lượng vải là lạc quan (một phần vải hao nằm ngoài layout); trộn cỡ và lỗi vải chưa thử.");

  // ---------------------------------------------------------------- 4.7
  H2("Quỹ đạo theo thời gian (anytime) và độ nhạy ngân sách");
  P("**Câu hỏi.** Nghiệm tốt dần theo thời gian ra sao, và phần lớn lợi ích đến lúc nào? **Kết quả** từ log của 200 lượt M9 và 200 lượt cơ sở trên dev-200 ({tab:traj}); {fig:replay} là một lượt thật có chụp nghiệm.");
  table("traj", "dev-200: n/UB trung bình của số bộ đã có tại thời điểm t (từ log của solver).", [2000, 700, 700, 700, 700, 700, 700, 700, 1754], [
    ["Cấu hình", "5 s", "10 s", "20 s", "40 s", "60 s", "80 s", "97 s", "Ghi chú"],
    ["M9 mặc định", "0.8182", "0.8227", "0.8272", "0.8323", "0.8406", "0.8427", "0.8438", "commit cuối trung vị 7.9 s, p90 = 50 s"],
    ["Cơ sở", "0.8199", "0.8241", "0.8287", "0.8355", "0.8429", "0.8436", "–", "kết thúc ở 80 s"],
  ], { center: [1, 2, 3, 4, 5, 6, 7], size: 17 });
  SRC("research/exp_dev200_analysis.md §2c; results/bench/dev200/s0/{new,base}/*.log.");
  P("152/200 instance (M9) đã đạt n cuối ở t ≤ 40 s, nhưng trung bình vẫn tăng +0.010 từ 40 s tới 80 s do khoảng 25% instance còn tiến triển muộn. Trên 8 instance chạy sparrow tới 1200 s, đường cong tăng chậm và theo bậc ({fig:ceil}). Với A0 ở mini_30, kas đạt 0.8361 ở 10 s, 0.8434 ở 30 s, 0.8490 ở 60 s và 100 s: 98.5% chất lượng 100 s đã có ở 10 s, 99.3% ở 30 s {{ĐO}} (tính từ {tab:a0}); thông lượng vận hành vì vậy có thể đánh đổi (mục 7). Lưu ý: lịch chạy co theo `--time` (pha A = 80% T), nên chạy ngắn hơn 100 s là một lượt chạy khác chứ không phải “lượt 100 s bị cắt”; {{GT}} lợi ích của chạy ngắn ở xưởng cần xác nhận bằng pilot.");
  fig("replay", "fig_replay_set_000278.png", 6400, "Diễn tiến thật của kas trên set_000278 (--time 100, một lượt): mỗi khung là một lần cập nhật nghiệm tốt nhất do bộ giải ghi (--snapshots); nghiệm dự phòng hợp lệ ở 0.01 s (4 bộ), 18 bộ ở 1.65 s, 19 bộ ở 57.1 s.", "results/bench/replay/set_000278_snaps/; research/exp_kas_gate2.md; docs/proposal/make_figs_v2.py.");

  // ---------------------------------------------------------------- 4.8
  H2("Ablation và giải phẫu nguồn mất mát");
  P("Bảng ablation dưới đây liệt kê mọi so sánh “có/không” nhóm thực sự đã đo. Một số ablation đơn lẻ (`--no-k34`, `--no-tail`, `--no-rot180` riêng lẻ) **chưa chạy** trên dev-200: chỉ có tổ hợp `--no-k34 --no-tail` (dòng cơ sở). Nhóm nêu rõ để người đọc không suy ra những gì chưa đo.");
  table("abl", "Ablation: mỗi dòng là một thành phần hoặc lựa chọn thiết kế và bằng chứng đo được.", [1900, 2300, 2900, 2254], [
    ["Thành phần", "Thiết lập", "Kết quả", "Kết luận"],
    ["Cấu trúc KAS (khối + DP) so với sparrow nguyên", "A0, cùng lõi, cùng 8 luồng, cùng T", "+5.3…+9.8 điểm; 87/25/1 trên 113 instance", "Cấu trúc KAS là nguồn lợi chính {{ĐO}}"],
    ["Khối k = 3, 4 + pha B (tổ hợp)", "dev-200, so cặp với cơ sở", "12/180/8; +0.0002 [−0.0021, +0.0024]", "Không có ý nghĩa"],
    ["Pha B riêng", "phân tích dev-200", "+6 bộ ở 6/200 instance; 5/18 ở e ≤ 30 mm", "Chỉ có ích khi gần n+1"],
    ["Khối k = 3, 4 so với seed thứ hai", "offline cùng compute, 30 instance", "605 (thư viện B) so với 601; +4/−0", "Có tín hiệu offline, không tái hiện ở dev-200 {{ÂM}}"],
    ["Xoay 180° khối (rot180)", "offline H3f, cùng compute", "600 → 601 (set_000070 35 → 36)", "Rẻ, giữ mặc định; ablation `--no-rot180` chưa chạy"],
    ["Thư viện giàu hơn (mọi seed, T10–T80)", "offline H3f", "n không đổi (600/600)", "Âm"],
    ["Cách chia luồng", "E1, 6 instance, T = 40 s", "8×1 rộng hơn 4×2 +0.69% [0.38, 1.01]; 2×4 ≈ 4×2", "Giữ 4×2"],
    ["Khối ăn khớp ranh giới (H3d)", "6 instance", "0/6; hệ số tự do b = −4.7 mm", "Âm"],
    ["Số seed (best-of-n)", "thí nghiệm S, 6 instance × 8 seed", "best-of-8 hẹp hơn 0.9–1.25%; best-of-2 0.38–0.54%", "Thêm tính toán có ích (mục 6)"],
    ["Seed thứ hai (best-of-2 trên mini_30)", "2 seed", "+0.38 điểm [0.0, 0.88]", "≈ gấp đôi tính toán"],
  ], { size: 17 });
  SRC("research/exp_dev200_analysis.md; exp_kas_m9.md; exp_H3f_tail_slack.md; exp_H3d_interlocking_blocks.md; exp_E1_parallelism.md; exp_S_race.md; exp_AI_forecast.md §13.");
  H3("Giải phẫu nguồn mất mát");
  P("Để biết nên cải tiến ở đâu, nhóm phân rã 30 nghiệm ACC-2 bằng raster 2 mm. Mật độ trung bình ρ = n·A_bộ/(x_max·1500) là 0.829. {fig:waterfall} cho thấy 17.6 điểm n/UB mất do mật độ gồm: khoảng trống trong khối **12.0**, vùng ranh giới giữa các khối 2.6, mép trên/dưới 1.5, khe cắt 1.35 (và mép trái 0.14); ngoài ra phần lẻ của UB làm cận trên rộng hơn thực tế 3.4 điểm (tính chất của cận, không phải hao hụt) và đuôi trống tốn 0.8 điểm {{ĐO}}. Phép ghép không thêm hao hụt (0.8285 so với 0.8288); ranh giới khối thấp hơn phần trong khối 1.6 điểm mật độ (≈ 8.3 mm chiều dài mỗi ranh giới). Nhóm **ước lượng** phần gần như không thể tránh (khe cắt, mép, khe hẹp dưới 8 mm) khoảng 4.7 điểm, phần có thể cải thiện khoảng 12–13 điểm, hầu hết nằm trong khối {{GT}}.");
  fig("waterfall", "diag_d_waterfall.png", 7200, "Giải phẫu n/UB của kas (30 nghiệm ACC-2): từ cận trên diện tích (100) đến 85.02; các số là điểm n/UB.", "research/10_loss_anatomy_and_next_ideas.md; experiments/analysis/loss_anatomy*.py.");
  P("**Độ nhạy.** Nếu mọi khối hẹp đi δ%, DP offline (thư viện khối H3e đã lưu, không phải lượt chạy mới) cho {tab:elast}. Mỗi 1% khối hẹp hơn ≈ +1 điểm n/UB (+0.99 trên mini_30 theo DP offline; +0.87 trên dev-200 ước lượng từ log): muốn đạt 0.86 cần khối hẹp hơn khoảng 1.1%.");
  table("elast", "Độ nhạy của n/UB theo độ hẹp của khối (DP offline, mini_30).", [2600, 2000, 2000, 2754], [
    ["Khối hẹp đi δ", "Σn (cơ sở 602)", "n/UB", "Tăng so với cơ sở (điểm)"],
    ["0%", "602", "0.8496", "+0.00"], ["0.5%", "606", "0.8545", "+0.49"], ["1.0%", "608", "0.8594", "+0.99"], ["2.0%", "614", "0.8665", "+1.69"], ["4.0%", "627", "0.8847", "+3.51"],
  ], { center: [0, 1, 2, 3], size: 18 });
  SRC("research/10_loss_anatomy_and_next_ideas.md (elasticity.txt); docs/proposal/btc_build/content_b.js.");
  H3("KAS yếu nhất ở đâu (dev-200)");
  P("n/UB của kas trên dev-200 có trung vị 0.846, phân vị 5% là 0.793, lớn nhất 0.909; **không instance nào đạt UB** (42 instance cách 2 bộ, 12 cách 1 bộ). Mật độ trung bình ρ = 0.828 (theo kết quả tốt hơn của M9 và cơ sở trên từng instance), tương quan dương với độ lồi (Spearman +0.52) và với kích thước mảnh lớn nhất so với cả bộ (+0.55). 20 instance thấp nhất (n/UB 0.769–0.805 theo kết quả tốt hơn của hai cấu hình): 14/20 có UB ≤ 16, chủ yếu do hiệu ứng làm tròn: ở UB nhỏ một bộ chiếm 7–11 điểm n/UB và bộ thứ n+1 cần thêm 5–12% chiều dài tấm, nên n kẹt ở khoảng 0.8·UB (8/10, 12/15, 7/9). Theo mật độ (không lượng tử hóa), nhóm thấp nhất (ρ 0.768–0.792) có nhiều mảnh hơn (31 so với 25 mảnh mỗi bộ) và ít mảnh chủ lực hơn (mảnh lớn nhất 8.1% so với 13.7% bộ).");
  table("near", "dev-200: khoảng cách tới bộ thứ n+1, theo phần thiếu e ước lượng từ log pha B (trung vị 143 mm = 2.39% chiều dài tấm).", [2600, 2000, 2400, 2354], [
    ["Phần thiếu e ≤", "% chiều dài tấm", "Số instance (/200)", "n/UB tăng nếu chuyển hết"],
    ["30 mm", "0.5%", "18", "+0.0034"], ["60 mm", "1.0%", "37", "+0.0087"], ["90 mm", "1.5%", "61", "+0.0140"], ["120 mm", "2.0%", "81", "+0.0189"], ["180 mm", "3.0%", "121", "+0.0271"],
  ], { center: [0, 1, 2, 3], size: 18 });
  SRC("research/exp_dev200_analysis.md §4; results/bench/dev200/analysis/report3.txt.");
  P("Để đạt 0.85 từ 0.8438 cần khối hẹp hơn khoảng 0.7%; mức này nằm sát độ dao động seed của một khối (σ ≈ 1%) nên không có bảo đảm. Thêm seed hoặc lõi có ích: danh mục max(M9, cơ sở) cao hơn M9 +0.22 điểm (3805 so với 3797 bộ), nghĩa là thêm tính toán cho cùng một phương pháp có giá trị hơn thêm phương pháp khác {{ĐO}}. Phân tích bổ trợ trên mini_30 (6 phương pháp × 30 instance): danh mục lý tưởng 0.8488 so với 0.8471 của H3e, tức +1 bộ ở 1 instance (set_000925); không phương pháp ngoài họ KAS là nghiệm tốt nhất duy nhất ở bất kỳ instance nào.");
  SRC("results/bench/complementarity_table.csv; research/exp_dev200_analysis.md §4.");

  // ---------------------------------------------------------------- 4.9
  H2("Độ bền: dữ liệu tổng hợp, hình tròn và số luồng");
  P("Bộ dữ liệu huấn luyện không có hình tròn nhưng đề thi cho phép, và bộ test ẩn có thể có đa giác tới 256 đỉnh. Các thí nghiệm sau **chỉ để đo, không để tinh chỉnh** tham số.");
  table("robust", "Độ bền trên dữ liệu tổng hợp (kas, --time 100, 1 lượt mỗi instance).", [2400, 1250, 1500, 1500, 2704], [
    ["Bộ", "Số instance", "Hợp lệ", "wall tối đa", "Ghi chú"],
    ["synthetic_circles (tròn 0–100%, 2 đối chứng)", "20", "20/20 (validator Python + oracle)", "97.1 s", "n/UB 0.821 (18 instance có tròn), 0.845 (2 đối chứng); hơn shelf 20/20; hơn xếp lục giác tự dựng 6/6"],
    ["synthetic_q0 (tròn, 30 loại, 256 đỉnh, toạ độ lệch 1e5, cạnh suy biến)", "18", "18/18 (3 checker)", "97.5 s", "n/UB trung bình 0.858; hơn shelf 16/18; không panic"],
  ], { center: [1, 2, 3], size: 17 });
  SRC("docs/proposal/computed_v2.json (circles, q0); results/bench/circles/m9_t100.jsonl (tính lại: 20 dòng, 20 hợp lệ, wall tối đa 97.1); research/exp_kas_m9.md §1, §4; research/exp_circles_setup.md.");
  P("Ở 2 instance kas chỉ bằng shelf (ví dụ q0_15: một loại mảnh × 40, shelf vốn đã tốt). Tham chiếu xếp lục giác tự dựng là cận dưới yếu (0.60–0.76 UB), không phải tối ưu; UB theo diện tích là cận lỏng với hình tròn nên n/UB ở đây không so trực tiếp với mini_30. Trước M9 các instance tròn chỉ có nghiệm shelf; sau khi đưa tròn vào tìm kiếm khối (proxy 48 cạnh), q0_01…q0_04 cho 14/7/8/4 bộ so với shelf 5/3/3/2. Hạn chế: m = 48 chưa tinh chỉnh; mỗi instance tròn một lượt; không có dữ liệu tròn thật của đề.");
  fig("circ", "figG_circles.png", 6600, "Kết quả trên bộ tổng hợp có hình tròn (synthetic_circles).", "docs/proposal/fig_v2/figG_circles.png; results/bench/circles/m9_t100.jsonl.");
  fig("q0", "figH_q0.png", 7600, "Kết quả trên bộ robustness synthetic_q0 (18 instance).", "docs/proposal/fig_v2/figH_q0.png; results/bench/kas_m9/q0_default/.");
  P("**Số luồng.** Bộ kiểm thử tự động chạy kas với 1, 2, 3 và 5 luồng và đều cho nghiệm hợp lệ (mục 3.8). Tuy nhiên **chất lượng theo số lõi chưa được đo**: nhóm chưa chạy kas trên cùng tập với `--threads` khác nhau để vẽ đường cong n/UB theo số lõi; chỉ có suy luận (nhiều lõi hơn cho thêm seed, ít lõi hơn thì số job giảm và chất lượng giảm) {{GT}}. Đây là một khoảng trống đã biết với máy chấm có cấu hình chưa rõ.");

  // ---------------------------------------------------------------- 4.10
  H2("Canh sợi: xoay hạn chế {0°, 180°}");
  P("**Câu hỏi.** Doanh nghiệp may thường chỉ cho phép xoay 0° hoặc 180° theo canh sợi. Ràng buộc này làm kas mất bao nhiêu, và kas còn hơn sparrow không? **Thiết lập.** mini_30, `--rotations 0,180` cho cả hai, cùng máy, 8 luồng, 100 s, seed 0.");
  table("grain", "Canh sợi {0°, 180°} trên mini_30 (100 s, 8 luồng, seed 0; mọi nghiệm hợp lệ).", [3000, 1000, 1300, 1700, 2354], [
    ["Phương pháp", "Σn", "n/UB", "So với kas {0°,180°}", "Ghi chú"],
    ["**kas {0°, 180°}**", "**583**", "**0.8271**", "–", "kas xoay tự do: 601 (0.8490); chi phí −3.0% bộ"],
    ["sparrow {0°, 180°}", "566", "0.8037", "kas 13/16/1", "sparrow xoay tự do ở 100 s: 555"],
    ["NFP-BLF R2 (≈ 5 s)", "532", "0.7448", "kas 30/0/0", "−8.7% vải/bộ"],
    ["Module tiling {0°, 180°} (30 s)", "537", "0.7581", "kas 28/2/0", "−7.9% vải/bộ"],
  ], { center: [1, 2, 3], size: 18 });
  SRC("results/bench/grain/runs.jsonl và postcheck.jsonl (tính lại: kas 583, sparrow 566, 13/16/1); results/bench/grain/mt_r2_30.csv; experiments/grain/analyze.py; logs/experiment_log.md (04:50 16/12).");
  P("{{ĐO}} Chi phí của ràng buộc với kas: Σn từ 601 xuống 583 (−3.0% số bộ, +3.1% vải/bộ); xoay tự do cho nhiều bộ hơn ở 17 instance, bằng ở 13, không instance nào kém hơn. Lợi thế của kas so với sparrow thu hẹp từ −7.7% vải (xoay tự do) xuống −2.9% (canh sợi). **Phát hiện bất ngờ:** sparrow lại khá hơn với {0°, 180°} so với xoay tự do ở 100 s (555 → 566 bộ). {{GT}} Giả thuyết: ít góc hơn thu nhỏ không gian tìm kiếm nên sparrow hội tụ nhanh hơn trong ngân sách ngắn (nó chạy tối đa 3 lượt ngắn để tìm n), còn phần lợi của DP với bản lật 180° của KAS đã được tận dụng một phần; chưa kiểm chứng riêng. Độ lệch góc so với {0°, 180°} ≤ 5e-8 rad (kas) và ≤ 3.6e-7 rad (sparrow, sau lớp xoay vi mô). Ràng buộc canh sợi thực tế còn gồm trộn cỡ và vùng lỗi vải, **chưa thử**.");

  // ---------------------------------------------------------------- 4.11
  H2("Tập góc xoay rời rạc");
  P("**Câu hỏi.** Mất 3% bộ khi canh sợi là chi phí hình học vốn có hay lỗi cài đặt (cách truyền góc, ghép khối)? Rà soát mã không tìm thấy lỗi truyền góc (đơn vị độ nhất quán, sparrow lấy mẫu đúng danh sách góc, rot180 bật khi tập đóng dưới +180). **Thí nghiệm.** 10 instance mini_30, kas 100 s, seed 0, các tập góc: tự do, 4, 8, 16 góc đều, {0°, 180°}.");
  table("rot", "Tập góc xoay rời rạc (10 instance mini_30, kas 100 s; 0 lỗi).", [3200, 1300, 2300, 2554], [
    ["Tập góc", "Σn (10 instance)", "Kém hơn xoay liên tục ở", "Hơn xoay liên tục ở"],
    ["Xoay liên tục (mặc định)", "238", "–", "–"],
    ["16 góc", "231", "7/10 instance", "0"],
    ["8 góc", "232", "6/10", "0"],
    ["4 góc", "233", "5/10", "0"],
    ["{0°, 180°}", "230", "7/10", "0"],
  ], { center: [1, 2, 3], size: 18 });
  SRC("results/bench/rot/runs.jsonl (tính lại khi viết báo cáo: 238/233/232/231/230; thắng/thua so với tự do 0/5, 0/6, 0/7, 0/7); research/exp_rotation.md.");
  P("{{ĐO}} Xoay liên tục tốt nhất trong các tập đã thử; mọi cách rời rạc hóa mất 2–3% số bộ và không hơn ở instance nào. Mức mất ≈ 3% dưới canh sợi là chi phí hình học vốn có. Giữ xoay tự do làm mặc định; chỉ dùng `--rotations` khi có ràng buộc canh sợi. Hạn chế: 10 instance, một seed.");

  // ---------------------------------------------------------------- 4.12
  H2("Kiểm tra độc lập trên 150 instance mới (fresh150)");
  P("**Mục đích.** fresh150 gồm 150 instance lấy mẫu (seed 20261216) từ 600 instance giữ lại chưa từng chạy; mô hình dự báo AI đã được đóng băng (SHA256 ghi sẵn) và quy tắc báo cáo đăng ký trước (mục 5.4) **trước khi** kas kết thúc trên tập này. Tập này vừa là phép thử không thiên lệch cho mô hình AI, vừa là lần chạy kas thứ ba trên dữ liệu chưa dùng (cùng cấu hình mặc định, một seed, `--time 100`). Kết quả được điền một lần, bằng `experiments/ai_forecast/eval_fresh.py`, sau khi tệp `results/bench/fresh150/s0/summary.jsonl` có dòng ALLDONE.");
  // FRESH150-FILL-HERE: the three tables below (tab "fresh_kas", "fresh_ai", "fresh_buy") have EMPTY cells ("") for the numbers.
  // To fill: replace the empty strings in rows of the arrays below with the values from results/bench/ai_forecast/fresh150_result.json
  // (keys: two_stage/*, feat_only/*, const/*, raw_nt/*, gating/{0.85,0.90}/{coverage,accuracy_accepted}, purchase_Q1000/*, headline_no_shortfall/*)
  // and from results/bench/fresh150/s0/summary.jsonl for the kas rows (mean n/UB, sum n, #invalid, max wall from log).
  table("fresh_kas", "fresh150: kas mặc định (M9), seed 0, 100 s — chất lượng và tính hợp lệ.", [3500, 2000, 3854], [
    ["Chỉ số", "fresh150 (150 instance)", "Tham chiếu đã đo"],
    ["n/UB trung bình [CI 95%]", "", "dev-200 0.8438; eval-200 0.8422 [0.838, 0.846]"],
    ["Σn / ΣUB", "", "dev-200 3797 / 4485; eval-200 3680"],
    ["Số nghiệm không hợp lệ (validator chính xác; oracle)", "", "0 ở mọi lượt kas đã báo cáo"],
    ["wall tối đa (log của solver)", "", "97.1 s (dev-200); 97.13 s (eval-200)"],
  ], { center: [1], size: 18 });
  table("fresh_ai", "fresh150: bộ dự báo AI đóng băng (đánh giá một lần). Cột “CV 400 bộ” là phép đo đăng ký trước.", [3300, 1900, 1900, 2254], [
    ["Mô hình", "Đúng số bộ [CI 95%]", "Sai số vải/bộ (MAPE)", "CV 400 bộ: đúng số bộ / MAPE"],
    ["Hai giai đoạn (n tại 5 s + Ridge/logistic)", "", "", "79.1% / 1.31%"],
    ["Ridge chỉ đặc trưng bộ rập", "", "", "69.4% / 1.88%"],
    ["Hằng số 0.84·UB", "", "", "60.9% / 2.29%"],
    ["Dùng thẳng n tại 5 s", "", "", "40.8% / 3.54%"],
    ["Gating ngưỡng 0.774 (mục tiêu ≥ 90%): độ phủ / độ chính xác", "", "", "58.4% / 90.1%"],
    ["Gating ngưỡng 0.669 (mục tiêu ≥ 85%): độ phủ / độ chính xác", "", "", "75.7% / 85.0%"],
  ], { center: [1, 2, 3], size: 17 });
  table("fresh_buy", "fresh150: kế hoạch mua vải (Q = 1000 bộ), đánh giá một lần.", [3300, 2000, 2000, 2054], [
    ["Quy tắc", "Tỉ lệ đơn không thiếu vải", "Mua dư (over-buy)", "CV 400 bộ: không thiếu / mua dư"],
    ["Conformal α = 5% (q = −0.175)", "", "", "94.7% / +1.06%"],
    ["Conformal α = 10% (q = −0.025)", "", "", "90.4% / +0.24%"],
    ["Quy tắc n − 1", "", "", "100% / +8.9%"],
    ["Điểm (làm tròn)", "", "", "89.4% / +0.10%"],
  ], { center: [1, 2, 3], size: 17 });
  SRC("results/bench/ai_forecast/fresh150_result.json và results/bench/fresh150/s0/summary.jsonl (sẽ có khi kas chạy xong); cột CV: research/exp_AI_forecast.md §10–13b. Các ô trống sẽ được điền một lần duy nhất; nhóm cam kết báo cáo cả kết quả xấu.");

  // ---------------------------------------------------------------- 4.13
  H2("Tính hợp lệ, thời gian và tài nguyên");
  table("valid", "Tổng hợp tính hợp lệ, thời gian tối đa và tài nguyên của các lượt kas được báo cáo.", [3000, 1000, 1400, 1500, 2454], [
    ["Thí nghiệm", "Số lượt", "Không hợp lệ", "wall tối đa (log)", "Kiểm tra bởi"],
    ["mini_30 ACC-2", "30", "0", "80.43 s", "Rust, Python, oracle"],
    ["mini_30 M9 và cơ sở (4 lượt)", "120", "0", "97.34 s", "Rust, Python, oracle"],
    ["dev-200 (M9 + cơ sở)", "400", "0", "97.1 s / 80.25 s", "validator Rust"],
    ["eval-200 (M9)", "200", "0", "97.13 s", "Python exact + oracle"],
    ["A0 (kas, T = 10/30/60)", "90", "0", "< T", "Python + oracle (postcheck)"],
    ["E-A (T = 100, 113 instance)", "113", "0 (0 cảnh báo giả)", "xem mục 4.5", "Python + oracle"],
    ["canh sợi mini_30", "30", "0", "97.55 s", "Python + oracle"],
    ["synthetic_circles", "20", "0", "97.1 s", "Python + oracle"],
    ["synthetic_q0", "18", "0", "97.5 s", "3 checker"],
    ["C2 (63 instance + 20 đối chứng, 2 cấu hình)", "166", "0", "–", "3 checker"],
    ["Tập góc xoay (50 lượt)", "50", "0", "97.9 s", "Rust validate"],
  ], { center: [1, 2, 3], size: 17 });
  SRC("results/bench/{dev200,eval200,compare,grain,circles,rot,c2}/; research/exp_kas_m9.md; research/exp_kas_gate2.md; logs/experiment_log.md. Số lượt mini_30 M9/cơ sở = 4 × 30; “C2” theo nhật ký 13:10 16/12.");
  P("RAM đỉnh 111 056 KB (≈ 108 MB). Sparrow nguyên bản có 4–5 cảnh báo giả của checker demo mỗi ngân sách trong A0 (lỗi khe cắt báo sai, mục 3.6) và 14 ở E-A; sau lớp xoay vi mô còn 0 nghiệm không hợp lệ.");

  // ---------------------------------------------------------------- 4.14
  H2("Xuất DXF và kiểm tra khứ hồi");
  P("Nhóm viết bộ xuất DXF ASCII R12 (đơn vị mm, gốc toạ độ góc dưới trái, trục x dọc chiều dài tấm), với lớp SHEET (khung 6000 × 1500), PIECES (POLYLINE kín cho mỗi mảnh, CIRCLE cho mảnh tròn) và LABELS (K<bộ>-<mảnh>), toạ độ 9 chữ số thập phân, chỉ cần thư viện chuẩn Python. Kiểm tra khứ hồi (`to_dxf.py --check-only`, tiêu chí ≤ 1e-6 mm) chạy lại khi viết báo cáo trên 2 bố cục thật: set_000400 (576 đa giác) và c10_large (238 đa giác + 7 hình tròn): sai lệch lớn nhất **5e-10 mm** trên cả hai {{ĐO}}. Thuyết minh nêu thêm set_000278 và việc LibreOffice mở được tệp DXF; bố cục set_000278 không tái kiểm được trong báo cáo này vì số đỉnh của tệp bố cục hiện có không khớp tệp DXF cũ. Nhóm chưa thử trên phần mềm CAD thương mại hay máy cắt cụ thể.");
  fig("dxf", "fig_dxf_preview.png", 6400, "Xem trước tệp DXF xuất từ một bố cục kas (render bằng `render_dxf_preview.py`).", "docs/proposal/fig_v2/fig_dxf_preview.png; experiments/export/{to_dxf,render_dxf_preview}.py; results/bench/export/.");
};
