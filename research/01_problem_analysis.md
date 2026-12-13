# 01 — Phân tích bài toán (Phase 1, tổng hợp bởi Opus)

Nguồn: `docs/competition/de_thi.md`, `the_le.md`, `ho_so_dang_ky.md` (đã đối chiếu từng điểm then chốt với file gốc trên Drive), `research/02_dataset_analysis.md`, `research/03_checker_analysis.md`.
Ký hiệu: **[BTC]** = quy định nguyên văn của BTC · **[CODE]** = thấy trong code checker demo · **[DATA]** = đo trên dataset · **[NHÓM]** = đề xuất/suy luận của nhóm · **[?]** = chưa rõ, cần hỏi BTC.

---

## 1. Business problem vs Computational problem

**Business:** lập sơ đồ cắt (marker making) cho một bộ rập quần: xếp được càng nhiều *bộ sản phẩm hoàn chỉnh* càng tốt trên một tấm vải cố định 6000 × 1500 mm, với khe dao 1 mm.

**Computational:** một biến thể của **2D irregular packing**, cụ thể là *knapsack/placement* với các phần tử giống hệt nhau theo nhóm (identical kits):
- Tấm vải cố định (không phải strip packing với chiều dài mở).
- Đơn vị lợi nhuận là **kit** (bộ), không phải từng mảnh. Mảnh lẻ của một bộ dở dang không có giá trị.
- Xoay **liên tục** (θ ∈ [0, 2π)), không lật, không scale.
- Ràng buộc khoảng cách tối thiểu (clearance) g = 1 mm giữa các mảnh, nhưng **0 mm với mép vải**.

**Hệ quả quan trọng [NHÓM]:** vì WA = L·W − n·A_bộ và A_bộ cố định, **hàm mục tiêu thực chất là n (số nguyên)**. Với cùng n, mọi lời giải hợp lệ có WA như nhau, và tie-break bằng thời gian chạy. Vì vậy:
- Bài toán là chuỗi **bài toán quyết định (decision problem)**: "có xếp được n bộ không?". Tìm n lớn nhất.
- "Utilization đẹp" ở mức n cố định **không đem lại điểm**. Thời gian chạy có giá trị sau khi đã đạt n tốt nhất.
- Có thể dừng sớm ngay khi đạt n = UB (upper bound đã chứng minh), giúp lợi thế tie-break về thời gian.

## 2. Mathematical Problem Definition

**Dữ liệu.** Vải R = [0, L] × [0, W], L = 6000, W = 1500. Tập loại mảnh K. Mỗi loại k ∈ K có hình P_k (simple polygon CCW, có thể lõm, không lỗ; hoặc hình tròn bán kính r_k) và số lượng q_k. Diện tích bộ A = Σ_k q_k·|P_k|. Khe g = 1, sai số ε = 10⁻⁶.

**Tập mảnh của n bộ.** I(n) = {(s, k, j) : s = 1..n, k ∈ K, j = 1..q_k}, tổng |I(n)| = n·Σq_k.

**Biến quyết định.** n ∈ ℕ; với mỗi i ∈ I(n): góc θ_i ∈ [0, 2π) và vectơ dời t_i ∈ ℝ². Mảnh đặt: P_i(θ_i, t_i) = t_i + Rot(θ_i)·P_{k(i)}.

**Mục tiêu.** max n ⇔ min WA = L·W − n·A. (Tiêu chí phụ: thời gian chạy.)

**Ràng buộc.**
1. *Containment (chạm mép được):* P_i(θ_i, t_i) ⊆ R, tức với mọi đỉnh v: 0 ≤ v_x ≤ L, 0 ≤ v_y ≤ W (với hình tròn: tâm ∈ [r, L−r] × [r, W−r]).
2. *Clearance (gồm cả non-overlap):* với mọi i ≠ j: dist(P_i, P_j) ≥ g, trong đó dist là khoảng cách Euclid nhỏ nhất giữa hai tập đóng (giao/chạm/chứa ⇒ dist = 0, vi phạm).
3. *Rigid-only:* chỉ phép quay (det = +1) và dời; không lật, không scale. Đầu ra tự nhiên thỏa mãn nếu ta sinh đỉnh bằng công thức trên.
4. *Complete sets:* mỗi set_id có đúng q_k mảnh loại k với mọi k ∈ K; n = số set_id khác nhau.

**Tái công thức hóa clearance → non-overlap [NHÓM, chuẩn trong literature]:**
dist(A, B) ≥ g ⇔ int(A ⊕ D_{g/2}) ∩ int(B ⊕ D_{g/2}) = ∅, với D_r là đĩa bán kính r và ⊕ là Minkowski sum.
Vậy nếu "phình" mỗi mảnh thêm 0.5 mm (offset tròn), bài toán trở thành non-overlap thông thường (được chạm). Vì không cần khe với mép vải, các mảnh phình được đặt trong vải mở rộng R' = [−0.5, L+0.5] × [−0.5, W+0.5].
Lưu ý: offset polygon xấp xỉ phải là **xấp xỉ ngoài** (bao trọn đĩa) để không bao giờ vi phạm. Margin an toàn đề xuất: offset 0.5 + δ với δ ≈ 10⁻³–10⁻² mm.

**Không gian cấu hình:** NFP_{A,B}(θ_A, θ_B) = A(θ_A) ⊕ (−B(θ_B)) ⇒ B chạm/không chồng A ⇔ t_B − t_A ∉ int(NFP). IFP của mảnh trong R' là một hình chữ nhật, vì R' là hình chữ nhật, nên rất rẻ.

**Độ khó:** bài toán quyết định 2D irregular packing là NP-hard (chứa bin packing). Không hy vọng có lời giải tối ưu chứng minh được. Chỉ có thể chứng nhận tối ưu khi n đạt cận trên.

**Cận trên (upper bounds).**
- UB_area = ⌊L·W / A⌋. [DATA] min 6 / median 21 / max 44.
- UB_buffer (hợp lệ): các mảnh phình 0.5 mm đôi một không giao nhau (vì dist ≥ 1) và nằm trong R' kích thước (L+1)×(W+1). Vậy n·A_buf ≤ (L+1)(W+1), với A_buf = Σ q_k·|P_k ⊕ D_0.5|. Script ở 02 dùng mẫu số L·W nên **hơi quá chặt (không đảm bảo là cận hợp lệ)**. Cần sửa công thức thành (L+1)(W+1); chênh lệch rất nhỏ (median vẫn ≈ 21).
- Các cận mạnh hơn (ví dụ dựa trên chiều rộng 1500: số mảnh "to" xếp được theo chiều ngang) là research question.

## 3. Ràng buộc & tiêu chí đánh giá (đầy đủ)

| # | Ràng buộc / quy định | Nguồn | Ghi chú |
|---|---|---|---|
| 1 | Vải 6000 × 1500 mm (nguyên) | [BTC] | Đúng ở cả 1000 file [DATA] |
| 2 | Mảnh: simple polygon (lõm được, không lỗ, CCW, 3–256 đỉnh, tọa độ ≤ 6 chữ số thập phân) **hoặc hình tròn** (radius nguyên ≥ 1) | [BTC] | Train: chỉ có polygon 4–96 đỉnh, 0 hình tròn [DATA]. **Test ẩn có thể có hình tròn**, nên phải hỗ trợ |
| 3 | ≤ 30 loại / bộ, ≤ 40 mảnh / bộ | [BTC] | Train: 6–16 loại, 9–40 mảnh [DATA] (đề ghi 8–40) |
| 4 | Xoay liên tục [0°, 360°), không lật, không scale | [BTC] | Mảnh gương là loại riêng; không bao giờ phải lật |
| 5 | Nằm trọn trong [0,L]×[0,W], chạm mép OK, sai số [−ε, L+ε] | [BTC]+[CODE] | Probe: −1e−7 pass, −2e−6 fail |
| 6 | Khe ≥ 1 mm giữa **mọi cặp** mảnh (kể cả khác bộ); đúng 1 mm hợp lệ; chấp nhận ≥ g − ε | [BTC]+[CODE] | Probe: 0.9999989 fail, 0.9999991 pass |
| 7 | Chỉ bộ hoàn chỉnh; n = số set_id khác nhau | [BTC] | |
| 8 | Output: `{"placements":[{set_id, piece_id, vertices \| center}]}`, đỉnh cùng số lượng & thứ tự với input, không cần góc | [BTC] | Checker tự fit rigid transform (số phức), độ lệch ≤ ε |
| 9 | Nên in ≥ 9 chữ số thập phân, chừa biên > ε | [BTC] | |
| 10 | 120 s / test; quá giờ hoặc invalid ⇒ WA = L·W (n = 0) | [BTC] | Cách đo thời gian & phần cứng: **sẽ công bố** [?] |
| 11 | Xếp hạng: mỗi test theo WA nhỏ nhất; **tổng WA** trên bộ test ẩn; chênh < 0.01 mm² coi bằng ⇒ xếp theo thời gian | [BTC] | Bộ test ẩn "khác đường viền hoặc khác khoảng giá trị" |
| 12 | Cấm nhận diện test để trả layout dựng sẵn; cấm truy cập mạng khi chạy | [BTC] | |
| 13 | Được dùng bất kỳ biểu diễn nội bộ (raster, Shapely, ...) nhưng kết quả chỉ do checker vector quyết định | [BTC] | Raster 1 mm/pixel là **không an toàn** |

**Hệ quả của "tổng WA" [NHÓM]:** Σ_tests WA = Σ(L·W) − Σ n_t·A_t. Mỗi bộ xếp thêm ở test có A_t lớn đáng giá hơn (theo mm²). Một test invalid mất trọn n_t·A_t, nên **validity tuyệt đối quan trọng hơn mọi cải tiến n**.

**Điểm cuộc thi (Thể lệ Điều 15, 100 điểm do BGK chấm):** Sáng tạo 20 · Kỹ thuật & AI 25 · Khả thi & giá trị ứng dụng 20 · Sản phẩm & demo 15 · Thuyết trình 10 · AI có trách nhiệm 10. Tie-break: tiêu chí 2 → 1 → 6. **[?] Bảng xếp hạng WA liên hệ thế nào với thang 100 điểm thì không được nêu.**

**Lịch [BTC]:** nộp hồ sơ vòng loại (thuyết minh B1–B6) trước **23:59 20/12/2026** · chấm ý tưởng 21/12 (chọn ≤ 10 đội) · chung kết 24+ giờ **09:00 26/12 – 11:00 27/12** · nộp trước 11:15 27/12 · thuyết trình 13:00 27/12.

## 4. Checker chính thức: điều đã biết

Chi tiết xem `research/03_checker_analysis.md`. Tóm tắt [CODE], chạy thật bằng node trên worker gốc:
- Hình học tự viết, float64 (BigInt cho tọa độ nguyên). Khoảng cách tính bằng min(đỉnh–cạnh) hai chiều sau khi kiểm giao cạnh và point-in-polygon. Không dùng buffer/raster.
- **Bất kỳ lỗi nào ⇒ toàn lời giải invalid, n = 0** (kể cả lỗi chỉ ở một bộ).
- Demo import chỉ khôi phục được góc 0/90/180/270 từ đỉnh. Đỉnh xoay góc bất kỳ ⇒ import thất bại, trong khi đề nói checker chính thức fit góc bất kỳ ⇒ **demo ≠ checker chấm thật** (về mặt import).
- Demo xuất `piece_id` dạng `A1, A2...` (mã chữ theo thứ tự loại), còn đề dùng id gốc (`R1`).

**Kế hoạch validator nội bộ [NHÓM]:** (1) port logic `xt` của worker làm oracle, chạy bằng node; (2) thêm bước fit rigid transform kiểu đề mô tả; (3) luôn validate **file JSON sau khi đã làm tròn**; (4) dùng margin an toàn (khe mục tiêu ≥ 1.001 mm).

## 5. Đặc điểm dataset quan trọng [DATA]

- 1000 file, 11 593 loại mảnh, 24 974 mảnh. Mảnh là **viền rập quần thật**, cạnh cong mã hóa bằng polyline dày (nhiều đỉnh gần thẳng hàng). Median 36 đỉnh/mảnh.
- 30–35% mảnh lồi (đa số là chữ nhật/đai/nẹp). Phần còn lại lõm vừa phải. Convexity ratio thấp nhất 0.42.
- Mảnh nhỏ so với vải: đường kính tối đa 576.5 mm < 1500. Mọi mảnh vừa vải ở mọi góc.
- A_bộ ∈ [0.20, 1.35] m², nên UB_area ∈ [6, 44], median 21.
- **Quy mô layout tại UB: 180–1428 mảnh, median ~480 mảnh, ~20 000 đỉnh.** Các benchmark ESICUP kinh điển phần lớn ≤ 100 mảnh. Đây là thách thức quy mô chính.
- Cạnh < 1 mm xuất hiện ở 41% loại mảnh (min 0.056 mm); 85 mảnh mảnh hơn 5 mm; aspect ratio tới 28 (đai lưng). Các đặc điểm này có thể gây lỗi số học hoặc hình học.
- Nhiều mảnh đối xứng gương (31%) hoặc đối xứng tâm 180° (24%). Mảnh trái/phải chủ yếu được mã hóa bằng quantity ≥ 2 (không lật được ⇒ hai bản giống hệt).
- Không có circle trong train, nhưng có trong đề và demo hỗ trợ.

## 6. Thách thức kỹ thuật cốt lõi

1. **Quy mô × thời gian:** khoảng 500 mảnh, xoay liên tục, 120 s, trên phần cứng chưa biết. Các metaheuristic kinh điển (GA + BLF với NFP) thường dùng hàng phút đến hàng giờ cho khoảng 100 mảnh.
2. **Xoay liên tục:** NFP chỉ tính được cho góc rời rạc. Cần chiến lược: tập góc rời rạc + tinh chỉnh liên tục (local), hoặc phương pháp overlap-minimization cho phép xoay liên tục.
3. **Độ bền hình học (robustness):** NFP của đa giác lõm (orbiting / Minkowski decomposition) dễ lỗi số. Khe 1 mm cộng ε = 10⁻⁶ cộng cạnh 0.05 mm đòi hỏi số học cẩn thận và margin an toàn. Chỉ một lỗi là cả test bằng 0.
4. **Cấu trúc "kit" lặp lại:** cùng một bộ lặp n lần. Đây là cơ hội (tái sử dụng NFP cache, xếp "module" nhiều bộ rồi nhân bản) nhưng cũng là bẫy: mảnh lẻ không có giá trị, nên phải quyết định n trước hoặc cân bằng các bộ.
5. **Tổng quát hóa:** test ẩn khác viền và khác khoảng giá trị (tới 30 loại, 256 đỉnh, hình tròn). Không được overfit vào train.
6. **Ràng buộc cuộc thi về code:** Điều 9.1 yêu cầu mọi dòng code phải được viết trong 24+ giờ (xem mục 8).

## 7. Research questions

- **RQ1.** Với bài toán max-kits trên vải cố định, nên giải trực tiếp (knapsack) hay quy về strip packing (tìm chiều dài nhỏ nhất ℓ*(n) cho n bộ rồi tìm n lớn nhất với ℓ*(n) ≤ 6000)? Cách nào cho n tốt hơn trong 120 s?
- **RQ2.** Xếp **module** (m bộ trong một khối W × ℓ_m, rồi nhân bản theo chiều dài) có làm mất bao nhiêu % so với xếp toàn cục? Ước tính ban đầu: phần dư cuối mỗi khối có thể làm mất ≥ 1 bộ.
- **RQ3.** Bao nhiêu góc rời rạc là đủ (2, 4, 8, 16, 36...)? Xoay liên tục (fine-tuning) đóng góp bao nhiêu thực sự?
- **RQ4.** Clearance 1 mm: offset polygon đúng chuẩn (round) so với offset miter đơn giản thì mất bao nhiêu diện tích? Có ảnh hưởng tới n không?
- **RQ5.** Constructive (BLF/NFP-based) + metaheuristic vs. overlap-minimization (separation/GLS kiểu Egeblad 2007, Imamichi 2009, Umetani 2022) vs. hybrid: cái nào cân bằng chất lượng/thời gian tốt nhất ở quy mô khoảng 500 mảnh?
- **RQ6.** Đơn giản hóa polygon (bỏ đỉnh gần thẳng hàng, xấp xỉ ngoài) giảm độ phức tạp hình học bao nhiêu mà không mất n?
- **RQ7.** Có thể xây cận trên chặt hơn UB_area để đo gap và dừng sớm không?

## 8. Những điểm chưa rõ / mâu thuẫn cần hỏi BTC

1. **Mâu thuẫn trong đề:** "Số bộ cuối cùng được ghi nhận là số bộ sau khi đã trừ các bộ bị vi phạm" so với "chỉ một vi phạm khe là lời giải bị tính n = 0". Checker demo áp dụng n = 0 cho toàn lời giải. Cách nào là chính thức?
2. **Checker chấm thật** có giống demo không? Demo không khôi phục được đỉnh xoay góc bất kỳ (chỉ 0/90/180/270 hoặc cần field `rotation,x,y`). BTC có công bố checker chính thức (script) không?
3. **piece_id:** id gốc trong input (`piece0`) hay mã `A1` như demo xuất? `set_id` bắt đầu từ 0 hay 1, có cần liên tục không?
4. **Môi trường chạy:** ngôn ngữ, phần cứng (số core, RAM), máy BTC hay máy đội, cách đo thời gian, có được đa luồng không? (Đề: "sẽ công bố sau".)
5. **Code vòng loại và Điều 9.1:** "mọi dòng mã phải được viết trong 24+ giờ", nhưng sản phẩm chung kết "bắt buộc kế thừa vòng loại". Code prototype viết bây giờ có được dùng không? Nếu công khai trước 26/12 và khai báo thì được dùng nhưng **không được tính điểm sáng tạo/kỹ thuật**. Vậy "kế thừa" nghĩa là kế thừa ý tưởng/thiết kế hay code?
6. Vòng loại chỉ chấm **thuyết minh** (ý tưởng sơ bộ) hay cần kèm code/kết quả? Bảng xếp hạng WA tính vào thang 100 điểm thế nào?
7. Bộ test ẩn: số lượng, có hình tròn không, phạm vi giá trị ("khác khoảng giá trị") cụ thể?
8. Demo UI giới hạn 400 placements; khoảng 70% set train có > 400 mảnh tại UB. Đây chỉ là giới hạn hiển thị phải không?
9. Mẫu khai báo AI (Điều 10.1 "theo mẫu BTC công bố") lấy ở đâu?

## 9. Roadmap nghiên cứu (đề xuất, cần thảo luận)

| Mốc | Việc | Deadline gợi ý |
|---|---|---|
| R1 | Literature review có trọng tâm (mục 10) + taxonomy | 14–15/12 |
| R2 | Thảo luận chọn 2–3 hướng; comparison matrix | 15–16/12 |
| R3 | Prototype nghiên cứu tối giản: validator khớp checker + baseline đơn giản (ví dụ BLF bbox/NFP 4 góc) để có **kết quả sơ khởi B3** và đo gap tới UB | 16–18/12 |
| R4 | Viết thuyết minh B1–B6 | 18–20/12 (nộp 20/12 23:59) |
| R5 | Thí nghiệm sâu hơn (ablation góc xoay, module vs toàn cục), chuẩn bị thiết kế cho 24 h chung kết | 21–25/12 |
| R6 | Chung kết: hiện thực lại theo thiết kế đã nghiên cứu (tùy câu trả lời của BTC cho câu 8.5) | 26–27/12 |

## 10. Chủ đề và paper cần đọc trước (sẽ xác minh nguồn ở Phase 3)

Danh sách ứng viên dưới đây được lập từ kiến thức nền. **Chưa xác minh DOI/chi tiết; Phase 3 sẽ kiểm chứng từng mục trước khi trích dẫn.**
1. Survey/typology: Wäscher, Haußner, Schumann (2007) *An improved typology of cutting and packing problems* (EJOR). Bennell & Oliveira (2008) *The geometry of nesting problems: A tutorial* (EJOR). Bennell & Oliveira (2009) *A tutorial in irregular shape packing problems* (JORS). Leao et al. (2020) *Irregular packing problems: A review of mathematical models* (EJOR).
2. NFP: Burke et al. (2007) *Complete and robust no-fit polygon generation for the irregular stock cutting problem* (EJOR). Bennell & Song (2008), Minkowski-sum NFP.
3. Constructive + search: Burke et al. (2006) *A new bottom-left-fill heuristic algorithm for the 2D irregular packing problem* (Oper. Res.). Gomes & Oliveira (2002, 2006): 2-exchange; SA + LP compaction.
4. Overlap minimization (rất liên quan đến xoay liên tục và quy mô lớn): Egeblad et al. (2007) *Fast neighborhood search for two- and three-dimensional nesting problems* (EJOR). Imamichi, Yagiura, Nagamochi (2009) *An iterated local search algorithm based on nonlinear programming for the irregular strip packing problem* (Discrete Optimization). Umetani et al. (2009) *Solving the irregular strip packing problem via guided local search for overlap minimization*. Elkeran (2013) *A new approach for sheet nesting problem using guided cuckoo search and pairwise clustering* (EJOR).
5. State-of-the-art gần đây: Gardeyn & Wauters (2023/2025), *sparrow / jagua-rs* (collision detection engine cho irregular packing, có mã nguồn công khai). Cần kiểm chứng tên, năm, venue.
6. Xoay liên tục: các nghiên cứu dùng phi-functions (Stoyan, Romanova, Chernov...) và NLP.
7. Learning-based: RL cho packing (ví dụ các công trình gần đây dùng RL để chọn thứ tự hoặc góc). Ưu tiên thấp vì giới hạn 120 s và bộ test ẩn.
8. Marker making ngành may: các bài về apparel nesting (ví dụ trousers/shirts instances của ESICUP).
