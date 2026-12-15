c.push(box([
  "**Tóm tắt.** (1) **Ý tưởng:** Kit-Aware Sparrow (KAS) khai thác việc n bộ rập giống hệt nhau: bố cục là chuỗi khối nhỏ (1–4 bộ), được nén chặt bằng sparrow rồi ghép tối ưu bằng quy hoạch động theo chiều dài tấm vải; bộ giải kas viết bằng Rust, chạy anytime và luôn xuất nghiệm hợp lệ.",
  "(2) **Kết quả xác nhận:** n/UB trung bình theo instance **0.844** trên 200 instance (dev-200: Σn = 3797 trên ΣUB = 4485), **0 nghiệm không hợp lệ trong 400 lượt chạy**, thời gian tối đa 97.1 s theo nhật ký bộ giải trên dev-200 (97.5 s ở trường hợp xấu nhất trong mọi thử nghiệm; giới hạn 120 s).",
  "(3) **Giá trị kinh tế** (30 instance mini_30, cùng máy, cùng 8 luồng): chỉ trong 10 giây, kas dùng ít hơn 4.7–8.0% vải cho mỗi bộ so với các phương pháp xếp truyền thống tự cài (NFP/BLF, module tiling) chạy tới 120 giây; ở 100 giây, ít hơn 6.3–7.7% so với truyền thống và 5.5–7.7% so với sparrow (SOTA 2025). Về chất lượng, kas hơn sparrow cùng điều kiện +5.3 đến +9.8 điểm n/UB ở 10–100 s và không thua instance nào trên mini_30; trên 113 instance ở 100 s, hơn +6.0 điểm, thắng/hòa/thua 87/25/1 (B2.5, B3.3).",
  "**Độ bền:** 20/20 instance hình tròn tổng hợp và 18/18 instance robustness cho nghiệm hợp lệ. *Lưu ý:* số liệu sơ bộ, một seed; giao thức chạy sparrow do nhóm thiết kế (B3.3); các hạn chế đầy đủ ở B3.11."]));
c.push(gap(80));
c.push(H2("B1. Tổng quan tình hình nghiên cứu trong và ngoài nước"));
c.push(H3("B1.1 Bài toán và phân loại"));
c.push(P(`Bài toán của đề thi là lập sơ đồ cắt vải (*marker making*): xếp nhiều bản sao của một "bộ" mảnh rập (đa giác có thể lõm, hoặc hình tròn), cho phép xoay tự do và không lật, lên tấm vải 6000 × 1500 mm, với khe cắt tối thiểu 1 mm giữa hai mảnh, sao cho số bộ hoàn chỉnh n lớn nhất. Trong hệ phân loại của Wäscher và cộng sự {cite:wascher2007}, đây là bài toán cắt–xếp hình hai chiều với mảnh bất quy tắc (*2D irregular nesting*, thuộc nhóm *irregular knapsack / cutting stock* với một loại bộ lặp lại n lần). Các tổng quan về hình học nesting {cite:bennell2008} và về mô hình toán {cite:leao2020} cho thấy bài toán thuộc lớp NP-khó; các mô hình quy hoạch nguyên chỉ giải được cho số mảnh nhỏ, nên thực tế phải dùng heuristic.`));
c.push(H3("B1.2 Phương pháp xây dựng và metaheuristic"));
c.push(P(`Nhánh kinh điển dựa trên đa giác không vừa (*No-Fit Polygon*, NFP) và chiến lược xếp dần như Bottom-Left-Fill (BLF) {cite:burke2006,burke2007}; thuật toán xây dựng TOPOS {cite:oliveira2000topos} gắn với các bộ dữ liệu may mặc TROUSERS, SHIRTS, SWIM {cite:esicupdatasets}. Các phương pháp này đặt mỗi mảnh một lần theo thứ tự đã chọn, nên chất lượng phụ thuộc mạnh vào thứ tự và được bọc bởi metaheuristic (mô phỏng luyện kim lai quy hoạch tuyến tính {cite:gomes2006}, v.v.). Trong thực nghiệm của nhóm (mục B3), các cách tiếp cận tự cài (xây dựng: NFP-BLF 0.7626, 0.779 khi thêm tìm kiếm cục bộ, module tiling 0.794; tối thiểu hóa chồng lấn: 0.755) dừng ở n/UB = 0.755–0.794 (UB là cận trên theo diện tích, xem B3.1).`));
c.push(H3("B1.3 Dòng tối thiểu hóa chồng lấn và hiện trạng (state of the art)"));
c.push(P(`Hướng hiệu quả nhất hiện nay cho strip packing là cho phép chồng lấn tạm thời rồi tối thiểu hóa: Egeblad và cộng sự {cite:egeblad2007} đề xuất tìm kiếm lân cận nhanh theo hướng này; Imamichi và cộng sự {cite:imamichi2009} dùng quy hoạch phi tuyến trong iterated local search; Umetani và cộng sự {cite:umetani2009} dùng guided local search (GLS) cho cực tiểu chồng lấn; các biến thể và mở rộng gồm {cite:leung2012,elkeran2013,wang2017,sato2019}. Gần đây, Gardeyn và cộng sự công bố *sparrow* {cite:gardeyn2025sparrow}, kết hợp GLS với bộ phát hiện va chạm *jagua-rs* {cite:gardeyn2026jagua} (mã nguồn mở: sparrow theo giấy phép MIT, jagua-rs theo MPL-2.0), hỗ trợ xoay liên tục và khoảng cách tối thiểu giữa mảnh, và cải thiện kỷ lục trên các bộ dữ liệu chuẩn.`));
c.push(P(`{tab:lit} tóm tắt mật độ sử dụng vải trung bình trên ba bộ dữ liệu may mặc của ESICUP {cite:esicupdatasets} theo bảng kết quả của Gardeyn và cộng sự {cite:gardeyn2025sparrow} (giới hạn 20 phút, 3 luồng; các số của phương pháp khác được trích lại từ bài này).`, { keepNext: true }));
c.push(TAB("lit", "Mật độ sử dụng vải trung bình E(ρ) (%) trên các bộ dữ liệu may mặc chuẩn (nguồn: Gardeyn và cộng sự, 2025, Table 2). Không có khe cắt, xoay 0°/180°."));
c.push(table([3100, 1100, 1700, 1700, 1755], [
  ["Phương pháp", "Nguồn", "TROUSERS", "SHIRTS", "SWIM"],
  ["Số loại / số mảnh", "", "17 / 64", "8 / 99", "10 / 48"],
  ["Leung và cộng sự (ELS)", cite("leung2012"), "88.29", "87.20", "74.10"],
  ["Elkeran (GCS)", cite("elkeran2013"), "89.02", "87.59", "74.49"],
  ["Wang và cộng sự (FLD)", cite("wang2017"), "89.17", "88.21", "74.66"],
  ["Sato và cộng sự (ROMA)", cite("sato2019"), "90.48", "87.62", "74.29"],
  ["**sparrow (trung bình 100 lần chạy)**", cite("gardeyn2025sparrow"), "**91.73**", "**89.66**", "**78.26**"],
  ["sparrow (tốt nhất từng đạt)", cite("gardeyn2025sparrow"), "92.62", "90.92", "79.83"],
], { center: [1, 2, 3, 4] }));
c.push(gap(80));
c.push(P("Lưu ý: mật độ 89–92% ở {tab:lit} không so sánh trực tiếp được với mật độ trung bình 0.83 của nhóm (B3.6): các bộ chuẩn không có khe cắt 1 mm, chỉ cho xoay 0°/180°, chạy 20 phút × 3 luồng và có tối đa khoảng 100 mảnh, trong khi đề thi yêu cầu khe 1 mm, xoay tự do, 120 s và khoảng 480 mảnh mỗi instance.", { run: { size: 22 } }));
c.push(H3("B1.4 Tình hình trong nước"));
c.push(P(`Theo khảo sát tài liệu của nhóm, các công bố công khai về tối ưu hóa sơ đồ cắt (marker making) bằng thuật toán tại Việt Nam còn hạn chế, và nhóm chưa tìm thấy công trình trong nước nào đã được xác minh để trích dẫn trong thuyết minh này. Trong thực tế sản xuất, các doanh nghiệp may chủ yếu dựa vào phần mềm CAD thương mại (như Gerber AccuMark hay Lectra) hoặc thao tác thủ công của nhân viên sơ đồ. Các số liệu hiệu suất sơ đồ của những phần mềm này không được công bố công khai theo cách có thể kiểm chứng, nên nhóm không so sánh trực tiếp với chúng. Ở cấp độ thế giới, mã nguồn mở đã tiến sát trình độ học thuật mới nhất {cite:gardeyn2025sparrow}; do đó khoảng cách đáng kể nằm ở khả năng tiếp cận và tùy biến thuật toán hơn là ở bản thân phương pháp.`));
c.push(H3("B1.5 Hạn chế và khoảng trống nghiên cứu"));
c.push(P("Đối chiếu với bài toán của đề thi, các kết quả chuẩn nói trên có những hạn chế sau:"));
c.push(B("**Quy mô.** Các bộ dữ liệu chuẩn có tối đa khoảng 100 mảnh (SHIRTS: 99 mảnh), trong khi bố cục tối ưu của một instance huấn luyện có từ 180 đến 1428 mảnh (trung vị khoảng 480). Nhóm không tìm thấy kết quả công bố nào cho cỡ 500 mảnh trong điều kiện tương tự."));
c.push(B("**Thời gian.** Kết quả kỷ lục dùng 20 phút × 3 luồng; đề thi giới hạn nghiêm ngặt 120 giây mỗi instance."));
c.push(B("**Ràng buộc.** Các bộ chuẩn không có khe cắt 1 mm và thường chỉ cho xoay 0°/180° (xoay tự do đã được nghiên cứu riêng, ví dụ {cite:peralta2018}); đề thi yêu cầu xoay tự do và khe 1 mm giữa mọi cặp mảnh (kể cả mảnh lõm lồng nhau)."));
c.push(B("**Cấu trúc lặp.** Chính các tác giả sparrow nêu rằng thuật toán thiếu cơ chế nhận ra và lặp lại các cụm mảnh nhỏ gọn trong những instance đồng nhất {cite:gardeyn2025sparrow}. Một bố cục gồm n bộ giống hệt nhau chính là trường hợp này. Theo khảo sát của nhóm, chưa có phương pháp công bố nào khai thác tính lặp của bộ sản phẩm trong strip packing bất quy tắc (đây là nhận định từ tìm kiếm tài liệu, không phải khẳng định tuyệt đối)."));
c.push(B("**Ràng buộc thực tế của phòng cắt** (nhận định của nhóm, không dựa trên số liệu doanh nghiệp): xoay thường bị giới hạn theo canh sợi (thường chỉ 0°/180°), một sơ đồ có thể trộn nhiều cỡ, và vải có lỗi hoặc họa tiết cần căn chỉnh. Đề thi chỉ có một cỡ, xoay tự do; các ràng buộc trên nằm ngoài phạm vi kết quả hiện tại (xem B2.5 và B5.1)."));
c.push(P(`**Khoảng trống:** thiếu một phương pháp tận dụng cấu trúc "n bộ giống hệt nhau" để mở rộng quy mô thuật toán tối thiểu hóa chồng lấn trong ngân sách thời gian ngắn.`, { before: 60 }));

// B2
c.push(H2("B2. Ý tưởng khoa học, tính cấp thiết và tính mới"));
c.push(H3("B2.1 Tính cấp thiết"));
c.push(P(`Vải là một trong những chi phí nguyên vật liệu lớn nhất của ngành may; lãng phí ở công đoạn cắt được ước tính vào khoảng 15% tổng lượng vải trong một tổng quan có bình duyệt {cite:elshishtawy2021} (trích WRAP 2019), và một tài liệu của nhà cung cấp phần mềm cho rằng phần vải thừa ở phòng cắt thường nằm trong khoảng 10–20% {cite:lectra2025waste} (nguồn thương mại, chỉ mang tính tham khảo). Dù con số cụ thể thay đổi theo doanh nghiệp, mỗi điểm phần trăm mật độ sơ đồ tăng thêm trực tiếp giảm lượng vải tiêu thụ và chi phí. Về mặt khoa học, việc giải bài toán cỡ hàng trăm mảnh trong vài phút cũng là điều kiện để đưa các thuật toán nesting vào quy trình thực tế, nơi sơ đồ phải được lập nhanh cho từng đơn hàng.`));
c.push(H3("B2.2 Ý tưởng khoa học: Kit-Aware Sparrow (KAS)"));
c.push(P(`**Quan sát cốt lõi.** Bố cục tối ưu của n bộ giống hệt nhau xấp xỉ là chuỗi các khối nhỏ (1–4 bộ) được nén rất chặt rồi ghép nối tiếp theo chiều dài tấm vải ({fig:compose}). Phép ghép không thêm hao hụt so với các khối đứng riêng: trên 30 nghiệm của kas, mật độ trung bình theo chiều rộng của các khối đứng riêng là 0.8285 còn mật độ của bố cục đã ghép là 0.8288 (phân tích 30 nghiệm của bản Rust đầu tiên, B3.6). Do đó nên dồn công sức tính toán vào chất lượng của vài khối lặp lại và ghép chúng tối ưu, thay vì tối ưu trực tiếp khoảng 480 mảnh. KAS gồm sáu thành phần:`));
c.push(...FIG("compose", "diag_b_compose.png", 624, "Nguyên lý khối–ghép của KAS trên instance set_000278 (bố cục thật do kas sinh ra, mỗi màu là một loại mảnh): nén một khối k bộ, ghép khối bằng DP theo chiều dài 6000 mm, đuôi quyết định số bộ n. Dữ liệu: bố cục thật do kas sinh ra trên instance set_000278 (một lượt chạy --time 100)."));
c.push(B("**(i) Phân rã theo bộ.** Bài toán được tách thành các khối gồm k bộ (k = 1…4, tức 9–160 mảnh), mỗi khối được nén bằng thuật toán tối thiểu hóa chồng lấn (sparrow/jagua-rs) trong vùng quy mô mà thuật toán này được thiết kế."));
c.push(B("**(ii) Ghép khối bằng quy hoạch động.** Các khối (cả hướng 0° và quay 180°) được trượt cứng sát nhau tới khe 1 mm; việc chọn chuỗi khối là bài toán ba lô một chiều theo chiều dài, giải chính xác bằng quy hoạch động (DP) để tối đa số bộ trong 6000 mm, đồng thời giảm phần mất do làm tròn ở đuôi tấm."));
c.push(B("**(iii) Dồn tính toán vào khối lặp, song song thật.** Trong pha A (80% thời gian), 4 job chạy đồng thời (khối k = 2, 1, 3, 4; mỗi job 2 luồng), mỗi job chia 50/50 giữa khám phá và nén; mọi lợi ích về chiều rộng của khối được nhân lên n/k lần."));
c.push(B("**(iv) Nhắm vào bộ thứ n+1 (pha B).** Khi phần dư cuối tấm gần đủ cho thêm một bộ (thiếu e ≤ 0.5% chiều dài), thời gian còn lại được dùng để nén nóng khối dùng nhiều nhất tới chiều rộng mục tiêu."));
c.push(B("**(v) Hậu xử lý an toàn theo checker.** Kẹp biên, xoay vi mô để phá song song tuyệt đối và kiểm tra bằng validator chính xác trước khi ghi nghiệm (xem B3.10)."));
c.push(B("**(vi) Một tiến trình Rust, luôn có nghiệm (anytime).** Điều phối, DP, validator và ghi file nằm trong một binary tự chứa (kas); nghiệm dự phòng hợp lệ có ngay sau < 1 s và nghiệm tốt nhất luôn được ghi nguyên tử, nên bị ngắt bất kỳ lúc nào vẫn có kết quả hợp lệ (B3.4)."));
c.push(H3("B2.3 Phần kế thừa và phần đóng góp của nhóm"));
c.push(table([3200, 6155], [
  ["Kế thừa (mã nguồn mở, không phải đóng góp của nhóm)", "Đóng góp của nhóm"],
  ["Thuật toán nén bằng tối thiểu hóa chồng lấn và GLS của sparrow {cite:gardeyn2025sparrow} (giấy phép MIT), dùng như thư viện", "Ý tưởng phân rã theo bộ và quy hoạch động ghép khối theo chiều dài (kas-compose, tự cài)"],
  ["Bộ phát hiện va chạm jagua-rs {cite:gardeyn2026jagua} (giấy phép MPL-2.0)", "Lịch chạy song song, dồn tính toán vào khối lặp, pha B nhắm bộ n+1, xử lý hình tròn bằng đa giác ngoại tiếp"],
  ["Ý tưởng chung về GLS cho cực tiểu chồng lấn {cite:umetani2009,egeblad2007}", "Hậu xử lý an toàn theo checker; validator độc lập; phát hiện và khắc phục lỗi báo sai của checker demo"],
  ["—", "Hạ tầng đánh giá: baseline A/B/C tự cài, thí nghiệm âm tính, bộ dữ liệu tổng hợp (hình tròn, 30 loại, 256 đỉnh), giải phẫu nguồn mất mát"],
], { size: 20 }));
c.push(gap(80));
c.push(P(`Các thành phần mã nguồn mở bên ngoài được khai báo công khai cùng phiên bản trong báo cáo kỹ thuật (xem B5.4 về Điều 9.1 của thể lệ).`));
c.push(H3("B2.4 Tính mới"));
c.push(B("Khai thác tường minh cấu trúc lặp của bộ sản phẩm trong thuật toán tối thiểu hóa chồng lấn, lấp khoảng trống mà chính các tác giả sparrow đã nêu {cite:gardeyn2025sparrow}; vì kas dùng chính sparrow làm lõi nén khối, so sánh kas với sparrow cùng điều kiện (B3.3) đo trực tiếp đóng góp của cấu trúc KAS."));
c.push(B("Kết hợp tối ưu cục bộ cho khối (cỡ phù hợp) với quy hoạch động toàn cục theo chiều dài thay cho tối ưu trực tiếp toàn bộ ~480 mảnh."));
c.push(B("Phân bổ ngân sách thời gian cố định theo giá trị biên của từng thành phần, được kiểm chứng bằng thực nghiệm (kể cả thực nghiệm âm tính, B3.9) thay vì giả định; giải phẫu định lượng nơi vải bị mất (B3.6)."));
c.push(B("Quy trình kiểm tra hai lớp (validator chính xác và checker demo) cùng cách khắc phục lỗi báo sai của checker demo."));
c.push(B("**Phần chính xác và phần xấp xỉ.** Bước ghép bằng quy hoạch động (DP) là tối ưu chính xác trong mô hình độ dài cộng tính theo cặp khối liền kề: với thư viện khối cho trước (mỗi khối có chiều rộng, số bộ k_b, kể cả biến thể xoay 180°), DP tìm dãy khối có tổng độ dài nhỏ nhất cho từng số bộ K (K ≤ UB + 2) và chọn K lớn nhất vừa chiều dài tấm L; khoảng cách giữa hai khối liền kề là độ dời cứng nhỏ nhất tới khe 1.003 mm (tìm bằng trượt từng bước 3 mm rồi chia đôi), nên hai khối có thể ăn khớp thay vì chỉ cộng chiều rộng. Độ phức tạp O(K_max·m²) với m là số khối trong thư viện. Bố cục thật được lắp lại và kiểm tra; nếu vượt L thì lùi về K nhỏ hơn, và với bố cục rất dài chỉ xét các mảnh gần mép phải để kịp thời gian. Phần xấp xỉ (heuristic) nằm ở chất lượng nén từng khối."));
c.push(P(`**Khả năng mở rộng (nhận định, chưa thử nghiệm).** Cách phân rã khối + DP chỉ cần (a) một lõi xếp dải cho từng khối và (b) nhu cầu là nhiều bản sao giống hệt của một bộ chi tiết, nên về nguyên tắc áp dụng được cho các bài toán nesting tương tự như bộ rập may, mũ giày theo đôi, hoặc bộ chi tiết đồ nội thất và tấm kim loại. Khi mọi chi tiết đều khác nhau thì phương pháp suy biến thành chính lõi xếp dải.`));
c.push(H3("B2.5 Lợi ích dự kiến"));
c.push(B("**Đối với ngành:** giảm lượng vải thừa nhờ sơ đồ chặt hơn trong thời gian tính toán ngắn; phương pháp áp dụng được cho mọi đơn hàng cùng một bộ rập lặp lại nhiều lần."));
c.push(B("**Đối với tổ chức chủ trì (Khoa CNTT, Trường ĐH Quốc tế):** một bộ mã nguồn, dữ liệu thực nghiệm và báo cáo tái lập được về tối ưu hóa tổ hợp và hình học tính toán, dùng cho đào tạo và nghiên cứu."));
c.push(B("**Đối với xã hội:** góp phần giảm lãng phí nguyên liệu và phát thải trong sản xuất may mặc."));
c.push(P(`**Quy đổi sang lượng vải.** Với nhu cầu cố định, số bộ trên mỗi tấm vải tỉ lệ với n. Nhóm định nghĩa, gộp trên 30 instance mini_30 (cùng số tấm vải): *số bộ trên mỗi tấm tăng* = Σn_kas/Σn_ref − 1 và *vải cho mỗi bộ giảm* = 1 − Σn_ref/Σn_kas, tức để làm cùng tổng số bộ cần ít vải hơn đúng tỉ lệ đó. {tab:save} là kết quả; các số đều đo cùng máy và cùng số luồng.`, { keepNext: true }));
c.push(TAB("save", "Tiết kiệm vải của kas so với các phương pháp khác trên mini_30 (gộp 30 instance, một seed; riêng dòng cuối gộp 112 instance). Phương pháp truyền thống là bản tự cài của nhóm."));
c.push(table([900, 3500, 1900, 1527, 1527], [["kas", "So với", "Thời gian phương pháp so sánh", "Số bộ/tấm", "Vải/bộ"],
  ["10 s", "NFP-BLF nhanh (truyền thống)", "≤ 11 s", "+8.6%", "−8.0%"],
  ["10 s", "NFP-BLF + tìm kiếm cục bộ", "120 s", "+6.5%", "−6.1%"],
  ["10 s", "Module tiling (tốt nhất trong nhóm truyền thống tự cài)", "120 s", "+5.0%", "−4.7%"],
  ["10 s", "sparrow (SOTA 2025), cùng 10 s", "10 s", "+13.4%", "−11.8%"],
  ["100 s", "NFP-BLF + tìm kiếm cục bộ", "120 s", "+8.3%", "−7.7%"],
  ["100 s", "Module tiling", "120 s", "+6.7%", "−6.3%"],
  ["100 s", "sparrow, cùng 100 s", "100 s", "+8.3%", "−7.7%"],
  ["100 s", "sparrow, tốt nhất trên mọi ngân sách (khoảng 200 s)", "—", "+5.8%", "−5.5%"],
  ["100 s", "sparrow, cùng 100 s (112 instance: 100 instance đầu của dev và mini_30, bỏ 1 instance sparrow không tìm được n khả thi)", "100 s", "+7.1%", "−6.7%"],
], { center: [0, 2, 3, 4], size: 20, nokeep: true }));
c.push(gap(60));
c.push(P(`**Ví dụ minh họa (giả định minh họa, không phải số liệu doanh nghiệp).** Tiết kiệm mỗi tháng = lượng vải dùng cho cắt × tỉ lệ tiết kiệm × đơn giá vải. Giả sử một xưởng dùng 100 000 m vải mỗi tháng cho các đơn hàng lặp bộ, đơn giá giả định 40 000 đồng/m: với mức thận trọng 4.7% thì tiết kiệm 4 700 m, khoảng 188 triệu đồng mỗi tháng; với 6.3% thì 6 300 m, khoảng 252 triệu đồng mỗi tháng. Doanh nghiệp thay số thực của mình vào công thức.`));
c.push(P(`**Các lưu ý trung thực.** (a) Các phương pháp "truyền thống" ở {tab:save} là bản tự cài của nhóm (NFP/BLF và module tiling kinh điển), không phải phần mềm CAD thương mại như Lectra hay Gerber, vốn không công bố hiệu suất (xem B1.4). (b) Số đo trên 30 instance huấn luyện, một seed. (c) Các ràng buộc thực tế (canh sợi 0°/180°, trộn cỡ) chưa được thử nghiệm và có thể làm giảm mức tiết kiệm. (d) Tiết kiệm áp dụng cho hiệu suất sơ đồ của các đơn hàng lặp bộ. (e) Các phương pháp truyền thống được chạy trước đó trong một phiên riêng với ngân sách 120 s (nhiều thời gian hơn 10 s của kas) và có thể khác tải nền của máy; các dòng kas so với sparrow là cùng điều kiện, còn các dòng so với phương pháp truyền thống thì không hoàn toàn như vậy.`));
c.push(P(`**Khả năng mở rộng cho điều kiện sản xuất thực (chưa thử nghiệm).** (i) *Canh sợi:* sparrow đã được chạy với tập góc xoay rời rạc 0°/180° trong bài báo gốc {cite:gardeyn2025sparrow}, nên về thiết kế có thể giới hạn tập góc xoay; nhóm **chưa thử nghiệm** điều này trong kas. (ii) *Trộn cỡ:* quy hoạch động ghép khối có thể mở rộng sang các khối thuộc nhiều cỡ (nhu cầu nhiều chiều); **chưa cài đặt**. (iii) *Lỗi vải và họa tiết:* cần mô hình hóa vùng cấm hoặc căn chỉnh họa tiết; **chưa nghiên cứu**. Phần "phát triển thêm" của vòng chung kết là dịp để nhóm nhắm tới các mở rộng này.`));

c.push(H3("B2.6 Vị trí của AI trong giải pháp"));
c.push(P(`Giải pháp của nhóm thuộc nhánh AI cổ điển về tìm kiếm và tối ưu: nesting được xem là bài toán tìm kiếm cục bộ (local search) trên không gian bố trí, nơi hàm mục tiêu là mức chồng lấn giữa các mảnh {cite:russell2021aima}. Lõi là metaheuristic tối thiểu hóa chồng lấn sparrow {cite:gardeyn2025sparrow}, được mở rộng bằng phân rã theo khối và quy hoạch động (DP) để khai thác cấu trúc lặp của bộ rập may. Nhóm không tuyên bố đây là học sâu: theo tìm kiếm tài liệu của nhóm (không phải khảo sát có hệ thống; "chưa có công bố" nghĩa là nhóm chưa tìm thấy), chưa có công bố nào cho thấy RL hay học sâu ngang metaheuristic hàng đầu ở quy mô vài trăm mảnh ({tab:ai}). Đóng góp "Kỹ thuật & AI" của nhóm do đó là kỹ thuật search có kiểm chứng: mọi kết quả được đo trên bộ dữ liệu cuộc thi, với checker độc lập.`, { keepNext: true }));
c.push(TAB("ai", "Hướng AI/học máy so với heuristic cho bài toán này (~480 mảnh, 120 s, khe 1 mm). Số liệu các công trình [21]–[26] theo công bố của tác giả, trên bộ dữ liệu và quy mô của họ; nhóm không chạy lại vì khác bài toán/quy mô."));
c.push(table([1350, 1750, 1700, 2500, 2054], [["Hướng", "Công trình", "Quy mô bài toán đã thử", "Kết quả so với heuristic hàng đầu", "Ý nghĩa cho bài của nhóm"],
  ["RL + Transformer cho đa giác", "Lehuger và Henon-Just 2026 {cite:lehuger2026}", "4 và 8 mảnh", "4 mảnh: 81.18 so với sparrow 81.07 (ngang); 8 mảnh: 81.79 so với 85.19 (thua 3.4 điểm); tác giả nêu khoảng cách còn khi tăng kích thước", "Chưa áp dụng được cho ~480 mảnh"],
  ["DRL dựa trên ảnh, kim loại tấm", "Abdou và cộng sự 2025 {cite:abdou2025}", "Bộ dữ liệu kim loại tấm", "Báo cáo hơn phần mềm nesting mã nguồn mở về thời gian và vật liệu; không so với sparrow", "Không đủ bằng chứng"],
  ["RL chọn vùng lân cận cho LNS", "GeoNest, Du và cộng sự 2026 {cite:du2026geonest}", "Knapsack trong thùng tròn", "Mô hình lai, +0.6–1.0% mật độ", "AI chỉ điều phối bộ giải hình học (cùng triết lý với KAS)"],
  ["Chọn thuật toán bằng học máy", "Alissa và cộng sự 2023 {cite:alissa2023}", "Bin packing một chiều", "Gần oracle trong 5% ở 80.88–97.63% instance (bài toán khác)", "Chưa có cho nesting tự do"],
  ["LLM tiến hóa heuristic", "FunSearch {cite:romera2023funsearch}, EoH {cite:liu2024eoh}", "Bin packing một chiều", "Tốt hơn heuristic cổ điển trên bin packing (bài toán khác)", "Hướng khám phá"],
  ["**Thử nghiệm của nhóm (C1)**", "ML chọn cấu hình theo instance", "200 instance dev-200 (đo thực tế trên 200 instance, kiểm định chéo 5-fold × 10 lần; n/UB tính trên kết quả chạy thật của cấu hình được chọn)", "Trần +0.0022 n/UB; mô hình tốt nhất 0.8450 so với 0.8438, không có ý nghĩa sau hiệu chỉnh; nhãn chủ yếu là nhiễu seed", "Không khai thác được"],
  ["**KAS (heuristic + DP)**", "Nhóm", "200 instance dev-200; 30 instance cùng điều kiện (đo thực tế; cùng điều kiện với sparrow)", "0.844 trên dev-200; cùng điều kiện hơn sparrow +5.3 đến +9.8 điểm ở 10–100 s", "Hướng được chọn"],
], { size: 18, nokeep: true }));
c.push(gap(60));
c.push(P("**Vì sao nhóm chọn heuristic:**", { keepNext: true, after: 40 }));
c.push(B("**Ràng buộc cứng.** Khe 1 mm và không chồng lấn: sai một cặp mảnh thì n = 0; điều này cần bộ giải hình học chính xác, mô hình học chỉ cho xấp xỉ."));
c.push(B("**Thiếu dữ liệu nghiệm tối ưu để học.** Mỗi đề là một bộ mảnh mới, và chính sparrow chạy 20 phút còn chưa cho nghiệm tối ưu."));
c.push(B("**Quy mô và thời gian.** Khoảng 480 mảnh trong 120 s, vượt xa quy mô các mô hình học đã công bố."));

c.push(H3("B2.7 Điểm mạnh và giới hạn của KAS — nhìn nhanh"));
c.push(TAB("sl", "Điểm mạnh và giới hạn của KAS; mỗi ô kèm số đo và mục tương ứng."));
c.push(table([4677, 4677], [["Điểm mạnh", "Giới hạn / điều kiện áp dụng"],
  ["Cùng máy, cùng 8 luồng, cùng thời gian, kas hơn sparrow ở mọi ngân sách: +5.3 đến +9.8 điểm n/UB, 0 instance thua trên mini_30; 87/25/1 trên 113 instance ở 100 s (B3.3).", "Một seed; giao thức tìm n của sparrow do nhóm thiết kế; kết quả eval-200 sẽ được bổ sung (B3.3, B3.11)."],
  ["Chỉ 10 s, kas đã dùng ít hơn 4.7–8.0% vải cho mỗi bộ so với các phương pháp truyền thống chạy 120 s (B2.5).", "Phương pháp truyền thống là bản tự cài của nhóm, không phải CAD thương mại, và chạy ở phiên khác (B2.5)."],
  ["0 nghiệm không hợp lệ trong 400 lượt dev-200 (B3.5); luôn có nghiệm hợp lệ (dự phòng < 1 s, anytime) (B2.2).", "Phụ thuộc máy: đo trên laptop 8 lõi; thêm lõi giúp, ít lõi thì số job giảm và chất lượng giảm (B3.4, B5.3)."],
  ["Độ bền: hình tròn 20/20, robustness 18/18, thời gian ≤ 97.5 s, RAM ≈ 63 MB (B3.8, B3.4b).", "Ràng buộc sàn cắt thật (canh sợi, trộn cỡ, lỗi vải) chưa được kiểm chứng (đang đánh giá) (B2.5)."],
  ["Lợi thế tăng theo quy mô: với UB ≥ 30, hơn sparrow +2.36 bộ mỗi instance ở 100 s (11/0/0) (B3.3).", "Dựa vào bộ lặp giống hệt: đơn nhỏ (UB < 15) chỉ hơn +0.71 bộ, nhiều hòa (B3.3)."],
  ["Bước ghép DP là tối ưu chính xác trong mô hình nêu ở B2.4; đóng góp của cấu trúc KAS đo trực tiếp bằng A0 (B3.3).", "Trần chất lượng do lõi nén: 12.0 trong 17.6 điểm n/UB mất nằm trong khối; 0.90 không đạt trong 120 s (B3.6, B3.7)."],
], { size: 20 }));
c.push(gap(80));

// B3
c.push(H2("B3. Kết quả nghiên cứu sơ khởi"));
c.push(P(`Các số liệu dưới đây là **sơ bộ**. Chỉ số chính là n/UB (số bộ n xếp được chia cho cận trên UB = ⌊L·W / A_bộ⌋ theo diện tích), lấy trung bình theo instance trên tập đang xét (30 instance với mini_30, 200 với dev-200); \"1 điểm\" nghĩa là 0.01 n/UB. Tập thử nhanh: mini_30 (30/1000 instance huấn luyện, thuộc tập phát triển). Máy chạy: Apple M1 Pro (8 lõi: 6 hiệu năng + 2 tiết kiệm điện). Danh mục thí nghiệm, dữ liệu và kết quả chính nằm ở Phụ lục A; số nào chưa có được đánh dấu vàng.`));
c.push(TAB("gloss", "Thuật ngữ và tên gọi dùng trong B3 và B5."));
c.push(table([2300, 7054], [["Thuật ngữ", "Ý nghĩa"],
  ["n, UB, n/UB", "n: số bộ hoàn chỉnh xếp được trên tấm vải. UB = ⌊L·W / A_bộ⌋: cận trên theo diện tích (không đạt được vì còn khe cắt và hình học). n/UB: chỉ số chất lượng, càng gần 1 càng tốt."],
  ["mini_30", "30 instance của tập huấn luyện, dùng để thử nhanh và tinh chỉnh (số phát triển)."],
  ["dev-200", "200 instance của tập phát triển (mini_30 là tập con); dùng để xác nhận."],
  ["eval-200", "200 instance lấy mẫu từ 800 instance giữ lại, khóa trước, chỉ dùng cho xác nhận cuối (chưa chạy)."],
  ["sparrow", "thuật toán tối thiểu hóa chồng lấn mã nguồn mở của Gardeyn và cộng sự; được dùng làm lõi nén khối và làm đối chứng \"sparrow nguyên bản\"."],
  ["kas", "bộ giải Rust của nhóm, hiện thực hóa KAS."],
  ["KAS-H3a, KAS-H3e", "các bản Python đầu tiên: H3a = nén khối + quy hoạch động ghép khối; H3e = H3a có dồn tính toán vào khối (nhiều seed song song, xoay 180°)."],
  ["ACC-2", "bản Rust đầu tiên: khối 1 và 2 bộ, hai seed, chưa có pha B."],
  ["M9 (kas mặc định)", "bản thêm khối 3–4 bộ, pha B (nhắm bộ thứ n+1) và hỗ trợ hình tròn."],
  ["cơ sở (--no-k34 --no-tail)", "M9 tắt khối 3–4 bộ và pha B; dùng làm đối chứng cho M9."],
  ["A0", "thí nghiệm so sánh cùng điều kiện: sparrow và kas chạy cùng máy, cùng 8 luồng, cùng ngân sách thời gian T (10, 30, 60, 100 s), mỗi lần một instance (mini_30)."],
  ["điểm n/UB", "1 điểm = 0.01 n/UB."],
  ["thời gian chạy (wall)", "thời gian thực từ lúc chạy đến khi ghi xong nghiệm."],
  ["anytime", "luôn có nghiệm hợp lệ tại mọi thời điểm, nghiệm tốt dần theo thời gian."],
  ["seed", "hạt giống ngẫu nhiên của một lượt chạy."],
], { size: 20 }));
c.push(gap(80));
c.push(H3("B3.1 Dữ liệu và giao thức đánh giá"));
c.push(P(`Tập huấn luyện công khai có ${N.dataset.train_instances} instance, tấm vải ${N.dataset.fabric}; mỗi instance có ${N.dataset.types_per_set} loại mảnh, ${N.dataset.pieces_per_set} mảnh mỗi bộ, đa giác 4–96 đỉnh. Cận UB có trung vị ${N.dataset.UB_median} (khoảng ${N.dataset.UB_range}); bố cục tại UB gồm ${N.dataset.layout_pieces} mảnh. Bộ kiểm thử ẩn có thể có hình tròn (khai báo bằng bán kính nguyên), tới 30 loại mảnh và 256 đỉnh; nhóm đã dựng các bộ dữ liệu tổng hợp tương ứng để kiểm tra độ bền (B3.8).`));
c.push(P(`Giao thức: *mini_30* dùng để loại nhanh ý tưởng và tinh chỉnh; *dev-200* (toàn bộ tập dev 200 instance, chia phân tầng với seed 42; mini_30 là tập con của dev nên hai tập không độc lập) dùng để tinh chỉnh ngưỡng và xác nhận; *eval-200* (${N.eval_plan}) được khóa trước khi xem kết quả và chỉ dùng cho xác nhận cuối. Do mỗi lần chạy mini_30 mất khoảng 50 phút (30 instance × khoảng 97 s) và ±1 bộ trên một instance tương đương 1/UB = 0.023–0.167 n/UB của instance đó (0.0008–0.0056 trên trung bình 30 instance) là nhiễu, kết luận quan trọng đều cần dev-200 và nhiều seed (B3.11).`));

c.push(H3("B3.2 Chuỗi lập luận nghiên cứu"));
c.push(P(`Thay vì thử thuật toán ngẫu nhiên, nhóm đi theo chuỗi giả thuyết → thí nghiệm → kết quả → quyết định ({fig:chain}); mỗi hộp âm tính (đỏ) là một hướng đã được loại bỏ bằng số đo, và các nhánh này được liệt kê ở B3.9. Những con số trong hình lấy từ các mục tương ứng của B3 và từ các thí nghiệm ở Phụ lục A.`));

c.push(...FIG("chain", "diag_e_chain.png", 624, "Chuỗi lập luận nghiên cứu, các bước chính (mã bước ghi trong hộp): giả thuyết, thí nghiệm và kết quả, quyết định; hộp xanh lá là kết quả dương, hộp đỏ là kết quả âm đã loại bỏ. Dữ liệu: các thí nghiệm ở Phụ lục A và các mục B3."));
c.push(H3("B3.3 So sánh các phương pháp"));
c.push(P(`**So sánh cùng điều kiện (thí nghiệm A0).** Để so sánh công bằng, nhóm chạy kas và sparrow trên cùng một máy (Apple M1 Pro), cùng 8 luồng, cùng ngân sách thời gian T = 10, 30, 60 và 100 s, mỗi lần một instance, seed 0, trên 30 instance mini_30; mọi nghiệm được kiểm bằng validator chính xác và checker demo. {tab:eb} và {fig:sweep} cho thấy kas hơn sparrow ở mọi ngân sách và không thua instance nào: chênh +0.098 n/UB ở 10 s, +0.069 ở 30 s, +0.053 ở 60 s và +0.066 ở 100 s, khoảng tin cậy bootstrap 95% đều nằm hẳn trên 0. Ở 10 s, kas (0.8361) đã vượt cả baseline nhanh nhất của nhóm (NFP-BLF, dưới 11 s, 0.7626).`, { keepNext: true }));
c.push(TAB("eb", "So sánh cùng điều kiện trên mini_30: cùng máy, cùng 8 luồng, cùng thời gian T, một instance mỗi lần, seed 0; khoảng tin cậy bootstrap 95% của hiệu n/UB (kas − sparrow). Dữ liệu: 30 instance mini_30."));
c.push(table([900, 1300, 1700, 2250, 1604, 1600], [["T", "kas n/UB", "sparrow n/UB", "Chênh n/UB [CI 95%]", "kas thắng/hòa/thua", "Σn kas/sparrow"],
  ["10 s", "0.8361", "0.7377", "+0.0984 [+0.090, +0.107]", "30/0/0", "591/521"],
  ["30 s", "0.8434", "0.7749", "+0.0685 [+0.055, +0.082]", "26/4/0", "597/546"],
  ["60 s", "0.8490", "0.7958", "+0.0532 [+0.039, +0.069]", "23/7/0", "601/561"],
  ["100 s", "0.8490", "0.7827", "+0.0664 [+0.044, +0.093]", "24/6/0", "601/555"],
], { center: [0, 1, 2, 3, 4, 5], size: 20 }));
c.push(gap(60));
c.push(...FIG("sweep", "fig_time_sweep.png", 470, "Chất lượng theo ngân sách thời gian (cùng máy, cùng 8 luồng, cùng T) trên mini_30; đường chấm là các baseline tự cài ở 120 s. Dữ liệu: 30 instance mini_30, một seed."));
c.push(P(`**A0 là phép loại trừ trực tiếp ý tưởng KAS.** kas dùng chính sparrow làm lõi nén khối, nên so sánh kas với sparrow trên cùng máy, cùng số luồng, cùng thời gian cô lập đóng góp của việc phân rã theo bộ, ghép khối bằng quy hoạch động (và lịch chạy): cùng lõi, cùng tài nguyên, chỉ khác cấu trúc KAS (lưu ý: giao thức tìm n của sparrow, nêu dưới đây). Nhờ vậy khoảng trống ở B1.5 dẫn tới ý tưởng ở B2.2 và được kiểm chứng ở {tab:eb} và ở 113 instance bên dưới.`));
c.push(P(`**Mở rộng ra 113 instance (E-A, T = 100 s).** Cùng máy, cùng 8 luồng, seed 0, trên 113 instance (100 instance đầu của dev và mini_30): n/UB trung bình của kas là 0.8398 so với 0.7801 của sparrow, chênh +0.0597 (CI bootstrap 95% [+0.047, +0.076]), kas thắng/hòa/thua 87/25/1, Σn 2190 so với 2016. Riêng 100 instance đầu của dev: 0.8382 so với 0.7833, +0.0549 [+0.042, +0.072], 74/25/1. Một lượt sparrow không tìm được n khả thi trong ngân sách (set_000409, tính là 0); bỏ instance này (112 instance), Σn là 2160 so với 2016, tức +7.1% bộ trên mỗi tấm và −6.7% vải cho mỗi bộ ({tab:save}). Instance duy nhất kas thua là set_000443 (13 so với 14 bộ). Về tính hợp lệ: kas 0 nghiệm không hợp lệ và 0 cảnh báo của checker demo; sparrow có 14 cảnh báo giả của checker demo, đều được sửa, còn 0 nghiệm không hợp lệ sau khi sửa. Lưu ý: một số lượt của đợt này bị gián đoạn do máy ngủ (macOS sleep) nên thời gian đo ngoài bị phóng đại; đồng hồ của bộ giải dừng khi máy ngủ nên ngân sách tính toán không bị ảnh hưởng, và nhóm không dùng thời gian đo ngoài của đợt này.`));
c.push(P(`**Giao thức chạy sparrow (cần lưu ý).** sparrow là bộ giải strip packing; để thu được n bộ trong một ngân sách thời gian, nhóm tìm n bằng tối đa 3 lượt chạy sparrow chia nhỏ ngân sách (bắt đầu từ ⌊0.8·UB⌋, rồi tăng n theo chiều dài đạt được). Giao thức này do nhóm thiết kế, và giải thích giá trị không đơn điệu của sparrow ở 100 s: 6 instance được ít bộ hơn ở 100 s so với 60 s (ví dụ một lượt bắt đầu từ một n không khả thi). Vì vậy nhóm kiểm tra thận trọng hơn: so với kết quả tốt nhất của sparrow cho từng instance trên cả bốn ngân sách (tổng khoảng 200 s tính toán), kas ở 100 s vẫn thắng/hòa/thua 22/8/0, n/UB 0.8490 so với 0.8072 (+4.2 điểm). Chênh lệch so với sparrow ở 100 s tăng theo quy mô instance: UB < 15 hơn +0.71 bộ mỗi instance (kas thắng/hòa/thua 3/4/0), UB 15–29 hơn +1.25 bộ (10/2/0), UB ≥ 30 hơn +2.36 bộ (11/0/0); so với kết quả tốt nhất của sparrow trên bốn ngân sách, các số tương ứng là +0.29 (2/5/0), +0.83 (9/3/0) và +1.91 bộ (11/0/0). Nghiệm của sparrow có 4–5 cảnh báo giả của checker demo mỗi ngân sách (lỗi khe cắt báo sai, B3.10); sau lớp xoay vi mô còn 0 nghiệm không hợp lệ, còn kas không bị cảnh báo nào.`));
c.push(P(`{fig:ab} minh họa trực quan thí nghiệm cùng điều kiện (cùng máy, cùng 8 luồng, cùng 30 s) trên một instance của {tab:eb}.`, { keepNext: true }));
c.push(...FIG("ab", "fig_ab_set_000278_T30.png", 530, "So sánh bố cục cùng điều kiện (cùng máy, 8 luồng, 30 s) trên instance set_000278: kas 18 bộ, phần dư cuối tấm 17 mm (khối 2 bộ lặp lại); sparrow 17 bộ, phần dư 244 mm. Màu = bộ."));
c.push(P(`{tab:base} tóm tắt các baseline và các bản KAS Python trên mini_30 (số phát triển). Ghi chú: dòng sparrow ở đây là lượt tham chiếu cũ (2 luồng, 120 s, giao thức khác, máy tải biến động, load trung vị 12 trên 8 lõi), nên không so trực tiếp được với 0.7827 của sparrow ở 100 s trong {tab:eb} (nhiều tính toán hơn cho mỗi lần tìm n khác giao thức); mốc đối chứng thận trọng của sparrow là 0.807 (tốt nhất trên bốn ngân sách), và phép so sánh công bằng là {tab:eb}.`, { keepNext: true }));
c.push(TAB("base", "n/UB trung bình trên mini_30 (một seed). UB tính theo diện tích. Dòng sparrow là lượt tham chiếu cũ, không cùng ngân sách với kas."));
c.push(table([3000, 1000, 5355], [["Phương pháp", "n/UB", "Ghi chú"], ...NR.filter(x => !x.name.startsWith("kas Rust")).map(x => x.name.startsWith("A:") ? ["A: NFP + BLF + tìm kiếm cục bộ (tự cài)", f3(x.nub), "xây dựng + tìm kiếm cục bộ, 120 s; bản NFP-BLF thuần nhanh (< 11 s): 0.7626"] : x.name.startsWith("B:") ? [x.name, f3(x.nub), "xây dựng, 120 s"] : [x.name, f3(x.nub), x.note])], { center: [1], size: 20 }));
c.push(gap(60));
c.push(P(`Bốn họ phương pháp xây dựng/tối thiểu hóa tự cài đều dừng ở 0.75–0.80: chúng cùng một chế độ thất bại (mỗi mảnh được đặt một lần theo luật tham lam và không được dời lại). Với sparrow nguyên bản, n/UB là 0.803; KAS tăng lên 0.838 (bản Python nén khối + quy hoạch động, KAS-H3a), 0.847 (bản Python dồn tính toán vào khối, KAS-H3e) và, sau khi cài lại bằng Rust (kas), 0.8502 (bản Rust đầu tiên, ACC-2) và 0.8521 (bản mặc định M9: thêm khối 3–4 bộ và pha B; trung bình 2 lượt).`));

c.push(H3("B3.4 Bộ giải kas (Rust)"));
c.push(P(`kas là một binary Rust gồm bốn crate: kas-core (đọc/ghi JSON, hình học, validator chính xác, lớp an toàn), kas-blocks (chạy sparrow/jagua-rs như thư viện trong cùng tiến trình), kas-compose (DP và ghép khối) và kas (lịch chạy, đồng hồ, xử lý tín hiệu). Luồng xử lý được mô tả ở {fig:pipeline} và lịch thời gian ở {fig:timeline}.`));
c.push(...FIG("pipeline", "diag_a_pipeline.png", 624, "Sơ đồ xử lý của kas: tiền xử lý (hình tròn → đa giác ngoại tiếp), nghiệm dự phòng tức thì, pha A (4 job khối song song), thư viện khối, DP ghép, pha B (nhắm bộ n+1), hậu xử lý an toàn, validator chính xác và ghi file. Dữ liệu: mô tả kiến trúc của kas (bốn crate Rust)."));
c.push(B(`**Hình tròn.** Mảnh tròn được thay bằng đa giác đều ngoại tiếp m = 48 cạnh (đỉnh ở bán kính r/cos(π/m); diện tích m·r²·tan(π/m) lớn hơn hình tròn khoảng 0.14% với m = 48), đặt tâm tại trọng tâm để xoay quanh tâm đúng nghĩa; m tăng theo bước 8 khi đường kính vượt bề rộng tấm. Vì hình tròn thật nằm trong đa giác, khe ≥ 1.003 mm giữa các đa giác kéo theo khe thật ≥ 1.003 mm; đầu ra và validator dùng hình tròn chính xác.`));
c.push(B(`**Song song.** 8 luồng chia thành 4 job × 2 luồng. Thí nghiệm E1 (6 instance, 3 lần lặp) cho thấy 8 job × 1 luồng cho khối rộng hơn 4 × 2 trung bình 0.69% (khoảng tin cậy bootstrap 95%: +0.38% đến +1.01%), còn 4 × 2 và 2 × 4 không phân biệt được (thí nghiệm E1, Phụ lục A); vì vậy chọn 4 × 2. Số job thích ứng khi máy có ít luồng hơn.`));
c.push(B(`**Độ bền.** Dự phòng ghi ngay; nghiệm mới chỉ thay khi qua validator và có n lớn hơn; deadline cứng với dự trữ 3 s và watchdog; SIGTERM dừng mềm và ghép lần cuối; job panic được chạy lại với seed khác. Bộ kiểm thử tự động (deadline cứng, ngắt giữa chừng, tiêm panic, số luồng 1, 2, 3 và 5, đầu vào suy biến) đều đạt (Phụ lục A).`));
c.push(P(`{fig:timeline} cho thấy hai điểm: nghiệm hợp lệ tốt dần ngay từ giây đầu (nhờ ghép các khối tạm thời), và phần lớn lợi ích đến sớm; pha B chỉ commit thêm 1 bộ trong một trong 60 lượt chạy (xem dưới).`));
c.push(...FIG("timeline", "diag_c_timeline.png", 590, "Lịch chạy mặc định (--time 100, 8 luồng) và hành vi anytime thật của kas trên ba instance: n/UB của nghiệm đang giữ tăng nhanh trong vài giây đầu. Dữ liệu: nhật ký chạy của kas (--time 100) trên ba instance mini_30."));
c.push(H3("B3.4b Hạ tầng triển khai và tái lập"));
c.push(TAB("infra", "Hạ tầng triển khai và tái lập."));
c.push(table([2300, 7054], [["Hạng mục", "Mô tả"],
  ["Phần cứng", "Laptop Apple M1 Pro, 8 lõi CPU (6 hiệu năng + 2 tiết kiệm điện); không cần GPU, không cần kết nối mạng."],
  ["Bộ giải", "Một file thực thi Rust duy nhất kas (≈ 1.5 MB), chạy bằng dòng lệnh kas --input X.json --output Y.json --time 100; tự thích ứng số luồng và số job theo số lõi của máy chấm; luôn ghi nghiệm hợp lệ trước (phương án dự phòng trong < 1 s)."],
  ["Tài nguyên", "Thời gian tối đa 97.1 s (dev-200, theo nhật ký của solver). RAM tối đa: ≈ 63 MB (đo thụ động trong các lượt chạy benchmark; mẫu chưa đầy đủ)."],
  ["Thư viện bên ngoài", "sparrow (MIT) và jagua-rs (MPL-2.0), đóng gói kèm trong kho mã để build không cần mạng (Rust stable, cargo build --release --offline)."],
  ["Kiểm thử", "Validator Python và Rust khớp nhau trên các bố cục kiểm thử; checker demo của ban tổ chức chạy cục bộ; kiểm thử tự động (đơn vị và end-to-end): hết giờ, ngắt giữa chừng, lỗi luồng, số luồng 1, 2, 3 và 5, đầu vào suy biến, hình tròn."],
  ["Thí nghiệm", "Kịch bản chạy tuần tự từng instance, ghi lại tải máy và chống ngủ máy (caffeinate), sau khi nhóm phát hiện máy ngủ (macOS sleep) làm phóng đại thời gian đo của 3 lượt chạy."],
  ["Dashboard", "Web tĩnh React (Vite), không cần backend."],
  ["Quản lý mã và dữ liệu", "Kho GitHub riêng tư, commit theo từng bước; dữ liệu kết quả và kịch bản tái lập nằm trong kho."],
], { size: 20, nokeep: true }));
c.push(gap(80));
c.push(H3("B3.5 Kết quả của kas trên mini_30 và cải tiến M9"));
c.push(P(`Bản Rust đầu tiên (ACC-2: khối k = 1, 2 với hai seed, không pha B) đạt ${C2.kas.acc2_sum} bộ (n/UB ${f4(C2.nub["kas Rust ACC-2 (1 lượt)"])}), 0 nghiệm không hợp lệ theo cả ba bộ kiểm tra (validator Rust, validator Python và checker demo), thời gian chạy (wall) tối đa 80.4 s. Bản mặc định (M9) thêm khối k = 3, 4 *thay cho* hai job seed thứ hai (cùng ngân sách tính toán), pha B và hỗ trợ hình tròn; M9 được so với cấu hình cơ sở (cùng binary, --no-k34 --no-tail) theo cặp. Cùng mini_30, kas ở 100 s cho 0.8490 (thí nghiệm A0), 0.8502 (bản Rust đầu tiên), 0.8510 và 0.8531 (hai lượt M9): đây là các lượt chạy độc lập, chênh lệch nằm trong nhiễu seed. Trên mini_30 (một lượt mỗi dòng, 0 nghiệm lỗi theo cả ba bộ kiểm tra): KAS-H3e (Python) 600 bộ, n/UB 0.8471; ACC-2 601 bộ, 0.8502 (wall tối đa 80.4 s); cơ sở 599 và 602 bộ ở hai lượt (0.8468 và 0.8503; wall tối đa 80.7 s); M9 602 và 604 bộ (0.8510 và 0.8531; wall tối đa 97.3 s), tức hơn cơ sở +3 và +2 bộ.`));
c.push(P(`Trên mini_30, trung bình hai lượt M9 hơn cơ sở +2.5 bộ (+0.0035 n/UB) nhưng **nằm trong nhiễu**: riêng hai lượt cơ sở đã chênh nhau 3 bộ (599 và 602) và kết quả offline dự báo +4 bộ không tái hiện đầy đủ (hiện tượng "winner's curse": thư viện được chọn sau khi xem bảng). Pha B chỉ khả thi ở 2/60 lượt và commit thêm 1 bộ ở đúng 1 lượt (set_000693, 92.2 s). Vì vậy nhóm chạy cả tập dev (**dev-200**: 200 instance, seed 0, --time 100, cùng binary, 400 lượt chạy): **kas mặc định (M9) đạt Σn = 3797, n/UB trung bình 0.8438; cấu hình cơ sở (--no-k34 --no-tail) đạt Σn = 3793, n/UB 0.8436** (Σ UB = 4485); 0 nghiệm không hợp lệ theo validator Rust trong 400 lượt chạy. So sánh cặp theo instance, M9 thắng/hòa/thua cơ sở = 12/180/8; hiệu n/UB = +0.0002, khoảng tin cậy bootstrap 95% [−0.0021, +0.0024]; kiểm định dấu hai phía p = 0.50. **Kết luận: khối k = 3, 4 cùng pha B không cho cải thiện có ý nghĩa thống kê trên 200 instance. Con số chính của nhóm là 0.844 (dev-200); 0.850–0.853 trên mini_30 chỉ là số phát triển.**`));
c.push(P(`**Cơ chế** (phân tích dev-200, Phụ lục A): các job k = 3, 4 thắng 7 instance (khối hẹp hơn k = 2 từ 2.0% đến 5.4% mỗi bộ) nhưng chiếm chỗ của seed thứ hai của k = 1, 2, nên thua 8 instance (khối k = 1, 2 rộng hơn 2.5–6.3%); trước pha B, M9 kém cơ sở 2 bộ (3791 so với 3793). Pha B chỉ chuyển được các instance có phần thiếu e ≤ 60 mm so với 6000 mm (+6 bộ ở 6 instance: chuyển 5/18 ở e ≤ 30 mm, 1/19 ở 30–60 mm, 0/163 ở e > 60 mm). Thời gian chạy tối đa theo log của solver: 97.1 s (M9) và 80.25 s (cơ sở); 3 lượt có thời gian đo ngoài bị phóng đại do máy ngủ (macOS sleep) nên dùng giá trị trong log của solver. Chỉ một seed (seed 0) và 200 instance nên chỉ phát hiện được chênh lệch từ khoảng 0.3 điểm n/UB trở lên.`));

c.push(H3("B3.6 Giải phẫu nguồn mất mát"));
c.push(P(`Để biết nên cải tiến ở đâu, nhóm phân rã 30 nghiệm ACC-2 bằng raster 2 mm (Phụ lục A). Mật độ trung bình ρ = n·A_bộ/(x_max·1500) là 0.829; {fig:waterfall} cho thấy 17.6 điểm n/UB mất do mật độ gồm: khoảng trống trong khối 12.0, vùng ranh giới giữa các khối 2.6, mép trên/dưới 1.5, khe cắt 1.35 (và mép trái 0.14); ngoài ra, phần lẻ của UB làm cận trên rộng hơn thực tế 3.4 điểm (tính chất của cận, không phải hao hụt của bố cục) và đuôi trống tốn 0.8 điểm.`));
c.push(B("Phép ghép không thêm hao hụt so với các khối đứng riêng (0.8285 so với 0.8288); bản thân ranh giới khối có tốn: vùng ranh giới thấp hơn phần trong khối 1.6 điểm mật độ (≈ 8.3 mm chiều dài mỗi ranh giới), đây là hiệu ứng mép mà mọi khối đều chịu và đã nằm trong cả hai số trên."));
c.push(B("Nhóm ước lượng phần gần như không thể tránh (khe cắt, mép, khe hẹp dưới 8 mm) khoảng 4.7 điểm (đây là **ước lượng**, chưa kiểm chứng); phần có thể cải thiện khoảng 12–13 điểm, hầu như nằm bên trong khối, tức là bài toán \"nén khối tốt hơn\"."));
c.push(P(`Độ nhạy: nếu mọi khối hẹp đi δ%, DP cho kết quả như {tab:elast} (tính offline trên thư viện khối H3e đã lưu, không phải lần chạy mới). Mỗi 1% chiều rộng khối hẹp đi tương ứng ≈ +1 điểm n/UB (δ = 1% cho +0.99 điểm theo DP offline trên mini_30; trên dev-200 ước lượng từ log là ≈ +0.87 điểm, B3.12): muốn đạt 0.86 cần khối hẹp hơn khoảng 1.1%, và nhóm chưa có đòn bẩy cấu trúc rẻ nào đã được chứng minh cho việc này (B3.9).`, { keepNext: true }));
c.push(TAB("elast", "Độ nhạy của n/UB theo độ hẹp của khối (DP offline trên thư viện H3e, mini_30)."));
c.push(table([2600, 2000, 2000, 2755], [["Khối hẹp đi δ", "Σn (cơ sở 602)", "n/UB", "Tăng so với cơ sở (điểm)"],
  ["0%", "602", "0.8496", "+0.00"], ["0.5%", "606", "0.8545", "+0.49"], ["1.0%", "608", "0.8594", "+0.99"], ["2.0%", "614", "0.8665", "+1.69"], ["4.0%", "627", "0.8847", "+3.51"]], { center: [0, 1, 2, 3], size: 20 }));
c.push(gap(80));
c.push(...FIG("waterfall", "diag_d_waterfall.png", 590, "Giải phẫu n/UB của kas (30 nghiệm ACC-2): từ cận trên diện tích (100) đến 85.02; các số là điểm n/UB. Dữ liệu: 30 nghiệm của bản Rust đầu tiên (ACC-2), phân tích raster 2 mm."));

c.push(H3("B3.7 Trần của sparrow khi tăng tính toán"));
c.push(P(`Khi chạy sparrow lâu hơn trên 8 instance (6 luồng), mật độ tăng khoảng 0.7 điểm mỗi lần nhân đôi thời gian từ 30 đến 120 s và khoảng 1.1 điểm từ 120 đến 1200 s: ${(N.sparrow_ceiling.density_30s * 100).toFixed(1)}% ở 30 s, ${(N.sparrow_ceiling.density_120s * 100).toFixed(1)}% ở 120 s và ${(N.sparrow_ceiling.density_1200s * 100).toFixed(1)}% ở 1200 s ({fig:ceiling}, Phụ lục B). Không lần chạy nào đạt ⌈0.9·UB⌉, nên nhóm đặt mục tiêu thực tế thấp hơn 0.90 (B5.1). Để so sánh thô: kas (ACC-2) đạt mật độ trung bình 0.829 trên mini_30 trong 100 s, cao hơn mật độ 0.813 của sparrow tại 120 s trên tập con 8 instance này; hai phép đo dùng tập instance và số luồng khác nhau nên chỉ mang tính chỉ báo.`));

c.push(H3("B3.8 Mảnh hình tròn và kiểm tra độ bền"));
c.push(P(`Bộ dữ liệu huấn luyện không có hình tròn nhưng đề thi cho phép. Nhóm dựng 20 instance tổng hợp (bộ dữ liệu tổng hợp; tỉ lệ diện tích tròn 0–100%, bán kính 20–740) và chạy kas với --time 100, chỉ để đo, không để tinh chỉnh ({fig:circles}, Phụ lục B). Kết quả: ${C2.circles.valid_exact}/${C2.circles.n_inst} nghiệm hợp lệ theo cả validator Python và checker demo, wall tối đa ${C2.circles.max_wall} s; n/UB trung bình ${C2.circles.mean_nub_circle_sets.toFixed(3)} trên 18 instance có hình tròn và ${C2.circles.mean_nub_ctrl.toFixed(3)} trên 2 instance đối chứng không có hình tròn; kas hơn shelf ở ${C2.circles.beats_shelf}/${C2.circles.n_inst} instance và hơn tham chiếu xếp lục giác tự dựng ở ${C2.circles.beats_hex}/${C2.circles.n_hex} instance chỉ có hình tròn (tham chiếu này là cận dưới yếu, 0.60–0.76 UB, không phải tối ưu). Bộ UB theo diện tích là cận lỏng với hình tròn nên n/UB ở đây không so được trực tiếp với mini_30.`));
c.push(P(`Ngoài ra, trên bộ robustness data/synthetic_q0 (${C2.q0.n_inst} instance: hình tròn, 30 loại mảnh, 256 đỉnh, tọa độ lệch 1e5, cạnh gần suy biến…), kas cho ${C2.q0.valid}/${C2.q0.n_inst} nghiệm hợp lệ trên cả ba bộ kiểm tra, wall tối đa ${C2.q0.max_wall} s, không panic. Ở ${C2.q0.n_inst - C2.q0.beats_shelf} instance kas chỉ bằng shelf (ví dụ q0_15: một loại mảnh × 40, shelf vốn đã tốt). Hạn chế: m = 48 chưa tinh chỉnh; mỗi instance tròn chỉ chạy một lượt.`));

c.push(H3("B3.9 Kết quả âm tính (bằng chứng cho các lựa chọn thiết kế)"));
c.push(TAB("neg", "Sáu kết quả âm tính tiêu biểu (mini_30 trừ khi ghi khác); các thí nghiệm âm tính còn lại (H1, H2, H3b, khối lớn hơn, GHFI, LNS) nằm ở Phụ lục A."));
c.push(table([2300, 7054], [
  ["Thử nghiệm", "Kết quả"],
  ["H3d: ăn khớp ở ranh giới khối", "0/6 instance tăng bộ; chiều rộng mỗi bộ gần như phẳng theo k (≈ 380 mm). Kết luận ban đầu \"mỗi ranh giới tốn 50–190 mm\" đã được nhóm tự đính chính."],
  ["P1: khối tuần hoàn", `${C2.p1.n_sets} instance: chu kỳ/chiều rộng khối trung vị ${C2.p1.median_P_over_w.toFixed(3)} (ngưỡng \"go\" ≤ 0.985); chỉ 1/${C2.p1.n_sets} instance tăng 1 bộ. Dừng.`],
  ["Lấp lỗ rồi nén lại; ghép cặp mảnh", "Cận trên của lấp lỗ ≤ +0.5 n/UB (ước lượng); ghép cặp bằng trượt thẳng không giảm phần lõm (diện tích/bao lồi 0.886 so với 0.879); chỉ bác bỏ dạng đơn giản, không bác bỏ mọi dạng phân cụm như {cite:elkeran2013}."],
  ["S: đua seed ngắn", "Tương quan Spearman giữa độ rộng khối ở 10–15 s và ở 80 s chỉ 0.08–0.36 (6 instance × 8 seed); lợi tối đa ≈ 0.1–0.2% độ rộng, dưới ngưỡng 0.3% → dừng. Ngược lại, thêm seed đầy đủ có lợi: best-of-8 hẹp hơn 0.9–1.25% so với một seed."],
  ["Khối k = 3, 4 và pha B (dev-200)", "Thắng/hòa/thua 12/180/8, +0.0002 n/UB, CI95 [−0.0021, +0.0024], p = 0.50: không có ý nghĩa. Khối k = 3, 4 thắng 7 instance nhưng chiếm chỗ seed thứ hai của k = 1, 2 (thua 8); pha B chỉ chuyển được instance thiếu e ≤ 60 mm (+6 bộ). Chi tiết ở B3.5."],
  ["C1: học máy chọn cấu hình theo instance (dev-200)", "Trần +0.0022 n/UB; mô hình tốt nhất 0.8450 so với 0.8438, CI95 [+0.0001, +0.0033], p = 0.04 thô nhưng ≈ 0.12 sau hiệu chỉnh Bonferroni cho 3 mô hình; chỉ 20 instance có nhãn. Nhãn chủ yếu là nhiễu seed (cùng cấu hình khác nhau 13–17% trên mini_30; giữa hai cấu hình 17% trên mini_30 và 10% trên dev-200). Dừng; cần ≥ 5 seed mỗi cấu hình (≈ 50 giờ CPU đơn luồng)."],
], { size: 20, nokeep: true }));
c.push(gap(60));
c.push(P(`Các kết quả này dẫn tới kết luận rằng nút thắt là chất lượng (chiều rộng) của khối lặp: ranh giới khối có tốn khoảng 1.6 điểm mật độ nhưng các cách thu hồi bằng cấu trúc (ăn khớp ở ranh giới H3d, khối tuần hoàn P1, lấp lỗ, ghép cặp) không thu hồi được; đòn bẩy còn lại chủ yếu là tính toán: khối hẹp thêm khoảng 0.46% mỗi lần nhân đôi thời gian (T20 → T80 giảm 0.92% độ rộng sau hai lần nhân đôi; phân tích giải phẫu mất mát). Thêm seed đầy đủ cũng có lợi (best-of-8 hẹp hơn ≈ 0.9–1.25%, thí nghiệm S ở trên), nên kas hưởng lợi khi máy chấm có nhiều lõi hơn: lịch chạy cho phép tới 8 job khi có từ 16 luồng; lợi ích tương ứng khoảng +1 điểm n/UB theo {tab:elast} là **ước lượng**, chưa được kiểm chứng trong kas.`));

c.push(P(`**Phân tích bổ trợ (portfolio).** Nhóm xét 38 lượt chạy của mọi phương pháp trên 30 instance của mini_30 và chọn nghiệm tốt nhất trên từng instance. Danh mục lý tưởng này đạt n/UB 0.8488, so với 0.8471 của KAS-H3e đứng một mình; mức tăng +0.0017 tương ứng đúng 1 bộ ở 1 instance (set_000925). Không phương pháp nào ngoài họ KAS là nghiệm tốt nhất duy nhất ở bất kỳ instance nào (KAS-H3e là nghiệm tốt nhất duy nhất ở 9 instance, KAS-H3a ở 1, sparrow và các phương pháp tự cài ở 0), nên các phương pháp khác không bổ sung giá trị. Ngược lại, trên dev-200, danh mục max(kas M9, kas cơ sở) đạt 0.8460, cao hơn 0.8438 của M9 +0.22 điểm n/UB (Σn 3805 so với 3797): thêm seed hoặc thêm lõi tính toán cho cùng một phương pháp có giá trị hơn thêm phương pháp khác.`));

c.push(H3("B3.10 Lỗi báo sai của checker demo và cách khắc phục"));
const dr = N.computed.demo_checker_rejections;
c.push(P(`Khi đối chiếu với checker demo của ban tổ chức, nhóm phát hiện hàm kiểm tra giao đoạn thẳng coi hai đoạn song song có hộp bao chồng nhau là cắt nhau, dù hai cạnh cách nhau vài mm, và báo sai lỗi khe cắt (GAP_VIOLATION). Vì một lỗi làm cả nghiệm thành n = 0, đây là rủi ro lớn. Số nghiệm bị checker demo loại trên kết quả tốt nhất của từng họ phương pháp (bản mini_30 trước khi kas có lớp an toàn tích hợp): A ${dr["A: NFP + BLF"].before_repair}/${dr["A: NFP + BLF"].n_sets}, C ${dr["C: overlap-min"].before_repair}/${dr["C: overlap-min"].n_sets}, sparrow ${dr.sparrow.before_repair}/${dr.sparrow.n_sets}, KAS-H3a ${dr["KAS-H3a"].before_repair}/${dr["KAS-H3a"].n_sets}, H2 ${dr.H2.before_repair}/${dr.H2.n_sets}, B ${dr["B: module tiling"].before_repair}/${dr["B: module tiling"].n_sets}, trong khi validator chính xác của nhóm không loại nghiệm nào (mọi cặp bị báo đều có khoảng cách thật ≥ 1.04 mm). Cách khắc phục: xoay vi mô (Δ ≈ 1e-8 rad) quanh trọng tâm để phá song song tuyệt đối, cùng kẹp biên; sau sửa, 0 nghiệm bị loại ở mọi hàng. Lớp an toàn này đã được cài trong kas (mô-đun an toàn của kas-core) và mọi đầu ra của kas trong B3.5–B3.8 đều qua cả hai bộ kiểm tra. Nhóm sẽ hỏi ban tổ chức liệu checker chấm thật có dùng cùng hàm hay không (chưa có trả lời).`));

c.push(H3("B3.11 Kết quả xác nhận trên dev-200 và hạn chế"));
c.push(P(`{tab:final} tổng hợp kết quả xác nhận. Tập dev-200 (toàn bộ tập dev, 200 instance) đã chạy xong với seed 0 và --time 100 cho cả kas mặc định (M9) và cấu hình cơ sở (400 lượt chạy, 0 nghiệm không hợp lệ). Tập eval-200 (khóa trước, dành cho xác nhận cuối) **chưa chạy**; so sánh với sparrow cùng điều kiện (A0) đã chạy trên mini_30 ({tab:eb}) và trên 113 instance ở 100 s (B3.3) nhưng chưa trên toàn bộ dev-200. Nhóm không điền số ước đoán vào các ô này.`, { keepNext: true }));
c.push(TAB("final", "Kết quả xác nhận. dev-200: 200 instance, seed 0, --time 100; wall là giá trị lớn nhất ghi trong log của solver. eval-200 (200 instance lấy mẫu từ 800 instance eval) chưa chạy."));
c.push(table([3000, 1700, 1500, 1500, 1654], [["Cấu hình", "n/UB (dev-200)", "n/UB (eval-200)", "Nghiệm lỗi (dev-200)", "wall tối đa (dev-200)"],
  ["A0: sparrow cùng máy, cùng 8 luồng, cùng thời gian", "113 instance ở 100 s: kas 0.8398 so với sparrow 0.7801 (B3.3)", "chưa chạy", "—", "—"],
  ["kas cơ sở (--no-k34 --no-tail)", "0.8436 (Σn 3793)", "chưa chạy", "0/200", "80.25 s"],
  ["**kas M9 mặc định**", "**0.8438** (Σn 3797)", "chưa chạy", "0/200", "97.1 s"],
  ["Ablation riêng lẻ --no-k34 / --no-tail / --no-rot180", "chưa chạy (chỉ có tổ hợp --no-k34 --no-tail = dòng cơ sở)", "chưa chạy", "—", "—"],
], { center: [1, 2, 3, 4], size: 19, nokeep: true }));
c.push(gap(60));
c.push(B("Mỗi cấu hình chỉ một seed trên dev-200 (và 1–2 lượt trên mini_30); với 200 instance chỉ phát hiện được chênh lệch từ khoảng 0.3 điểm n/UB, nên các chênh lệch nhỏ hơn (như +0.0002 giữa M9 và cơ sở) là nhiễu. Tập mini_30 nhỏ (30/1000) và đã dùng để tinh chỉnh nên số trên mini_30 lạc quan hơn dev-200."));
c.push(B("Máy chạy là Apple M1 Pro (8 lõi, gồm 2 lõi hiệu năng thấp); cấu hình máy chấm chưa biết. Các lượt có tiến trình nền (trình duyệt, chat) và load do chính kas gây ra. So sánh cùng điều kiện với sparrow có trên mini_30 (bốn ngân sách) và trên 113 instance ở 100 s, một seed, với giao thức chạy sparrow do nhóm thiết kế (B3.3); phần còn lại là nhiều seed và eval-200 (đang chạy)."));
c.push(B("Hình tròn chỉ kiểm tra trên bộ tổng hợp (không phải dữ liệu thật của đề); chưa tinh chỉnh m. Checker chấm thật có thể khác checker demo (chưa xác nhận)."));
c.push(B(`Đánh giá cuối dự kiến trên ${N.eval_plan}, so sánh cặp theo instance kèm khoảng tin cậy bootstrap.`));

c.push(H3("B3.12 Nơi KAS yếu nhất"));
c.push(P(`Trên dev-200 (phân tích dev-200, Phụ lục A), n/UB của kas có trung vị 0.846 (phân vị 5%: 0.793; lớn nhất 0.909); không instance nào đạt UB (42 instance cách UB 2 bộ, 12 instance cách 1 bộ). Mật độ trung bình ρ = n·A_bộ/(x_max·1500) là 0.828 (theo kết quả tốt hơn của M9 và cơ sở trên từng instance) và tương quan dương với độ lồi của bộ mảnh (Spearman +0.52 với tỉ lệ diện tích/bao lồi) và với kích thước mảnh lớn nhất so với cả bộ (+0.55).`));
c.push(B("**20 instance thấp nhất** (theo kết quả tốt hơn của M9 và cơ sở trên từng instance; n/UB 0.769–0.805): 14/20 có UB ≤ 16 (trung vị UB 14.5). Phần lớn là hiệu ứng làm tròn: ở UB nhỏ, một bộ chiếm 7–11 điểm n/UB, và bộ thứ n+1 cần thêm 5–12% chiều dài tấm nên n kẹt ở khoảng 0.8·UB (8/10, 12/15, 7/9). Mật độ trung bình của nhóm này là 0.790 so với 0.828 toàn tập."));
c.push(B("**Bộ nhiều mảnh nhỏ:** xếp theo mật độ (không bị lượng tử hóa), 20 instance thấp nhất (ρ 0.768–0.792) có nhiều mảnh/loại hơn (31 mảnh mỗi bộ so với 25) và ít mảnh chủ lực (mảnh lớn nhất chiếm 8.1% bộ so với 13.7%); mật độ chênh khoảng 3 điểm giữa nhóm lõm nhất và lồi nhất."));
c.push(B("**Hai instance UB lớn** trong nhóm thấp nhất (set_000181, set_000853) có độ lồi thấp (0.833 và 0.839)."));
c.push(P(`{tab:near} cho thấy kas còn cách n+1 bộ bao xa: phần thiếu là số mm vượt 6000 mm mà phương án n+1 bộ rẻ nhất cần (ước lượng từ log của pha B). Trung vị 143 mm (2.39% chiều dài tấm); 37 instance chỉ thiếu ≤ 60 mm và 81 instance ≤ 120 mm. Khối hẹp hơn đều 1% tương ứng khoảng +0.87 điểm n/UB (dev-200; trên mini_30 DP offline cho +0.99, B3.6), nên để đạt 0.85 từ 0.8438 cần khối hẹp hơn khoảng 0.7%; mức này nằm sát độ dao động seed của một khối (σ ≈ 1%), nên chưa có bảo đảm.`, { keepNext: true }));
c.push(TAB("near", "Khoảng cách tới bộ thứ n+1 trên dev-200 (kas M9, 200 instance), theo phần thiếu e ước lượng từ log pha B. Dữ liệu: dev-200, 200 instance."));
c.push(table([2600, 2000, 2400, 2355], [["Phần thiếu e ≤", "% chiều dài tấm", "Số instance (/200)", "n/UB tăng nếu chuyển hết"],
  ["30 mm", "0.5%", "18", "+0.0034"], ["60 mm", "1.0%", "37", "+0.0087"], ["90 mm", "1.5%", "61", "+0.0140"], ["120 mm", "2.0%", "81", "+0.0189"], ["180 mm", "3.0%", "121", "+0.0271"]], { center: [0, 1, 2, 3], size: 20 }));
c.push(gap(80));

// B4
c.push(H2("B4. Tài liệu tham khảo"));
c.push(P("*Chỉ liệt kê các tài liệu đã được trích dẫn trong thuyết minh; thông tin thư mục đã được nhóm đối chiếu qua Crossref/arXiv/trang gốc.*", { run: { size: 22 }, keepNext: true }));
const refsAt = c.length;
// ==B5==
// B5
const c2 = [];
c2.push(H2("B5. Kế hoạch và phương pháp nghiên cứu"));
c2.push(H3("B5.1 Mục tiêu"));
c2.push(B("**Mục tiêu 1, hợp lệ và thời gian (đã đạt):** kas nhận JSON đầu vào theo định dạng đề thi và luôn xuất nghiệm hợp lệ trong 120 giây (hiện chạy --time 100), 0 nghiệm không hợp lệ theo cả validator chính xác và checker demo; kết quả ở B3.5, B3.8."));
c2.push(B(`**Mục tiêu 2, chất lượng:** duy trì n/UB ≥ 0.84 trên tập eval-200 giữ lại (hiện 0.844 trên dev-200, B3.5) và hướng tới 0.85 bằng hai đòn bẩy đã được đo: tận dụng thêm lõi hoặc seed (best-of-2 đến best-of-4 làm khối hẹp hơn khoảng 0.6–1.0%, best-of-8 khoảng 0.9–1.25%) và nén có mục tiêu cho các instance chỉ thiếu vài chục mm để thêm một bộ (B3.12). Mức 0.85 cần khối hẹp hơn khoảng 0.7% và là mục tiêu mở rộng; ${N.target_nub} chỉ đạt được nếu có thêm tính toán. 0.90 nằm ngoài tầm: không lần chạy sparrow 20 phút nào đạt.`));
c2.push(B("**Mục tiêu 3, ràng buộc thực tế (chưa thử nghiệm):** mở rộng sang canh sợi (tập góc xoay hạn chế), trộn nhiều cỡ trong một sơ đồ và vùng lỗi vải, theo hướng ở B2.5; nhắm tới phần \"phát triển thêm\" của vòng chung kết."));
c2.push(B("**Mục tiêu 4, chứng minh khoa học:** ablation theo cờ (--no-k34, --no-tail, --no-rot180), thí nghiệm A0 (sparrow cùng điều kiện; đã chạy trên mini_30, mở rộng sang dev-200), nhiều seed, tập eval-200 tách khỏi tập tinh chỉnh, kèm khoảng tin cậy bootstrap."));
c2.push(B("**Mục tiêu 5, sản phẩm demo:** dashboard web React (trang Câu chuyện, So sánh, Bố cục, Phân tích, Kiểm tra) và trình xem bố cục cho vòng loại; trực quan hóa 3D cho vòng chung kết (B5.2, ND6)."));
c2.push(B(`**Hướng khám phá, kết hợp AI và heuristic (chưa thực hiện):** học cách phân bổ tính toán theo từng instance, nhưng thí nghiệm C1 (B2.6) cho thấy cần ít nhất 5 seed cho mỗi cấu hình trên 200 instance (≈ 50 giờ CPU đơn luồng) để gán nhãn đủ sạch; và heuristic do mô hình ngôn ngữ lớn tiến hóa theo kiểu FunSearch/EoH {cite:romera2023funsearch,liu2024eoh} ở mức thăm dò, vì bằng chứng công bố mới ở bin packing một chiều hoặc hình chữ nhật.`));
c2.push(H3("B5.2 Nội dung nghiên cứu"));
const nd = [
  ["Nội dung 1: Phân tích bài toán, dữ liệu và checker",
   "Nắm rõ luật chơi, phân bố dữ liệu và cách chấm để thiết kế đúng mục tiêu, tránh các rủi ro hợp lệ. (Đã hoàn thành phần lớn.)",
   "Đọc đề, thể lệ và mã checker demo; thống kê 1000 instance (số mảnh, cận UB, độ lõm, đối xứng); phân tích cận trên theo diện tích; thử nghiệm checker để phát hiện hành vi bất thường (B3.10); ghi lại các điểm mâu thuẫn của đề để hỏi ban tổ chức."],
  ["Nội dung 2: Hạ tầng hình học và validator độc lập",
   "Có validator chính xác (f64) tương đương checker chính thức để loại hoàn toàn nghiệm không hợp lệ. (Đã hoàn thành; bản Python và bản Rust đối chiếu nhau.)",
   "Kiểm tra bản sao cứng (xoay + dời), nằm trong tấm vải, khe ≥ 1 mm theo khoảng cách đỉnh–cạnh (có hỗ trợ hình tròn), đủ bộ; so khớp kết quả giữa validator Python, validator Rust và checker demo trên các bố cục sinh ra; bộ kiểm thử đơn vị cho các trường hợp biên."],
  ["Nội dung 3: Thuật toán KAS",
   "Hoàn thiện KAS với đủ sáu thành phần (B2.2) và các tham số được chọn bằng thực nghiệm.",
   "Nén khối k = 1…4 bằng sparrow/jagua-rs; DP ghép khối theo chiều dài (xoay 180° xen kẽ); pha B nhắm bộ n+1; hậu xử lý an toàn; luôn giữ nghiệm hợp lệ tốt nhất và có phương án dự phòng nhanh (shelf < 1 s). Lý giải: các hướng thay thế (B3.9) đã bị loại bằng số đo; giải phẫu mất mát (B3.6) chỉ ra đòn bẩy còn lại là chất lượng khối."],
  ["Nội dung 4: Cài đặt Rust và song song",
   "Dùng trọn ngân sách thời gian: chạy song song các khối, không mất trạng thái tìm kiếm giữa các bước, một binary tự chứa. (Đã đạt: ACC-2 601 bộ, 0 lỗi, vượt kill criterion đặt ra: ≥ 600 bộ, 0 lỗi.)",
   "Điều phối trong một tiến trình Rust dùng sparrow/jagua-rs như thư viện; thread pool theo mức job (4 × 2, chọn theo E1); thích ứng số luồng; deadline cứng và watchdog; kiểm thử tự động. Việc còn lại: tinh chỉnh job_frac/pha B (đo được: 1 bộ trong 60 lượt trên mini_30 và +6 bộ trong 200 lượt trên dev-200) và độ nhạy với số lõi của máy chấm."],
  ["Nội dung 5: Thực nghiệm và ablation",
   "Kiểm chứng khoa học hiệu quả và độ ổn định của KAS. (dev-200 seed 0 đã xong: kas 0.8438, cơ sở 0.8436; A0 đã chạy trên mini_30; còn nhiều seed và eval-200.)",
   `Chia dữ liệu (seed 42, phân tầng): dev 200 / eval 800 instance, trong đó mini_30 là tập con của dev; mini_30 dùng để loại nhanh, dev-200 để tinh chỉnh/xác nhận, eval-200 (${N.eval_plan}, khóa trước khi xem kết quả) chỉ để xác nhận cuối; nhiều seed mỗi cấu hình; ablation theo cờ (bỏ k = 3, 4; bỏ pha B; bỏ rot180), A0 (sparrow cùng máy, cùng số luồng và thời gian) và độ nhạy thời gian 30/60/90/100 s; kiểm tra bằng cả validator chính xác và checker demo; so sánh cặp theo instance kèm khoảng tin cậy bootstrap.`],
  ["Nội dung 6: Sản phẩm demo và trực quan hóa",
   "Giúp ban giám khảo nắm nhanh kết quả; chuẩn bị cho phần phát triển thêm của vòng chung kết.",
   "Dashboard web React (đã có, xem {fig:dashboard}) gồm các trang Câu chuyện, So sánh, Bố cục (trình xem canvas, so sánh A/B, phát lại quá trình xếp), Phân tích và Kiểm tra (tải file JSON lên); hiển thị bố cục 2D, n, mật độ, thời gian và lỗi; dự kiến bổ sung trực quan hóa 3D (xếp lớp vải/cuộn) ở vòng chung kết tùy yêu cầu phát triển thêm sẽ được công bố."],
];
nd.forEach(([t, g, m]) => { c2.push(NDT(t)); c2.push(P("**Mục tiêu nội dung:** " + g, { indent: { left: 720 } })); c2.push(P("**Phương pháp:** " + m, { indent: { left: 720 } })); });
const TL = [
  ["13/12", "Phân tích đề, dữ liệu, checker; khảo sát tài liệu", "ND1, ND2"],
  ["13–14/12", "Baseline A/B/C, sparrow tham chiếu; H1, H2, H3a–H3f, LNS, E1, Q4 (đã xong)", "ND3, ND5"],
  ["14/12", "Binary Rust kas: io, validator, safety, scheduler, DP (ACC-2: 601 bộ); M9 (k = 3, 4, pha B, hình tròn); robustness; giải phẫu mất mát; P1; benchmark hình tròn (đã xong)", "ND2, ND3, ND4"],
  ["14–15/12", "Chạy xác nhận dev-200 (kas M9 và cơ sở, seed 0, 400 lượt chạy; đã xong): 0.8438 so với 0.8436, không có ý nghĩa thống kê; phân tích nơi kas yếu (đã xong). So sánh cùng điều kiện với sparrow (A0) trên mini_30: đã xong, kas hơn +5.3 đến +9.8 điểm n/UB", "ND5"],
  ["16/12", "Ablation riêng lẻ (--no-k34, --no-tail, --no-rot180), độ nhạy thời gian, thêm seed; đánh giá eval-200 nếu kịp", "ND5"],
  ["17/12", "Chốt số liệu, khoảng tin cậy bootstrap; hoàn thiện dashboard", "ND5, ND6"],
  ["18–20/12", "Hoàn thiện thuyết minh; nộp trước 23:59 20/12", "—"],
  ["26–27/12", "Vòng chung kết: phát triển thêm theo yêu cầu công bố; trực quan hóa 3D", "ND6"],
];
c2.push(H3("B5.3 Tiến độ thực hiện"));
c2.push(TAB("plan", "Kế hoạch thực hiện (các mốc đến 15/12 là đã thực hiện; phần còn lại là kế hoạch và có thể điều chỉnh)."));
c2.push(table([1500, 5400, 2455], [["Thời gian", "Công việc", "Nội dung liên quan"], ...TL], { size: 20 }));
c2.push(gap(80));
c2.push(P("**Rủi ro chính và cách giảm thiểu:** (1) checker chấm thật có thể khác checker demo — đã có hậu xử lý an toàn và sẽ hỏi ban tổ chức; (2) cấu hình máy chấm chưa biết — số job và luồng thích ứng lúc chạy, có biên 3 s dưới --time 100 và 20 s dưới giới hạn 120 s; (3) quá khớp dữ liệu huấn luyện — tách dev/eval, bộ kiểm thử tổng hợp (hình tròn, 30 loại mảnh, 256 đỉnh), không mã cứng theo đặc trưng từng instance; (4) lợi ích M9 không có ý nghĩa thống kê trên dev-200 (12/180/8) — nhóm không dựa vào nó và sẽ thử nén có mục tiêu cho các instance gần n+1 bộ, kèm nhiều seed; (5) phụ thuộc vào sparrow: trần của lõi nén quyết định trần của kas (B3.7); (6) số lõi của máy chấm: nhiều lõi hơn 8 có lợi (thêm seed), ít lõi hơn thì số job tự giảm và chất lượng giảm theo — nhóm sẽ đo độ nhạy với --threads; (7) ràng buộc thực tế (canh sợi, trộn cỡ, lỗi vải) chưa được kas xử lý — chưa thử nghiệm, nhắm tới phần phát triển thêm của vòng chung kết."));
c2.push(H3("B5.4 Tuân thủ thể lệ, minh bạch và sử dụng AI có trách nhiệm"));
c2.push(B("**Mã nguồn mở:** sparrow (MIT) và jagua-rs (MPL-2.0) được khai báo công khai cùng phiên bản; checker demo của ban tổ chức chỉ chạy cục bộ làm oracle, không phân phối lại (nhóm sẽ hỏi ban tổ chức về quyền sử dụng)."));
c2.push(B("**Sử dụng công cụ AI:** nhóm dùng Claude Code (các mô hình Opus, Sonnet, Haiku, dưới dạng tác tử phân công) để điều phối, phân tích, viết mã thí nghiệm và mã Rust; mọi lần sử dụng được ghi lại trong nhật ký sử dụng AI của kho mã. Kết quả quan trọng được kiểm lại độc lập bằng validator chính xác, checker demo và chạy lại bộ kiểm thử, không chỉ dựa vào báo cáo của tác tử. [[ĐIỀN: xác nhận của nhóm về việc đã rà soát và hiểu toàn bộ nội dung]]"));
c2.push(B("**Điều 9 của thể lệ (mã nguồn):** Điều 9.1 quy định mọi dòng mã của sản phẩm dự thi phải được viết trong khoảng thời gian 24+ giờ thi, và sản phẩm vòng chung kết bắt buộc kế thừa từ sản phẩm vòng loại rồi phát triển thêm; Điều 9.2 yêu cầu kho mã tạo sau thời điểm công bố đề, cấp quyền đọc cho ban tổ chức và commit thường xuyên; Điều 9.3 cho phép dùng thư viện, mã nguồn mở có giấy phép phù hợp, còn mã có sẵn của đội chỉ khi đã công khai trước ngày khai mạc, được khai báo và không được tính điểm sáng tạo/kỹ thuật. KAS được phát triển trong thời gian vòng loại; nhóm sẽ duy trì kho mã theo Điều 9.2, và các thành phần mã nguồn mở bên ngoài (sparrow MIT, jagua-rs MPL-2.0) được khai báo theo Điều 9.3. Nhóm sẽ xác nhận với ban tổ chức cách tính mã của vòng loại đối với yêu cầu \"24+ giờ thi\". [[XÁC NHẬN với BTC]]"));
c2.push(B("**Dữ liệu:** chỉ dùng dữ liệu huấn luyện công khai của đề và dữ liệu tổng hợp do nhóm tạo; không có dữ liệu cá nhân."));

// B6
c2.push(H2("B6. Sản phẩm của đề tài"));
c2.push(P("Phần demo hiện có gồm dashboard web React tĩnh, không cần backend, và bộ giải kas chạy dòng lệnh; {fig:dashboard} gồm bốn khung: trang Câu chuyện, trình xem bố cục, trang So sánh và một đoạn log thật của kas. Dashboard còn các trang Phân tích và Kiểm tra (tải file JSON lên)."));
c2.push(...FIG("dashboard", "fig_product_grid.png", 624, "Sản phẩm của đề tài: (a) trang Câu chuyện của dashboard, (b) trình xem bố cục (canvas, làm sáng theo bộ, minimap), (c) trang So sánh trên 200 instance, (d) bộ giải kas chạy dòng lệnh, luôn có nghiệm hợp lệ và cải thiện dần theo thời gian (log thật)."));
c2.push(TAB("prod", "Danh mục sản phẩm đăng ký và tiêu chí hoàn thiện."));
c2.push(table([2500, 3700, 3155], [["Sản phẩm", "Mô tả", "Tiêu chí hoàn thiện"],
  ["Bộ giải kas (Rust)", "Chương trình dòng lệnh đọc JSON đầu vào, ghi JSON đầu ra theo định dạng đề thi; chạy trong giới hạn thời gian, luôn xuất nghiệm hợp lệ (có phương án dự phòng).", "0 nghiệm không hợp lệ; wall ≤ 100 s; n/UB ≥ 0.84 trên 200 instance (dev-200: 0.8438, đạt; eval-200 chưa chạy)."],
  ["Validator độc lập và lớp an toàn", "Kiểm tra hợp lệ chính xác (f64, hỗ trợ hình tròn), đối chiếu với checker demo; xoay vi mô và kẹp biên tránh lỗi báo sai.", "Khớp checker demo trên mọi bố cục kiểm thử; test đơn vị và e2e đạt."],
  ["Bộ benchmark và dữ liệu tổng hợp", "Baseline tự cài, kịch bản chạy, bộ synthetic_q0 (18) và synthetic_circles (20), hướng dẫn tái lập.", "Tái lập được các bảng/hình của B3 bằng một lệnh cho mỗi hình."],
  ["Dashboard web React và trình xem bố cục", "Các trang Câu chuyện, So sánh, Bố cục (canvas, so sánh A/B, phát lại), Phân tích, Kiểm tra (tải JSON); kế hoạch bổ sung 3D cho vòng chung kết.", "Mở được mọi đầu ra kas; hiển thị đúng số liệu so với validator."],
  ["Báo cáo kỹ thuật và mã nguồn", "Mô tả thuật toán, kết quả ablation và âm tính, khai báo thành phần mã nguồn mở và việc sử dụng AI.", "Đầy đủ khai báo theo thể lệ."],
], { size: 20, nokeep: true }));
c2.push({ sec: "AP" });
c2.push(`<w:p><w:pPr><w:pStyle w:val="Heading1"/><w:keepNext/><w:spacing w:before="280" w:after="120" w:line="276" w:lineRule="auto"/><w:ind w:end="-244"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:t>Phụ lục A. Danh mục thí nghiệm và dữ liệu</w:t></w:r></w:p>`);
c2.push(P("Toàn bộ mã, dữ liệu kết quả và kịch bản tái lập nằm trong kho mã của nhóm (GitHub, sẽ cấp quyền đọc cho ban tổ chức theo Điều 9.2); mỗi hình/bảng trong thuyết minh tái tạo được bằng một lệnh.", { keepNext: true }));
c2.push(TAB("appx", "Danh mục thí nghiệm: câu hỏi, thiết kế, kết quả chính và kết luận. Mọi số lấy từ các mục B3 tương ứng."));
c2.push(table([1450, 1700, 2200, 2000, 2004], [["Thí nghiệm", "Câu hỏi", "Thiết kế", "Kết quả chính", "Kết luận"],
  ["Baseline A/B/C (tự cài)", "Xếp tuần tự có đủ tốt?", "mini_30, 120 s mỗi instance", "n/UB 0.779 / 0.794 / 0.755", "Bỏ hướng xây dựng tuần tự (B3.3)"],
  ["sparrow tham chiếu", "sparrow nguyên bản làm được gì trong 120 s?", "mini_30, 2 luồng, 1 seed, máy tải biến động", "n/UB 0.803 (cận dưới)", "Dùng làm lõi nén khối, không dùng trực tiếp cho ~480 mảnh"],
  ["KAS Python H3a/H3e", "Nén khối và quy hoạch động có hiệu quả?", "mini_30, khối 1–4 bộ, 20 s mỗi khối (H3a); dồn tính toán vào khối (H3e)", "n/UB 0.838 / 0.847", "Giữ khối + DP; nút thắt là độ rộng khối"],
  ["kas Rust ACC-2", "Cài lại bằng Rust có tái hiện kết quả?", "mini_30, --time 100, 4 job × 2 luồng", "601 bộ, n/UB 0.8502, 0 lỗi", "Chọn kas làm bộ giải chính thức"],
  ["Q4: khối 3–4 bộ", "Khối lớn có hẹp hơn trên mỗi bộ không?", "mini_30, 1 seed, 80 s mỗi khối", "k = 3 rộng hơn k = 2 khoảng 0.7%; DP thêm +3 đến +6 bộ (offline)", "Chỉ giúp độ mịn ở đuôi (B3.9)"],
  ["M9 (mini_30)", "Khối 3–4 bộ + pha B có hơn cơ sở?", "mini_30, 2 lượt, so cặp", "+2.5 bộ (+0.0035 n/UB)", "Trong nhiễu; cần dev-200"],
  ["dev-200", "M9 và cơ sở trên 200 instance", "dev-200, seed 0, --time 100, 400 lượt chạy, so cặp", "n/UB 0.8438 và 0.8436; thắng/hòa/thua 12/180/8; p = 0.50", "Không có ý nghĩa thống kê; số chính 0.844"],
  ["E1: song song", "Chia 8 luồng thế nào?", "6 instance × 3 lần lặp", "8×1 rộng hơn 4×2 khoảng 0.69%; 4×2 ≈ 2×4", "Chọn 4 job × 2 luồng"],
  ["P1: khối tuần hoàn", "Khối tuần hoàn có thêm bộ?", "8 instance", "P/w trung vị 1.001; 1/8 instance tăng 1 bộ", "Dừng"],
  ["S: đua seed", "Nhiều seed ngắn, giữ seed tốt nhất?", "6 instance × 8 seed", "Spearman 0.08–0.36; best-of-8 đầy đủ hẹp hơn 0.9–1.25%", "Đua seed ngắn không lợi; thêm seed đầy đủ có lợi"],
  ["H1, H2, H3b, khối lớn hơn, GHFI, LNS (âm tính)", "Nén có khởi tạo, mảnh lớn trước, khởi tạo nóng, khối k ≤ 6, dời mảnh nhỏ vào lỗ, LNS theo cửa sổ có hơn?", "mini_30 (một phần: 8 instance cho LNS)", "H1 0.797 so với 0.794; H2 0.793; H3b 0/23; k ≤ 6 0.836; GHFI 0/30; LNS 35 s: 0/8, 300 s: 1/8", "Không hơn; dừng (B3.9)"],
  ["Giải phẫu mất mát", "Vải mất ở đâu?", "30 nghiệm ACC-2, raster 2 mm", "Mật độ 0.829; khoảng trống trong khối 12.0 điểm n/UB", "Đòn bẩy là nén khối tốt hơn (B3.6)"],
  ["Trần của sparrow", "Thêm thời gian có lên 0.90?", "8 instance, 6 luồng, đến 1200 s", "Mật độ 79.9% / 81.3% / 84.8% ở 30 / 120 / 1200 s", "Không đạt ⌈0.9·UB⌉; mục tiêu thực tế < 0.90"],
  ["Hình tròn và robustness", "Có chạy được trên hình tròn và dữ liệu khó?", "20 instance tròn tổng hợp; 18 instance robustness; --time 100", "20/20 và 18/18 hợp lệ", "Đủ độ bền; chưa tinh chỉnh m"],
  ["Checker demo", "Checker demo có báo sai?", "mini_30, kết quả tốt nhất của 6 họ phương pháp", "A 30/30 bị loại trước khi sửa; 0 sau khi sửa", "Xoay vi mô và kẹp biên (B3.10)"],
  ["Bổ trợ giữa phương pháp", "Phương pháp khác có bổ sung giá trị?", "38 lượt chạy, 30 instance mini_30", "Danh mục lý tưởng 0.8488 so với 0.8471", "Các phương pháp khác không bổ sung"],
  ["C1: học máy chọn cấu hình", "Chọn cấu hình theo instance có lợi?", "dev-200, 3 mô hình, kiểm định chéo", "Trần +0.0022; tốt nhất 0.8450 so với 0.8438", "Không có ý nghĩa; nhãn là nhiễu seed"],
  ["A0: so sánh cùng điều kiện", "sparrow so với kas khi cùng máy, 8 luồng, cùng thời gian", "mini_30, T = 10/30/60/100 s; 113 instance ở 100 s; 1 seed", "kas hơn +5.3 đến +9.8 điểm n/UB (mini_30); +6.0 điểm, 87/25/1 trên 113 instance", "kas hơn ở mọi ngân sách; kiểm tra thận trọng +4.2 điểm"],
  ["C2: nén có mục tiêu cho instance gần n+1", "Nén có mục tiêu có thêm được bộ?", "đã cài đặt, đang đánh giá", "—", "—"],
], { size: 17 }));
c2.push(`<w:p><w:pPr><w:pStyle w:val="Heading1"/><w:keepNext/><w:spacing w:before="280" w:after="120" w:line="276" w:lineRule="auto"/><w:ind w:end="-244"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:t>Phụ lục B. Hình bổ sung</w:t></w:r></w:p>`);
c2.push(P("Các hình dưới đây bổ sung cho B3; số liệu chính đã nêu trong văn bản.", { keepNext: true }));
c2.push(...FIG("circles", "figG_circles.png", 600, "Kết quả trên 20 instance hình tròn tổng hợp: (a) n/UB theo tỉ lệ diện tích tròn và cỡ bán kính, vạch đỏ là nghiệm shelf dự phòng; (b) số bộ của shelf, tham chiếu lục giác và kas trên 6 instance chỉ có hình tròn. Dữ liệu: 20 instance tổng hợp, kas --time 100."));
c2.push(...FIG("ceiling", "figE_ceiling.png", 560, "Mật độ tốt nhất khả thi của sparrow theo thời gian chạy (thang log) trên 8 instance; vạch đứng: 120 s. Dữ liệu: 8 instance, sparrow chạy đến 1200 s, 6 luồng, Apple M1 Pro."));
