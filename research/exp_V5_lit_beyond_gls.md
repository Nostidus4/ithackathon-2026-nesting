# exp_V5 - Literature: có gì vượt GLS/sparrow >= 3 % không (2026-12-24)

Phạm vi: chỉ đọc web, không chạy solver, không commit. Query chỉ dùng thuật ngữ chung, không đưa dữ liệu của repo ra ngoài.
Nhãn: VERIFIED = đã mở trang/bảng và đọc số trong phiên này (qua WebFetch tóm tắt trang, nên là "đọc qua công cụ", không phải tôi tự đọc PDF). UNVERIFIED = chỉ snippet tìm kiếm hoặc không mở được. [OWN] = tính toán/suy luận của tôi.
Công cụ web yếu: nhiều PDF trả về binary nén (arXiv 2606.10611 PDF, 2612.29492), Wiley 403. Mọi chỗ hở đều ghi rõ.
Không lặp lại V3_D4, V3_D11, V3_R1, V4: (không phương pháp nào thắng GLS trên garment, RL yếu, Elkeran pairing ~1 %).

## Kết luận ngắn

Không tìm thấy bất kỳ phương pháp nào có số liệu công bố thắng sparrow >= 3 % density trên instance garment-like. Cái duy nhất đạt >= 3 % là chính sparrow so với best-known cũ (SWIM +3.9 điểm). Với bài toán lặp k kit giống nhau, tài liệu periodic packing chỉ cho cận trên/benchmark vô hạn, không có số đo cho dải hữu hạn có seam. Matheuristic MIP: có nhưng kém heuristic tốt nhất. Không có ứng viên nào qua ngưỡng ">= 3-5 % cho block 20-40 mảnh".

## Q1. BKS ESICUP và khoảng cách của sparrow

Nguồn: Gardeyn, Vanden Berghe, Wauters, arXiv 2509.13329 v3 (11/02/2026), Bảng 2-3. https://arxiv.org/html/2509.13329v3 . VERIFIED (qua WebFetch, đọc 100000 ký tự đầu). Điều kiện: sparrow 20 phút, 3 luồng, Ryzen 9 7950X; Bảng 2 = E(rho) trên 100 run; Bảng 3 = best-ever. Holder: L=Leung 2012, E=Elkeran 2013, W=Wang 2017, S=Sato 2019 (ROMA).

| Instance | BKS cũ | Holder | sparrow best | sparrow E(rho) | sparrow best - BKS cũ (điểm) |
|---|---|---|---|---|---|
| ALBANO | 89.58 | E | 89.82 | 89.47 | +0.24 |
| DAGLI | 89.51 | E | 90.17 | 89.26 | +0.66 |
| FU | 92.41 | E | 92.41 | 92.24 | 0 (hòa) |
| JAKOBS1 | 89.09 | L/E/W/S | 89.26 | 89.09 | +0.17 |
| JAKOBS2 | 87.73 | E/S | 87.73 | 84.77 | 0 (hòa) |
| MAO | 86.05 | S | 86.87 | 86.14 | +0.82 |
| MARQUES | 91.02 | S | 92.02 | 90.93 | +1.00 |
| SHAPES0 | 68.79 | E/W/S | 69.98 | 68.60 | +1.19 |
| SHAPES1 | 76.73 | E/S | 76.73 | 75.69 | 0 (hòa) |
| SHAPES2 | 84.84 | E | 86.23 | 84.68 | +1.39 |
| SHIRTS | 88.96 | E/W | 90.92 | 89.66 | +1.96 |
| SWIM | 75.94 | E | 79.83 | 78.26 | +3.89 |
| TROUSERS | 91.06 | S | 92.62 | 91.73 | +1.56 |

Điểm cần lưu ý:
- Có instance nào method khác thắng sparrow >= 3 %? Không. Ngoại lệ về E(rho): SHAPES0 ROMA 68.73 vs sparrow 68.60 (+0.13); SHAPES2 PS (Fontan, chạy 1 lần cùng điều kiện) 85.49 vs 84.68 (+0.81). Cả hai là shapes (hình rất lồi lõm, không phải garment), chênh < 1 điểm. VERIFIED.
- JAKOBS2, SHAPES1, FU: sparrow chỉ hòa best, E(rho) thấp hơn BKS (JAKOBS2 84.77 vs 87.73 = -2.96 điểm so với BKS best-of-many-runs). Đây là chỗ duy nhất "BKS tốt hơn sparrow trung bình" gần 3 điểm, nhưng so best-vs-mean, và best vẫn hòa. Không phải bằng chứng một method thắng.
- Rotation: bài báo không nêu rõ cho instance academic (tôi không đọc được 12563 ký tự cuối). UNVERIFIED rằng các instance này là free rotation; ESICUP gốc đa số là rotation rời rạc (0/90/180 hoặc không xoay). Theo ghi chú V3_D11, TROUSERS 91.73 là 0/180, không gap. Do đó không so sánh trực tiếp được với free rotation + gap 1 mm của ta.
- Ảnh hưởng thời gian: bài có Fig. 11 time-sensitivity (20 run/điểm), chưa đọc số. UNVERIFIED.
- PR cộng đồng #175 trên repo sparrow (10/2026): "refine" layout đã lưu, 6 instance (gardeyn0/2/4/5/6, shapes0), rút chiều dài strip 0.03-0.47 % (gardeyn5 -0.468 % lớn nhất), dùng thêm compute, không phải chạy sparrow mới, không mô tả thuật toán. VERIFIED số liệu từ trang PR. https://github.com/JeroenGar/sparrow/pull/175 . Hàm ý: phần dư của sparrow sau 20 phút là cỡ <= 0.5 % khi refine thêm, khớp với trần "seeds/time <= 1.7 %" của ta.

## Q2. Periodic / lattice / repeated copies

- Atkinson, Jiao, Torquato, Phys. Rev. E 86, 031302 (2012), arXiv 1405.0245: stochastic Adaptive Shrinking Cell trên fundamental cell tuần hoàn chứa N hạt, mỗi hạt tự do xoay. Kết quả định tính: hạt đối xứng tâm -> lattice Bravais tối ưu; không đối xứng -> packing tuần hoàn phi-lattice (basis 2-4 hạt). Abstract không có số density cụ thể. VERIFIED abstract (https://arxiv.org/abs/1405.0245), số liệu bảng không đọc được. Đây là vô hạn mặt phẳng, hình đơn (hoặc một họ nhỏ), không có biên dải, không có gap bắt buộc 1 mm, không có tập mảnh hỗn hợp 20-40 mảnh.
- Kallus-Kusner arXiv 1509.02241 và Torquato-Jiao Nature 2009 (https://www.nature.com/articles/nature08239): double-lattice cho polygon lồi. Không áp dụng cho kit hỗn hợp lõm. UNVERIFIED nội dung (chỉ snippet).
- Nesting công nghiệp (marker making): chỉ thấy patent và luận án Bremen về pattern matching hoa văn (EP0664091, EP0950752, US6173211...), không có đo density cho "cyclic strip boundary". Không tìm được bài học thuật nào về "periodic boundary strip packing / toroidal nesting" với số liệu. UNVERIFIED sự tồn tại; kết quả tìm = rỗng.
- [OWN] Vì block là k kit giống nhau và waste là hole lặp lại, periodic cell là mô hình đúng về mặt khái niệm (loại bỏ seam giữa các block), nhưng nguồn công bố chỉ cho cận trên vô hạn, không chứng minh được lợi ích cho 20-40 mảnh hỗn hợp. Ghi chú V4 cũng thấy double lattice thắng 360 mm thân nhưng trả 372 mm seam. Không có số đo gain >= 3 % trong tài liệu.

## Q3. Matheuristic / exact-hybrid

| Nguồn | Gì | Số liệu | Nhãn |
|---|---|---|---|
| Cherri, Carravilla, Toledo, Pesquisa Operacional 36(3) 2016, DOI 10.1590/0101-7438.2016.036.03.0447, https://scielo.br/j/pope/a/DXgtyMFKv4KHqcQVw93W8LD/ | 3PM: relax-and-fix trên dotted board, VND, compaction LP | Cải thiện constructive ~19 %; compaction thêm ~9.7 % (gấp đôi thời gian); nhưng trung bình ~6.3 % TỆ HƠN Leung 2012 và Elkeran 2013; TROUSERS 286.0 vs 244.67 | VERIFIED |
| Lastra-Díaz, Ortuño, EJOR 313(1) 69-91 (2024), DOI 10.1016/j.ejor.2023.08.009 | MIP NFP-CM-VS vertical slices | giải tối ưu 10 instance trong 1 giờ, lớn nhất 27 mảnh; là mô hình exact, không phải cải thiện layout heuristic | abstract VERIFIED, bảng chưa đọc |
| arXiv 2503.21009 (03/2025) | parallel branch-and-bound-and-prune, rotation rời rạc | exact, không có so sánh với sparrow | snippet UNVERIFIED |
| Martinez-Sykora et al. EJOR 2017 (bin packing free rotation, matheuristic) | | chưa mở | UNVERIFIED |

Không tìm thấy bài 2020-2026 nào dùng MIP/CP/Benders/column generation để cải thiện layout 20-40 mảnh >= 3 % so với heuristic mạnh, và không bài nào so sánh trực tiếp với sparrow. Các MIP dùng rotation cố định/rời rạc, gap không bắt buộc; 27 mảnh là mức biên của exact.

## Q4. Công trình 2025-2026 trích sparrow

- arXiv 2606.10611 (Lehuger, Henon-Just), RL "PoT" cho unconstrained nesting (box cả hai chiều tự do, PCB). Sparrow được bọc grid-search container, khóa cùng lưới 720 góc. Trung bình occupancy P4: PoT 81.18 vs sparrow 81.07 (+0.11); P8: PoT 81.79 vs sparrow 85.19 (-3.40, sparrow thắng 13/15). Compute: sparrow ~1 giờ trên 364 CPU; PoT train ~240 giờ trên 8 GPU. VERIFIED (qua alphaxiv). Kết luận: RL không vượt, 4-8 mảnh, không phải strip.
- Random-Key Optimization for 2D irregular packing, ITOR (DOI 10.1111/itor.70246; preprint arXiv 2603.00484; Optimization Online 2026/07): bài toán MRCAP (diện tích dư liền khối), đối tượng khác (knapsack), thắng sparrow trên metric của họ chứ không phải density strip. Wiley 403 nên chỉ thấy snippet. UNVERIFIED chi tiết. Không liên quan.
- Dunnock (arXiv 2612.29492, Fornlund, sheet metal): dùng separation search của sparrow làm cơ sở, PDF không đọc được; không có bằng chứng thắng sparrow. UNVERIFIED.
- sparrow-3d, SparrowGH, sparrowstudio: phái sinh, không cải tiến thuật toán strip. UNVERIFIED chi tiết (snippet).
- INFORMS JoC 38(5) 2026 (Gardeyn et al., collision detection engine): nền hình học của sparrow, không phải kết quả vượt sparrow. UNVERIFIED chi tiết.
- Không thấy bài nào, kể cả garment, báo cáo vượt sparrow trên strip packing >= 3 %.

## Bảng ứng viên mạnh nhất so với ngưỡng của ta

Quy tắc: chỉ thử nếu có khả năng thu hẹp block 20-40 mảnh >= 3-5 %.

| Ứng viên | Gain công bố vs sparrow-class | Điều kiện | Phán quyết |
|---|---|---|---|
| PS (Fontan) trên SHAPES2 | +0.81 điểm E(rho) | shapes, 1 run, rotation không rõ | Không (< 1 %, bản thân ta đã đo hòa) |
| ROMA trên SHAPES0 | +0.13 điểm | shapes | Không |
| Sparrow refine thêm compute (PR #175) | 0.03-0.47 % chiều dài | thêm compute, thuật toán không công bố | Không (< 1 %) |
| RL PoT (2606.10611) | +0.11 (P4), -3.40 (P8) | 4-8 mảnh, box tự do | Không |
| Matheuristic 3PM (2016) | -6.3 % so với Elkeran/Leung | rotation cố định | Không |
| MIP NFP-CM-VS (EJOR 2024) | không so sánh heuristic | tối ưu đến 27 mảnh, rotation rời rạc | Không (exact, không free rotation) |
| Periodic cell / ASC (PRE 2012) | không có số cho dải hữu hạn | hình đơn, vô hạn | Chưa chứng minh; chỉ là cận trên khái niệm |

Verdict: không ứng viên nào đạt ngưỡng. Hướng duy nhất còn có lý do toán học (không phải bằng chứng tài liệu) là periodic-boundary cell cho block k kit, nhưng nó là tự xây, không có gain công bố; nếu thử phải coi là nghiên cứu mới và kiểm tra bằng cận trên trước khi chạy.

Hạn chế: không đọc được bảng số trong PRE 2012, bảng của EJOR 2024, Fig. 11 của sparrow, và bài Wiley; 12563 ký tự cuối của sparrow v3 chưa đọc.
