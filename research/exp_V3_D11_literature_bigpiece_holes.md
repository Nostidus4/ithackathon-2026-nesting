# exp_V3_D11 — Tài liệu: mảnh lớn pack chặt hơn, đồng thiết kế lỗ trống (2026-12-22)

Phạm vi: chỉ đọc web/tài liệu, không chạy solver, không sửa file nào khác. Đã đọc trước: `research/23_plan_hierarchical_clusters.md` §1, `research/exp_V3_D4_literature_90.md`, và các write-up D2/D7c/D8 trong worktree. Không đề xuất lại những gì đã đo (ghép cặp cứng ratio ~1.01, lattice đơn loại trong dải 1500, large-first + chèn mảnh nhỏ, seed cặp, PackingSolver).

Nhãn nguồn: **VERIFIED** = đã mở và đọc phần liên quan (bản PDF/HTML gốc hoặc bản tóm tắt qua fetch, có trích số); **UNVERIFIED** = chỉ thấy snippet/abstract thứ cấp hoặc trang bị chặn (403/429/binary). Công cụ tìm kiếm của phiên này trả về rất ít nội dung và nhiều trang bị chặn, nên phần UNVERIFIED lớn. Nhãn số: [H] = giả thuyết của tôi, không phải số đã công bố.

## 0. Kết luận ngắn (trung thực)

1. **Tài liệu tôi đọc được không có phương pháp nào có bằng chứng định lượng đóng được khoảng cách 5–7 điểm mật độ** trên bài toán free-rotation, 300–900 mảnh, dải hẹp. Không có bài nào (trong những bài mở được) báo cáo gain của "jigsaw/complementary-edge matching", "max-contact placement" hay "hole-aware objective" so với overlap-minimisation thuần. Những phương pháp này tồn tại ở mức ý tưởng/constructive từ thập niên 1990–2000 và đã bị GLS/overlap-minimisation vượt (Umetani 2008, Elkeran 2013, sparrow 2025).
2. **Bằng chứng gián tiếp duy nhất cho "còn dư địa"**: tác giả sparrow viết rằng với instance đồng nhất (GARDEYN4/5/7) sparrow "lacks a mechanism to repeat" các nhóm mảnh, không khai thác được "structure/regularity", và họ "confident vastly superior solutions are attainable". Không có số đi kèm, và dữ liệu D3/D3b/D7c của bạn cho thấy lặp tuần hoàn ở cấp khối đã bão hoà (chu kỳ/bề rộng ≈ 1.00, k=8,12 không hơn k=4).
3. **Hiệu chuẩn trần**: mật độ công bố cao nhất trên quần là sparrow TROUSERS 91.73 % (mean, 20 phút, 3 luồng; best-ever 92.62 %) nhưng mảnh TROUSERS có piece/hull ≈ 0.943 (số nội bộ doc 21, dùng lại từ D4; chưa kiểm lại) và xoay 0/180. Tỉ lệ đạt/hull ≈ 0.973. Của bạn: 0.836/0.885 ≈ 0.945. Nếu đạt được 0.973 hull-efficiency [H] thì mật độ = 0.973 × 0.885 ≈ **0.861**. Tức là mức "ngang state of the art trên ESICUP, quy đổi theo hình dạng" là ~0.86, không phải 0.89–0.90. Muốn 0.89 phải lồng lõm nhiều hơn mọi mức đã công bố cho hình có hull ratio như vậy. (Đây là suy luận số học, không phải kết quả thí nghiệm.)

## 1. Q1 — Jigsaw/complementary-edge, max-contact, matching ghép cặp, tài liệu may mặc

| Hướng | Nguồn | Nội dung đã xác nhận | Gain so với overlap-min | Nhãn |
|---|---|---|---|---|
| Shape reasoning / jigsaw (cạnh + góc kẹp, "protrusion/pocket", ghép hình bù với vùng còn trống) | Lamousin & Waggenspack 1997 | chỉ thấy abstract qua snippet: đặt mảnh bằng cách khớp hình bù giữa mảnh chưa đặt và vùng trống | không có số | UNVERIFIED |
| Tiêu chí đặt "Maximum Utilisation": chọn vị trí tối đa (CHarea(m)+area(p)) / CHarea(m+p) (hull của vùng đã đặt) | Abeysooriya, Bennell, Martinez-Sykora, IJPE 195:12-26, 2018 | VERIFIED trong bản accepted: có BL, Min-Length, Max-Utilisation; abstract nói BL "does not perform as well as other options"; free rotation tốt hơn 4 góc ở 16/18 so sánh; permutation ngẫu nhiên tốt hơn sắp giảm dần theo diện tích 3.6 % (F) nhưng chậm hơn | chỉ so trong họ constructive/Jostle cho bin packing, không so với GLS | VERIFIED |
| Ghép cặp để thu nhỏ độ phức tạp (Jostle "join and release": chỉ ghép 2 mảnh kề nhau nếu hợp thành đa giác lồi không lỗ) | cùng bài | VERIFIED: ghép chỉ khi lồi, tách ra khi "kick" | không tách riêng được | VERIFIED |
| Gộp cặp trước, rồi tìm kiếm (guided cuckoo + NFP) | Elkeran, EJOR 231(3):757-769, 2013, doi:10.1016/j.ejor.2013.06.020 | abstract (RePEc) chỉ nói lai cuckoo search + guided local search; chi tiết "pairwise clustering" qua mô tả của Cherri 2016: "first the pieces are clustered in pairs, then a guided cuckoo search ... best results in the literature" | TROUSERS 244.67 (Elkeran) vs 246.7 (Leung 2012) trong bảng Cherri (độ dài, thấp hơn là tốt): chênh 0.8 %, không tách được phần do clustering | VERIFIED (qua luận án Cherri) cho phát biểu; UNVERIFIED cho bài gốc |
| Tối ưu cụm hai vật thể, xoay tự do, phi-function | Bennell, Scheithauer, Stoyan, Romanova, Pankratov, J. Global Optim. 61(3):497-524, 2015, doi:10.1007/s10898-014-0192-0 | snippet: tìm cặp có hình bao (chữ nhật/tròn/đa giác lồi) nhỏ nhất, hai thuật toán cây nghiệm, benchmark mới | không có số sau khi đưa vào nesting | UNVERIFIED |
| Cluster -> packing chữ nhật | Opus Incertum (arXiv 2402.17542) | VERIFIED phần phương pháp: single-linkage theo độ "không tương thích hình học", sắp thứ tự mỗi cụm, greedy pack, rồi đóng gói các hình chữ nhật bao; bảng thí nghiệm tôi đọc cho mật độ 60–86 % (cấu hình COBYLA/SLSQP… lượng tử/tối ưu), không cạnh tranh với sparrow | thua xa | VERIFIED (phần đọc) |
| LP compaction của pants marker | Li & Milenkovic, EJOR 84(3):539-561, 1995 (và SCG 1993) | abstract (Miami): compaction LP "has improved cloth utilization of human generated pants markers"; separation + CSDL marker người "approach human performance" | abstract không có con số | VERIFIED (abstract), số không có |
| Marker making thương mại | AUTEX Res. J. 2018 (hyper-heuristic grid + GA, 5 tập may mặc) | snippet: hiệu suất tốt nhất 78.67–87.19 % | n/a | UNVERIFIED |
| Wong & Leung 2009 (grid heuristic + evolutionary strategy cho pattern may mặc) | polyu.edu.hk | chỉ abstract qua snippet, trang 403 | không có số | UNVERIFIED |

Không tìm được (không bịa): Yeung & Tang, Javanshir et al. (không có kết quả mở được); mô tả công khai cách automarker thương mại (Lectra, Gerber, Optitex) sắp xếp/định hướng mảnh lớn trước. Điều duy nhất có bằng chứng: Jostle (VERIFIED) đặt mảnh theo thứ tự "largest to smallest" rồi đảo chiều xen kẽ và có hole-filling (xem Q2); nhưng bài cho thấy hoán vị ngẫu nhiên tốt hơn thứ tự diện tích giảm dần 3.6 %, tức "lớn trước" không phải luật mạnh.

Kết luận Q1: không có phương pháp matching nào có số đo cho thấy hơn overlap-minimisation. Elkeran (cluster cặp + GLS-like) là bằng chứng gián tiếp rằng cặp có ích trong thế hệ trước sparrow, chênh nhỏ (≤ 1 % độ dài trên TROUSERS giữa các heuristic hàng đầu thời đó), phù hợp với việc bạn đo ghép cặp cứng ≈ 1.01.

## 2. Q2 — Đồng thiết kế lỗ (hole co-design)

* **Hai pha "mảnh lớn trước, mảnh nhỏ vào lỗ"**: Jostle (Abeysooriya 2018, VERIFIED) tính các lỗ của đa giác hợp nhất (chỉ giữ lỗ có diện tích lớn hơn mảnh chưa đặt nhỏ nhất), sắp lỗ theo toạ độ x trái nhất, thử đặt mảnh vào lỗ trước khi đặt vào vùng mới, với quay hữu hạn hoặc quay tự do. Đây chính là hole-filling cổ điển; bài không báo gain riêng của hole-filling.
* **Burke, Hellier, Kendall, Whitwell, Oper. Res. 54(3):587-601, 2006, doi:10.1287/opre.1060.0293**: BLF + tabu/hill-climb trên thứ tự, cho phép đặt vào lỗ; cải thiện 25/26 benchmark thời đó (abstract qua Stirling). UNVERIFIED nội dung; thế hệ cũ, GLS đã vượt.
* **Dunnock (arXiv 2612.29492)**: VERIFIED. Sắp theo diện tích đường bao giảm dần "so a ring is placed before the parts that fit into it"; ứng viên vị trí gồm bên trong lỗ của mảnh đã đặt. Nhưng "lỗ" ở đây là **lỗ trong một mảnh (khung/vòng)**, không phải khoảng trống giữa các mảnh. Benchmark công khai không có mảnh có lỗ nên không đo; trường hợp duy nhất: 18 khung + 72 tấm, Dunnock và PackingSolver cách nhau 0.2 %, ironnest (không chấp nhận lỗ) cần dài hơn 65 %. Không áp dụng cho khe giữa các mảnh quần.
* **Mô hình MIP có xét lỗ**: Cherri 2016 (luận án, VERIFIED) có tập instance "metal" gồm mảnh lớn có lỗ để mảnh nhỏ lọt vào (metal2 lỗ vừa, metal3 lỗ không vừa) và lưới "piece-based mesh" tận dụng lỗ/lõm; chỉ ở quy mô vài chục mảnh, không phải 300+.
* **Part-in-part / common-cut trong kim loại tấm**: các kết quả tìm được chỉ là trang vendor/tạp chí (The Fabricator, Autodesk): common-line cutting chủ yếu giảm thời gian cắt/pierce, không có con số tiết kiệm vật liệu riêng; một trang vendor nêu "10–15 %" do gom cụm chặt hơn nhưng trộn nhiều yếu tố. Bỏ qua (UNVERIFIED, không dùng được; hơn nữa common-cut không áp dụng cho vải).
* **Bilevel/Lagrangian/hàm mục tiêu thưởng hình dạng lỗ**: không tìm được bài nào cho nesting không đều. Không có bằng chứng.
* **Dữ liệu của bạn đáng tin hơn tài liệu ở điểm này**: D2 (lỗ quá hẹp, mảnh nhỏ tới 1/7 bề rộng khối; chèn lại implied/w_full median 0.997) cho thấy hole-filling cổ điển không thắng joint overlap-min.

Kết luận Q2: không có phương pháp nào đã công bố đồng chọn bố cục mảnh lớn để lỗ vừa mảnh nhỏ với gain đo được. Cái gần nhất (Jostle) là heuristic cũ, không có gain tách riêng.

## 3. Q3 — Sửa mục tiêu/penalty của overlap-minimisation để thưởng sự đều đặn

Từ bài sparrow (arXiv 2509.13329v3, VERIFIED qua fetch, đọc 100k/112k ký tự):
* Mục tiêu = tổng các đánh giá va chạm theo cặp; mỗi cặp = căn của proxy diện tích chồng (tổng độ sâu xuyên theo "pole", trọng số theo đường kính pole nhỏ) nhân hệ số hình dạng λ_ab dựa trên căn diện tích **convex hull**; lý do tác giả nêu: tìm kiếm hay hội tụ ở "minor amounts of overlap between pairs of items with large and/or concave shapes".
* Local move: dời lần lượt từng mảnh đang va chạm theo thứ tự ngẫu nhiên; chạy song song nhiều lần giữ kết quả tốt nhất. Không có move hoán vị chung; hoán vị duy nhất là ở bước phá của exploration: "swapping two large items" từ nghiệm pool.
* Mục 12 (VERIFIED): với instance đồng nhất "lacks a mechanism to repeat them and is therefore unable to exploit the inherent structure or regularity"; hướng tương lai "promising"; "confident vastly superior solutions are attainable".
* Không có thông tin về cụm di chuyển, trọng số theo loại mảnh, hay symmetry. Các bài MIP (arXiv 2206.00032, 2503.21009) chỉ dùng thứ tự theo x để phá đối xứng giữa mảnh giống nhau, không phải cơ chế tăng chất lượng.
* Cơ chế liên quan trong họ GLS đời trước: Imamichi et al. 2009 (ILS, hoán vị cặp mảnh + NLP separation) và Leung et al. 2012 (hai neighbourhood + NLP) qua mô tả của Cherri (VERIFIED, thứ cấp). Hoán vị cặp mảnh khác loại là một neighbourhood sparrow đang thiếu ở local search.

Kết luận Q3: tài liệu xác nhận chỗ trống (sparrow thiếu cơ chế lặp/đều đặn) nhưng không cung cấp cơ chế đã thử. Mọi thay đổi mục tiêu là giả thuyết [H] cần tự đo.

## 4. Q4 — Hậu xử lý exact/MIP/LP trên nghiệm GLS vài trăm mảnh

* **LP compaction/separation (Li & Milenkovic 1995; Gomes & Oliveira 2006)**: mô hình tuyến tính tính vị trí mới trực tiếp, cố định hướng; tối ưu cục bộ. Gomes & Oliveira, EJOR 171(3):811-829, doi:10.1016/j.ejor.2004.09.008 (UNVERIFIED nội dung: tôi chỉ có mô tả của bản tìm kiếm, "SA + LP, compaction và separation model giữ tuyến tính, không nguyên"). Không có số %.
* **Cherri 2016 (VERIFIED)**: pha compaction tuyến tính cuối của 3PM cải thiện trung bình **9.7 %** so với nghiệm constructive+improvement, nhưng đó là vì hai pha đầu dựa trên lưới "dotted board" (phụ thuộc lưới); chính tác giả viết compaction "eliminate the grid dependence". Không chuyển sang nghiệm GLS liên tục. Cùng bảng: 3PM kém Elkeran/Leung 6.3 % → LP compaction không đưa nghiệm tới mức GLS.
* **Rotational overlap minimization & compaction (Milenkovic, Comput. Geom. 10(4):305-318, 1998)**: abstract (Miami, VERIFIED): dịch + xoay tới cực tiểu cục bộ, và compaction từ nghiệm hợp lệ; "experiments suggest ... work well"; không có số.
* **NLP/phi-function (Stoyan, Romanova… 2015–2018)**: các bài có thấy (snippet) nhưng không có bảng theo số mảnh; D4 đã loại cho 300–900 mảnh (B&B rời rạc ở arXiv 2503.21009 chỉ xử lý ít mảnh). UNVERIFIED.
* **Umetani et al. 2008 (METR 08-22, VERIFIED)**: GLS overlap-min trên ISP; bảng 2 TROUSERS (17 loại, 64 mảnh, quay 0/180): 89.96 % tốt nhất của họ. Đây là mốc "overlap-min thế hệ 2008" mà sparrow (91.73) vượt khoảng 1.8 điểm trên cùng instance.
* Các thí nghiệm của bạn (D5: PackingSolver và kas ngang nhau, ratio 0.993–1.009) cho thấy nén cục bộ đã ở trần của họ thuật toán; LP translation compaction trên nghiệm sparrow hầu như chỉ vét thêm vài phần mười % [H].

Kết luận Q4: **không có số %-chiều dài đáng tin cho LP/NLP compaction trên nghiệm GLS**. Chỉ có số 9.7 % không áp dụng được (vì phụ thuộc lưới). Tôi không thể báo cáo gain thực.

## 5. Q5 — Tối đa 5 ý tưởng khả thi trong 1–2 ngày (xếp theo kỳ vọng gain)

Quy ước: gain kỳ vọng là [H], không phải số công bố. Nhiễu seed của bạn ≈ 1 % bề rộng, nên cần ≥ 16 cặp (set, seed) mới thấy 0.5 %.

| # | Ý tưởng | Cơ chế / nguồn | Vì sao chưa bị đo | Thí nghiệm bác bỏ rẻ | Gain kỳ vọng [H] |
|---|---|---|---|---|---|
| 1 | **Trọng số va chạm theo cỡ mảnh** ("mảnh lớn có quyền ưu tiên"): nhân hệ số < 1 (vd 0.5) vào hệ số va chạm/trọng số GLS của các cặp có ít nhất một mảnh nhỏ (< 3 % kit), hoặc tăng λ cho cặp lớn–lớn; thêm tỉ lệ lớn hơn cho bước "swap two large items" ở exploration. Cơ sở: λ_ab theo hull trong sparrow là chỗ tác giả đã chỉnh để xử lý chồng chéo ở mảnh lớn/lõm; việc tinh chỉnh theo cỡ chưa có trong tài liệu | D2/D2b là tách hai pha cứng (pin), còn đây là mềm trong cùng một lần tìm kiếm; D6/D8 là khởi tạo, không phải mục tiêu | Cờ trong `kas/crates/sparrow`; 8 set × 2 seed × 60–120 s, k=2, ghép cặp theo (set, seed) với mặc định. Quyết định: trung vị tỉ lệ bề rộng ≤ 0.99 thì tiếp, ≥ 0.995 thì KILL | 0–1 % bề rộng; thấp |
| 2 | **Hoán vị cặp mảnh khác loại (Imamichi swap) có tái tối ưu cục bộ** làm một neighbourhood riêng ở pha exploration của sparrow (hiện chỉ hoán vị hai mảnh lớn từ pool) | Imamichi 2009 (VERIFIED thứ cấp qua Cherri): ILS hoán vị cặp + separation | Chưa có thí nghiệm nào hoán vị theo loại; D8 là seed không phải move | Trên 4 nghiệm đã có, dùng Python: hoán vị hai mảnh lớn lân cận (khác loại), tách bằng sparrow chỉ vùng 2-3 hàng xóm, đo mức giảm chiều rộng khối; KILL nếu dưới 5 % số thử cải thiện được hoặc trung vị giảm < 0.3 % | 0–0.5 % |
| 3 | **LP translation compaction (Li–Milenkovic) làm hậu xử lý** với góc quay cố định, 1 pha trên khối đã nén: biến (x_i,y_i,L), ràng buộc phân tách cố định từ cặp cạnh gần nhất; HiGHS (scipy) 1 luồng | Li & Milenkovic 1995 (abstract VERIFIED) | D5 chỉ so các solver GLS; chưa có LP compaction trên nghiệm sparrow | 5 nghiệm khối k=4 có sẵn; đo mức giảm L. KILL nếu trung vị < 0.3 % bề rộng; GO nếu ≥ 0.5 % | ≤ 0.5 % |
| 4 | **Phân tích sẵn không cần solver: trần theo hull-ratio trên dev-50**. Với mỗi set đo piece/hull và hiệu suất hull đạt được (density ÷ ratio); so với 0.973 (mức TROUSERS sparrow 91.73/94.3) | Số sparrow Table 2 (VERIFIED) + số hull 0.943 (nội bộ, chưa kiểm lại) | Chưa làm theo set | Pandas trên kết quả dev-50. Nếu hiệu suất hull của set tốt nhất đã ≈ 0.97 thì trần thực ~0.86 và nên dừng đuổi 0.89 bằng cấu trúc | chẩn đoán |
| 5 | **Nhân bản motif (pose cloning)** theo gợi ý tác giả sparrow: trong khối k=4, sau pha explore, lấy vị trí tương đối (cặp hoặc bộ ba hàng xóm) của bản sao tốt nhất của mỗi loại lớn và áp lên các bản sao khác rồi tách lại | sparrow §12 (VERIFIED) | D8 gieo cặp từ lattice vô hạn (sparrow phá cấu trúc); D3 lặp cả khối; đây là cloning từ chính nghiệm tốt nhất của khối | Đo trước: độ lệch pose tương đối giữa các bản sao cùng loại trong 8 khối k=4; nếu độ lệch bước nhảy > vài mm hoặc bản "tốt nhất" không hơn trung bình theo cục bộ thì cloning vô ích. Chỉ khi có ≥ 10 % cặp pose "ngon" khác biệt thì thử | 0–0.5 % |

Thứ tự đề nghị: 4 (rẻ nhất, quyết định kỳ vọng) → 3 → 1 → 5 → 2.

**Nói thẳng**: không ý nào ở trên có bằng chứng công bố cho +5–7 điểm. Cộng gộp tối đa [H] ≈ +1–2 điểm mật độ (0.836 → ~0.85), phù hợp với trần ~0.86 ở §0.3. Nếu mục tiêu bắt buộc 0.89 cần lồng lõm dày hơn mọi số đã công bố cho hình có hull-ratio 0.885, và tài liệu không cho thấy phương pháp nào làm được.

## 6. Việc tôi không làm được / giới hạn

* Bị chặn hoặc không đọc được nội dung: Harvard TR-13-93 (429), Gomes & Oliveira 2006 (chỉ metadata), Elkeran 2013 bản đầy đủ, Bennell et al. 2015 (chỉ snippet), Wong & Leung 2009 (403), Lamousin & Waggenspack 1997 (WAF), AUTEX 2018 (403), Twente thesis (không có nội dung), Egeblad 2007, Imamichi 2009 gốc, Sato et al. 2012 (đóng).
* Không tìm được bài nào về "turning function / curvature matching" áp dụng cho nesting ngoài lĩnh vực ghép tranh xếp hình (Illig et al. arXiv 2109.06922, UNVERIFIED, dùng integral invariant cho ghép puzzle, không phải packing).
* Số TROUSERS hull-ratio 0.943 và 0.885 là từ tài liệu nội bộ, chưa được kiểm lại trong phiên này.

## 7. Tài liệu tham khảo

| # | Nguồn | URL/DOI | Nhãn |
|---|---|---|---|
| 1 | Gardeyn et al., "An open-source heuristic to reboot 2D nesting research" (sparrow), arXiv 2509.13329v3 | https://arxiv.org/abs/2509.13329 ; html v3 https://arxiv.org/html/2509.13329v3 | VERIFIED (≈ 100k/112k ký tự) |
| 2 | Abeysooriya, Bennell, Martinez-Sykora, "Jostle heuristics for the 2D-irregular shapes bin packing problems with free rotation", IJPE 195:12-26 (2018), doi:10.1016/j.ijpe.2017.09.014 | https://eprints.whiterose.ac.uk/id/eprint/134688/ | VERIFIED (accepted version) |
| 3 | Cherri, "Nesting problems" (luận án USP/FEUP, 2016) | https://repositorio-aberto.up.pt/bitstream/10216/84291/2/137203.pdf | VERIFIED (đọc các mục liên quan) |
| 4 | Umetani, Yagiura, Imahori, Imamichi, Nonobe, Ibaraki, "Solving the irregular strip packing problem via guided local search for overlap minimization", METR 2008-22 | https://www.keisu.t.u-tokyo.ac.jp/data/2008/METR08-22.pdf | VERIFIED (abstract + bảng) |
| 5 | Dunnock, open-source nesting engine for sheet metal, arXiv 2612.29492 | https://arxiv.org/html/2612.29492 | VERIFIED (qua fetch tóm tắt) |
| 6 | Opus Incertum / irregular strip packing with quantum optimization, arXiv 2402.17542 | https://arxiv.org/pdf/2402.17542 | VERIFIED (phần phương pháp) |
| 7 | Li & Milenkovic, "Compaction and separation algorithms for non-convex polygons and their applications", EJOR 84(3):539-561 (1995); bản SCG 1993 | https://scholarship.miami.edu/esploro/outputs/conferenceProceeding/A-compaction-algorithm-for-non-convex-polygons/991031559010702976 | VERIFIED (abstract) |
| 8 | Milenkovic, "Rotational polygon overlap minimization and compaction", Comput. Geom. 10(4):305-318 (1998) | https://scholarship.miami.edu/esploro/outputs/journalArticle/Rotational-polygon-overlap-minimization-and-compaction/991031576066402976 | VERIFIED (abstract) |
| 9 | Elkeran, EJOR 231(3):757-769 (2013), doi:10.1016/j.ejor.2013.06.020 | https://ideas.repec.org/a/eee/ejores/v231y2013i3p757-769.html | VERIFIED abstract; nội dung UNVERIFIED |
| 10 | Gomes & Oliveira, "Solving irregular strip packing problems by hybridising simulated annealing and linear programming", EJOR 171(3):811-829 (2006) | https://ideas.repec.org/a/eee/ejores/v171y2006i3p811-829.html | UNVERIFIED |
| 11 | Bennell et al., "Optimal clustering of a pair of irregular objects", J. Global Optim. 61(3):497-524 (2015), doi:10.1007/s10898-014-0192-0 | https://eprints.soton.ac.uk/390813 | UNVERIFIED |
| 12 | Burke, Hellier, Kendall, Whitwell, Oper. Res. 54(3):587-601 (2006), doi:10.1287/opre.1060.0293 | https://econpapers.repec.org/RePEc:inm:oropre:v:54:y:2006:i:3:p:587-601 | UNVERIFIED (abstract qua snippet) |
| 13 | Lamousin & Waggenspack, "Nesting of two-dimensional irregular parts using a shape reasoning heuristic" (1997) | https://www.bohrium.com/paper-details/nesting-of-two-dimensional-irregular-parts-using-a-shape-reasoning-heuristic/811188139992285186-2539 | UNVERIFIED |
| 14 | Wong & Leung, "A hybrid planning process for improving fabric utilization" (2009) | https://research.polyu.edu.hk/en/publications/a-hybrid-planning-process-for-improving-fabric-utilization/ | UNVERIFIED |
| 15 | Hyper-heuristic marker efficiency, AUTEX Res. J. (Dec 2018) | https://doaj.org/article/dedc26e9fa3742769c8db0b12cdc216b | UNVERIFIED |
| 16 | Sato, Martins, Tsuzuki, Comput.-Aided Des. (2012), doi:10.1016/j.cad.2012.03.004 | https://repositorio.usp.br/item/002292884 | UNVERIFIED |
| 17 | Geometry-Aware RL for 2D Irregular Nesting (PoT), arXiv 2606.10611 | https://arxiv.org/html/2606.10611 | UNVERIFIED (qua snippet) |
| 18 | Irregular strip packing MIP + survey, arXiv 2206.00032; B&B rời rạc, arXiv 2503.21009 | https://arxiv.org/pdf/2206.00032 ; https://arxiv.org/pdf/2503.21009 | VERIFIED (D4) |
| 19 | Illig, Thompson, Yu, jigsaw integral invariants, arXiv 2109.06922 | https://arxiv.org/pdf/2109.06922 | UNVERIFIED |
