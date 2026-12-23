# exp_V3_D4 — Tài liệu: có cơ sở nào cho 0.90+ với quần (free rotation, ~0.885 piece/hull) không? (2026-12-22)

Phạm vi: chỉ đọc tài liệu/web, không chạy solver. Đã đọc 21_pipeline_v2.md (mục 0, 2, 3, bảng "Đã bị bác"); không dùng lại các ý đã bị bác trừ khi có bằng chứng mới.
Nhãn nguồn: VERIFIED = đã mở và đọc phần liên quan; UNVERIFIED = chỉ thấy tiêu đề/snippet tìm kiếm hoặc trang bị chặn (403). Con số trích từ công cụ fetch tóm tắt trang, nên "VERIFIED" ở đây nghĩa là đã lấy từ trang gốc qua fetch, chưa đối chiếu bản PDF.
Giới hạn trung thực: tìm kiếm web trả về rất ít số liệu hiệu suất sơ đồ cắt (marker efficiency) có nguồn tin cậy; phần Q1 (công nghiệp) chủ yếu là UNVERIFIED.

## 0. Kết luận ngắn

1. Không có nguồn nào tôi mở được cho thấy mật độ >0.88–0.90 với hình dạng như của bạn (quần lõm, free rotation, khe 1 mm). Số cao nhất có nguồn trên quần là ESICUP TROUSERS 91.73 % (E(ρ), 20 phút, 3 luồng) và 92.62 % best-ever, nhưng đó là mảnh có piece/hull = 0.943 (số của tài liệu nội bộ 21, không phải của sparrow) và xoay 0/180, không khe.
2. Tác giả sparrow tự nói sparrow thiếu cơ chế khai thác tính đều đặn trên instance đồng nhất (GARDEYN4/5/7) và kỳ vọng nghiệm "vượt trội" nếu bổ sung. Đây là bằng chứng gián tiếp duy nhất rằng còn dư địa cho đúng loại bài toán lặp của bạn, nhưng không có con số.
3. Lattice/periodic: lý thuyết (Kuperberg 1990, Stoyan–Patsuk 2000, Milenkovic 2002, Costa 2009) tồn tại, nhưng tôi không đọc được bất kỳ bảng mật độ nào; không có mã mở tìm thấy. Tiling nguyên cả kit đã bị bác bằng dữ liệu của bạn (exp_B 0.794).
4. Bằng chứng mới duy nhất cho hướng "ghép cặp lồng nhau" là nghiên cứu vật lý (Atkinson–Jiao–Torquato): hình không đối xứng tâm đóng gói dày nhất bằng double-lattice/periodic không-lattice, tức cặp quay 180° quanh một điểm. Đây là cơ sở cho ý tưởng 1 bên dưới, nhưng nó chỉ là bằng chứng về tồn tại, không phải về mật độ của hình quần.
5. Dữ liệu công nghiệp về quần: chỉ có một trang vendor (iFactory) nêu CAD 81–85 %, "AI" 89–93 % (nguồn không kiểm chứng được). Nếu đúng thì 82 % của bạn ngang CAD thương mại, còn 90 %+ là mức quảng cáo chưa kiểm chứng.

## 1. Q1 — Mật độ công bố / công nghiệp cho quần

| Nguồn | Con số | Điều kiện | Độ tin cậy |
|---|---|---|---|
| Gardeyn 2025 sparrow, Table 2 | TROUSERS E(ρ) 91.73 ± 0.05; GCS 89.02; ROMA 90.48; best-ever 92.62 (20 phút) | ESICUP, 100 run, 3 luồng, Ryzen 9 7950X, 20 phút. Số mảnh/xoay không nêu trong bài (phần fetch) | VERIFIED |
| Cùng nguồn | SHIRTS 89.66 (best 90.92); SWIM 78.26 (79.83); DAGLI 89.26; MAO 86.14; ALBANO 89.47; MARQUES 90.93 | như trên | VERIFIED |
| iFactory (vendor) "Trousers and Chinos" | Manual 76–82 %, CAD 81–85 %, "AI" 89–93 % | "audits across 40 factories" 01/2025–03/2026; không rõ số size, khổ, tilt | Trang đã đọc, số liệu vendor không kiểm chứng được |
| LinkedIn (search snippet) | woven 80–88 %, denim 75–85 % | không nguồn | UNVERIFIED, bỏ qua |
| Lectra case studies (search snippet) | tiết kiệm vải ~1–2 % khi dùng Diamino (kèm thiết bị khác) | khách hàng tự báo | UNVERIFIED |
| AUTEX Research J. 2019 (Gerber, quần/áo sơ mi vừa người) | "hiệu suất tuyến tính theo khổ vải"; quần kinh tế hơn áo | không lấy được số (403) | UNVERIFIED |
| hrcak.srce.hr 460823 (AccuMark, quần nữ) | marker nhiều size giảm tiêu hao vải rõ rệt (4 size vs 2 size) | không lấy được số (fetch lỗi) | UNVERIFIED |
| Tekstilna industrija 2024 | đổi khổ + tỉ lệ size: +6.01 % hiệu suất so với nhà máy | chỉ snippet | UNVERIFIED |

Điều kiện chi phối (chỉ ở mức định tính, từ snippet): số size trộn trong một marker (nhiều size thì cao hơn), khổ vải (hiệu suất tăng theo khổ), ràng buộc grainline (hạn chế xoay). Không tìm được số cụ thể cho 0/180 vs tilt. Câu trả lời trung thực: "thường 80–88 %" là ước lượng dựa trên một trang vendor và một post LinkedIn, không phải bằng chứng.

Hàm ý: marker công nghiệp thường chỉ cho xoay 0/180 (ràng buộc grain), nên số 81–85 % của CAD thương mại không so trực tiếp với bài toán free-rotation của bạn. Bài toán của bạn dễ hơn về xoay nhưng nặng hơn về số mảnh (300–900) và khe 1 mm.

## 2. Q2 — Phương pháp cho instance lặp cao

### Đã xác nhận
* Costa, Gomes, Oliveira (EJOR 192(1):29–40, 2009; doi:10.1016/j.ejor.2007.09.012): bài toán "nhiều bản sao của một hình trên tấm có giới hạn", đề xuất đặt theo lưới tuần hoàn (lattice), 3 heuristic; tuyên bố các phương pháp tổng quát làm kém khi hướng tự do. Abstract đã đọc; bản đầy đủ bị chặn, không có số mật độ. VERIFIED (chỉ abstract).
* Kuperberg & Kuperberg (Discrete Comput Geom 5:389–397, 1990, doi:10.1007/BF02187800): mọi vật lồi phẳng có double-lattice packing mật độ >= sqrt(3)/2 ≈ 0.866. Qua nguồn thứ cấp (Wikipedia, arXiv 1509.02241). UNVERIFIED (bản gốc). Chỉ cho vật lồi; quần của bạn lồi-bao có 0.885, nên cận 0.866 không có ý nghĩa tại đây.
* Milenkovic, "Densest translational lattice packing of non-convex polygons", Comput. Geom. 22(1-3):205–222, 2002, doi:10.1016/S0925-7721(01)00051-7: chỉ xác nhận siêu dữ liệu; không đọc abstract. Chỉ tịnh tiến (không xoay). UNVERIFIED (nội dung).
* Stoyan & Patsuk (EJOR 124(1):204–216, 2000, doi:10.1016/S0377-2217(99)00115-0): mô hình δ-function cho lattice packing đa giác có hướng cố định; snippet: chỉ cần 4 điều kiện không chồng lấn cho mỗi cặp. UNVERIFIED (chỉ snippet).
* Atkinson, Jiao, Torquato (arXiv 1405.0245, Phys. Rev. E 2014 theo nguồn thứ cấp): với hạt 2D lồi và lõm, hạt có đối xứng tâm đóng gói dày nhất là Bravais lattice; hạt không đối xứng tâm thì nghiệm dày nhất tìm được là periodic không-lattice. Hình lõm "curved triangle" đạt 0.4467–0.8964 (double-lattice); hình lưỡi liềm tới 0.9323. Chỉ là kết quả số, không có chứng minh, và là các hình toán học đặc biệt, không phải hình quần. VERIFIED.
* Khảo sát irregular strip packing (arXiv 2206.00032): không chứa mục về lattice/periodic và không cho mật độ; liệt kê mô hình circle-covering cho xoay tự do (Jones; Rocha; Wang) và Φ-function (Stoyan, Chernov). VERIFIED.

### Chưa tìm thấy
* Mã nguồn mở cho densest lattice/periodic packing của đa giác lõm có xoay: không tìm thấy (không có kết quả nào chỉ tới repo). Mã ASC (adaptive shrinking cell) cho hạt lõm: bài báo mô tả phương pháp nhưng tôi không xác nhận có mã.
* Bảng mật độ lattice vs free-form trên instance nesting thực: không đọc được số nào (Costa 2009 bị chặn).

Lưu ý quan trọng với repo của bạn: các hướng lattice/tiling nguyên kit đã bị bác (exp_B 0.794; P1: P/w ≈ 1.002). Tài liệu Costa là chính xác dạng "một hình lặp lại", nên kết luận của bạn thực chất đã kiểm chứng điều đó cho kit như một hình khối. Lattice theo từng loại mảnh riêng (ý tưởng 1) là phiên bản mà dữ liệu hiện chưa bác.

## 3. Q3 — Kỹ thuật cho free rotation vượt GLS

* NLP/Φ-function (Stoyan 2015–2016, Chernov 2012) cho phép xoay liên tục nhưng ở quy mô nhỏ; không có số mật độ so với sparrow; tôi không tìm được head-to-head sparrow vs Φ-function. Tìm thấy nhận định trong bài khảo sát: phương pháp chính xác chỉ xử lý được ít mảnh (Lastra-Díaz & Ortuño 2025, arXiv 2503.21009, rời rạc xoay, B&B). Kết luận: không phải hướng cho 300–900 mảnh. VERIFIED (abstract).
* 2025–2026 so với sparrow: không tìm thấy bài nào vượt sparrow trên ESICUP. Hai kết quả liên quan: PoT (arXiv 2606.10611): theo abstract chỉ "vượt nhẹ" sparrow trên instance 4 đa giác nhỏ, còn "scaling gap" ở 8 đa giác (VERIFIED, abstract); MergeDJD (arXiv 2603.00484) là bài irregular bin packing, không đọc được nội dung (UNVERIFIED).
* Sparrow trên GARDEYN0–3 (từ dữ liệu Lectra, mỗi cái có biến thể xoay 90 và xoay liên tục): bài không in mật độ trong phần tôi đọc; kết quả nằm ở repo. Đây là bộ dữ liệu gần bài toán của bạn nhất; **nên lấy số từ repo sparrow** (chưa làm).
* Tác giả sparrow: nghiệm tốt nhất sau 20 phút vẫn cải thiện đều, lợi ích giảm dần; best-ever hơn E(ρ) 0.7–1.3 điểm (TROUSERS 92.62 vs 91.73; SHIRTS 90.92 vs 89.66; SWIM 79.83 vs 78.26). Nghĩa là phương sai giữa các run cho phép +0.9 điểm nếu chọn best of many, nhưng seed racing của bạn đã đo ≤ 0.2 % (đã bác).

## 4. Q4 — Ghép cặp lồng nhau (crotch curve)

Không tìm được nguồn nào (sách giáo khoa/paper) cho mật độ cặp mảnh quần lồng nhau. Thông tin thực hành tìm được (ví dụ "one-way" vs "two-way" lay, nap-either-way) chỉ ở mức định tính qua snippet/slide không đọc được; không có số. Điều đã có là dữ liệu của bạn: probe trượt cặp 24 góc x 48 hướng: hull 0.886 → 0.879 (self-pair), cross 0.846 (đã bác); GCS có clustering cặp nhưng thấp hơn sparrow (89.02 vs 91.73). Nghĩa là về mặt thực nghiệm, ghép cặp theo kiểu cứng không cải thiện. Hướng mở duy nhất theo tài liệu: Atkinson et al. cho thấy hình không đối xứng tâm thích cặp quay 180°, tức "double lattice" cần mảnh xoay đúng 180° quanh một điểm, mà bạn chưa thử đủ mịn (probe của bạn dùng 24 góc, bước 15°).

## 5. Q5 — Tối đa 5 ý tưởng, xếp theo kỳ vọng gain

Kỳ vọng chung: tôi không thấy bằng chứng từ tài liệu cho mức > 0.88–0.90 với hình này. Mọi con số "gain" dưới đây là giả thuyết [H], không phải kết quả đã công bố.

Phép tính nền (dựa số nội bộ của tài liệu 21): ρ = 0.90 trên piece/hull = 0.885 đòi tổng hull của mảnh lớn hơn diện tích dải khoảng 1.7 %, tức các mảnh phải lấp phần lõm của nhau nhiều hơn 18 % hiện có. Mật độ hull của bạn đã khoảng 0.93; TROUSERS đạt 0.917/0.943 ≈ 0.97 của hull. Phần dư chỉ nằm ở (a) lấp lõm, (b) hiệu quả hull 0.93 → ~0.96.

| # | Ý tưởng | Cơ chế | Bằng chứng | Khác danh sách đã bác ở đâu | Thí nghiệm bác bỏ rẻ |
|---|---|---|---|---|---|
| 1 | Lattice một-loại-mảnh với xoay liên tục, gồm cả double-lattice (cặp quay 180° quanh điểm) | Với từng loại mảnh lớn, tìm mật độ lattice/double-lattice trên mặt phẳng vô hạn tối ưu theo góc xoay liên tục, rồi dùng làm "dải" cho mảnh lớn và để sparrow lấp mảnh nhỏ | Atkinson 2014 (hình không đối xứng tâm: double-lattice/periodic); Stoyan–Patsuk 2000 (UNVERIFIED nội dung); Kuperberg 1990 (UNVERIFIED) | Bác cũ: probe trượt thẳng 24 góc (bước 15°) và tiling nguyên kit. Ở đây: góc xoay mịn (0.25°), quay 180° quanh điểm, tối ưu mật độ lattice mặt phẳng, không phải tịnh tiến thẳng | Python 1 luồng: với mỗi loại mảnh, quét góc theta và hai vector lattice; mật độ lattice. Nếu mật độ lattice mọi loại mảnh lớn < 0.90 (hoặc không > piece/hull + 0.03) thì bác |
| 2 | Chặn trên theo lattice để biết trần thực | Chỉ chạy bước đo ở ý 1 cho cả kit để biết "trần lattice" của từng loại; so với 0.83 hiện có | cùng trên | Là chẩn đoán, không phải solver | cùng thí nghiệm với 1, thêm in bảng trần theo loại mảnh; nếu trần cho tổng kit < 0.88 thì dừng hướng cấu trúc |
| 3 | Lấy số GARDEYN0–3 (Lectra, xoay liên tục) từ repo sparrow làm hiệu chuẩn | So mật độ sparrow trên dữ liệu thời trang thật; nếu ≈ 0.80–0.84 thì 0.82 của bạn là trạng thái nghệ thuật và 0.90 không thực tế | Gardeyn 2025 §12 (VERIFIED nguồn gốc dữ liệu); số thì chưa đọc | Chưa nằm trong K0 (K0 chỉ hiệu chuẩn TROUSERS) | Tải repo, đọc file kết quả (không chạy solver) |
| 4 | Khai thác "tính đều đặn" cho instance đồng nhất như tác giả sparrow nói còn thiếu | Cho di chuyển được áp dụng đồng bộ lên mọi bản sao cùng loại (chuyển động nhóm) trong sparrow, hoặc ghép các pose lặp từ block tốt | Gardeyn 2025 §12: "lacks a mechanism to repeat", GARDEYN4/5/7 (VERIFIED) | Chồng lấn với V2-2/V2-4 (warm start/pose lặp); chỉ khác ở chỗ chuyển động nhóm trong lúc tìm kiếm. Nếu coi là cùng thì bỏ | Đo trước: trong block k=4 tốt nhất, độ lệch pose giữa các bản sao cùng loại; nếu pose khác nhau > vài mm, nhóm hoá sẽ làm tệ hơn |
| 5 | Kiểm tra lượng tử hoá n | Utilisation = n x diện tích kit/tấm; với n = 10–15 một kit bằng 5–8 điểm. Dạng quyết định: ép n+1 kit vào 6000 mm bằng sparrow toàn tấm | suy ra từ định nghĩa metric (không cần nguồn) | Có thể đã làm (seam/seam-pack trong pipeline); tôi không kiểm chứng | Đếm trong dev-50: set nào có n/UB > 0.97 hay < 0.88, và nếu sai lệch là do làm tròn n |

Gợi ý thứ tự: 2 (rẻ, chẩn đoán) → 1 → 3 → 5 → 4. Nếu ý 1/2 cho trần < 0.88, thì câu trả lời trung thực là "tài liệu không hỗ trợ > 0.88–0.90" và nên đầu tư vào phần còn lại (hiệu quả hull 0.93 → 0.95, throughput) thay vì cấu trúc.

## 6. Những gì tôi không làm được (cần người khác/lần sau)
* Không đọc được: AUTEX 2019, hrcak 460823, Tekstilna industrija 2024, IJST (403/lỗi mạng); Costa 2009 và Milenkovic 2002 bản đầy đủ; Harvard TR-13-93 (429).
* Không tìm được số Optitex, Gerber AccuNest, Nester, Deepnest/SVGnest có kiểm chứng; SVGnest README chỉ nói "ngang phần mềm thương mại" (tự báo cáo, snippet).
* Không kiểm tra PoT (2606.10611) bảng 4–5.

## 7. Tài liệu tham khảo

1. Gardeyn, Vanden Berghe, Wauters (2025/2026). An open-source heuristic to reboot 2D nesting research. arXiv:2509.13329 (v3). https://arxiv.org/abs/2509.13329 — VERIFIED (Table 2, §12; đọc qua html v3).
2. Costa, Gomes, Oliveira (2009). Heuristic approaches to large-scale periodic packing of irregular shapes on a rectangular sheet. EJOR 192(1):29–40. doi:10.1016/j.ejor.2007.09.012; https://repositorio-aberto.up.pt/handle/10216/91984 — VERIFIED (abstract); toàn văn không truy cập.
3. Atkinson, Jiao, Torquato (2014). Maximally dense packings of two-dimensional convex and concave noncircular particles. arXiv:1405.0245; https://ar5iv.labs.arxiv.org/html/1405.0245 — VERIFIED.
4. Survey irregular strip packing, arXiv:2206.00032; https://ar5iv.labs.arxiv.org/html/2206.00032 — VERIFIED (phần 0–100k ký tự).
5. Lastra-Díaz, Ortuño (2025). Parallel B&B&P for irregular strip packing with discrete rotations. arXiv:2503.21009; https://arxiv.org/abs/2503.21009v2 — VERIFIED (abstract).
6. Lehuger, Henon-Just. Geometry-Aware RL for 2D Irregular Nesting. arXiv:2606.10611; https://arxiv.org/abs/2606.10611 — VERIFIED (abstract).
7. Liu et al. MergeDJD. arXiv:2603.00484; https://arxiv.org/pdf/2603.00484 — UNVERIFIED (nội dung không đọc được).
8. Milenkovic (2002). Densest translational lattice packing of non-convex polygons. Comput. Geom. 22:205–222. doi:10.1016/S0925-7721(01)00051-7 — UNVERIFIED (chỉ metadata, Crossref).
9. Stoyan, Patsuk (2000). A method of optimal lattice packing of congruent oriented polygons in the plane. EJOR 124(1):204–216. doi:10.1016/S0377-2217(99)00115-0; https://ideas.repec.org/a/eee/ejores/v124y2000i1p204-216.html — UNVERIFIED (snippet).
10. Kuperberg, Kuperberg (1990). Double-lattice packings of convex bodies in the plane. DCG 5:389–397. doi:10.1007/BF02187800; tóm tắt qua https://en.wikipedia.org/wiki/Double_lattice và arXiv:1509.02241 — UNVERIFIED (nguồn thứ cấp).
11. Li, Milenkovic (1993). Compaction and separation algorithms for non-convex polygons. Harvard TR-13-93; https://dash.harvard.edu/bitstream/handle/1/25620473/tr-13-93.pdf — UNVERIFIED (snippet).
12. Eppstein. Textile layout. https://ics.uci.edu/~eppstein/gina/textile.html — VERIFIED (không có số).
13. iFactory, "AI pattern cutting and marker making cuts waste 15 percent". https://ifactoryapp.com/industries/textile-manufacturing/ai-pattern-cutting-fabric-waste-reduction — trang đã đọc; số vendor không kiểm chứng.
14. AUTEX Research Journal (Jun 2019), Gerber, fitted trousers/shirts. https://doaj.org/article/bd40c91af34441abba95b483165903dd — UNVERIFIED (403).
15. hrcak.srce.hr/file/460823 (AccuMark, quần nữ) — UNVERIFIED. Tekstilna industrija 2024 https://doaj.org/article/22999af82e0045ffae58c104490b1c55 — UNVERIFIED. IJST AccuMark 8.5.1 https://indjst.org/articles/reduction-of-garments-cutting-wastage-for-bulk-production-by-increasing-or-decreasing-pattern-size-matching-with-garments-size-tolerance — UNVERIFIED.
16. Lectra case studies (Pradhan Mercantile, Romanita): https://www.textileworld.com/textile-world/knitting-apparel/2018/01/romanita-a-cut-above-the-rest-with-lectra/ — UNVERIFIED (snippet).
17. Lallier et al. (2022). Nesting tasks dataset for 2d-nesting efficiency estimation. doi:10.5281/zenodo.7030786 — UNVERIFIED (không mở).
