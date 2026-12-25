# V5: literature + toán nhẹ về upper bound và mật độ đạt được (0.84 gần tối ưu chưa?)

Chỉ đọc tài liệu + vài phép tính trên aggregate (`results/dataset_analysis/regime_features.csv`, 1000 dòng, `.venv/bin/python`). Không chạy solver, không có dữ liệu official trong truy vấn web. Gắn nhãn: **VERIFIED** = đã thấy nội dung trong kết quả tìm kiếm/tài liệu nội bộ; **UNVERIFIED** = chỉ dựa vào tiêu đề/abstract hoặc trí nhớ; **PROOF** = chứng minh chặt trong file này; **HEURISTIC** = ước lượng.

Đọc trước: `exp_V3_R8_instance_upper_bounds.md` (B1), `exp_V3_M2_large_piece_density_proof.md`, `exp_V3_D27_large_only_density.md`. Không có file `exp_V3_D6*` trong thư mục `research/` (ls không khớp); số "lattice 0.92 trên mặt phẳng" lấy gián tiếp từ D27 và M2.

## 1. Lower bound cho strip length (= upper bound cho density) trong literature

| Nguồn | Nội dung | Trạng thái |
|---|---|---|
| Fowler et al. 1981 (qua [Lastra-Díaz & Ortuño, arXiv 2503.21009](https://arxiv.org/abs/2503.21009v2)) | Irregular strip packing là NP-complete | VERIFIED (trích dẫn trong bài 2025) |
| Toledo, Carravilla, Ribeiro, Oliveira, Gomes 2013, dotted-board ([EconPapers](https://econpapers.repec.org/RePEc:eee:proeco:v:145:y:2013:i:2:p:478-487)) | MIP rời rạc hoá bằng lưới điểm, rotation cố định; exact chỉ cho vài chục mảnh | UNVERIFIED về độ chặt của LP bound; R8 cũng không tìm được số |
| Martínez-Sykora, Álvarez-Valdés et al., thesis "Nesting Problems: Exact and Heuristic Algorithms" ([thesis](https://www.uv.es/marsyan/docs/thesis.pdf)) | Có mục "lower bounds" + branch-and-bound + dotted-board | UNVERIFIED: tôi chỉ thấy mục lục, không đọc được số gap |
| Lastra-Díaz & Ortuño 2025 ([arXiv 2503.21009](https://arxiv.org/abs/2503.21009v2)) | Hai ILP dotted-board rotation rời rạc + một thuật toán lower bound mới (abstract) | UNVERIFIED nội dung; chỉ abstract |
| Lastra-Díaz & Ortuño 2022 ([arXiv 2206.00032](https://pdf.arxiv.org/pdf/2206.00032)) | Nêu heuristic không cho chứng minh tối ưu hay gap; đề xuất MIP slice dọc | VERIFIED qua tóm tắt tìm kiếm |
| Sparrow ([arXiv 2509.13329](https://arxiv.org/abs/2509.13329v1)) | Nói exact còn "impractical" cho đa số instance học thuật | VERIFIED (abstract/tóm tắt) |

Kết luận phần 1: các bound dựa LP/MIP (dotted-board) chỉ chạy cho 10-60 mảnh, rotation rời rạc, và **không** có bảng "gap tới BKS" mà tôi truy cập được. Trên benchmark irregular (swim, shirts, trousers...) cái người ta dùng làm lower bound thực tế vẫn là **area bound** (density ≤ 1, hoặc ≤ 1 trừ trần nguyên), và gap tới BKS lớn (BKS density 0.75-0.92). Tức là literature **không** cho bound chặt hơn area bound áp dụng được cho 9-40 mảnh, free rotation, chiều 500 mm của ta. Với strip hình chữ nhật (không phải irregular), có bound kiểu DFF/knapsack ([Fekete & Schepers](https://arxiv.org/pdf/cs/0402044), R8) nhưng chỉ chứng minh cho hình chữ nhật.

## 2. Lý thuyết mật độ (một loại mảnh)

- **Kuperberg & Kuperberg 1990**: mọi convex disc xếp được với density >= sqrt(3)/2 = 0.8660 bằng double lattice (đối xứng tâm 180 độ). Wikipedia/Kallus-Kusner: [Double lattice](https://en.wikipedia.org/wiki/Double_lattice), [Kallus & Kusner arXiv 1509.02241](https://arxiv.org/pdf/1509.02241). Giá trị ví dụ: ngũ giác đều 0.9213, thất giác đều 0.8926 (conjecture là xấu nhất). Bản gốc: [DCG 5, doi 10.1007/BF02187800](https://api.crossref.org/works/10.1007%2FBF02187800). **VERIFIED** (qua tóm tắt tìm kiếm). Đây là lower bound của **tối ưu** (tức achievable), không phải upper bound.
- **Mount & Silverman 1990** "Packing and covering the plane with translates of a convex polygon": lattice packing dày nhất của convex n-gon tìm được trong O(n) ([UMD record](https://lccd.umiacs.umd.edu/node/15609)). **VERIFIED** (abstract); tên tạp chí tôi chưa xác nhận.
- **Fejes Toth / Oler (upper bound cho convex)**: density packing các bản sao của convex K <= area(K)/area(hexagon ngoại tiếp nhỏ nhất) ([Cambridge excerpt](https://assets.cambridge.org/97805218/01577/excerpt/9780521801577_excerpt.pdf), [Oler overview arXiv 1710.06886](https://arxiv.org/pdf/1710.06886)). Phát biểu đúng cho từng lớp (centrally symmetric / translative / congruent) **UNVERIFIED**; tìm kiếm không cho đúng câu định lý. Với kit ta: (a) chỉ áp dụng cho các bản sao **một** loại convex, (b) mảnh của ta phần lớn non-convex (convexity trung bình 0.884, xem dưới), (c) với non-convex, hull-based bound **không valid** vì các mảnh cài vào hõm của nhau.
- **Non-convex**: không có định lý tương đương Kuperberg (density có thể thấp tuỳ ý với hình rất lõm: HEURISTIC/UNVERIFIED) và cũng không có upper bound hình học tổng quát tôi biết; M2/D27 cũng nêu double lattice trên mặt phẳng cho mảnh lớn của ta đạt 0.83-0.96 raw.
- **Hiệu chỉnh dải hữu hạn**: strip cao 1500 với mảnh ~500 mm chỉ chứa ~3 hàng; lattice phải "commensurate" với chiều cao, biên dải và seam giữa các section tốn mất (M2: 550-920 mm sheet mỗi lần nối section). Không có công thức đóng; là hiệu ứng thực nghiệm.

### Điều lý thuyết đảm bảo được cho ta (PROOF cho cấu trúc, HEURISTIC cho số)
Nếu P là mảnh non-convex với hull H, thì một packing các bản sao của H cũng là packing hợp lệ của P (P ⊆ H, gap chỉ lớn hơn). Với double lattice của hull: density(P) >= 0.866 × area(P)/area(H) = 0.866 × convexity (đã lập luận ở mức tồn tại cho mặt phẳng vô hạn, một loại; hull của một vài mảnh có thể không đối xứng nên tính 0.866 là cận dưới KK cho convex bất kỳ). Tính trên `convexity` của 1000 instance (cột `convexity` là share area/hull trung bình theo kit):

- convexity trung bình 0.884 (min 0.764, p95 chưa vượt 0.937), nên "bảo đảm kiểu Kuperberg" = **0.766** trung bình (p5 0.722, p95 0.794) trong mặt phẳng, một loại mảnh mỗi vùng, **chưa trừ** seam giữa các loại, biên dải, gap 1 mm.
- Vậy 0.84 > 0.766: solver đã vượt xa cận đảm bảo cơ bản (khoảng +7 điểm) nhờ interlocking ngoài hull. Cận này **không** là upper bound; nó chỉ nói mức "dễ" là ~0.77.

## 3. Có upper bound per-instance chặt hơn B1 không?

Rigorous bound tốt nhất vẫn là **B1** (area với buffer r = 0.5 mm và sàn nguyên): mean **0.9589**, min 0.861, p5 0.922 (R8, PROOF trong R8 §1; `regime_features.csv` cột `u_B1` đọc lại cùng số: mean 0.959, min 0.861, max 0.988).

Các thử nghiệm đối với bound chặt hơn:

1. **Cột/ô không thể xếp 2 mảnh** (min-width > 750 mm): PROOF hợp lệ nhưng **không bao giờ kích hoạt**. Max min-width trên 1000 instance là 249 mm (cột `maxshort` max 248.6) = 0.33 × 750. Vậy mỗi vị trí x có thể có ít nhất 3 mảnh, loại bound này suy biến thành area bound.
2. **Chord argument (DFF trên mỗi đường thẳng đứng)**: với mọi x, tổng chord của các mảnh cắt đường x cộng (k-1) gap <= W. Lấy tích phân theo x: sum area + ∫(k(x)-1) <= LW. Muốn khác area bound cần cận dưới k(x); mảnh có thể chỉ chạm đường x tại một đầu nhọn, nên chord nhỏ và k không bị chặn dưới nhiều. Phần lớn chord 100-250 mm (R8): DFF không chặt. PROOF rằng bound này không yếu hơn B1 chỉ ở mức lập luận, **chưa chứng minh nó chặt hơn**; không tính số.
3. **Hull-based / Oler-based**: KHÔNG valid cho non-convex (mảnh cài vào hõm); hull density > 1 đã được đạt (R8: dev-50 có hull density có gap 0.9635, zero-gap 0.9508; benchmark swim 1.037). Cấm dùng.
4. **Biên dải**: mảnh được phép chạm biên (R8 §1, validator), nên không có border-loss chứng minh được. D20 đo 0.745 vs 0.833 ở lớp 75 mm biên chỉ là thực nghiệm.
5. **Pair-density bound** (tối đa density của hai mảnh khít nhất kiểu Kuperberg "pair"): không phải upper bound cho packing nhiều mảnh; local optimality của double lattice (Kallus-Kusner) chỉ cho convex polygon, **không** áp dụng non-convex.

Kết luận phần 3: tôi **không tìm/derive được bound chặt hơn B1**. Mọi con số "trần" thấp hơn 0.959 (ví dụ 0.86-0.87 trong R8 §7) là HEURISTIC xu hướng từ 7 benchmark, không phải chứng minh.

### Điểm cần cẩn thận về "trần"
- B1 (0.959) là upper bound **hợp lệ**, nhưng khoảng cách 0.959 - 0.84 = 11.9 điểm không phải "mức có thể đạt thêm"; nó chủ yếu là do thiếu bound hình học.
- Số mảnh nhỏ trong benchmark (7 instance) cho trend E(rho) ~ 0.346 + 0.583 × (piece/hull) (R8, ước lượng thô): tại piece/hull ≈ 0.884 dự đoán 0.861. Đây là chứng cứ so sánh, không có tính chứng minh; benchmark dùng rotation hạn chế và thời gian khác.

## 4. Có thể gọi 0.84 là "gần tối ưu" không?

- **Không chứng minh được.** Bound hợp lệ duy nhất (B1, mean 0.959) cho phép tới +11.9 điểm; literature không có bound irregular chặt hơn cho kích thước này.
- **Chứng cứ gián tiếp (độ tin cậy trung bình):** (a) cận Kuperberg qua hull ~0.77 thấp hơn 0.84, nên solver đã khai thác interlocking; (b) construction double lattice thuần của mảnh lớn (M2) cho 0.85-0.88 asymptote cho phần mảnh lớn, nhưng tại số kit thực chỉ 0.69-0.80, tệ hơn solver; (c) trend benchmark ~0.861 cho piece/hull này, solver ở 0.84-0.85 (R8). Tổng hợp: có khả năng còn +1-3 điểm, khó +5 trở lên.
- Nhưng lưu ý: tất cả (a)-(c) là gián tiếp. Cách nói an toàn: "0.84 nằm ở gần trend benchmark công bố cho độ lõm tương tự, và cách bound hợp lệ 0.959; chưa có chứng minh gần tối ưu." Không dùng cụm "near-optimal" nếu không kèm giới hạn đó.

## 5. Việc chưa làm / không kiểm chứng
- Chưa đọc được số gap thực trong Martínez-Sykora thesis hay Toledo 2013 (chỉ mục lục/abstract).
- Chưa xác nhận định lý Fejes Toth đúng phạm vi (translative vs congruent, symmetric vs bất kỳ).
- Không có file `exp_V3_D6*`.
- Bound 0.766 phụ thuộc giả định "một loại mỗi vùng, mặt phẳng vô hạn" (HEURISTIC cho kit hỗn hợp).
