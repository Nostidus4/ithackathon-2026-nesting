// Section 0 (executive summary) + Section 1 (problem & data) + Section 2 (research journey)
module.exports = function (c) {
  const { P, B, H1, H2, H3, table, box, fig, SRC, gap } = c;

  H1("Tóm tắt điều hành", { noNum: true, noBreak: true });
  P("**Vấn đề.** Phòng cắt của doanh nghiệp may phải xếp nhiều bản sao của một “bộ” mảnh rập lên tấm vải sao cho số bộ trên mỗi tấm là lớn nhất, với khe cắt tối thiểu 1 mm, xoay tự do, trong vài phút. Đây là bài toán nesting hai chiều với mảnh bất quy tắc (NP-khó). Bộ giải hiện đại nhất theo công bố (sparrow) dừng ở khoảng 0.78–0.80 so với cận trên diện tích khi bị giới hạn 100–120 s và phải xử lý khoảng 480 mảnh mỗi instance.");
  P("**Hệ thống.** KAS-AI đi từ báo giá đến cắt. Lõi tối ưu KAS (Kit-Aware Sparrow, một binary Rust ≈ 1.5 MB) khai thác việc “n bộ giống hệt nhau”: nén vài khối nhỏ (1–4 bộ) bằng sparrow rồi ghép các khối bằng quy hoạch động theo chiều dài tấm; mọi nghiệm qua validator chính xác và lớp an toàn. Lớp AI dự báo số bộ trên mỗi tấm trong khoảng 1 ms từ bộ rập, và trong 5 s từ quỹ đạo anytime của chính bộ tối ưu, để báo giá và mua vải trước khi có sơ đồ cắt.");
  box("Sáu con số bằng chứng chính (mọi số đều có nguồn trong báo cáo)", [
    "**1. Chất lượng.** n/UB trung bình theo instance: **0.844** trên 200 instance phát triển (dev-200) và **0.842** [0.838, 0.846] trên 200 instance giữ lại (eval-200); 0 nghiệm không hợp lệ.",
    "**2. So với phương pháp hiện đại.** Cùng máy, cùng 8 luồng, cùng thời gian: kas hơn sparrow +5.3 đến +9.8 điểm n/UB ở 10–100 s (mini_30, không thua instance nào); 87/25/1 (thắng/hòa/thua) trên 113 instance ở 100 s.",
    "**3. Tiết kiệm vải.** Chỉ 10 s, kas dùng ít hơn 4.7–8.0% vải cho mỗi bộ so với các phương pháp truyền thống tự cài chạy tới 120 s; ít hơn 7.7% so với sparrow ở 100 s; với canh sợi {0°, 180°} vẫn ít hơn 2.9% so với sparrow.",
    "**4. AI dự báo.** Sai số 1.89% vải/bộ và đúng số bộ 71.0% chỉ từ bộ rập (eval-200); 1.31% và 79.1% khi thêm kết quả 5 s đầu của kas (kiểm định chéo 400 bộ). Đây là cải thiện nhỏ nhưng có ý nghĩa thống kê so với ước lượng đơn giản.",
    "**5. Độ bền.** 0 nghiệm không hợp lệ trong 400 lượt dev-200 và trong mọi lượt kas được báo cáo; thời gian tối đa 97.1 s (giới hạn 120 s); RAM đỉnh ≈ 108 MB; 20/20 instance hình tròn và 18/18 instance robustness hợp lệ; xuất DXF khứ hồi.",
    "**6. Giá trị kinh doanh (giả định minh họa).** Chi phí vận hành cỡ 2.5 triệu đồng/tháng cho một máy 8 nhân; tiết kiệm ước tính 43.5–220 triệu đồng/tháng ở các kịch bản giả định; cần pilot 2–4 tuần để kiểm chứng.",
  ]);
  P("**Giới hạn (nói thẳng).** (i) Mọi kết quả tối ưu là một seed, một máy (Apple M1 Pro); (ii) cải tiến M9 (khối 3–4 bộ + pha B) không có ý nghĩa thống kê trên dev-200 (12/180/8, p = 0.50); (iii) mức 0.90 nằm ngoài tầm: không lần chạy sparrow 20 phút nào đạt; (iv) canh sợi {0°, 180°} làm mất 3.0% số bộ; (v) các phương pháp truyền thống là bản tự cài, chưa so với phần mềm CAD thương mại; (vi) AI dự báo hơn ước lượng đơn giản 0.84·UB chỉ khiêm tốn, và việc chọn cấu hình bằng học máy (C1) không có ích; (vii) kiểm tra độc lập trên 150 instance mới (fresh150) được báo cáo ở mục 4.12, số liệu cập nhật khi kas chạy xong.");
  P("**Cách đọc báo cáo.** Mỗi khẳng định được gắn nhãn {{ĐO}} (đã đo, có nguồn tệp), {{GT}} (giả thuyết hoặc ước lượng chưa kiểm chứng), {{GĐ}} (giả định đầu vào do nhóm đặt) hoặc {{TK}} (thiết kế cho tương lai). Kết quả âm tính được báo cáo đầy đủ ở mục 6 vì chúng là bằng chứng cho các lựa chọn thiết kế.");

  // ------------------------------------------------------------------ 1
  H1("Bài toán và dữ liệu");
  H2("Luật chơi và chỉ số đánh giá");
  P("Một instance cho một “bộ” gồm 6–16 loại mảnh (đa giác, có thể lõm, hoặc hình tròn khai báo bằng bán kính nguyên) với số lượng mỗi loại 1–4. Cần xếp n bản sao hoàn chỉnh của bộ lên tấm vải 6000 × 1500 mm, cho phép xoay tự do và không lật, khe giữa hai mảnh bất kỳ tối thiểu 1 mm, trong 120 s mỗi instance. Chỉ cần một cặp mảnh vi phạm thì nghiệm bị tính n = 0.");
  P("**Chỉ số.** n/UB, trong đó UB = ⌊L·W / A_bộ⌋ là cận trên theo diện tích (L·W = 9·10⁶ mm²). UB không đạt được vì còn khe cắt và hình học; trung bình theo instance của n/UB được dùng xuyên suốt, và “1 điểm” nghĩa là 0.01 n/UB. Lưu ý Σn/ΣUB khác trung bình của tỉ số: trên dev-200, Σn = 3797 và ΣUB = 4485 cho 0.8466, trong khi trung bình theo instance là 0.8438. Báo cáo này luôn dùng trung bình theo instance trừ khi nói khác.");
  H2("Bối cảnh nghiên cứu");
  P("Trong hệ phân loại của Wäscher và cộng sự {cite:wascher2007}, đây là bài toán cắt–xếp hình hai chiều với mảnh bất quy tắc; các tổng quan về hình học nesting {cite:bennell2008} và mô hình toán {cite:leao2020} cho thấy bài toán thuộc lớp NP-khó, nên thực tế phải dùng heuristic. Nhánh kinh điển dùng đa giác không vừa (No-Fit Polygon) và xếp dần kiểu Bottom-Left-Fill {cite:burke2006,burke2007} hoặc thuật toán xây dựng TOPOS {cite:oliveira2000topos}; các phương pháp này đặt mỗi mảnh một lần nên chất lượng phụ thuộc mạnh vào thứ tự. Hướng hiệu quả nhất hiện nay cho strip packing cho phép chồng lấn tạm thời rồi tối thiểu hóa chồng lấn {cite:egeblad2007,imamichi2009,umetani2009}; sparrow {cite:gardeyn2025sparrow}, xây trên bộ phát hiện va chạm jagua-rs {cite:gardeyn2026jagua}, là phương pháp mã nguồn mở đạt kỷ lục trên các bộ chuẩn ESICUP {cite:esicupdatasets}.");
  P("**Vì sao các con số công bố không so trực tiếp được.** Theo bảng kết quả của Gardeyn và cộng sự (giới hạn 20 phút, 3 luồng), sparrow đạt mật độ trung bình 91.73% (TROUSERS), 89.66% (SHIRTS) và 78.26% (SWIM). Các bộ chuẩn này không có khe cắt 1 mm, chỉ cho xoay 0°/180°, có tối đa khoảng 100 mảnh và được chạy 20 phút; đề thi yêu cầu khe 1 mm, xoay tự do, 120 s và khoảng 480 mảnh mỗi instance. Do đó nhóm không đặt các số 89–92% cạnh mật độ ≈ 0.83 của kas (mục 4.8) mà so trực tiếp kas với sparrow chạy cùng máy, cùng ràng buộc (mục 4.4). Chính các tác giả sparrow nêu rằng thuật toán thiếu cơ chế nhận ra và lặp lại các cụm mảnh nhỏ trong instance đồng nhất {cite:gardeyn2025sparrow}; một bố cục gồm n bộ giống hệt nhau chính là trường hợp này. Theo khảo sát tài liệu của nhóm (không phải khảo sát có hệ thống), chưa có công bố nào khai thác tường minh tính lặp của bộ sản phẩm trong strip packing bất quy tắc; đây là nhận định từ tìm kiếm tài liệu, không phải khẳng định tuyệt đối. Về nhu cầu thực tế, lãng phí vải ở công đoạn cắt được ước tính khoảng 15% trong một tổng quan có bình duyệt {cite:elshishtawy2021}, và một tài liệu thương mại nêu 10–20% {cite:lectra2025waste} (nguồn thương mại, chỉ mang tính tham khảo).");
  H2("Phân tích bộ dữ liệu huấn luyện công khai");
  P("Bộ huấn luyện công khai gồm 1000 instance, mọi instance đều có tấm vải 6000 × 1500 mm và toạ độ tối đa 3 chữ số thập phân. Nhóm thống kê trước khi thiết kế thuật toán ({tab:ds}); mọi đa giác đều hợp lệ (0 lỗi, 0 lỗ, toàn bộ ngược chiều kim đồng hồ).");
  table("ds", "Thống kê bộ dữ liệu huấn luyện công khai (1000 instance).", [3300, 6054], [
    ["Đại lượng", "Giá trị"],
    ["Số loại mảnh / tổng số mảnh", "11 593 loại; 24 974 mảnh (gộp theo số lượng của mọi bộ)"],
    ["Loại mảnh mỗi bộ", "6–16; mảnh mỗi bộ 9–40, trung vị 25"],
    ["Số đỉnh mỗi đa giác", "4–96, trung vị 36 (trung bình 40.3)"],
    ["Độ lồi (diện tích/bao lồi)", "trung vị 0.935; 35.3% loại mảnh là lồi; số đỉnh lõm trung vị 10"],
    ["Diện tích một loại mảnh (mm²)", "trung vị 7925; min 96; max 95 041"],
    ["Cạnh ngắn nhất của đa giác", "trung vị 1.60 mm; 4762 loại có cạnh < 1 mm; 649 loại có cạnh < 0.1 mm"],
    ["Cận trên UB (diện tích)", "6–44, trung vị 21, trung bình 22.5"],
    ["Số mảnh trên bố cục tại UB", "180–1428, trung vị ≈ 480"],
    ["Cặp mảnh đồng dạng", "25 bộ có mảnh đồng dạng sau xoay; 14 bộ có cặp đối xứng gương"],
    ["Mảnh không vừa tấm vải", "0 (min width > 1500 mm: 0; đường kính > 1500 mm: 0)"],
  ], { center: [] });
  SRC("results/dataset_analysis/summary.json; research/02_dataset_analysis.md; docs/proposal/numbers_v2.json.");
  P("Hai phát hiện của phân tích này định hướng thiết kế: (a) bố cục tại UB gồm cỡ 480 mảnh, vượt xa quy mô 100 mảnh của các bộ chuẩn nesting trong văn liệu {{ĐO}}; (b) vì chỉ có một bộ lặp lại n lần, một bố cục tốt có thể được xem như chuỗi các khối nhỏ lặp lại. Phần (b) là cơ sở của KAS (mục 3).");
  fig("hist", "../../../results/dataset_analysis/histograms.png", 8200, "Phân bố số mảnh, số loại mảnh, diện tích và độ lồi của bộ dữ liệu huấn luyện (histograms).", "results/dataset_analysis/histograms.png (sinh bởi experiments/dataset_analysis/analyze_dataset.py).");

  H2("Các tập dữ liệu và giao thức tách tập");
  P("Để tránh nhầm lẫn giữa tập dùng để chỉnh thuật toán và tập dùng để báo cáo, nhóm khoá trước cách chia (phân tầng, seed 42, lưu trong `split.json`).");
  table("splits", "Các tập dữ liệu và vai trò.", [1450, 1350, 6554], [
    ["Tập", "Kích thước", "Vai trò và ghi chú"],
    ["mini_30", "30", "Tập con của dev; vòng lặp nhanh để loại ý tưởng (một lượt 100 s ≈ 50 phút). Đã dùng để tinh chỉnh nên số trên mini_30 lạc quan hơn."],
    ["dev-200", "200", "Toàn bộ tập dev (20% của 1000), chia phân tầng, seed 42; chứa mini_30. Dùng để tinh chỉnh ngưỡng và xác nhận."],
    ["eval-200", "200", "Lấy mẫu (seed 20261214) từ 800 instance giữ lại; khoá trước khi xem kết quả; chỉ chạy kas mặc định, một seed, dùng cho xác nhận cuối."],
    ["fresh150", "150", "Lấy mẫu (seed 20261216) từ 600 instance giữ lại còn lại, chưa từng chạy; chỉ dùng để kiểm tra bộ dự báo AI đúng một lần (mục 4.12 và 5)."],
    ["synthetic_q0", "18", "Bộ tổng hợp kiểm tra độ bền: hình tròn, 30 loại, 256 đỉnh, toạ độ lệch 1e5, cạnh gần suy biến. Chỉ để đo tính hợp lệ, không để tinh chỉnh."],
    ["synthetic_circles", "20", "Bộ tổng hợp có hình tròn (tỉ lệ diện tích tròn 0–100%, bán kính 20–740) và 2 instance đối chứng không có tròn."],
  ], { center: [1] });
  SRC("results/dataset_analysis/split.json, eval200.json, fresh150.json; data/synthetic_q0/descriptions.json; data/synthetic_circles/ (kèm generate.py); research/exp_circles_setup.md.");
  P("**Giao thức chống rò rỉ (leakage).** (1) mini_30 và dev-200 dùng để thiết kế; eval-200 chỉ được chạy khi cấu hình cuối đã đóng băng và chỉ một lần; (2) mô hình AI được huấn luyện chỉ trên dev-200 (đánh giá một lần trên eval-200), rồi sau khi eval-200 đã bị “nhìn” nên không còn là tập kiểm tra, nhóm chuyển sang kiểm định chéo lặp trên 400 bộ và đóng băng mô hình (SHA256 ghi trước) trước khi fresh150 kết thúc; (3) so sánh với sparrow chỉ chạy trên dữ liệu dev mà kas đã được tinh chỉnh còn sparrow thì không, nên đây là phép so sánh có lợi cho sparrow về độ rò rỉ; (4) nhãn của các bộ tổng hợp không được dùng để tinh chỉnh tham số.");
  P("**Bộ test ẩn.** Đề nêu bộ test ẩn có thể khác phân phối (đa giác tới 256 đỉnh, hình tròn, tới 30 loại mảnh). dev-200 và eval-200 đều lấy từ phân phối của tập huấn luyện nên không bao phủ sự dịch chuyển đó; các bộ tổng hợp chỉ cung cấp bằng chứng về tính hợp lệ, không về chất lượng.");

  // ------------------------------------------------------------------ 2
  H1("Hành trình nghiên cứu");
  P("Nhóm không thử thuật toán ngẫu nhiên mà đi theo chuỗi giả thuyết → thí nghiệm → số đo → quyết định. {tab:journey} liệt kê các bước theo thứ tự thời gian; {fig:chain} là bản đồ trực quan. Câu chuyện có ba giai đoạn.");
  H2("Giai đoạn 1: các phương pháp kinh điển dừng ở 0.75–0.80");
  P("Ba họ phương pháp tự cài trên mini_30 ngân sách 120 s: xây dựng bằng No-Fit Polygon và Bottom-Left-Fill (A), ghép module tuần hoàn (B) và tối thiểu hóa chồng lấn tự cài (C) cho n/UB lần lượt 0.7626 (0.779 khi thêm tìm kiếm cục bộ), 0.794 và 0.755. Cả ba cùng một chế độ thất bại: mỗi mảnh được đặt một lần theo luật tham lam và hầu như không được dời lại. Sparrow, bộ giải tối thiểu hóa chồng lấn hiện đại nhất, cho 0.803 trong lượt tham chiếu cũ (2 luồng, 120 s, nên chỉ là cận dưới). Hai ý tưởng cải tiến bằng khởi tạo nóng (H1: 0.797) và “mảnh lớn trước, mảnh nhỏ lấp lỗ” (H2: 0.793) không vượt module tiling đáng kể.");
  H2("Giai đoạn 2: khai thác cấu trúc lặp của bộ (KAS)");
  P("Bước ngoặt là quan sát rằng sparrow được thiết kế cho vài chục đến khoảng trăm mảnh, trong khi một bố cục có ≈ 480 mảnh gồm n bản sao của cùng một bộ. H3a nén khối 1–4 bộ bằng sparrow rồi ghép bằng quy hoạch động: 0.838, hơn sparrow nguyên bản 18/12/0 trên mini_30. H3e dồn ngân sách vào khối lặp (nhiều seed song song, ghép thêm bản xoay 180°): 0.8471. Kết quả đo độ nhạy cho thấy mỗi 1% khối hẹp hơn tương ứng ≈ +1 điểm n/UB, nên toàn bộ công sức sau đó nhắm vào chiều rộng của khối.");
  P("Nhóm cài lại bằng Rust (kas) với kill criterion đặt trước ngày 15/12: nếu chưa tái hiện được ≥ 600 bộ trên mini_30 với 0 nghiệm lỗi thì quay về đường Python. Cổng 2 replay khối H3e bằng DP Rust trùng n trên 30/30 instance; ACC-2 (`kas --time 100`) đạt 601 bộ, n/UB 0.8502, 0 lỗi, nên kas trở thành đường chính thức. Một lần máy Mac ngủ làm vài lượt đo ngoài dài 102–663 s; nhóm tra nhật ký pmset, xác nhận đồng hồ của bộ giải dừng khi máy ngủ và thêm watchdog theo `SystemTime` (mục 3.8).");
  H2("Giai đoạn 3: xác nhận trung thực và các hướng bị loại");
  P("Cải tiến M9 (thêm khối 3–4 bộ và pha B nhắm bộ thứ n+1) cho +2.5 bộ trên mini_30 nhưng nằm trong nhiễu seed, nên nhóm chạy cả dev-200: 12/180/8, +0.0002 n/UB, p = 0.50, tức không có ý nghĩa. Phân tích nguồn mất mát (loss anatomy) cho thấy 12.0 trong 17.6 điểm mật độ mất nằm bên trong khối; mọi cách thu hồi bằng cấu trúc (ăn khớp ở ranh giới, khối tuần hoàn, lấp lỗ, nén có mục tiêu) đều âm tính. Nhóm dừng ở M9 như cấu hình mặc định, công bố 0.844/0.842 và đóng khung phần còn lại như giới hạn đã đo. Đây là điểm quan trọng với người đánh giá: các số cuối không được chọn sau khi nhìn tập giữ lại.");
  table("journey", "Dòng thời gian giả thuyết và quyết định (mini_30 nếu không ghi khác; n/UB trung bình).", [820, 2200, 3550, 2784], [
    ["Mã", "Giả thuyết / thí nghiệm", "Kết quả", "Quyết định"],
    ["E001–E002", "Thống kê dataset; thử checker demo", "UB 6/21/44; 0 đa giác lỗi; ngưỡng khe 0.999999; checker báo sai (mục 3.6)", "Dựng validator chính xác và lớp an toàn"],
    ["A", "NFP + Bottom-Left-Fill, 4–16 góc", "0.7626 (R4, theo diện tích, < 11 s); 0.779 với tìm kiếm cục bộ 117 s", "Bỏ hướng xây dựng tuần tự"],
    ["B", "Module tiling (khối chu kỳ)", "0.794 (120 s); m = 4 ở 40 s: 0.797", "Baseline mạnh nhất nhóm truyền thống"],
    ["C", "Tối thiểu hóa chồng lấn tự cài", "0.755 (4 góc); liên tục 0.719", "Bỏ; dùng sparrow thay thế"],
    ["D", "Sparrow nguyên bản làm tham chiếu", "0.803 (2 luồng, 120 s); 600 s (4 instance): +1 bộ ở 2, 0 ở 2", "Dùng làm lõi nén khối"],
    ["H1", "Khởi tạo nóng + nén lại", "0.797 so với 0.794 (+0.003)", "Không đáng kể"],
    ["H2", "Mảnh lớn trước, lấp lỗ sau", "0.793; 1/3/26 so với B", "Âm"],
    ["H3a", "Nén khối k = 1–4 bộ + DP", "0.838; 18/12/0 so với sparrow 0.803", "Giữ: ý tưởng KAS"],
    ["H3b/H3d", "n+1 bộ bằng khởi tạo nóng từ H3a; khối ăn khớp ở ranh giới", "H3b 0/23; H3d 0/6, b ≈ −4.7 mm", "Âm; tự đính chính giả thuyết “ranh giới tốn 50–190 mm”"],
    ["LNS/GHFI", "Nén cục bộ cửa sổ cạnh khe; dời mảnh nhỏ vào lỗ", "LNS 35 s: 0/8; 300 s: 1/8; GHFI 0/30", "Âm; bỏ"],
    ["H3e", "Dồn tính toán vào khối lặp", "0.8471 (600 bộ)", "Giữ"],
    ["H3f", "Xoay 180° khối; nén nóng đuôi", "0.8479; +warm 0.8503; trần ≈ 2× tính toán 0.8529", "Giữ rot180"],
    ["E1", "Song song cấp job hay cấp worker", "8×1 rộng hơn 4×2 trung bình +0.69%", "Giữ 4 job × 2 luồng"],
    ["Rust ACC-2", "Cài lại bằng Rust (kill 15/12)", "601 bộ, 0.8502, 0 lỗi, wall 80.4 s", "kas là bộ giải chính thức"],
    ["Q4/M9", "Khối 3–4 bộ + pha B", "mini_30: +2.5 bộ (nhiễu); dev-200: 12/180/8, p = 0.50", "Giữ làm mặc định, không tuyên bố cải thiện"],
    ["P1, S, C1, C2", "Khối tuần hoàn; đua seed; chọn cấu hình bằng ML; nén có mục tiêu", "Đều âm (mục 6)", "Dừng; trần là chất lượng nén khối"],
    ["A0, E-A", "So sánh cùng điều kiện với sparrow", "+5.3 đến +9.8 điểm; 87/25/1 trên 113", "Bằng chứng chính"],
    ["AI", "Dự báo vải/bộ; hai giai đoạn", "1.89% → 1.31% sai số", "Dùng cho báo giá, không thay kas"],
  ], { size: 17, center: [0] });
  SRC("logs/experiment_log.md; research/exp_*.md; research/09_master_plan.md; docs/proposal/btc_build/content_b.js (bảng tổng hợp, đã được kiểm lại ở research/13_proposal_audit.md).");
  fig("chain", "diag_e_chain.png", 6000, "Chuỗi lập luận nghiên cứu: giả thuyết, thí nghiệm, kết quả, quyết định; hộp xanh lá là kết quả dương, hộp đỏ là kết quả âm đã loại bỏ.", "docs/proposal/fig_v2/diag_e_chain.png (sinh bởi docs/proposal/make_diagrams.py).");
  fig("methods", "figA_method_bar.png", 7800, "n/UB trung bình trên mini_30 của các phương pháp, theo thứ tự thời gian phát triển. Các thanh baseline/sparrow dùng 120 s, 2 luồng (lượt tham chiếu cũ); kas dùng --time 100, 8 luồng. Không so được trực tiếp với phép so sánh cùng điều kiện ở mục 4.4.", "docs/proposal/fig_v2/figA_method_bar.png.");
};
