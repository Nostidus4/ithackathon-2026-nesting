// Section 3: KAS-AI system
module.exports = function (c) {
  const { P, B, NUM, H1, H2, H3, table, box, fig, SRC, gap } = c;
  H1("Hệ thống KAS-AI");
  H2("Kiến trúc tổng thể");
  P("KAS-AI là một chuỗi liên tục từ báo giá đến cắt ({fig:system}). Giá trị của giải pháp dựa trên ba ý tưởng: (i) **khai thác bộ lặp** (KAS): bố cục của n bộ giống hệt nhau là chuỗi các khối nhỏ nén bằng sparrow rồi ghép bằng quy hoạch động; (ii) **khai thác quỹ đạo anytime**: kas ghi nghiệm hợp lệ tốt nhất mỗi khi cải thiện, nên nghiệm sau 5 s cùng đặc trưng của bộ rập đủ để dự báo kết quả 100 s; (iii) **AI và tối ưu bổ trợ nhau**: AI nhanh (≈ 1 ms) nhưng xấp xỉ (sai số 1.3–1.9% vải/bộ) phục vụ báo giá và mua vải, còn KAS cho nghiệm hợp lệ để cắt.");
  fig("system", "fig_kasai_system.png", 8800, "Hệ thống KAS-AI từ bộ rập đến sơ đồ cắt theo trục thời gian. Các con số là kết quả đo (mục 4 và 5); khung nét đứt là hướng phát triển, chưa đo.", "docs/proposal/fig_v2/fig_kasai_system.png (docs/proposal/btc_build/make_system_fig.py).");
  P("**Nguyên tắc thiết kế: dự phòng nhiều tầng.** Ở tầng bộ giải, nghiệm dự phòng hợp lệ (shelf) có sau < 1 s, rồi nghiệm KAS tốt dần, và mọi nghiệm đều qua validator trước khi ghi, nên bị ngắt lúc nào cũng có nghiệm hợp lệ. Ở tầng dự báo, báo giá sơ bộ ≈ 1 ms; sau 5 s, AI hai giai đoạn trả lời ngay cho đơn có độ tin cậy cao; đơn không chắc tự động chờ kết quả đầy đủ; mua vải theo dự báo conformal có tỉ lệ thiếu vải đặt trước (mục 5). Bảng tầng dự phòng đầy đủ ở mục 3.8.");

  H2("Quan sát cốt lõi và sáu thành phần của KAS");
  P("Bố cục tối ưu của n bộ giống hệt nhau xấp xỉ là chuỗi các khối nhỏ (1–4 bộ) được nén rất chặt rồi ghép nối tiếp theo chiều dài tấm ({fig:compose}). Phép ghép không thêm hao hụt so với các khối đứng riêng: trên 30 nghiệm ACC-2, mật độ trung bình theo chiều rộng của các khối đứng riêng là 0.8285 còn của bố cục đã ghép là 0.8288 {{ĐO}} (mục 4.8). Do đó công sức tính toán nên dồn vào chất lượng của vài khối lặp lại và ghép chúng tối ưu, thay vì tối ưu trực tiếp khoảng 480 mảnh.");
  fig("compose", "diag_b_compose.png", 7600, "Nguyên lý khối–ghép trên set_000278 (bố cục thật do kas sinh; mỗi màu là một loại mảnh): nén một khối k bộ, ghép khối bằng DP theo chiều dài 6000 mm, đuôi quyết định số bộ n.", "docs/proposal/fig_v2/diag_b_compose.png (bố cục thật từ một lượt `kas --time 100`).");
  NUM("**Phân rã theo bộ.** Tách bài toán thành các khối gồm k bộ (k = 1…4, tức 9–160 mảnh), mỗi khối được nén bằng thuật toán tối thiểu hóa chồng lấn (sparrow/jagua-rs) trong vùng quy mô mà thuật toán này được thiết kế.", 1);
  NUM("**Ghép khối bằng quy hoạch động.** Các khối (hướng 0° và bản xoay 180°) được trượt cứng sát nhau tới khe 1 mm; việc chọn chuỗi khối là bài toán ba lô một chiều theo chiều dài, giải chính xác bằng DP (mục 3.3).", 1);
  NUM("**Dồn tính toán vào khối lặp, song song thật.** Pha A (80% thời gian): 4 job chạy đồng thời (k = 2, 1, 3, 4; mỗi job 2 luồng), mỗi job chia 50/50 giữa khám phá và nén; mọi lợi ích về chiều rộng khối được nhân n/k lần.", 1);
  NUM("**Nhắm vào bộ thứ n+1 (pha B).** Khi phần thiếu e của phương án n+1 bộ rẻ nhất nhỏ (e ≤ 0.5% chiều dài), thời gian còn lại dùng để nén nóng các khối dùng nhiều nhất tới chiều rộng mục tiêu.", 1);
  NUM("**Hậu xử lý an toàn theo checker.** Kẹp biên, xoay vi mô để phá song song tuyệt đối, kiểm tra bằng validator chính xác trước khi ghi (mục 3.6–3.7).", 1);
  NUM("**Một tiến trình Rust, luôn có nghiệm.** Điều phối, DP, validator, ghi file nằm trong một binary tự chứa; nghiệm tốt nhất luôn được ghi nguyên tử (mục 3.8–3.9).", 1);

  H2("Quy hoạch động ghép khối (hình thức hóa)");
  P("**Phần chính xác và phần xấp xỉ.** Bước ghép là tối ưu chính xác trong một mô hình rõ ràng; phần xấp xỉ (heuristic) nằm ở chất lượng nén từng khối.");
  box("Mô hình DP", [
    "**Thư viện khối** gồm m khối (mỗi khối b có k_b bộ, bề rộng w_b theo trục dài của tấm, gồm cả bản xoay 180°). Với hai khối a, b liền kề, d(a, b) là độ dời cứng nhỏ nhất của b theo trục dài sao cho khe giữa mọi cặp mảnh thuộc hai khối ≥ 1.003 mm (tìm bằng trượt từng bước 3 mm rồi chia đôi 14 lần).",
    "**Chuỗi khối** (b₁, …, b_s) có tổng chiều dài ℓ = Σ_{i<s} d(b_i, b_{i+1}) + w_{b_s} và tổng số bộ K = Σ k_{b_i}. DP tính g(K, b) = chiều dài nhỏ nhất của một chuỗi có K bộ kết thúc bằng khối b: g(K, b) = min_a [ g(K − k_b, a) − w_a + d(a, b) + w_b ], với K ≤ UB + 2.",
    "**Chọn nghiệm.** n = max{ K : min_b g(K, b) ≤ L }, L = 6000 mm. Độ phức tạp O(K_max · m²), tính trong ≤ 0.011 s mỗi instance. Bố cục thật được lắp lại (mỗi khối trượt sát hợp mọi khối đã đặt) và kiểm tra; nếu vượt L thì lùi về K nhỏ hơn, tối đa 3 lần; với bố cục rất dài chỉ xét các mảnh gần mép phải để kịp thời gian.",
    "**Giới hạn của tính tối ưu.** DP tối ưu trong mô hình độ dời cộng tính theo cặp liền kề; khi lắp thật, khối thứ ba có thể ăn khớp với khối thứ nhất nên bố cục thật có chiều dài ≤ mô hình (Rust chọn theo extent nhỏ nhất, xmax Rust thường nhỏ hơn hoặc bằng Python).",
  ]);
  P("Cổng kiểm tra 2 của việc cài DP bằng Rust: replay thư viện khối H3e đã lưu cho **30/30 instance trùng n với bản Python** (tổng 600 bộ) và 601/601 khi có bản xoay 180° (kiểm lại bằng validator Python và node oracle: 30/30 hợp lệ), thời gian compose ≤ 0.011 s mỗi instance {{ĐO}}.");
  SRC("research/exp_kas_gate2.md; results/bench/kas_gate2/; kas/crates/kas-compose.");

  H2("Bộ điều phối (scheduler)");
  table("sched", "Lịch chạy của kas trong ngân sách --time T (T = 100 s trong mọi thí nghiệm; mặc định của CLI là 110 s).", [1700, 7654], [
    ["Pha", "Nội dung"],
    ["0 (< 1 s)", "Nghiệm dự phòng shelf hợp lệ ghi ngay (4 bộ ở 0.01 s trên set_000278)."],
    ["A (0 → 0.8·T)", "4 job × 2 luồng: khối k = 2, 1, 3, 4 (cấu hình cơ sở `--no-k34`: k = 2, 1, 2, 1 với hai seed). Mỗi job: 50% khám phá, 50% nén. Sau mỗi cải thiện (tối đa mỗi 1.5 s): compose = DP + rot180 + lắp + kiểm tra, ghi nghiệm nếu n lớn hơn."],
    ["B (→ T − 3 s)", "Khi mọi job pha A xong: tính phương án n+1 rẻ nhất và phần thiếu e so với L; nén nóng (warm start, không khám phá) các khối dùng nhiều nhất, mỗi job một slot, tới hạn chót; kích hoạt khi e ≤ 0.5% L."],
    ["Dự trữ 3 s", "Job kết thúc ở T − 3 s; compose cuối, finalize và ghi file ≈ 0.1 s; wall tối đa quan sát 97.1–97.5 s ở T = 100."],
    ["Thích ứng luồng", "≥ 8 luồng: 4 job × 2; 4–7: 2–3 job; 2–3: 2 job × 1 luồng; 1: tuần tự k = 1 (40%) rồi k = 2 (60%); ≥ 16: tối đa 8 job."],
  ], { size: 18 });
  SRC("research/exp_kas_m9.md §2; research/exp_kas_gate2.md §2; kas/crates/kas/src/sched.rs.");
  P("**Vì sao 4 job × 2 luồng.** Thí nghiệm E1 (6 instance mini_30, 3 lần lặp, 648 lượt chạy sparrow, 0 lỗi) so ba cách chia 8 luồng ở T = 40 s: chênh lệch cặp độ rộng khối tốt nhất của nhóm 8×1 so với 4×2 là +0.0069 [+0.0038, +0.0101] (8×1 hẹp hơn chỉ ở 9/36), 2×4 so với 4×2 là +0.0006 [−0.0026, +0.0038] không phân biệt được. Giả thuyết “song song cấp job hơn cấp worker” không được ủng hộ; chọn 4 × 2 {{ĐO}}. Hạn chế: máy không yên tĩnh (tải 4–14), chỉ 6 instance, chỉ T = 40 s.");
  SRC("research/exp_E1_parallelism.md; results/bench/e1/e1_summary.txt.");

  H2("Xử lý hình tròn");
  P("Mảnh tròn không được đưa trực tiếp cho sparrow mà được thay bằng đa giác đều ngoại tiếp m = 48 cạnh (đỉnh ở bán kính r/cos(π/m), đặt tâm tại trọng tâm để xoay quanh tâm đúng nghĩa; m tăng theo bước 8 khi đường kính vượt bề rộng tấm). Diện tích đa giác lớn hơn hình tròn m·tan(π/m)/π − 1 ≈ 0.14% với m = 48 (tính lại trong báo cáo này). Vì hình tròn thật nằm trong đa giác, khe ≥ 1.003 mm giữa các đa giác kéo theo khe thật ≥ 1.003 mm; đầu ra và validator dùng hình tròn chính xác (đầu ra dùng `center` thay cho `vertices`, theo đặc tả của đề). Hạn chế: m chưa tinh chỉnh; các thí nghiệm hình tròn chỉ đo (mục 4.9).");

  H2("Lớp an toàn và phát hiện lỗi báo sai của checker demo");
  P("Khi đối chiếu với checker demo của ban tổ chức (một worker JavaScript chạy cục bộ qua node, dùng làm oracle), nhóm phát hiện một lỗi báo sai: hàm kiểm tra giao đoạn thẳng, khi hai đoạn song song (|cross| ≤ 1e-12), rơi vào nhánh “collinear” chỉ kiểm tra một đầu mút có nằm trong hộp bao của cả hai đoạn hay không, **không** kiểm tra hai đoạn có cùng một đường thẳng. Hai cạnh xiên song song nhưng cách nhau vài mm (hộp bao chồng nhau) bị coi là cắt nhau, kéo theo `GAP_VIOLATION` dù khoảng cách thật ≥ 1.04 mm. Vì một lỗi làm cả nghiệm thành n = 0, đây là rủi ro lớn; lỗi xảy ra với hai bản sao cùng loại ở cùng góc xoay hoặc lệch đúng 180°, tức đúng cấu trúc lặp của bài toán.");
  P("**Cách khắc phục.** Xoay vi mô quanh trọng tâm một góc Δ ≈ 1e-8…5e-8 rad để phá song song tuyệt đối (khi đó cross ≈ |a||b|·sin Δ ≫ 1e-12; dịch chuyển đỉnh ≤ R·Δ ≤ 1.5e-5 mm), kẹp biên nếu bbox vượt tấm, kèm bước phòng ngừa (preventive jitter): mỗi mảnh nhận một Δ trong [1e-8, 5e-8] với 41 mức cách nhau 1e-9, tô màu tham lam để các mảnh có bbox gần nhau không trùng mức. Chỉ chấp nhận khi **cả hai** checker (validator chính xác và oracle) đều hợp lệ. Lớp này nằm trong `kas-core` (mô-đun an toàn) nên mọi đầu ra của kas đều đi qua nó.");
  table("fp", "Số nghiệm bị checker demo loại (báo sai) trên mini_30, trước và sau sửa; validator chính xác không loại nghiệm nào (mọi cặp bị báo có khoảng cách thật ≥ 1.04 mm).", [3500, 1900, 1900, 2054], [
    ["Họ phương pháp (kết quả tốt nhất của họ)", "Bị loại trước sửa", "Bị loại sau sửa", "Validator chính xác loại"],
    ["A: NFP + BLF", "30/30", "0", "0"],
    ["C: tối thiểu hóa chồng lấn tự cài", "22/30", "0", "0"],
    ["sparrow nguyên bản", "3/30", "0", "0"],
    ["KAS-H3a (Python)", "2/28", "0", "0"],
    ["H2", "1/30", "0", "0"],
    ["B: module tiling", "0/30", "0", "0"],
  ], { center: [1, 2, 3] });
  SRC("docs/proposal/numbers_v2.json (computed.demo_checker_rejections); research/exp_oracle_repair.md; results/bench/oracle_repair_summary.csv; src/nesting/oracle_repair.py.");
  P("{{ĐO}} Trong phép so sánh 113 instance ở 100 s, kas không có cảnh báo nào của checker demo; sparrow có 14 cảnh báo giả, đều được sửa còn 0 nghiệm không hợp lệ (mục 4.5). {{GT}} Chưa rõ checker chấm thật có dùng cùng hàm hay không; nhóm sẽ hỏi ban tổ chức (chưa có trả lời), và lớp an toàn là biện pháp phòng ngừa cho trường hợp đó.");

  H2("Validator độc lập");
  P("Validator chính xác (số thực 64 bit) kiểm tra: mỗi mảnh là bản sao cứng của mảnh gốc (xoay + dời, không lật), nằm trong tấm vải, khoảng cách giữa mọi cặp mảnh ≥ 1 mm theo khoảng cách đỉnh–cạnh (có hỗ trợ hình tròn, khoảng cách giữa hai hình tròn và tròn–đa giác), và đủ số lượng từng loại mảnh cho n bộ. Có hai bản cài đặt độc lập, Rust (`kas-core`, `kas validate`) và Python (`src/nesting/validate.py`), cộng oracle node (worker gốc của checker demo). Script `kas/scripts/check.sh --parity` đối chiếu cả ba. Kiểm tra thực nghiệm: mọi nghiệm được báo cáo ở mục 4 đều được kiểm bằng validator chính xác; các thí nghiệm A0, grain, eval-200, tròn và q0 còn được kiểm bằng oracle node (tệp `postcheck`/nhật ký tương ứng); dev-200 được kiểm bằng validator Rust trong 400 lượt.");

  H2("Dự phòng nhiều tầng");
  table("tiers", "Các tầng dự phòng của KAS-AI và bằng chứng kiểm tra.", [2250, 3650, 3454], [
    ["Tầng", "Cơ chế", "Bằng chứng"],
    ["Nghiệm tức thì", "Shelf hợp lệ ghi trong < 1 s; ghi nguyên tử, chỉ thay khi nghiệm mới qua validator và có n lớn hơn", "Replay set_000278: 4 bộ ở 0.01 s, 16 ở 0.12 s, 18 ở 1.65 s, 19 ở 57.1 s"],
    ["Hạn chót cứng", "Job dừng ở T − 3 s; watchdog theo `Instant` và `SystemTime` (thoát tại start + T + 1.5 s)", "Test `deadline_hard`: wall ≤ 8.6 s ở --time 8; wall tối đa 97.1–97.5 s ở T = 100"],
    ["Ngắt giữa chừng", "SIGTERM dừng mềm và compose lần cuối; SIGKILL: file luôn parse được và hợp lệ", "Test `kill_midway` ở 30/600/2500/4000 ms: SIGTERM thoát < 3 s"],
    ["Lỗi luồng", "Job panic được chạy lại với seed khác; thích ứng khi ít luồng", "Test `panic_injection` (n ≥ 20 vẫn hợp lệ); test số luồng 1, 2, 3, 5"],
    ["Đầu vào suy biến", "Guard: bỏ tìm kiếm nếu UB × mảnh/bộ > 40 000 hoặc > 1500 mảnh/bộ, giữ shelf", "Bộ q0: 18/18 hợp lệ (mục 4.9)"],
    ["Checker", "Lớp an toàn: xoay vi mô, kẹp biên, kiểm hai checker", "Mục 3.6; 0 nghiệm bị loại sau sửa"],
    ["Dự báo AI", "Báo giá 1 ms → AI hai giai đoạn sau 5 s cho đơn tin cậy cao → đơn không chắc chờ bộ tối ưu", "Mục 5.3 và 5.6"],
  ], { size: 18 });
  SRC("research/exp_kas_gate2.md; research/exp_kas_m9.md; research/exp_kas_exit_fix.md; results/bench/replay/; kas/crates/kas/tests/e2e.rs.");
  P("**Sự cố “kas thoát trễ” và bài học.** Ba lượt dev-200 có thời gian đo ngoài 102/435/663 s (set_000212, 400, 402). Nhóm tra nhật ký `pmset`: các lượt trùng Idle Sleep (23 s, 355 s) và Maintenance Sleep (567 s). Đồng hồ `Instant` trên macOS (mach_absolute_time) đứng yên khi máy ngủ nên log của kas (80 s) đúng, còn đồng hồ tường thực tế thì chạy tiếp. Đây không phải lỗi treo. Biện pháp: watchdog bổ sung theo `SystemTime`; chạy benchmark dưới `caffeinate -dims`; dùng thời gian trong log của solver. Nhóm đã bỏ một cáo buộc “lỗi nghiêm trọng” viết trước đó vì nó sai {{ĐO}}.");

  H2("Kỹ thuật triển khai");
  table("infra", "Hạ tầng triển khai và tái lập.", [2000, 7354], [
    ["Hạng mục", "Mô tả (nguồn đo ghi kèm)"],
    ["Phần cứng", "Laptop Apple M1 Pro, 8 lõi (6 hiệu năng + 2 tiết kiệm điện); không GPU, không cần mạng."],
    ["Ngôn ngữ, cấu trúc", "Rust stable, 4 crate: `kas-core` (I/O JSON, hình học, validator, lớp an toàn), `kas-blocks` (chạy sparrow/jagua-rs như thư viện trong cùng tiến trình), `kas-compose` (DP, ghép khối, pha B), `kas` (scheduler, đồng hồ, tín hiệu). Thêm `kas-bench` (validate-batch, safety-batch, replay)."],
    ["Kích thước binary", "1 521 232 byte (≈ 1.5 MB), `kas/target/release/kas`."],
    ["RAM", "Đỉnh 111 056 KB ≈ 108 MB (RSS thụ động trong toàn bộ 200 lượt eval-200) {{ĐO}}."],
    ["Luồng", "8 luồng = 4 job × 2 luồng; tự thích ứng số job theo số lõi."],
    ["Thư viện ngoài", "sparrow 0.3.0 (MIT, fork có ghi `PATCHES.md`, mọi sửa đánh dấu `// KAS:`) và jagua-rs 2.0.0 (MPL-2.0, dùng nguyên bản). Build offline: `cargo build --release --offline`."],
    ["Kiểm thử tự động", "Đơn vị + e2e: hạn chót cứng, ngắt giữa chừng, tiêm panic, số luồng 1/2/3/5, đầu vào suy biến, hình tròn, `--rotations 0,180`; `exit_time_within_budget` (thêm sau sự cố máy ngủ; nhật ký 15/12 ghi chưa chạy, không được tính là bằng chứng)."],
    ["Đầu ra", "JSON theo đề thi; DXF R12 (mm) qua `experiments/export/` (lớp SHEET, PIECES, LABELS)."],
    ["Dashboard", "Web tĩnh React/Vite (trang Câu chuyện, So sánh, Bố cục, Phân tích, Kiểm tra); không cần backend."],
  ], { size: 18 });
  SRC("kas/README.md; kas/crates/sparrow/PATCHES.md; results/bench/ram/rss_samples.tsv (đỉnh cột 3 = 111 056 KB); logs/experiment_log.md.");
  fig("pipeline", "diag_a_pipeline.png", 5600, "Sơ đồ xử lý của kas: tiền xử lý (tròn → đa giác ngoại tiếp), nghiệm dự phòng, pha A (4 job khối song song), thư viện khối, DP ghép, pha B, hậu xử lý an toàn, validator, ghi file.", "docs/proposal/fig_v2/diag_a_pipeline.png.");
};
