# exp_V3_R2 — Commercial automarker: cấu trúc "4 hàng dựng đứng, 0/180 xen kẽ, tilt nhỏ" được tạo ra như thế nào? (2026-12-22)

Phạm vi: chỉ đọc web/tài liệu, không chạy solver, không git. Không dùng thông tin dự án trong truy vấn web.
Nhãn: **VERIFIED** = đã mở và đọc phần liên quan (trang gốc, hoặc PDF tải về và trích bằng pdftotext). **UNVERIFIED** = chỉ có đoạn trích do công cụ tìm kiếm tóm tắt (kể cả khi đoạn trích nói là trích từ PDF), hoặc trang bị chặn (403/429/paywall/PS bitmap). Nhãn [own] = ý tưởng/thiết kế của tôi, KHÔNG có trong nguồn.

## 0. Kết luận ngắn (trung thực)

1. **Không có nguồn công khai nào mô tả thuật toán bên trong AccuNest, Diamino, Optitex Nest++, Gemini Nest Expert, Tukatech, Assyst automarker, v.v.** Tôi chỉ tìm được trang marketing và trang help (Optitex help bị redirect, không đọc được). Mọi câu về "bên trong" các sản phẩm này đều là suy luận. Đây là kết quả âm tính quan trọng.
2. **Có 3 cơ chế công khai, được chứng thực bằng patent/paper, giải thích được cấu trúc "hàng + xen kẽ + tilt" mà không cần solver tối ưu toàn cục:**
   - **(a) Database/template**: Gerber US 5,703,781 (VERIFIED) copy vị trí + góc xoay từ một marker người làm "tương tự", rồi sửa chồng lấn (Minkowski) và compaction LP. Cấu trúc 4 hàng xen kẽ trong ảnh nhà máy rất có thể là kế thừa từ marker mẫu của con người, không phải do solver tự phát hiện. [own: suy luận]
   - **(b) Cluster/tier-template**: EP 1 069 521 (VERIFIED) và EP 0 880 910 Assyst (VERIFIED) mô hình marker quần jean bằng các "cluster" = hàng ngang (tier) có chiều dài bằng một mảnh panel, cạnh đó cluster riêng cho cạp quần, mảnh nhỏ nhét sau. Đây chính xác là "hàng mảnh lớn trước, mảnh nhỏ lấp sau".
   - **(c) Milenkovic–Daniels–Li**: đặt panel lớn bằng heuristic riêng, đặt trim vào khe, rồi compaction LP; tilt ≤ 3° (VERIFIED trong bài 1998). Hiệu suất quần 89–91% (UNVERIFIED, đoạn trích của TR-13-93).
3. Mô tả chính xác "panel đặt theo cột bằng panel placement heuristic, trim bằng containment" **không tìm được văn bản gốc**: tất cả PDF/PS liên quan (TR-13-93 trên Harvard DASH: 429; luận án Li/Daniels: không có bản mở; wacg96.ps.gz/ejor.ps.gz tải được nhưng là dvips bitmap font, không trích chữ được, không có công cụ render PS trên máy này; Springer: paywall) không đọc được. Chỉ có abstract-level (UNVERIFIED).
4. Con số 87% trong ảnh nhà máy so với 83.6% của ta: nằm trong khoảng 89–91% (human-level, 1990s, tilt ≤3°) mà Li–Milenkovic nêu cho quần; không có nguồn nào cho biết buffer/gap trong các con số đó. Khoảng cách 3–4 điểm có thể thu hẹp được về nguyên tắc, nhưng không có bằng chứng định lượng nào cho dữ liệu của ta.

## 1. Q1 — Những gì công khai về engine thương mại

| Hệ thống | Điều tìm được | Nhãn |
|---|---|---|
| **Gerber US 5,703,781** "Automatic market[sic] making system and method" | CSDL SQL các marker cũ; tìm marker "tương tự" (tên/style, khổ, hiệu suất, size, số bundle), xếp hạng theo số tiêu chí khớp; ghép từng mảnh mới với mảnh marker cũ theo style/size/tên; copy position + rotation; chỉnh theo ràng buộc; đo hiệu suất so với mục tiêu; nếu chưa đạt: sửa chồng lấn bằng Minkowski sum, rồi compaction (mảnh = vật rắn không ma sát; "gravity" sang trái hoặc "reach in" mở khe), quy về chuỗi LP, chia marker thành các vùng và compact từng vùng, vùng có mảnh "hard-to-place" được ưu tiên; hết thời gian thì báo marker tốt nhất. Không có số hiệu suất, không nhắc hàng/cột. | VERIFIED (patents.google.com/patent/US5703781) |
| EP 0 664 091 (Gerber, bản tiền thân) | Cùng ý tưởng dùng marker có sẵn | UNVERIFIED (snippet) |
| **Assyst EP 0 880 910** (Palfreyman, 1998) | Marker = một cluster lớn chia thành cluster nhỏ tới từng mảnh. Ví dụ jeans: nhóm cạp + hai "tier" panel. Cluster có biên hình học (thường chồng lên cluster bên cạnh) và loại mảnh được phép. "Goal net": goal (quyết định) và interactor (hành động: Stacker cho cạp, TierInitiator mở tier trái nhất); quan hệ "presupposition": PANELS chỉ được chú ý khi BANDS đã thỏa mãn. Interactor làm 3 bước scouting/testing/building. Thời gian chạy ví dụ đồ chơi: 146 s (không cluster) -> 106 s (cluster cạp) -> 37 s (ràng buộc mảnh khó vào tier trái). Không có % hiệu suất. | VERIFIED (patents.google.com/patent/EP0880910A1/en) |
| **EP 1 069 521** "method for producing a marker" | Cluster-template + piece-template. Thuật toán: lấy cluster-template đầu, đặt theo specification; lấy từ dãy mảnh thứ hai mảnh đầu thỏa quan hệ vị trí, đặt vào cluster theo "placement field" (trường hút/đẩy, ví dụ điểm đẩy đẩy mảnh ra biên/góc); lặp tới khi không mảnh nào vừa; sang cluster kế. Nếu hiệu dụng vật liệu dưới ngưỡng: gỡ mảnh, sắp lại thứ tự, thử lại, dừng khi đạt ngưỡng hoặc hết ngân sách thời gian. "Clearance area" cấm tâm mảnh nhỏ gần biên để không chặn chỗ mảnh lớn cho cluster sau; cluster chồng nhau cho phép mảnh nhô sang cluster kế; cluster lồng nhau. **Ví dụ jeans (Fig. 11): hai cluster có kích thước bằng chiều dài một panel, một cluster riêng chỉ chứa cạp, phần panel còn lại tối ưu cùng nhóm túi.** Nói rõ: cluster nhỏ + ràng buộc chặt -> nhanh; cluster lớn + ràng buộc lỏng -> hiệu suất cao nhưng chậm; nỗ lực tăng nhanh hơn tuyến tính khi yield tăng (lợi suất giảm dần); bài toán đơn giản hoá là NP-complete. Không có % hiệu suất. | VERIFIED (patents.google.com/patent/EP1069521A1/en) |
| Gerber AccuNest MC | "phân tích nhiều lời giải nesting, chọn utilization cao nhất"; Multi-Core "tốt hơn đến 1%" (product sheet) hoặc "đến 2%" (báo chí); 8 core "khám phá gấp 8 lần số chiến lược"; chạy không người trông qua đêm. Không có đường cong hiệu suất theo thời gian. | UNVERIFIED (snippet; trang aeccafe 403) |
| Optitex Nest++ / Nest++2 / Pro | Có cap thời gian, "tiếp tục tìm đến hết thời gian"; Pro đa lõi; compaction sau nesting có từ 15.6SP3; Nest++2 thêm xoay theo tilt-angle; ràng buộc orientation/buffer/matching. Không có số liệu. Trang help gốc redirect, trang sản phẩm chỉ marketing. | trang optitex.com/products/marker VERIFIED (chỉ marketing); phần còn lại UNVERIFIED |
| Lectra Diamino / Valia, Tukatech, Gemini Nest Expert, Shape Shifter/"Prophet", Morgan Tecnica, Polytropon, Human Solutions | Không tìm được mô tả thuật toán. Lectra: V6 tăng 0.3% so với bản cũ (1 user, UNVERIFIED). | UNVERIFIED / không có |
| iFactory (vendor blog) | CAD 81–85%, "AI" 89–93% cho quần (từ D4); số của vendor, không kiểm chứng. | Vendor claim |

**Cơ chế cụ thể rút ra (chỉ những gì có nguồn):**
- Mảnh lớn (panel) tạo thành "tier"/hàng có chiều dài bằng một panel; cạp quần tách riêng; mảnh nhỏ (túi...) tối ưu sau trong khe còn lại (EP 1 069 521 Fig. 11, EP 0 880 910 Fig. 1). VERIFIED.
- Thứ tự ưu tiên: panel (khó) trước, mảnh nhỏ sau, có "clearance" để mảnh nhỏ không chiếm chỗ panel kế. VERIFIED.
- Compaction LP có phân vùng, ưu tiên mảnh khó (Gerber). VERIFIED.
- Tận dụng marker người làm qua CSDL (Gerber; Li–Milenkovic "database-driven"). VERIFIED (Gerber), UNVERIFIED (Li–Milenkovic, abstract).
- Xoay 180 xen kẽ và "S-curve interlock": **không có nguồn nào mô tả tường minh**. Chỉ có (i) Milenkovic nói các nhà sản xuất cho phép tilt "thường không quá 3 độ" (VERIFIED), (ii) hướng dẫn PrimeCenter nói đặt rotation = 180 để giữ hướng (UNVERIFIED). Cấu trúc xen kẽ trong ảnh là suy luận/quan sát, [own].
- Hiệu suất theo thời gian: chỉ có định tính (EP 1 069 521: lợi suất giảm dần; Optitex: chạy tới hết cap; Gerber: nhiều lõi = nhiều chiến lược). **Không có đường cong 1 phút / 10 phút / 1 giờ nào được công bố.** Ảnh nhà máy (12 phút, 86.7–87.8%) là điểm dữ liệu duy nhất của ta.

## 2. Q2 — Dòng Milenkovic / Daniels / Li

### 2.1 Danh mục (đã xác định tồn tại; hầu hết không đọc được nội dung)
| Tài liệu | Nội dung / vai trò | Nhãn |
|---|---|---|
| Milenkovic, Daniels, Li, "Automatic Marker Making", CCCG 1991 (cccg91.ps.gz) | Hệ thống đầu tiên | Tải lỗi (trang trả HTML); UNVERIFIED |
| Milenkovic, Daniels, Li, "Placement and Compaction of Nonconvex Polygons for Clothing Manufacture", 4th CCCG 1992, tr. 236–243 | Panel placement + compaction cho quần | Chỉ biết tên/venue; UNVERIFIED |
| Li & Milenkovic, "Compaction and separation algorithms for non-convex polygons and their applications", EJOR 84(3):539–561 (1995); TR-13-93 | Compaction LP (vị trí, nhanh ~100x so với mô phỏng vật lý); separation tối thiểu chuyển động là NP-complete nhưng có local optimum; kết hợp CSDL marker người + kỹ thuật so khớp -> layout "tiệm cận người" | Abstract trang Miami: VERIFIED. PDF TR-13-93: 429, không đọc |
| TR-13-93 (đoạn trích qua công cụ tìm kiếm) | "pants marker do người làm hiệu suất 89.62%"; "thuật toán đặt panel (large piece) có thể vượt người ít nhất 60% trường hợp; trung bình sau đặt panel tự động + compaction hơi tốt hơn trung bình người"; "pants marker tự động 89–91%, có thể trong vòng ~1% so với tối ưu" | UNVERIFIED (đoạn trích) |
| Li, PhD thesis Harvard 1994, TR-15-94 "Compaction algorithms for non-convex polygons and their applications" | Có chương marker making | Chỉ biết tồn tại; UNVERIFIED |
| Daniels, PhD thesis Harvard 1995, TR-12-95 "Containment algorithms for nonconvex polygons with applications to layout" | Containment dịch chuyển (không xoay) cho polygon không lồi, nhiều thành phần | Trang DASH: abstract-level; UNVERIFIED |
| Daniels & Milenkovic, "Multiple translational containment" Part I/II, Algorithmica 1997 | Containment k mảnh | Chỉ tên; UNVERIFIED |
| Daniels & Milenkovic, "Column-based strip packing using ordered and compliant containment", WACG 1996 (LNCS 1148, tr. 33–38) | "Oriented strip packing": nhiều polygon không lồi, mỗi mảnh vài hướng, dải rộng cố định, tối thiểu chiều dài. **Ordered containment**: tuyến tính theo k khi các polygon dài theo một chiều container và có thứ tự theo chiều kia. **Compliant containment**: đã có mảnh đặt sẵn, thêm mảnh mới và đồng thời có chuyển động không chồng lấn của mảnh cũ để vừa. Dùng cho k <= 10, làm khối xây cho heuristic cho k >> 10. | UNVERIFIED (đoạn trích). File wacg96.ps.gz tải được nhưng là bitmap, không đọc |
| Milenkovic, "Rotational polygon overlap minimization and compaction", Comput. Geom. 10 (1998) 305–318 | Xem 2.2 | **VERIFIED** (PDF từ cs.miami.edu/~vjm/Papers/rpomc.pdf, pdftotext) |

### 2.2 Những điều VERIFIED từ bài Milenkovic 1998 (PDF đọc được)
- Công nghiệp may: vì vải có grain nên chỉ cho một tập hướng hữu hạn; "nhà sản xuất thường cho xoay nhỏ (tilting), điển hình không quá 3 độ, nhưng đủ để khác biệt đáng kể về hiệu quả vải".
- "Phần mềm layout hiện dùng bị giới hạn ở khoảng 5% sau người về hiệu quả vải" (theo nguồn trong ngành, lúc đó). Các hướng liệt kê: SA, boundary matching, nhóm polygon thành sub-rectangle, GA, incremental, **database-driven layout [16,18]**, hybrid.
- Translational compaction đã dùng trong công nghiệp từ 1993: layout >100 mảnh, 4–5 vòng lặp, "dưới một phút trên PC"; giảm lãng phí trung bình ~0.5% (đồ lót > 1%), **quần nam trung bình ~0.25%**. Nghĩa là marker người làm gần như đã là local minimum; compaction chỉ nhặt phần nhỏ.
- Thêm tilt: thí nghiệm của Li trên 162 layout cho thấy thêm xoay tiết kiệm "ít nhất 49% vải nhiều hơn" so với chỉ compaction tịnh tiến (tức gần 1.5x lợi ích của compaction thuần).
- Bảng 1: compaction xoay trên 5 layout công nghiệp (23–360 mảnh, đã tịnh tiến compaction) cho thêm giảm chiều dài 1.65, 1.12, 0.12, 0.43, 1.52%; 22–33 vòng LP; thời gian 41 s đến 15890 s (DEC Alpha, 1998), thời gian ~ bậc hai theo kích thước; gợi ý chia vùng.
- Giới hạn bước: |dx|,|dy| <= 0.25 inch, |dtheta| <= 0.1 rad mỗi vòng.

### 2.3 Chiến lược "panel theo cột -> trim bằng containment -> compaction": đã chứng thực được tới đâu?
- Chứng thực (VERIFIED/abstract): có thuật toán đặt panel riêng (ref [21] trong TR-13-93), compaction LP, separation + CSDL marker người.
- **Không chứng thực được** (không mở được văn bản): panel được đặt *theo cột* bằng chính heuristic nào; trim đặt bằng containment ra sao; số liệu hiệu suất cụ thể theo từng bước. Cụm "column-based" chỉ chắc chắn nằm trong tiêu đề bài WACG 1996 (strip packing tổng quát, k <= 10 mỗi cột/containment).
- Điều gì có thể làm trong 1–2 ngày: không tái hiện được các thuật toán containment chính xác (Daniels), vì không có văn bản. Làm được: [own] dựng lại **hình dạng** của quy trình (panel theo hàng -> trim vào khe -> compaction) bằng công cụ có sẵn của ta (NFP/collision từ jagua-rs, sparrow làm compaction/separation), xem Mục 5.

## 3. Q3 — Row/column nhiều kiểu mảnh trong văn học rộng hơn

| Nguồn | Nội dung | Dùng được cho hàng hỗn hợp? | Nhãn |
|---|---|---|---|
| Stoyan & Patsuk 2000 EJOR 124:204–216 ("optimal lattice packing of congruent oriented polygons"); Stoyan & Pankratov 1999 EJOR 113:653–675 (regular packing) | Lattice/double-lattice cho polygon **giống nhau** | Không: đơn kiểu. Trang IDEAS không có abstract. Slide Geseke: "double lattice = lattice của S0 ∪ S1, S1 là bản xoay của S0" | Chỉ tên/slide: UNVERIFIED |
| aPriori cost-model guide (blanking) | Double-row blank layout có hai loại: interlocking và non-interlocking; pitch = chiều theo hướng cuộn + khoảng cách | Một kiểu mảnh; chỉ là định nghĩa | UNVERIFIED (snippet) |
| Cimatron nesting help | "tự động tìm góc xoay tối ưu" cho utilization dải | Một kiểu | UNVERIFIED (snippet) |
| Slide strip-layout (scribd) | economy factor = diện tích × số hàng / (pitch × bề rộng dải) | Công thức định nghĩa, một kiểu | UNVERIFIED |
| Gardeyn et al. sparrow (D4/D11) | Tác giả nói sparrow thiếu cơ chế khai thác tính đều đặn ở instance đồng nhất | Không có construction | từ D4/D11 |
| arXiv 2509.13329 (open-source heuristic) | Ghi chú: constructive heuristic kém xa SOTA; Umetani–Murakami: nhiều ngành chỉ cho 0/180 | Không | UNVERIFIED (snippet) |
| Daniels–Milenkovic WACG 1996 | Chiến lược cột + ordered containment cho nhiều kiểu mảnh, mỗi mảnh vài hướng | **Có**, đây là thứ gần nhất về nguyên tắc (mảnh khác nhau, thứ tự, vài hướng) nhưng chỉ k <= 10 mỗi containment | UNVERIFIED |
| EP 1 069 521 / EP 0 880 910 | Tier/cluster = hàng, mảnh khác loại cùng cluster, nhồi theo thứ tự + placement field | **Có**: đây là công thức xây hàng hỗn hợp duy nhất có mô tả tường minh, nhưng ở mức hệ thống (không có công thức pitch hình học) | VERIFIED |

**Kết luận Q3:** không tìm được construction tường minh có công thức pitch chính xác cho hàng **hỗn hợp** nhiều kiểu mảnh 0/180 + tilt. Mọi thứ tường minh về pitch (lattice, double-row) đều là một kiểu mảnh. Phần "hàng hỗn hợp" phải tự thiết kế [own] (Mục 5): pitch của cặp (i,j) được tính bằng NFP số, không cần công thức đóng.

## 4. Q4 — Hiệu ứng kit/ratio, buffer

| Nguồn | Phát hiện | Nhãn |
|---|---|---|
| Nilanto et al., Tekstilna industrija 72(3), 2024 (Modaris V6R1 vs Gemini Pattern Designer X17; áo knit; 5 size S–XXL, ratio 1:3:4:3:1, khổ 165 cm) | Marker nhà máy 5 size: **86.72%**. Chia thành marker 2–3 size, thử 120 tổ hợp (10 đại diện) với khổ 164–166 cm: trung bình mỗi nhóm 87.99–92.73%, tốt nhất **92.73%** (+6.01 điểm). Tức **ít size/ít mảnh hơn trong một marker, kèm chọn khổ vừa, cho hiệu suất cao hơn**, ngược với quan niệm sách giáo khoa "nhiều size nhiều dư địa". Lưu ý: chọn tốt nhất trong nhiều tổ hợp (selection bias), khổ thay đổi, một style knit, hiệu suất nhà máy và Lectra từ hai phần mềm khác nhau, không có buffer được nêu. | VERIFIED (PDF, pdftotext) |
| Sách/slide (textilelearner, slideshare) | "Nhiều size hơn -> nhiều dư địa tiết kiệm"; "hiệu suất tăng tuyến tính theo khổ vải"; tăng số áo và size trong một marker có thể tăng utilization nhưng gây khó cho cut-order plan | UNVERIFIED (snippet, nguồn thứ cấp) |
| Blog vendor | 2 inch khổ khác biệt: 85% -> 75% | UNVERIFIED, minh hoạ |
| Milenkovic 1998 | Phần mềm tự động ~5% sau người; compaction quần nam ~0.25% | VERIFIED |
| Domović et al., AUTEX 2018 (hyper-heuristic Grid) | Hiệu suất 80.13–86.7% trên các dataset ESICUP (ALBANO, DAGLI, MAO, MARQUES, SHIRTS) | UNVERIFIED (snippet) |

**Không tìm được nguồn nào định lượng hiệu suất theo số áo trong marker hay đặt buffer/gap trong các số 87–91%.** Các con số hiệu suất trong tài liệu may thường tính diện tích mảnh / (khổ x chiều dài), thường có buffer cắt nhỏ nhưng khác 1 mm; điều này không xác minh được. Hệ quả cho ta: so sánh 87% (ảnh) với 83.6% (ta) có ít nhất các yếu tố gây nhiễu sau, không thể tách bằng nguồn: (i) khe 1 mm của ta là cứng, nhà máy có thể 0 hoặc khác; (ii) kit của ta nhỏ (chiều dài 6000 mm, vài panel mỗi loại), nên hiệu ứng đầu/cuối marker lớn; marker thương mại có thể dài hơn; (iii) mix size/ratio khác; (iv) định nghĩa hiệu suất (có tính phần dư hoặc không). [own] Nên đo hiệu suất của ta ở cùng định nghĩa trước khi kết luận còn 3 điểm.

## 5. Q5 — Đề xuất thuật toán cho bài toán của ta

Ký hiệu: H=1500 (bề rộng, trục y), L=6000 (chiều dài, trục x). "Hàng" = chuỗi panel dựng đứng, trục dài panel gần song song trục y. Hình trong ảnh: 4 hàng xếp chồng theo y hay 4 panel xếp chồng theo y? [own giải thích]: 4 panel xếp chồng theo y (mỗi panel ~350–400 mm trên H=1500), và mỗi "hàng" thực ra là một dãy x (cột chạy theo chiều dài marker) với panel xen kẽ 0/180. Đây trùng "cluster có chiều dài bằng một panel" (EP 1 069 521) và "tier" (EP 0 880 910). Tôi dùng chữ "hàng" cho dãy dọc theo x, có 4 hàng theo y.

### Nguồn vs tự thiết kế
| Bước | Nguồn | Ghi chú |
|---|---|---|
| Panel trước, mảnh nhỏ sau | EP 1 069 521, EP 0 880 910, Milenkovic (UNVERIFIED) | VERIFIED |
| Cluster/tier theo chiều dài panel; cạp riêng | EP 1 069 521 Fig. 11 | VERIFIED |
| Clearance để mảnh nhỏ không chiếm chỗ panel kế | EP 1 069 521 | VERIFIED |
| Tilt <= vài độ, xoay 180 | Milenkovic 1998 (tilt <= 3°) | VERIFIED; 180 xen kẽ: [own] |
| Compaction LP có vùng; copy từ marker mẫu | Gerber US 5,703,781; Li–Milenkovic | VERIFIED |
| Tính pitch cặp bằng NFP, DP/beam chọn thứ tự và tilt trong hàng | [own] | |
| Chọn gán kiểu mảnh vào hàng để tổng bề cao = H | [own] | |
| Stagger giữa các hàng để "S-curve" khớp nhau | [own] (nguồn chỉ mô tả cấu trúc ảnh) | |
| Lấp mảnh nhỏ bằng sparrow với mảnh lớn cố định | [own] | cần kiểm tra khả thi kỹ thuật |

### Phác thảo (mỗi bước: quyết định cần đưa ra)
**B0. Lượng hoá mảnh.** Tách kit: mảnh lớn (panel) và mảnh nhỏ. Quyết định: ngưỡng "lớn". Đo A_L (tổng diện tích panel), A_s (mảnh nhỏ), và bề cao hiệu dụng h_i(θ) của từng loại panel khi tilt θ (chiều cao bao theo trục y).
**B1. Số hàng theo y và gán loại.** R = số panel chồng theo y (kỳ vọng 4). Quyết định: mỗi "cột y" gồm những loại nào (ví dụ A,B,A,B hoặc A,A,B,B) sao cho tổng h_i(θ_i) + (R-1)·gap (+ lồng nhau do S-curve) ≈ H; tilt cho phép co/giãn h_i vài mm đến vài chục mm. Cách làm: liệt kê tổ hợp (số loại panel nhỏ nên rất ít).
**B2. Pitch cặp.** Với mỗi cặp có thứ tự (i, θ_i, o_i) -> (j, θ_j, o_j) với o ∈ {0, 180}: tính NFP của hai polygon đã xoay (jagua-rs/ shapely), với dịch y tự do trong khoảng cho phép, giá trị x nhỏ nhất để không chồng và giữ khe 1 mm. Lưới θ ∈ [-6°, 6°] bước 1–2°, dy bước ~5 mm. Đầu ra: bảng pitch P[(i,θ,o),(j,θ',o')](dy). Chi phí tính: vài nghìn cặp, rẻ.
**B3. Dựng một hàng.** DP/beam trên chuỗi: trạng thái = (kiểu mảnh cuối, θ, o, dy tích luỹ); mục tiêu = tổng pitch nhỏ nhất cho nhiều bản kit; ràng buộc: số panel mỗi loại = số kit. Quyết định: xen kẽ 0/180 bắt buộc hay để DP chọn; có nên lấy tilt chung cho cả hàng không.
**B4. Ghép các hàng theo y.** Mỗi hàng có biên trên và biên dưới (envelope) theo x. Stagger s_k (dịch x) giữa hàng k và k+1 để envelope khớp: tìm s_k tối thiểu hoá khoảng trống (hoặc tối thiểu hoá bề cao yêu cầu); R hàng phải vừa H. Quyết định: tilt từng hàng có độc lập không; hàng nào bị cắt cụt ở đầu/cuối (end effect của L=6000).
**B5. Kit đầy đủ.** Vì chỉ có kit lặp, hàng dài ~L; số panel mỗi loại = số kit: quyết định làm sao tránh "cột cuối dở dang" (lỗi đã gặp ở D7c: mất kit). Cách: quyết định số panel mỗi hàng chia đều (kit x loại / R) cho tới khi dư thì hàng cuối ít hơn và dành chỗ cho mảnh nhỏ.
**B6. Mảnh nhỏ vào khe.** Khoảng trống = container trừ panel. Hai lựa chọn: (a) greedy hole-fit mảnh nhỏ theo diện tích giảm dần với xoay tự do; (b) chạy sparrow chỉ cho mảnh nhỏ với panel làm vật cản cố định (cần kiểm tra jagua-rs hỗ trợ item cố định/hole của container). Có "clearance" kiểu EP 1 069 521 để mảnh nhỏ không chặn khe cần cho panel còn lại (nếu dựng panel xong trước thì không cần).
**B7. Compaction/hoàn thiện.** Cho toàn bộ layout làm điểm khởi đầu của sparrow ở giai đoạn exploration (nếu có thể inject solution) hoặc LP compaction tịnh tiến+xoay nhỏ theo Li/Milenkovic (bước |d|<=6 mm, |dθ|<=0.1 rad, 22–33 vòng). Kỳ vọng cộng thêm nhỏ: nguồn cho 0.1–1.7% chiều dài từ compaction xoay, ~0.25% quần nam từ compaction tịnh tiến (VERIFIED), nhưng đó là trên marker người đã tốt; không áp dụng trực tiếp cho layout dựng sẵn.

### Thử nghiệm rẻ nhất (cổng quyết định, không cần dựng toàn bộ)
**Test T1 (khoảng nửa ngày, Python/shapely, 1 luồng).** Chỉ panel lớn, bỏ mảnh nhỏ:
1. Với mỗi loại panel, tính bảng pitch (B2) và pitch xen kẽ tốt nhất của chuỗi đơn loại (0/180, tilt lưới). Chuỗi đồng loại trước: kiểm tra có lặp lại "lattice 0.93 vô hạn" nhưng ở R hàng.
2. Dựng hàng hỗn hợp theo kit (B3) và ghép R hàng (B4) với lưới stagger; đo mật độ chỉ panel lớn ρ_L = A_L / (H · L_L) trong đó L_L là chiều dài đo tới điểm xa nhất.
3. **Cổng**: mật độ cuối ≈ ρ_L + A_s · η / (H · L_L) với η là tỷ lệ lấp thực tế của mảnh nhỏ vào khe (chưa biết; dùng 0.5–0.7 làm giả thiết [own] để tính ngưỡng). Nếu ρ_L + A_s/(H·L_L) (η = 1, giới hạn trên) < 0.84 thì dừng; nếu ρ_L ≥ 0.80–0.82 và khe đủ diện tích cho mảnh nhỏ thì làm tiếp T2. Các số ngưỡng 0.80–0.84 là phán đoán của tôi.
**Test T2 (khoảng nửa ngày).** Lấp mảnh nhỏ bằng greedy hole-fit (B6a) vào layout T1; đo mật độ thật so với 0.836 trên 3–5 instance, trong đó có instance của nhóm "set yếu". Ghi cả chiều dài so với sparrow cùng seed.
**Test T3 (nếu qua T2).** Thử đưa layout làm khởi tạo cho sparrow exploration (nếu khả thi) để xem compaction có mang tới thêm mật độ.

Không thực hiện T1–T3 ở đây (yêu cầu không chạy solver).

### Rủi ro đã biết (trích từ kinh nghiệm D7/D7c/D10 của dự án)
- Lattice đơn kiểu đạt 0.93 ở mặt phẳng vô hạn nhưng chỉ 0.80–0.85 khi dải H=1500: biên (đầu/cuối hàng và hai mép trên/dưới) mất nhiều. Hàng hỗn hợp với tilt linh hoạt có thể giảm mất mát ở mép y (vì tilt co/giãn bề cao), nhưng chưa có bằng chứng.
- Mất kit do cột dở dang (B5) cần quy tắc phân bổ rõ.
- Cấu trúc "4 hàng" có thể là kết quả của khổ vải 140 cm và panel ~350 mm (cho phép 4 chồng với khe); trên dữ liệu BTC khổ 1500 và panel 350–500 mm thì R có thể là 3 hoặc 4 tuỳ loại; cần kiểm tra bề cao panel thực.

## 6. Danh mục nguồn

VERIFIED (đã mở, đọc phần liên quan):
1. Gerber, US 5,703,781 "Automatic market making system and method" — https://patents.google.com/patent/US5703781
2. Assyst (Palfreyman), EP 0 880 910 A1 "Method and system for automatic marker making" — https://patents.google.com/patent/EP0880910A1/en (bản PDF EPO là font mã hoá, không đọc được; dùng Google Patents)
3. EP 1 069 521 A1 "Method for producing a marker" — https://patents.google.com/patent/EP1069521A1/en
4. V. Milenkovic, "Rotational polygon overlap minimization and compaction", Computational Geometry 10 (1998) 305–318 — http://www.cs.miami.edu/~vjm/Papers/rpomc.pdf (PDF tải về, trích bằng pdftotext)
5. Nilanto, Islam, Morsalin, Ahmed, Khan, "Investigation of marker efficiency combining different size garments and using different width materials", Tekstilna industrija 72(3), 2024, DOI 10.5937/tekstind2403040N — https://scindeks-clanci.ceon.rs/data/pdf/0040-2389/2024/0040-23892403040M.pdf
6. Z. Li, V. Milenkovic, EJOR 84(3) 539–561 (1995), abstract trên Univ. Miami scholarship — https://scholarship.miami.edu/esploro/outputs/journalArticle/Compaction-and-separation-algorithms-for-non-convex/991031615200402976 (chỉ abstract)
7. V. Milenkovic publications list (tên bài, link) — https://www.cs.miami.edu/~vjm/papers.html
8. Optitex product page (chỉ marketing) — https://optitex.com/products/marker/

UNVERIFIED (snippet / chặn):
9. Li & Milenkovic, "Compaction and separation algorithms for non-convex polygons and their applications", Harvard TR-13-93 — https://dash.harvard.edu/bitstream/handle/1/25620473/tr-13-93.pdf?sequence=1 (HTTP 429 / HTML chặn; số 89.62%, 89–91%, "vượt người >= 60%" chỉ từ đoạn trích tìm kiếm)
10. Li, PhD thesis 1994, TR-15-94; Daniels, PhD thesis 1995 TR-12-95 — https://dash.harvard.edu/entities/publication/73120379-0030-6bd4-e053-0100007fdf3b (chỉ trang metadata)
11. Daniels & Milenkovic, "Column-based strip packing using ordered and compliant containment", WACG 1996, LNCS 1148 — DOI 10.1007/BFb0014488 (paywall; abstract qua tìm kiếm); bản PS http://www.cs.miami.edu/~vjm/Papers/wacg96.ps.gz tải được nhưng là bitmap, không trích chữ được
12. Milenkovic, Daniels, Li, "Placement and compaction of nonconvex polygons for clothing manufacture", CCCG 1992; "Automatic marker making", CCCG 1991 (link bc.edu trả HTML)
13. EP 0 664 091 (Gerber) — https://data.epo.org/publication-server/rest/v1.2/patents/EP0664091NWA1/document.pdf (snippet)
14. Gerber AccuNest MC press release (1% / 2% / 8x) — https://aeccafe.com/nbc/articles/1/1270314/Gerber-Technology-Introduces-AccuNest-Multi-Core-Automated-Nesting-Software (403), product sheet https://pdf.directindustry.com/pdf/gerber-technology-lectra-company/en-accunest-product-sheet/55072-953803.html (snippet)
15. Optitex help (Nest++, time cap, compaction) — https://help.optitex.com/1382687/Content/Marker/Nesting_Your_Pieces.htm (redirect, không đọc)
16. Domović et al., "Hyper-heuristic approach for improving marker efficiency", AUTEX Res. J. 2018 — https://doaj.org/article/dedc26e9fa3742769c8db0b12cdc216b (403; snippet)
17. Stoyan & Patsuk, EJOR 124(1):204–216 (2000) — https://ideas.repec.org/a/eee/ejores/v124y2000i1p204-216.html (không abstract); Stoyan & Pankratov, EJOR 113 (1999) 653–675 (snippet)
18. aPriori coil stock options (double-row interlocking) — https://www.apriori.com/Collateral/Documents/English-US/online_help/2019_R2/COST_MODEL_GUIDE/AP_CMG0524Coil_Material_Stock_Options.html (snippet)
19. iFactory vendor page, racklify blog (snippet, vendor claims)
