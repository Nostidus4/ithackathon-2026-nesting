# exp_V3_R1 — Các họ thuật toán / bản cài đặt nesting khác ngoài sparrow và PackingSolver (2026-12-22)

Phạm vi: chỉ đọc web và tài liệu, không chạy solver. Đã đọc trước (không lặp lại): `research/exp_V3_D4_literature_90.md`, `research/exp_V3_D11_literature_bigpiece_holes.md`, và `.claude/worktrees/v3-d5/research/exp_V3_D5_external_solvers.md`.

Nhãn: **VERIFIED** = đã mở và đọc phần liên quan (trang HTML, hoặc PDF đã tải về và đọc bằng pdftotext). **UNVERIFIED** = chỉ thấy snippet / kết quả tìm kiếm / mô tả thứ cấp. [H] = suy luận của tôi, không phải số công bố. Số "tự tính" đều ghi rõ cách tính.

## 0. Kết luận ngắn (nói thẳng)

1. **Không có phương pháp nào trong tài liệu mà tôi đọc được cho thấy tốt hơn sparrow ở khâu nén (compression).** Trên các instance ESICUP giống quần (TROUSERS, SHIRTS, SWIM), mọi phương pháp khác có số công bố đều thấp hơn sparrow, không phải cao hơn. Chênh lệch: TROUSERS sparrow trung bình 91.73 % so với tốt-nhất-sau-nhiều-lần-chạy của phương pháp khác là 91.06 % (Sato/ROMA) và 91.00 % (GCS); tức sparrow hơn +0.7 điểm ngay cả khi so số trung bình của sparrow với số *tốt nhất* của đối thủ (VERIFIED, §2).
2. **Cảnh báo về mức độ áp dụng được của benchmark**: các instance ESICUP đó chỉ có 48–99 mảnh, chỉ xoay 0/180 độ (VERIFIED, bảng 1 của Umetani–Murakami). Chưa ai công bố số trên bài toán của bạn (300–900 mảnh, xoay tự do). Nên "sparrow thắng" ở đây là bằng chứng ở quy mô nhỏ, không phải bằng chứng ở quy mô của bạn.
3. **Ngoại lệ thật sự duy nhất** trong bảng: JAKOBS2 (GCS/ROMA tốt nhất 87.73 so với trung bình sparrow 84.77; best-ever sparrow cũng 87.73) và SHAPES1 (GCS/ROMA best 76.73 so với trung bình sparrow 75.69). Đó là best-of-nhiều-lần-chạy của đối thủ so với trung bình của sparrow, và là hình dạng đa giác góc vuông kiểu ghép hình, không giống quần. Không áp dụng cho bạn.
4. **Không có bản cài đặt mã mở nào của GCS/Elkeran, FITS, ILSQN, 2DNest, ROMA/Sato, Leung, Wang** tôi tìm được (bài sparrow nói thẳng là chưa có thuật toán cạnh tranh học thuật nào có mã công khai, theo snippet tìm kiếm; UNVERIFIED câu trích, nhưng cùng chiều với việc tôi không thấy repo nào). Nghĩa là "thay sparrow bằng họ khác" không khả thi trong 1–2 ngày, kể cả khi muốn.
5. Các solver mã mở khác (SVGnest/Deepnest, libnest2d, Dunnock, lbf) hoặc xoay rời rạc, hoặc là bin-packing, hoặc tự nhận không phải SOTA. Không cái nào là ứng viên thay thế khâu nén.
6. Hướng đáng thử nhất là **bổ sung** cho sparrow, mỗi cái kỳ vọng ≤ ~1 điểm và chưa có bằng chứng công bố (§4): (a) đua đa-bộ-giải PackingSolver + sparrow (từ số D5 tự tính ~0.5 % chiều dài, chưa kiểm soát compute); (b) di chuyển nhóm / đều đặn mà chính tác giả sparrow nêu là thiếu; (c) neighbourhood hoán đổi hai mảnh khác loại; (d) gravity/LP compaction làm bước cuối.

## 1. Kiểm kê bản cài đặt mã mở (Q1)

| Công cụ | Họ thuật toán | Licence | Ngôn ngữ | Xoay tự do? | 500+ mảnh? | Mật độ ESICUP công bố | Phán quyết cho bài của bạn | Nhãn |
|---|---|---|---|---|---|---|---|---|
| sparrow (tham chiếu) | GLS overlap-min + jagua-rs, exploration/compression, warm start từ JSON | MIT | Rust (cần 1.90+) | Có, theo từng mảnh (rời rạc, bước, hoặc liên tục) | Có (đã dùng) | TROUSERS 91.73, SHIRTS 89.66, SWIM 78.26 (E(ρ), 20 phút, 3 luồng, 100 lần) | Nền hiện tại | VERIFIED (README + bài) |
| PackingSolver `irregular` | tree search + LS direct-trigonometry (họ GLS), cũng có periodic-packing tree search theo D5 | MIT | C++ | Có (liên tục + rời rạc) | Không giải được toàn tấm trong 100 s (D5) | 1 lần chạy trong bảng sparrow: TROUSERS 89.30, SHIRTS 85.99, SWIM 71.44; thắng chỉ SHAPES2 (85.49 vs 84.68) | Đã đo ở D5: hòa ở khâu khối | VERIFIED (README, bảng bài sparrow), D5 là phép đo nội bộ |
| jagua-rs `lbf` | constructive left-bottom-fill | (jagua-rs; licence chưa kiểm) | Rust | Có | Có | Không có số; bài jagua-rs nói "far from the state of the art" | Chỉ làm tham chiếu API, không phải bộ giải | VERIFIED (arXiv 2508.08341) |
| SVGnest | GA trên thứ tự + góc, đặt bằng NFP (Minkowski) | MIT | JavaScript (trình duyệt) | Số góc rời rạc cấu hình được | Không nêu giới hạn; NFP cỡ n log n cho lần đặt đầu; part-in-part tắt mặc định vì nặng | Không có số ESICUP. Trong bảng GFPack++ (tập garment của chính bài đó; số mảnh không rõ) SVGnest 72.75 % so với 77.04 % của GFPack++ | Không. Tự nhận "ngang phần mềm thương mại sau ~5 phút" (README, không kiểm chứng được) | VERIFIED (README); số GFPack++ VERIFIED |
| Deepnest / deepnest-next | như SVGnest + addon C++ cho NFP | MIT (nhánh deepnest-next, theo snippet) | JS/Electron + C++ | rời rạc | không nêu | không có | Không | UNVERIFIED (snippet) |
| libnest2d / nest2d (pynest2d) | NFP placer + first-fit (cho PrusaSlicer) | LGPL-3.0 (libnest2d, đọc README); nest2d trên PyPI nói bản copyleft kiểu GPL | C++ (header-only) + binding Python | README không nêu; D5 ghi rời rạc [H] | README: tốt với chữ nhật và lồi, "chưa đầy đủ tính năng", chưa xét lõm tốt | không có | Không (thiết kế cho in 3D) | VERIFIED (README libnest2d), UNVERIFIED (PyPI) |
| Dunnock (Polhem) arXiv 2612.29492 | separation search kiểu sparrow + bước "squeeze", mục tiêu là số tấm/vật liệu trên tấm cố định | Apache-2.0 | C++17 + wheel Python | Chỉ (0,90,180,270) / (0,180) / (0,) | Không nêu | Tự báo cáo: hơn 6 chương trình mã mở khác (gồm sparrow, PackingSolver, ironnest, Deepnest, SVGnest, libnest2d) ở 19/23 instance công khai (10 s, 1 lõi); chênh trung vị 0.3 % cho bài 1 tấm, 3.7 % cho nhiều tấm | Không: bin-packing, chỉ 4 góc; tự báo cáo | VERIFIED (arXiv + README); kết quả là của chính tác giả |
| ironnest (TexasCoding) | fork jagua-rs f64 + PyO3 | chưa kiểm | Rust + Python | chưa kiểm | chưa kiểm | không có | Không (fork của cùng nền); chỉ biết từ PyPI | UNVERIFIED |
| GFPack++ (arXiv 2406.07579) | diffusion/gradient field + attention, cần GPU huấn luyện | chưa phát hành mã (bản v1: "plan to release") | PyTorch | Có xoay liên tục | Thử 5–200 mảnh, 16–128 cho dental | Garment 77.04 % mật độ trung bình (so XAtlas 69.53, NFP 65.49, SVGnest 72.75); runtime 10–65 s/lần trên 4×RTX 4090 | Không: 77 % thấp hơn 83.6 % của bạn, không có mã | VERIFIED (v1) |
| PoT / CORL (arXiv 2606.10611) | RL + transformer trên polygon | dữ liệu + benchmark, chưa rõ mã | – | không nêu | 4–8 mảnh | "hơi hơn sparrow ở 4 mảnh, còn khoảng cách lớn ở 8 mảnh" | Không | VERIFIED (abstract) |
| GPU / song song (Informa 2022, doi 10.1080/0951192X.2022.2050302) | song song hoá overlap-minimisation | – | – | – | – | snippet: tăng tốc local search tới 16×, toàn thuật toán 4.5× | Không có mã để dùng | UNVERIFIED (snippet) |
| Umetani–Murakami raster GCDH (arXiv 2104.04525) | GLS + coordinate descent trên raster (double scanline) | – | C, 1 luồng | rời rạc, theo từng instance (0/180) | thử tới độ phân giải cao | thấp hơn vector: TROUSERS 88.29, SHIRTS 84.33, SWIM 74.08 (best, 1200 s, Core i7) | Không | VERIFIED (đọc PDF) |
| FITS (Umetani 2009), ILSQN (Imamichi 2009), 2DNest (Egeblad 2007), GCS (Elkeran 2013), ROMA (Sato 2019), Leung 2012, Wang 2017 | GLS/ILS + NLP/penetration depth / cuckoo+GLS+pairwise clustering / raster penetration map | – | C/C++ trong bài | 0/180 ở ESICUP | 8–99 mảnh | xem §2 | **Không tìm thấy mã công khai nào** | số: VERIFIED; "không có mã": UNVERIFIED (không tìm thấy, không phải chứng minh vắng mặt) |
| Burke BLF; Bennell–Song beam search/TOPOS | constructive + tìm kiếm thứ tự | – | – | – | – | BLF avg toàn bộ 77.2 % vs sparrow cao hơn nhiều (bảng 12 trong 2104.04525); beam search: không lấy được số | Không (lỗi thời so với GLS) | VERIFIED (BLF), UNVERIFIED (beam search số) |
| WasteOptimiser, OpenNest, CGAL-based | – | – | – | – | – | tìm không ra gì có thể mở được | Không đánh giá được | UNVERIFIED (không tìm thấy) |

Ghi chú SVGnest vs GFPack++: bảng đó là tập "Garment" trong bài GFPack++ (số mảnh đơn lẻ nhỏ, không phải cỡ marker 300–900 mảnh); tôi không xác định được số mảnh. Chỉ dùng để nói rằng SVGnest (GA+NFP) thấp hơn cả một phương pháp học 77 %.

## 2. Bảng benchmark ESICUP theo phương pháp (Q2)

Nguồn: (S) Bảng 2 và 3 của bài sparrow v3 (VERIFIED); (U8) Table 2 của Umetani et al. METR08-22 (đọc PDF, VERIFIED) cho SAHA, 2DNest, ILSQN, FITS (số 2008–2009); (U22) Table 12 của Umetani–Murakami arXiv 2104.04525 (đọc PDF, VERIFIED) cho FITS, GCS, ROMA, với lưu ý bài đó đã hiệu chỉnh vài số do lỗi làm tròn trong tài liệu gốc.

Mật độ % (cao hơn là tốt). "best" = tốt nhất trong nhiều lần chạy; "mean" = trung bình.

| Instance (số mảnh, xoay) | SAHA best (U8) | 2DNest best (U8) | ILSQN best (U8) | FITS best (U8 / U22) | GCS best / mean (U22) | ROMA best / mean (U22; S) | sparrow mean E(ρ) (S) | sparrow best-ever (S) | Tốt nhất của phương pháp khác (S, "previous best") |
|---|---|---|---|---|---|---|---|---|---|
| TROUSERS (64, 0/180) | 89.96 | 89.84 | 89.79 | 89.40 / 90.19 | 91.00 / 89.02 | 90.75 / 90.36 (S: 90.48) | **91.73** | **92.62** | 91.06 (Sato) |
| SHIRTS (99, 0/180) | 86.79 | 86.33 | 88.78 | 86.92 / 88.08 | 88.96 / 87.59 | 88.52 / 87.29 (S: 87.62) | **89.66** | **90.92** | 88.96 (Elkeran/Wang) |
| SWIM (48, 0/180) | 74.37 | 71.53 | 75.29 | 74.54 / 75.70 | 75.94 / 74.49 | 73.23 / 70.37 (S: 74.29) | **78.26** | **79.83** | 75.94 (Elkeran) |
| MAO (20, 90 inc.) | 82.54 | 85.15 | 83.44 | 83.73 / 85.19 | 85.44 / 82.93 | 83.61 / 81.08 | 86.14 | 86.87 | 86.05 (Sato) |
| MARQUES (24, 90 inc.) | 88.14 | 89.17 | 89.03 | 89.21 / 90.65 | 90.59 / 89.40 | 91.02 / 89.87 | 90.93 | 92.02 | 91.02 (Elkeran/Sato) |
| ALBANO (24, 0/180 trong U22) | 87.43 | 87.44 | 88.16 | 87.56 / 88.86 | 89.58 / 87.47 | 85.72 / 82.66 | 89.47 | 89.82 | 89.58 (Elkeran) |
| DAGLI | 87.15 | 85.98 | 87.40 | 86.35 / 87.76 | 89.51 / 87.06 | 88.73 / 87.25 | 89.26 | 90.17 | 89.51 (Elkeran) |
| FU (12, 90 inc.) | 90.96 | 91.84 | 90.67 | 91.23 / 92.14 | 92.41 / 90.68 | 91.94 / 91.94 | 92.24 | 92.41 | 92.41 (Elkeran) |
| JAKOBS2 (25, 90 inc.) | 77.28 | 80.41 | 82.51 | 80.84 / 80.56 | 87.73 / 81.14 | 87.73 / 82.53 | 84.77 | 87.73 | 87.73 |
| SHAPES1 (43, 0/180) | 71.25 | 73.84 | 73.84 | 73.88 / 73.81 | 76.73 / 73.79 | 76.73 / 75.86 | 75.69 | 76.73 | 76.73 |
| SHAPES2 | 83.60 | 81.21 | 84.25 | 81.68 / – | – | – | 84.68 | 86.23 | 84.84 (Elkeran) ; PackingSolver 85.49 (1 lần) |

Điều kiện chạy (VERIFIED): sparrow 20 phút, 3 luồng, Ryzen 9 7950X, 100 lần/instance, báo trung bình (S). FITS 1200 s × 10 lần, Xeon 2.8 GHz / Core i7 3.2 GHz; GCS 600–1200 s × 20 lần, Core i7 2.2 GHz; ROMA 600–1200 s × 30 lần, Core i9 3.3 GHz; BLF tới "best" trong 4×10 lần; ILSQN/2DNest 10–20 lần với giới hạn riêng (U8, U22). Tức đối thủ chủ yếu 1 luồng và báo *tốt nhất trong 10–30 lần chạy*, vẫn thấp hơn trung bình của sparrow ở TROUSERS, SHIRTS, SWIM, MAO (trừ 2DNest/GCS best 85.15/85.44 so 86.14), ALBANO, DAGLI.

Trả lời Q2: **không có phương pháp nào công bố hơn sparrow quá ~1 điểm trên instance giống quần.** Trên TROUSERS khoảng cách là +0.7 so với best của đối thủ và +1.2 đến +3.6 so với trung bình của họ (91.73 so với ROMA 90.48, GCS 89.02, FITS 88.78 trong U8 avg). Cao nhất đã công bố ngoài sparrow: 91.06 (Sato, best-ever) / 91.00 (GCS best). Thời gian: 600–1200 s/lần, 1 luồng; sparrow dùng 1200 s × 3 luồng. Các số 2024–2026 khác (PoT, GFPack++, Dunnock) hoặc không so trên ESICUP strip, hoặc thấp hơn.

Caveat đối chiếu: số "FITS best" khác nhau giữa U8 (89.40) và U22 (90.19) cho TROUSERS; tôi không giải thích được sự chênh lệch (khác lần chạy hoặc hiệu chỉnh). Số ROMA mean của bài sparrow (90.48) khác 90.36 trong U22.

## 3. Giải pháp từng khâu (Q3)

| Khâu | Ứng viên tốt nhất theo tài liệu | Bằng chứng | Bản cài đặt có sẵn | Kết luận cho bạn |
|---|---|---|---|---|
| (a) Layout khởi tạo | Không đáng đầu tư: BLF/TOPOS beam search/lbf; hoặc nhân bản block tốt nhất rồi để GLS sửa | BLF thấp hơn GLS xa (avg toàn bộ 77.2 % vs GCDH 82.6 % và sparrow cao hơn nữa; U22 Table 12). Abeysooriya–Bennell–Martinez-Sykora (IJPE 2018): permutation ngẫu nhiên tốt hơn sắp giảm dần theo diện tích 3.6 % (nêu trong D11) | jagua-rs `lbf` (Rust) | Khởi tạo ít quan trọng vì GLS phá và dựng lại; chỉ đáng để tiết kiệm thời gian, không phải mật độ |
| (b) Tìm kiếm toàn cục | GLS overlap-minimisation (sparrow; họ FITS/GCS/LS-DT). GA trên thứ tự + NFP (SVGnest/Deepnest) yếu hơn | Mục 2; SVGnest 72.75 vs GFPack++ 77.04 trên garment; D5 hòa PackingSolver | sparrow, PackingSolver | Giữ sparrow. Dùng PackingSolver như đối tác đua (§4 P1) |
| (c) Nén cuối / tối ưu cục bộ với xoay liên tục | (1) kiểu NLP/separation + quasi-phi-function (Stoyan–Romanova): đúng cho xoay liên tục nhưng ít mảnh; (2) LP compaction (Li–Milenkovic 1995): abstract nói "improved cloth utilization of human pants markers"; (3) raster penetration map (Sato 2019); (4) pha compression của sparrow | Leung 2012 (ELS, họ NLP) TROUSERS 88.29 so sparrow 91.73 (bảng S). Phi-function: bài tổng quan chỉ nói chạy được vài mảnh (D4: arXiv 2503.21009 abstract cho B&B). LP compaction: không có số công bố tôi lấy được | Không có mã mở cho 1–3. (4) trong sparrow | NLP/phi-function không phải hướng cho 300–900 mảnh. LP/gravity chỉ là bước vá nhỏ (§4 P4) |
| (d) Khai thác kit lặp (periodic, lattice, cụm) | Costa–Gomes–Oliveira 2009 (lattice theo chu kỳ, 3 heuristic; abstract chỉ); Elkeran 2013 (ghép cặp rồi cuckoo+GLS); chuyển động nhóm mà sparrow chưa có (§12 bài sparrow) | Costa: abstract nói phương pháp chung kém khi hướng tự do (D4). Elkeran: TROUSERS 244.67 vs 246.7 Leung = chênh 0.8 % (D11, thứ cấp). Sparrow §12: "lacks a mechanism to repeat…", GARDEYN4/5/7, "confident vastly superior solutions are attainable" (VERIFIED) | Không có mã công khai. PackingSolver có cờ `use-tree-search-periodic-packing` theo D5 (chưa thấy mô tả trong README, UNVERIFIED) | Đây là chỗ duy nhất mà tác giả sparrow tự nói còn dư địa, nhưng không có con số công bố; dữ liệu của bạn (D3/D7c) cho thấy lặp cấp khối đã bão hòa |
| (e) Chọn hướng mảnh | Xoay tự do theo từng mảnh (sparrow); không có thuật toán chọn hướng riêng nào vượt | Abeysooriya 2018: xoay tự do tốt hơn 4 góc ở 16/18 so sánh (D11, VERIFIED); D5: kas 4 góc vs tự do ~1 % | sparrow (đã có) | Giữ xoay tự do; không có bằng chứng cho bộ chọn hướng tách riêng |

## 4. Khuyến nghị: tối đa 5 đề xuất "thêm" (Q4)

**Nói thẳng: không có thành phần nào trong tài liệu được chứng minh tốt hơn sparrow ở khâu nén.** Các đề xuất dưới đây là bổ sung, kỳ vọng mỗi cái nhỏ (0–1 điểm) và là giả thuyết [H].

| # | Đề xuất | Nguồn | Có sẵn? | Công sức | Thí nghiệm bác bỏ rẻ | Kỳ vọng [H] |
|---|---|---|---|---|---|---|
| P1 | Đua đa-bộ-giải: với mỗi block chạy cả PackingSolver LS-DT lẫn sparrow, giữ cái ngắn hơn | D5; bài sparrow (bảng PackingSolver) | Có (D5 đã build) | 0.5 ngày (script) | Từ số D5 tự tính: best-of-(PS s0,s1) so best-of-(kas s0,s1) hẹp hơn ở 4/6 bộ, trung bình −0.49 % chiều dài (583 −0.79, 261 −0.10, 648 −1.32, 106 −0.72, 459 +0.8 xấu, 295 +1.0 xấu). **Chưa kiểm soát compute**: phải so với best-of-4 seed kas cùng tổng CPU. Nếu best-of-4 kas ≈ best-of-(2+2) thì bác bỏ | ≤0.5 % chiều dài (~0.4 điểm mật độ) |
| P2 | Chuyển động nhóm (cùng pose áp dụng cho các bản sao cùng loại) / ép tính đều đặn trong sparrow | Bài sparrow §12 (VERIFIED) | Sửa mã Rust sparrow | 2–4 ngày | Trước hết đo độ lệch pose giữa các bản sao cùng loại trong block k=4 tốt nhất (D4 ý 4); nếu lệch > vài mm thì nhóm hoá thêm ràng buộc sẽ làm tệ | 0 tới vài điểm, chưa có số |
| P3 | Neighbourhood hoán đổi hai mảnh *khác loại* cỡ tương đương rồi chạy separator | Imamichi 2009 (ILS có swap + NLP; mô tả qua Cherri, D11 thứ cấp); sparrow chỉ swap hai mảnh lớn ở bước phá | Cài trong sparrow hoặc qua warm-start JSON bên ngoài | 1–2 ngày | Sau khi một block hội tụ, thử 50 hoán đổi ngẫu nhiên + chạy separator ngắn; đếm tỉ lệ cải thiện chiều dài. Nếu 0/50 thì bác bỏ | ≤0.3 điểm |
| P4 | Gravity / LP compaction làm bước cuối sau compression (tịnh tiến, không xoay) | Li & Milenkovic 1995 (abstract: cải thiện marker quần do người làm) | Không có mã; tự viết bằng shapely + bisect | 1 ngày | Với 5 layout cuối, lần lượt trượt từng mảnh về trái bằng bisect giữ khoảng cách ≥ 1 mm, lặp tới khi hết; đo chiều dài giải phóng. Nếu < 0.1 % thì bác bỏ (sparrow compression đã làm tương tự) | ≤0.2 điểm |
| P5 | Raster penetration map làm toán tử đặt lại mảnh nhỏ vào lỗ (full search trên lưới) | Sato 2019 (abstract EJOR; số: ROMA TROUSERS 90.48 < sparrow) | Không có mã | 3+ ngày | Không có thí nghiệm rẻ; D2 đã cho thấy chèn lại lỗ ≈ không lợi (implied/w_full ~0.997). Không khuyến nghị | ≈0 |

Không theo đuổi (có lý do): thay sparrow bằng Dunnock/SVGnest/Deepnest/libnest2d/GFPack++/PoT; tìm bản cài FITS/GCS/ROMA/2DNest (không có mã công khai, và số đã thấp hơn sparrow); phi-function/NLP toàn tấm (quy mô).

## 5. Những gì tôi không làm được / còn thiếu

* Không đọc được bài gốc: Sato 2019 (chỉ abstract qua IDEAS), Elkeran 2013, Bennell–Song 2010 (không lấy được bảng mật độ), Costa 2009 (đã nêu ở D4), Li–Milenkovic 1995 (chỉ abstract).
* Không xác minh licence của jagua-rs, ironnest, nest2d (PyPI chỉ từ snippet), deepnest-next.
* Không tìm được số GARDEYN0–3 (xoay liên tục, dữ liệu Lectra) của sparrow dạng bảng; README chỉ có hình, bài không in mật độ (VERIFIED). Số này cần lấy từ `data/experiments` của repo sparrow (chưa làm) để hiệu chuẩn bài của bạn.
* Không tìm được bài 2024–2026 nào công bố hơn sparrow trên strip packing ESICUP; điều này dựa trên vài truy vấn tìm kiếm, không phải khảo sát có hệ thống.

## 6. Tài liệu tham khảo

1. Gardeyn, Vanden Berghe, Wauters. An open-source heuristic to reboot 2D nesting research (sparrow), arXiv:2509.13329 v3. https://arxiv.org/html/2509.13329v3 — VERIFIED (Table 2, 3, §12; 100k/112k ký tự đầu, phần cuối chỉ lấy tham chiếu một phần).
2. sparrow repo. https://github.com/JeroenGar/sparrow — VERIFIED (README: MIT, exploration/compression 80/20, warm start, `-x`, `--workers`, rotation theo từng mảnh; spyrrow, sparrow-studio).
3. jagua-rs, arXiv:2508.08341 v4. https://arxiv.org/html/2508.08341v4 ; repo https://www.github.com/JeroenGar/jagua-rs — VERIFIED (nhận xét về lbf, NFP/raster khó với xoay tự do); repo chỉ thấy qua tìm kiếm.
4. Umetani, Murakami. Coordinate descent heuristics for the irregular strip packing problem of rasterized shapes, arXiv:2104.04525. https://arxiv.org/abs/2104.04525 — VERIFIED (PDF đọc bằng pdftotext; Table 1, 12, 13).
5. Umetani, Yagiura, Imahori, Imamichi, Nonobe, Ibaraki. Solving the irregular strip packing problem via guided local search for overlap minimization. ITOR 16(6):661–683, 2009; báo cáo METR08-22. https://www.keisu.t.u-tokyo.ac.jp/data/2008/METR08-22.pdf — VERIFIED (PDF; Table 2, 3).
6. Imamichi, Yagiura, Nagamochi. An iterated local search algorithm based on nonlinear programming for the irregular strip packing problem. Discrete Optimization 6(4):345–361, 2009. https://www.econbiz.de/Record/solving-the-irregular-strip-packing-problem-via-guided-local-search-for-overlap-minimization-umetani-shunji/10003908826 (trang tìm kiếm liên quan) — UNVERIFIED (chỉ snippet).
7. Egeblad, Nielsen, Odgaard. Fast neighborhood search for two- and three-dimensional nesting problems. EJOR 183(3):1249–1266, 2007. https://ideas.repec.org/a/eee/ejores/v183y2007i3p1249-1266.html — UNVERIFIED (metadata); số 2DNest lấy từ ref 5 (VERIFIED).
8. Elkeran. A new approach for sheet nesting problem using guided cuckoo search and pairwise clustering. EJOR 231(3):757–769, 2013. https://ideas.repec.org/a/eee/ejores/v231y2013i3p757-769.html — UNVERIFIED (metadata); số qua ref 1, 4.
9. Sato, Martins, Gomes, Tsuzuki. Raster penetration map applied to the irregular packing problem. EJOR 279(2):657–671, 2019, doi:10.1016/j.ejor.2019.06.008. https://ideas.repec.org/a/eee/ejores/v279y2019i2p657-671.html — UNVERIFIED (abstract qua index).
10. Leung, Lin, Zhang (2012), doi:10.1016/j.cor.2011.05.025; Wang, Xiao, Wang (2017), doi:10.1080/00207543.2016.1229070 — tên tham chiếu VERIFIED trong ref 1; nội dung bài gốc không đọc.
11. Fontan. PackingSolver. https://github.com/fontanf/packingsolver — VERIFIED (README: MIT, xoay liên tục và rời rạc, open-dimension, spacing); phần "periodic packing" không có trong README, chỉ theo D5.
12. D5: `/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d5/research/exp_V3_D5_external_solvers.md` (đo nội bộ).
13. SVGnest. https://github.com/Jack000/SVGnest — VERIFIED (README: MIT, JS, GA + NFP, số góc cấu hình được).
14. libnest2d. https://github.com/tamasmeszaros/libnest2d — VERIFIED (README: LGPL-3.0, C++11, NFP + first-fit); nest2d PyPI https://pypi.org/project/nest2d — UNVERIFIED (snippet về copyleft).
15. Deepnest (deepnest-next và các fork). https://github.com/deepnest-next/rust-babushka-nfp ; kết quả tìm kiếm https://github.com/tyisi/deepnest-io — UNVERIFIED (snippet; MIT cho deepnest-next).
16. Fornlund. Dunnock, arXiv:2612.29492. https://arxiv.org/abs/2612.29492 ; https://github.com/Polhem-AB/dunnock — VERIFIED (abstract + README: Apache-2.0, C++17, rotation 4 góc, so sánh với sparrow/PackingSolver/ironnest/Deepnest/SVGnest/libnest2d; kết quả tự báo cáo).
17. ironnest. https://pypi.org/project/ironnest/ — UNVERIFIED (snippet tìm kiếm).
18. Xue et al. GFPack++, arXiv:2406.07579. https://arxiv.org/html/2406.07579v1 — VERIFIED (Table 1, runtime, phần cứng; mã chưa phát hành trong v1). GFPack gốc arXiv:2310.19814 https://arxiv.org/pdf/2310.19814 — UNVERIFIED (snippet).
19. Lehuger, Henon-Just. Geometry-Aware RL for 2D Irregular Nesting (PoT), arXiv:2606.10611. https://arxiv.org/abs/2606.10611 — VERIFIED (abstract).
20. Lastra-Díaz, Ortuño. Parallel B&B for irregular strip packing with discrete rotations, arXiv:2503.21009. https://arxiv.org/abs/2503.21009v2 — UNVERIFIED trong phiên này (đã VERIFIED abstract ở D4).
21. Bennell, Song. A beam search implementation for the irregular shape packing problem. J. Heuristics 16(2):167–188, 2010, doi:10.1007/s10732-008-9095-x. https://link.springer.com/doi/10.1007/s10732-008-9095-x — UNVERIFIED (snippet; không có số).
22. Stoyan, Romanova, et al. Quasi-phi-functions: https://econpapers.repec.org/RePEc:spr:spochp:978-3-319-18899-7_13 ; JORS 2016 https://link.springer.com/10.1057/jors.2015.94 — UNVERIFIED (snippet).
23. Abeysooriya, Bennell, Martinez-Sykora. Jostle heuristics for the 2D-irregular shapes bin packing problems with free rotation. IJPE 195:12–26, 2018. https://eprints.soton.ac.uk/414392/1/Accepted_article_IJPE.pdf — VERIFIED trong D11; không mở lại trong phiên này.
24. Li, Milenkovic. Compaction and separation algorithms for non-convex polygons and their applications. EJOR 84(3):539–561, 1995 — UNVERIFIED trong phiên này (abstract đã đọc ở D11).
25. Costa, Gomes, Oliveira (2009), Atkinson–Jiao–Torquato (2014), Kuperberg (1990) — xem `research/exp_V3_D4_literature_90.md` mục 7.
26. GPU/song song hoá overlap-minimisation, doi:10.1080/0951192X.2022.2050302. https://informahealthcare.com/doi/abs/10.1080/0951192X.2022.2050302 — UNVERIFIED (snippet).
