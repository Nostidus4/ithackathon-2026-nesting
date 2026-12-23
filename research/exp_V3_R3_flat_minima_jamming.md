# exp_V3_R3: "Hình học flat minima" và vật lý jamming: có giúp khối nén hẹp thêm >= 3 % không? (2026-12-22)

Phạm vi: đọc web và đọc tài liệu nội bộ, không chạy solver, không git. Truy vấn web chỉ dùng thuật ngữ kỹ thuật chung.
Nhãn nguồn: **VERIFIED** = đã mở trang gốc và đọc phần liên quan (ở đây phần lớn là abstract hoặc một đoạn thân bài, ghi rõ). **UNVERIFIED** = chỉ có đoạn tóm tắt của công cụ tìm kiếm, hoặc nguồn thứ cấp trích lại.
Mỗi nhận định gắn nhãn: **(a)** nguồn nói gì, **(b)** số đo của ta, **(c)** suy luận của tôi.

## 0. Kết luận ngắn

1. **(a)** Hai họ kết quả "flat minima" khác hẳn nhau. Họ về tổng quát hóa (Hochreiter, Keskar, SAM, Entropy-SGD) bị chính Dinh et al. phản biện về định nghĩa độ phẳng. Họ về thỏa mãn ràng buộc (Baldassi, Zecchina) mới là ứng viên chuyển giao, vì bài toán của ta ở mỗi bề rộng cố định là một bài toán feasibility.
2. **(c)** Nhưng chiều của phép ẩn dụ bị đảo so với giả thuyết của orchestrator. Trong Baldassi, vùng "dày đặc, hiếm, truy cập được" là vùng có **nhiều nghiệm lân cận** (độ lỏng cao), giúp thuật toán tìm nghiệm ở mật độ ràng buộc cao hơn. Trạng thái xếp chặt nhất lại là trạng thái mà tập nghiệm co về một điểm (jamming), tức là **sắc theo định nghĩa**. Vì vậy local entropy giúp đẩy ngưỡng thuật toán lên gần ngưỡng cấu trúc, không giúp vượt ngưỡng cấu trúc.
3. **(a)** Vật lý jamming 2D nói điều ngược với phần "mặc định vô trật tự": nén chuẩn các đĩa đơn phân tán trong 2D cho **đa tinh thể** (phi ~ 0.88), trạng thái vô trật tự thật (MRJ, phi = 0.826) phải dựng bằng thuật toán đặc biệt (VERIFIED, Atkinson-Stillinger-Torquato). Thủy tinh chỉ xuất hiện khi có đa phân tán/đa hình dạng đủ lệch. Với hình thuôn (ellipse), khoảng cách giữa trạng thái nén nhanh tốt nhất và tinh thể chỉ ~1.3-1.7 % (VERIFIED, Hoy 2024).
4. **(b)** Số đo của ta **không ủng hộ** bức tranh "trật tự đặc hơn nhưng sắc": cột trật tự khớp tường cho loại lớn chỉ ~0.83 (D10), lưới đơn loại 0.80-0.85 trong dải 1500 (D6, D7c), seed lưới không được giữ (D8). Giải thích khớp ít giả thiết hơn: **trong dải cao 1500, tối ưu thật của các hình này có thể chính là ~0.85-0.86 và tương đối vô trật tự**, GLS đang ở cách đó ~1-3 %, không phải 10 %.
5. **(c)** Câu trả lời cho "có đường tới >= 3 % hẹp hơn": **không, trừ khi có yếu tố khác ngoài chủ đề này** (xác suất 5 %). Các ý tưởng lấy cảm hứng từ cảnh quan cộng lại kỳ vọng ~1-1.5 % (không cộng tuyến tính), xem mục 4.3. Chỗ còn 2-3 điểm là khoảng cách tới máy thương mại 0.867-0.878 (không khe, tấm lớn, dựng theo cột), mà nguồn gốc cấu trúc của nó là template/cluster (R2), không phải do cảnh quan.

## 1. Q1: Flat vs sharp minima trong ML, phần nào là constraint satisfaction

### 1.1 Bảng kết quả và cơ chế

| Công trình | Điều nguồn nói (a) | Loại | Nhãn |
|---|---|---|---|
| Hochreiter & Schmidhuber, "Flat Minima", Neural Comput. 9(1):1-42, 1997 | Vùng phẳng = vùng liên thông của không gian trọng số nơi lỗi gần hằng; lập luận MDL/Bayes: mạng đơn giản hơn, ít overfit | Tổng quát hóa | UNVERIFIED (kết quả tìm kiếm; DOI lấy từ trang tổng hợp, chưa kiểm ở doi.org) |
| Keskar et al. 1609.04836 | Batch lớn hội tụ vào minimizer **sắc**, batch nhỏ vào **phẳng**, quy cho nhiễu gradient; khoảng cách tổng quát hóa tới 5 % | Tổng quát hóa | VERIFIED (abstract) |
| Dinh et al. 1703.04933 | "Hầu hết khái niệm độ phẳng có vấn đề với mô hình sâu": với ReLU dựng được mô hình tương đương hàm số nhưng minimum sắc tùy ý; tái tham số hóa đổi hình học mà không đổi tổng quát hóa | Phản biện | VERIFIED (abstract) |
| Foret et al., SAM 2010.01412 | Tối thiểu hóa đồng thời loss và độ sắc: tìm tham số mà cả lân cận có loss thấp (min-max) | Tổng quát hóa | VERIFIED (abstract) |
| Chaudhari et al., Entropy-SGD 1611.01838 | Mục tiêu local entropy ưu tiên "vùng phẳng lớn", phạt thung lũng sắc; hai vòng SGD lồng nhau, vòng trong là Langevin; cảnh quan mượt hơn | Cả hai (xuất phát từ vật lý thống kê) | VERIFIED (abstract) |
| Garipov et al. 1802.10026 | Các optimum của loss mạng sâu "nối với nhau bằng đường cong đơn giản" mà độ chính xác gần hằng | Hình học cảnh quan | VERIFIED (abstract) |
| Baldassi et al., PRL 115, 128101 (2015), 1509.05753 | Mạng nhị phân: phân tích chuẩn nói nghiệm chủ yếu cô lập và khó tìm; nhưng tồn tại vùng nghiệm **dưới trội (subdominant), cực dày**, truy cập được bằng luật học đơn giản, bền với nhiễu | Constraint satisfaction | VERIFIED (abstract, diễn giải) |
| Baldassi et al., PNAS 113:E7655 (2016), 1605.06444 | "Robust ensemble": tổng y bản sao hàm chi phí, mỗi bản sao kéo về một cấu hình trung tâm (hệ số gamma), tăng gamma dần ("scoping"). y = 3 với SA lặp trên perceptron, y = 7 với SGD lặp trên committee machine. Với SA: thời gian tới nghiệm đa thức (số mũ b ~ 1.7) khi có tương tác, dạng mũ khi gamma = 0; với SGD: dung lượng từ 0.3 lên gần 0.6 mẫu/synapse. Tác giả nói khái quát cho mạng sâu mới là **giả thuyết** | Constraint satisfaction | VERIFIED (abstract + thân bài PMC5137727, qua trích đoạn; không có số wall-clock) |
| Baldassi, Pittorino, Zecchina PNAS 117:161 (2020) | Chỉ một số ít minimum rất rộng, hiếm nhưng truy cập được; cross-entropy thiên về chúng; có thuật toán focusing BP; mô hình Parity Machine **không** có minimum phẳng rộng | Cả hai | UNVERIFIED (tìm kiếm) |
| Chaudhari et al. 1511.06485 | Mô hình spin-glass cầu: số hạng điều hòa đổi cảnh quan từ "rất nhiều minimum" sang "đa thức" rồi "một minimum"; AnnealSGD bắt đầu từ cảnh quan dễ và siết dần | Phương pháp tôi luyện cảnh quan | VERIFIED (abstract) |

### 1.2 Ứng viên chuyển giao
**(a)** Chỉ Baldassi 2015/2016 (và focusing BP) nói về bài toán thỏa ràng buộc rời rạc, kèm số đo thuật toán: replicated SA đổi thời gian giải từ dạng mũ sang đa thức trên perceptron nhị phân. Nhóm tổng quát hóa (Keskar, SAM, Dinh) không có nội dung chuyển được cho bài toán xếp hình, vì "flatness" ở đó là tính chất của hàm sai số trên dữ liệu kiểm tra, còn ở ta không có tập kiểm tra.

**(c)** Ba điểm khác biệt khiến chuyển giao khó:
- Phép chuyển giao trực tiếp: "ràng buộc" = không chồng lấn từng cặp, "mật độ ràng buộc" = 1/độ rộng dải. Baldassi dùng được vì thuật toán đa số fail ở mật độ ràng buộc mà vùng dày vẫn tồn tại. Phải giả định rằng GLS hiện đang ở **ngưỡng thuật toán thấp hơn ngưỡng của vùng dày**. Số đo của ta (mọi điểm xuất phát cho cùng bề rộng, mọi solver ngang nhau) nhất quán với giả định này nhưng cũng nhất quán với việc ngưỡng cấu trúc ở rất gần, xem 4.1.
- Hoán vị: các bản sao cùng loại trong kit hoán đổi được, tức nhóm đối xứng hoán vị giống đối xứng ReLU trong Dinh et al. Mọi "khoảng cách giữa hai layout" (cần cho gamma) phải tính **sau ghép cặp theo loại** (Hungarian), không thì ép gần nhau vô nghĩa. Đây là suy luận, chưa kiểm.
- Baldassi dùng bản sao của **toàn hệ** kéo về một tâm; ý tưởng "ép các bản sao kit trong một khối về cùng sắp xếp" là một ràng buộc đối xứng, khác bản chất. Xem 4.3 (i).

## 2. Q2: Vật lý packing/jamming là phép tương tự đúng hơn

### 2.1 Những gì nguồn nói
| Chủ đề | Điều nguồn nói (a) | Nhãn |
|---|---|---|
| RCP vs MRJ | Torquato-Truskett-Debenedetti: "random close packing" không xác định chặt (luôn thêm được trật tự để đặc hơn), thay bằng MRJ, phi_MRJ ~ 0.63 (3D, hình cầu) | UNVERIFIED (tìm kiếm cond-mat/0003416) |
| Jammed packings tổng quan | Torquato-Stillinger 1008.2982: trạng thái jam có phổ mật độ liên tục; thay RCP bằng MRJ; trạng thái đặc nhất, tunneled crystal và vô định hình cùng tồn tại | VERIFIED (abstract). Abstract không nói gì về phụ thuộc giao thức |
| Đĩa 2D | Atkinson-Stillinger-Torquato PNAS 2014: giao thức chuẩn trong 2D cho "highly crystalline packings... large triangular domains" vì **không có frustration**; đa tinh thể phi ~ 0.88; MRJ đĩa đồng nhất đẳng tĩnh phi = 0.826 +- 0.001 (rattler 3.5 %) phải dựng bằng LP, kích thước ~200 đĩa | VERIFIED (thân bài PMC4284597). Bài này **không** bàn tốc độ nén, không có số 0.9069 |
| Tốc độ nén | Lubachevsky-Stillinger 1990: nén chậm giữ hệ đơn phân tán ở trạng thái lỏng tới khi kết tinh; nén nhanh cho trạng thái giả bền; mật độ jam giảm khi tốc độ tăng (trích từ các bài sau) | UNVERIFIED (đoạn trích bài thứ cấp, chưa mở bản gốc) |
| Ellipse 2D | Hoy 2409.19196: các nghiên cứu trước (nén kiểu LS hoặc nén + conjugate gradient) đạt phi_J(alpha_max) ~ 0.891-0.897 so với tinh thể 0.9069 (thấp hơn 1.0-1.7 %); đĩa phi_J(1) ~ 0.883. Thêm **biased SWAP** + bậc tự do tạm thời được 0.9034 (< 0.4 % dưới tinh thể), tăng so với tốt nhất cũ ~ 1 %; mức tăng phụ thuộc alpha (~ 5 % ở alpha = 1, ~ 1 % ở ~1.6, ~ 6 % ở alpha = 5, theo cách bài tóm tắt). Gói alpha thấp là đa tinh thể phân đoạn, alpha cao là miền nematic cục bộ. Bài không báo thời gian chạy và không đổi tốc độ nén | VERIFIED (abstract + trích thân bài) |
| ASC cho đa giác lõm | Torquato-Jiao 1008.2747 (ASC dạng LP tuần tự, tế bào co biến dạng); Atkinson-Jiao-Torquato PRE 86, 031302: với hạt đối xứng tâm (lồi hoặc lõm) trong các ví dụ, packing đặc nhất là Bravais lattice; hạt không đối xứng tâm thì periodic không phải lattice | UNVERIFIED (tìm kiếm). Với Fejes Toth-Rogers: packing đặc nhất của hình lồi đối xứng tâm 2D là lattice (như nguồn trích dẫn) |
| Đa giác đều | Anderson et al. PRX 7, 021001: hạt đa giác 3-14 cạnh, mô phỏng tới ~10^6 hạt; entropy hướng/đối xứng cục bộ quyết định kịch bản nóng chảy (>= 7 cạnh như đĩa) | UNVERIFIED (tìm kiếm) |
| Hỗn hợp nhị phân đĩa | Fayen et al. 2003.08889: dùng Floppy Box MC với tối đa 12 đĩa/ô, tìm cấu trúc tuần hoàn và random tiling. Đoạn trích tìm kiếm nói với tỉ lệ kích thước > 0.74 pha duy nhất ổn định là cùng tồn tại hai hcp (tức tách pha); dưới 0.74 có nhiều tinh thể hợp chất | Abstract VERIFIED (không có ngưỡng 0.74); ngưỡng 0.74 UNVERIFIED (chỉ thấy trong đoạn trích) |
| Thủy tinh | Callaham-Machta 1701.00263: hỗn hợp cầu cứng nhị phân 1.4:1 là chất tạo thủy tinh; population annealing chạm giới hạn cân bằng ở phi ~ 0.60-0.667 | UNVERIFIED (tìm kiếm) |
| Gõ (tapping) | Knight et al., PRE 51:3957 (1995): mật độ vật liệu hạt rung trong ống tiến về trạng thái ổn định, quan hệ thời gian không phải mũ đơn, mật độ cuối phụ thuộc cường độ rung. Kết luận "log" chỉ có trong bài thứ cấp (Ben-Naim et al.) | Abstract VERIFIED (OSTI), phần "logarit" UNVERIFIED |
| Cắt tuần hoàn | Cắt tuần hoàn biên độ nhỏ làm kết tinh đồng nhất cầu (phi ~ 0.646); nén tuần hoàn 2D gỡ khuyết tật dần; ở đĩa 2D cắt tuần hoàn tạo vài miền trật tự lớn nhưng không thành một miền duy nhất | UNVERIFIED (tìm kiếm) |
| Giam trong khe | Hạt cứng giữa hai tường: chuỗi n lớp tam giác - (n+1) lớp vuông - (n+1) lớp tam giác theo khe H; kết tinh và nóng chảy dao động theo độ khớp (commensurability), có buckling khi khe lệch | UNVERIFIED (kết quả tìm kiếm của các bài cond-mat/0604169, 0705.3135) |

### 2.2 Câu hỏi con
- **Tốc độ nén có đáng tin ra trạng thái đặc có trật tự không?** **(a)** Với một hình đơn trong 2D thì xu hướng là có (kết tinh khi nén đủ chậm, UNVERIFIED), nhưng đa tinh thể dừng ở 0.88 với nén chuẩn (VERIFIED). Với ellipse thì ngay cả các giao thức tốt vẫn thiếu 1-1.7 % so với tinh thể (VERIFIED), cần SWAP mới tới gần. Cho hỗn hợp vài hình tỉ lệ cố định: **không có nguồn nào ta mở được** nói nén chậm cho trạng thái đặc có trật tự. **(c)** Không thể kết luận cho trường hợp của ta từ vật lý.
- **Tường:** **(a)** Độ khớp giữa khe và chu kỳ lớp quyết định mật độ và cấu trúc (UNVERIFIED). **(b)** Dải 1500 chứa ~3 chiều dài mảnh (350-500). Số mảnh xếp dọc theo chiều 1500 chỉ là 3-4, nên "độ khớp" là tham số bậc nhất: ví dụ L = 500 xếp 3 vừa 1500, L = 400 xếp 3 chỉ 1200 (thiếu 20 %, trước khi kể mảnh khác). **(c)** Đây là cơ chế tự nhiên giải thích vì sao D7c/D10 mất lợi thế của lưới vô hạn: lưới 0.92 ở mặt phẳng vô hạn, 0.80-0.85 trong dải; và cũng giải thích vì sao máy thương mại làm "4 hàng dựng đứng" (1500/4 = 375, hợp loại L ~ 350-375). Hướng khai thác (mục 4.3 v): trộn nhiều loại trong cùng một cột sao cho tổng chiều dài ~ 1500 (bài toán knapsack 1-D trên chiều dài, có hai hướng xen kẽ 180 độ); D10 chỉ thử cột đơn loại, không thấy trong write-up đã đọc phép thử cột hỗn hợp.

## 3. Q3: Thuật toán cố ý nhắm tới trạng thái đặc có trật tự

| Thuật toán | Bằng chứng đã đọc (a) | Chi phí/độ mở rộng | Áp dụng cho 300-900 đa giác lõm, xoay tự do, 300 s x 8 lõi |
|---|---|---|---|
| ASC / LP tuần tự (Torquato-Jiao) | Nhanh và bền hơn LS, đảm bảo jam thật, sinh được cả vô trật tự và đặc nhất (UNVERIFIED, tóm tắt) | Ô nhỏ (<= vài chục hạt) | Chỉ khả thi cho ô tuần hoàn của MỘT kit; tuyến tính hóa NFP của đa giác lõm là việc nặng, >> 2 ngày |
| Nén sự kiện (LS) chậm | Mật độ jam giảm khi tốc độ tăng (UNVERIFIED) | Chi phí tăng tỉ lệ nghịch tốc độ | Sparrow đã là GLS hậu overlap, khác nén; thí nghiệm D12 (60 -> 240 s: < 0.7 %) cho thấy chậm hơn gần như không đổi gì |
| Biased SWAP + bậc tự do tạm thời (Hoy) | +~1 % ở alpha ~ 1.6, tối đa vài % ở alpha xa 1; tới < 0.4 % dưới tinh thể (VERIFIED trong abstract/html) | Không báo thời gian | Đối ứng: đổi chỗ hai mảnh KHÁC LOẠI có diện tích gần nhau rồi sửa chồng lấn; chưa thấy trong sparrow, cần kiểm mã |
| Population annealing / parallel tempering | Hợp cho thủy tinh; ví dụ hỗn hợp nhị phân tới phi ~ 0.6 (UNVERIFIED). Không tìm được bài dùng replica exchange theo áp suất để tìm packing đặc nhất | Tỉ lệ số bản sao | Có thể ghép với 8 lõi, nhưng không có bằng chứng ra packing đặc hơn |
| Gõ / cắt tuần hoàn | Làm mật độ tăng dần, hướng tới trật tự cục bộ, không ra một miền duy nhất (UNVERIFIED) | Tuyến tính theo số chu kỳ | Rẻ nhất: chỉ là lịch trình nén lại |
| Basin hopping, "cut-and-splice" GA | **Tôi không mở được nguồn nào cho packing**; không đưa vào bảng bằng chứng | | |

## 4. Q4: Lập luận cho trường hợp của ta

### 4.1 Bức tranh "đáy phẳng vô trật tự vs cực tiểu sắc có trật tự" có khớp mọi số đo?

| Số đo (b) | Bức tranh orchestrator dự đoán | Giải thích thay thế: tối ưu thật trong dải 1500 cũng vô trật tự ~0.85-0.86 | Phân biệt được? |
|---|---|---|---|
| Cùng bề rộng từ mọi điểm xuất phát, kể cả seed lưới (cắt vào dải ở mật độ 0.48-0.61) (D8) | Có: GLS "nấu chảy" cấu trúc rồi rơi về đáy rộng | Có: mọi cấu trúc ban đầu bị nén cùng về một mức | Không. Seed ở mật độ 0.48-0.61 rất loãng, không phải trạng thái trật tự bị jam |
| Thêm giờ ít giúp (60 -> 240 s < 0.7 %; 100 -> 300 s +0.5 điểm) | Có: kẹt trong bồn thủy tinh | Có: gần trần cấu trúc | Chỉ phân biệt nếu dịch bên trái đuôi theo N seed vẫn giảm (không có số hiện tại) |
| Solver khác ngang (D5), nhiễu seed ~1 % | Có | Có | Không |
| Lưới kép 0.92 vô hạn, 0.80-0.85 trong dải; cột khớp tường loại lớn ~0.83 (D6, D7c, D10) | **Mâu thuẫn một nửa:** trật tự thật có tồn tại, nhưng trong dải nó không đặc hơn GLS | Có: tường + độ khớp 1500 phá lợi thế | Đây là bằng chứng mạnh nhất chống lại bức tranh "trật tự đặc hơn" **trong dải** |
| GLS giữ không giữ lưới kể cả đơn loại (D8, D1: 0.796 đơn loại < 0.836 trộn) | Có | Có | Không |
| D14: đẩy trái chính xác chỉ thêm 0.3 % | Có (đã gần jam cục bộ) | Có | Không |
| Máy thương mại 0.867-0.878 (không khe, 12 phút, 4 hàng dựng đứng, chỉ tấm lớn) | Có: trật tự đặc hơn | Mâu thuẫn một nửa nếu tối ưu là 0.85-0.86, nhưng không so sánh táo được (khác khe, khác dữ liệu) | Chưa. Cần dữ liệu cùng khe |

**(c)** Hai điểm cần lưu ý khi so sánh với máy thương mại. Thứ nhất, hiệu chỉnh khe 1 mm: với mảnh quần dài 350-500 mm, chu vi ~ 1 m, nửa khe 0.5 mm phình thêm ~ 0.5e3 mm^2 trên diện tích mảnh cỡ 4e4-6e4 mm^2 thì khoảng 1-1.5 % (ước tính thô, giả thiết diện tích, cần tính từ polygon thật). Thứ hai, "chỉ tấm lớn": ta đo được mật độ mảnh lớn riêng lẻ dưới GLS ~0.80 (D2: bỏ 10.5 % diện tích hẹp 6.9 % cho 0.895/0.931 x 0.836 ~ 0.804, và D1). Như vậy nếu so với máy thương mại theo cùng ý nghĩa thì khoảng cách là ~0.855-0.865 (đã trừ khe) vs 0.80, khoảng 6-8 %. Đó là khoảng cách lớn hơn mức 3 % cần tìm, nhưng nó chứa cả hiệu ứng "không có mảnh nhỏ" và "dữ liệu khác" nên không dùng làm bằng chứng cho trần của ta.

Một chỉ số hình học nữa **(b, suy tính)**: mật độ khối 0.836 chia diện tích/bao lồi 0.89 cho 0.94, tức là ở mức bao lồi các mảnh đã xếp đặc hơn đĩa tinh thể 0.9069. Điều đó chỉ ra rằng mảnh đã lồng vào chỗ lõm của nhau; "tinh thể của hình này" không phải con số 0.9069 của đĩa. Không dùng 0.9069 làm trần.

### 4.2 Hỗn hợp kit: vật lý dự đoán gì
**(a)** (i) Hỗn hợp nhị phân đĩa cộng tính có tỉ lệ kích thước > ~0.74: trạng thái đặc nhất là tách pha hai tinh thể (UNVERIFIED, chỉ trích đoạn). Dưới ngưỡng đó mới có tinh thể hợp chất và random tiling (VERIFIED trong abstract: có "wide range of periodic crystal structures" và random tiling, không nêu ngưỡng). (ii) Hỗn hợp 1.4:1 với 50/50 là chất tạo thủy tinh (UNVERIFIED).
**(b)** Kit của ta có 3-6 loại lớn dài 350-500 mm (tỉ lệ kích thước >= 0.7) cộng mảnh nhỏ ~ 10 % diện tích; D7c: gom theo loại, vùng 1500-3000 mm đạt 0.73-0.80 (< 0.836); D2/D2b: mảnh nhỏ "đi nhờ lỗ trống".
**(c)** Dự đoán vật lý cho vô hạn: tách theo loại (đặc nhất) hoặc thủy tinh (nếu nén nhanh), không phải tinh thể hợp chất, vì các loại lớn có kích thước gần nhau. Trong dải 1500, chi phí của mặt tiếp giáp (seam) và độ khớp tường (4.1) làm tách theo loại thua. Nơi trật tự còn có thể tồn tại là **chiều dọc 1500**, không phải trong mặt phẳng: mỗi cột có tổng chiều dài các mảnh ~ 1500 (hỗn hợp loại), các cột ghép theo x với xen kẽ 180 độ. Đó là cấu trúc "hàng" thương mại (R2: tier/cluster). Mảnh nhỏ làm "chất độn" cho khe, tương tự hạt nhỏ trong lỗ hổng, và việc bỏ chúng (D2) chỉ cho 6.9 % khi mất 10.5 % diện tích, nghĩa là chúng gần như "miễn phí" ở trạng thái hiện tại.

### 4.3 Các thay đổi thuật toán, ưu tiên và tiên nghiệm

Bảng dưới: "Giảm bề rộng khối" là kỳ vọng trung tâm (so với khối GLS cùng ngân sách), "P(>=1 %)" là xác suất tôi gán. Tất cả là **(c)**; cơ sở số liệu ghi ở cột cuối. Các hiệu ứng cùng đánh vào bề rộng khối nên không cộng tuyến tính.

| # | Ý tưởng | Công sức | Kỳ vọng | P(>=1 %) | Cơ sở |
|---|---|---|---|---|---|
| iv | LP compaction chính xác (dịch + xoay nhỏ) sau GLS | 1-2 ngày nếu viết lại; tái dùng được nếu đã có bộ nén | 0.3-0.6 % | 8 % (P >= 0.3 % ~ 70 %) | D14: đẩy trái đơn mảnh +0.3 % chiều dài; Milenkovic 1998 theo R2: compaction tịnh tiến ~0.25-0.5 %, xoay thêm 0.1-1.7 % trên 5 layout công nghiệp. Chắc chắn nhưng nhỏ. Không thuộc chủ đề cảnh quan |
| ii | Gõ/cắt tuần hoàn: nở x %, nén lại, lặp (biên độ lớn 2-5 %) | Thấp, nếu warm start có sẵn (nhánh algo/v3-d8-lattice-seed) | 0.3-0.8 % | 15 % | Nguồn: nén tuần hoàn như annealing (UNVERIFIED). Số đo: D8 "explore fraction không liên quan" gợi ý lịch trình hiện có đã làm điều tương tự; D9 knob ~1 % mỗi thứ |
| vii | SWAP loại khác nhau (đổi chỗ 2 mảnh khác loại, diện tích gần) rồi sửa chồng lấn | 1-2 ngày; phải kiểm sparrow đã có move swap chưa | 0.3-1 % | 15 % | Hoy: SWAP đưa packing ellipse từ ~1.3-1.7 % dưới tinh thể lên < 0.4 % (VERIFIED). Chuyển giao yếu: đa phân tán hạt đồng dạng vs kit loại rất khác |
| iii | Tempering theo bề rộng giữa 8 worker, có trao đổi | 1-2 ngày | 0.3-0.7 % | 12 % | Không tìm được bằng chứng PT/PA ra packing đặc hơn; sparrow multi-seed đã dùng 8 lõi |
| i-a | "Robust ensemble" thật: y = 3-4 bản sao toàn khối, kéo về tâm (khoảng cách sau ghép cặp theo loại) | 2+ ngày (sửa loss của sparrow) | 0-0.8 % | 8 % | Baldassi: lợi ở bài toán nhị phân dạng "golf course"; ở ta mỗi bản sao chỉ còn 1/y thời gian, mất ~0.3-0.7 % theo log-thời-gian (D12) |
| i-b | Ép các bản sao kit trong khối về cùng sắp xếp tương đối (thiên lệch đều đặn) | 1-2 ngày | ~0 | 5 % | Tương đương chu kỳ trong x = D3 (chu kỳ/bề rộng ~1.00) và cặp cứng D8 (không lợi). Không phải robust ensemble của Baldassi |
| v | Gieo trật tự cho loại lớn, giữ cứng, mảnh nhỏ thả lỏng, lần này **cột hỗn hợp tổng ~1500 theo knapsack 1-D** | 2 ngày | 0-1 % | 10 % | Khác với D2b/D8: các lần trước dùng cột/cặp đơn loại. D10: cột đơn loại 0.83, mất ~10 % do lượng tử hóa cột; cột hỗn hợp có thể giảm lãng phí lượng tử nhưng seam vẫn tồn tại |
| vi | ASC: ô tuần hoàn cho MỘT kit, ô cao 1500 và có tường | > 2 ngày | 0-2 % | 8 % | D3: chu kỳ x/bề rộng ~1.00. ASC cho ô trong mặt phẳng vô hạn sẽ lặp lại lưới vô hạn 0.92 và mất khi cắt vào dải (D6, D7c) |

**Hiểu thêm (c):** logarit-thời-gian. D12: 60 -> 240 s (hai lần gấp đôi) giảm < 0.7 % tức <= 0.35 % mỗi lần gấp đôi; 100 -> 300 s: +0.5 điểm util. Nếu quy luật này tiếp tục, 3 % cần ~8-10 lần gấp đôi thời gian. Đó là dấu hiệu của động học kiểu thủy tinh (giống nén hạt), nhưng một trần cấu trúc gần đó cũng cho đường cong phẳng như vậy.

**Câu trả lời ngắn cho >= 3 %:** tổng kỳ vọng các ý tưởng trên ~1-1.5 % nếu mọi thứ đều chạy (không cộng tuyến tính), P(tổng >= 3 %) ~ 5 %.

### 4.4 Hai thí nghiệm bác bỏ rẻ nhất

Công cụ: `blk batch` (--t, --seeds, --rotations; khởi động ấm có ở nhánh algo/v3-d8-lattice-seed). Nhiễu seed ~1 % bề rộng nên mỗi quyết định dựa trên **trung vị tỉ lệ bề rộng ghép cặp (set, seed)** và cần >= 16 cặp (sai số trung vị ~0.3 %).

**Thí nghiệm A: gõ/nở-nén lại (ii).**
- Cấu hình: 8 set dev50 x 2 seed = 16 cặp, k = 4 (cấu hình ứng viên của D9) hoặc k = 2.
- Đối chứng: một lần nén T = 240 s. Biến thể: T = 60 s nén đầu, rồi 6 chu kỳ x 30 s, mỗi chu kỳ nở ngang +3 % (nhân x), nén lại từ layout hiện tại bằng warm start; giữ layout tốt nhất.
- Số quyết định: trung vị (bề rộng biến thể / bề rộng đối chứng). <= 0.99: tiếp tục (thêm biên độ, số chu kỳ). >= 0.997: bác bỏ. Cùng ngân sách thời gian là điều kiện bắt buộc.
- Phần thêm (miễn phí): ghi bề rộng theo từng chu kỳ để biết nở-nén có giảm dần theo log hay phẳng.

**Thí nghiệm B: SWAP khác loại (vii), nếu sparrow chưa có move này.**
- Từ layout cuối của đối chứng ở T = 240 s tại bề rộng W: thử W' = 0.99 W bằng cách hoán đổi tâm + góc của hai mảnh khác loại (diện tích chênh <= 15 %), sau đó cho GLS sửa chồng lấn trong 20 s; lặp tới 10 lần; chấp nhận nếu khả thi. 
- Cùng 16 cặp. Số quyết định: tỉ lệ cặp có W' khả thi >= 25 % và trung vị bề rộng cuối <= 0.99 so với đối chứng thì tiếp tục. Nếu dưới 10 % cặp khả thi, bác bỏ.
- Thí nghiệm chẩn đoán miễn phí, **không cần chạy mới** (làm trước A và B): đọc lại số đo D12/D9 để vẽ min theo N seed. Nếu min giảm tiếp khi N tăng từ 4 đến 16 (đuôi thủy tinh), ngưỡng chưa phải cấu trúc; nếu min phẳng từ N = 4 thì ta ở trần cấu trúc và cả hai thí nghiệm có tiên nghiệm thấp hơn nữa.

## 5. Bottom line

**Không (P ~ 5 %) cho mục tiêu >= 3 % hẹp hơn từ chủ đề này.** Lý do:
1. **(a)** Phần flat-minima chỉ có Baldassi/Zecchina là thật sự thuộc bài toán thỏa ràng buộc, và họ chứng minh lợi ích trên bài toán nhị phân có ngưỡng thuật toán thấp hơn ngưỡng cấu trúc; họ không chứng minh cảnh quan xếp hình liên tục có cấu trúc đó.
2. **(a)** Vật lý jamming 2D: trạng thái vô trật tự chỉ xuất hiện khi đa phân tán đủ mạnh; với hình thuôn, khoảng cách giữa nén tốt và tinh thể chỉ ~1.3-1.7 %, và SWAP thu hẹp còn < 0.4 %. Nếu kit ta nằm ở chế độ tương tự, mức tăng khả dĩ là 1-2 %, không phải 3 %+.
3. **(b)** Dữ liệu của ta cho thấy trật tự trong dải 1500 không đặc hơn GLS (D10 0.83, D7c 0.73-0.80), tức là phần "trật tự đặc hơn" của giả thuyết không được chính số đo của ta ủng hộ.
4. **(c)** Khoảng cách còn lại tới máy thương mại nhiều khả năng đến từ cấu trúc theo cột/template khớp 1500 (R2), tức hướng constructor, không phải cảnh quan.

**Điều không biết:** (1) có hay không có move swap trong sparrow (cần đọc mã); (2) đuôi trái của phân phối seed (chẩn đoán miễn phí ở 4.4); (3) ngưỡng 0.74 của Fayen et al. và các tuyên bố tốc độ nén của Lubachevsky-Stillinger mới có từ đoạn trích, chưa đọc gốc.

## 6. Danh mục tham khảo

VERIFIED = đã mở và đọc phần liên quan (ghi rõ abstract hay thân bài). UNVERIFIED = chỉ có đoạn tóm tắt tìm kiếm.

| Nguồn | URL / DOI / arXiv | Nhãn |
|---|---|---|
| Keskar et al., On large-batch training... sharp minima | arXiv:1609.04836 | VERIFIED (abstract) |
| Dinh et al., Sharp minima can generalize for deep nets (ICML 2017) | arXiv:1703.04933 | VERIFIED (abstract) |
| Foret et al., Sharpness-Aware Minimization | arXiv:2010.01412 | VERIFIED (abstract) |
| Chaudhari et al., Entropy-SGD (ICLR 2017) | arXiv:1611.01838 | VERIFIED (abstract) |
| Chaudhari et al., (AnnealSGD, spin-glass landscape) | arXiv:1511.06485 | VERIFIED (abstract; tiêu đề chưa lấy được) |
| Garipov et al., loss surfaces, mode connectivity | arXiv:1802.10026 | VERIFIED (abstract) |
| Baldassi et al., Subdominant dense clusters..., PRL 115, 128101 | arXiv:1509.05753 | VERIFIED (abstract) |
| Baldassi et al., Unreasonable effectiveness..., PNAS 113:E7655, doi:10.1073/pnas.1608103113 | arXiv:1605.06444; https://pmc.ncbi.nlm.nih.gov/articles/PMC5137727 | VERIFIED (abstract + trích thân bài) |
| Baldassi, Pittorino, Zecchina, Shaping the learning landscape..., PNAS 117:161, doi:10.1073/pnas.1908636117 | arXiv:1905.07833; PMC6955380 | UNVERIFIED |
| Hochreiter & Schmidhuber, Flat Minima, Neural Comput. 9(1):1-42 | doi:10.1162/neco.1997.9.1.1 (từ trang tổng hợp, chưa kiểm) | UNVERIFIED |
| Torquato & Stillinger, Jammed hard-particle packings: from Kepler to Bernal and beyond | arXiv:1008.2982 | VERIFIED (abstract) |
| Torquato, Truskett, Debenedetti, Is random close packing of spheres well defined? | arXiv:cond-mat/0003416 | UNVERIFIED |
| Atkinson, Stillinger, Torquato, Existence of isostatic MRJ monodisperse hard-disk packings, PNAS 111:18436, doi:10.1073/pnas.1408371112 | https://pmc.ncbi.nlm.nih.gov/articles/PMC4284597 | VERIFIED (thân bài, qua trích đoạn) |
| Torquato & Jiao, Robust algorithm... via linear programming (ASC), PRE 82 (2010) | arXiv:1008.2747 | UNVERIFIED |
| Atkinson, Jiao, Torquato, Maximally dense packings of 2D convex and concave noncircular particles, PRE 86, 031302 | arXiv:1405.0245; doi:10.1103/PhysRevE.86.031302 | UNVERIFIED |
| Hoy, Generating ultradense jammed ellipse packings using biased SWAP | arXiv:2409.19196 | VERIFIED (abstract + trích html) |
| Anderson et al., Shape and symmetry determine 2D melting of hard regular polygons, PRX 7, 021001 | arXiv:1606.00687 | UNVERIFIED |
| Fayen et al., Infinite-pressure phase diagram of binary mixtures of (non)additive hard disks | arXiv:2003.08889 | VERIFIED (abstract); ngưỡng 0.74 UNVERIFIED |
| Callaham & Machta, Population annealing simulations of a binary hard sphere mixture, PRE 95, 063315 | arXiv:1701.00263 | UNVERIFIED |
| Lubachevsky & Stillinger, Geometric properties of random disk packings, J. Stat. Phys. 60:561 (1990) | doi:10.1007/BF01025983 | UNVERIFIED (qua bài thứ cấp) |
| Knight et al., Density relaxation in a vibrated granular material, PRE 51:3957 (1995) | doi:10.1103/PhysRevE.51.3957; https://www.osti.gov/biblio/45551-density-relaxation-vibrated-granular-material | VERIFIED (abstract trang OSTI); phần "logarit" UNVERIFIED |
| Cắt tuần hoàn 2D đĩa | arXiv:2411.03667 | UNVERIFIED |
| Hạt cứng giữa hai tường | arXiv:cond-mat/0604169, arXiv:0705.3135 | UNVERIFIED |
| Milenkovic, Rotational polygon overlap minimization and compaction, Comput. Geom. 10 (1998) | cs.miami.edu/~vjm/Papers/rpomc.pdf | VERIFIED trong tài liệu nội bộ R2, chưa mở lại ở đây |

Tài liệu nội bộ dùng: research/23_plan_hierarchical_clusters.md, research/exp_V3_R2_commercial_automarkers.md, research/exp_V3_D10_wall_fitted.md (nhánh v3-d10), cùng các con số D1, D2/D2b, D3, D5, D6, D7c, D8, D9, D12, D14, D16 do orchestrator cung cấp (tôi chỉ đọc lại trực tiếp D10, R2 và tài liệu 23; các số còn lại lấy từ brief).
