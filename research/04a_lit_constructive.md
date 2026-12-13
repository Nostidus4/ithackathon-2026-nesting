# 04a. Khảo sát tài liệu: phương pháp constructive / hình học / metaheuristic cổ điển / exact cho nesting 2D

Phạm vi: typology, NFP/IFP, Bottom-Left (BL/BLF/TOPOS), metaheuristic dựa trên thứ tự (sequence-based), compaction/separation bằng LP, MIP/exact, raster, công cụ mã nguồn mở, biến thể "kit/knapsack", marker-making, xử lý khoảng cách tối thiểu.
Tham chiếu BibTeX: `references_a.bib` (key trong ngoặc vuông, ví dụ [burke2006]).

**Quy ước độ tin cậy.**
- Mọi trích dẫn (tác giả, năm, tạp chí, trang, DOI) đã được đối chiếu với ít nhất một trang nguồn thật (xem trường `note` trong .bib).
- Con số thực nghiệm chỉ được ghi khi đọc được trong nguồn; ghi rõ nguồn.
- Chỗ nào là kiến thức nền của tôi mà **chưa đọc lại được bản gốc** (nhiều PDF bị 403 / lỗi mạng) thì gắn nhãn **[CHƯA KIỂM CHỨNG]**. Đừng trích các chỗ đó vào báo cáo mà chưa đối chiếu.
- Mục "ý tưởng đề xuất của chúng ta" là suy luận của tôi, không phải kết quả đã công bố.

---

## 0. Tóm tắt điều hành (executive summary)

1. **Kích thước của ta lớn hơn hẳn benchmark học thuật cổ điển.**
   - ESICUP SHIRTS có 99 mảnh, TROUSERS 64, SWIM 48 (theo kết quả tìm kiếm về bộ dữ liệu ESICUP/MergeDJD).
   - Ta có ~180–1428 mảnh, trung vị ~480, với ≤16 hình dạng khác nhau, xoay liên tục, và 120 s.
   - Phần lớn paper cổ điển (2-exchange, SAHA, beam search, tabu+LP) chạy hàng phút đến hàng giờ cho ≤100 mảnh, thường xoay rời rạc 0/90/180/270. Không thể dùng nguyên xi.
2. **Exact/MIP (dotted-board, Alvarez-Valdes B&B, Cherri, Rodrigues–Toledo, Lastra-Díaz–Ortuño) bị loại.**
   - Mức exact hiện tại: Alvarez-Valdes giải tối ưu đến ~16 mảnh. Dotted-board giải tối ưu 34/45 instance với 16–56 mảnh.
   - Dùng làm tài liệu lý thuyết và bộ kiểm chứng (oracle) cho instance nhỏ. Không dùng làm solver chính.
3. **Hướng khả thi nhất là lai:**
   - (a) hình học robust: offset 0.5 mm + NFP/IFP + cache theo (loại, góc);
   - (b) constructive BLF/TOPOS-like có điều khiển bởi "kit";
   - (c) cải thiện bằng compaction/separation cục bộ (LP hoặc overlap minimisation kiểu GLS), có thời gian giới hạn.
4. **Biến thể "tối đa số bộ hoàn chỉnh" hầu như không có văn bản chuyên biệt.**
   - Gần nhất: Mundim et al. 2018 (H4NP) và Del Valle et al. 2012 (knapsack/cutting-stock với irregular).
   - Cách quy đổi của ta (strip packing ℓ(n) rồi tìm n lớn nhất sao cho ℓ(n) ≤ 6000) là hợp lý và nhất quán với văn bản.
5. **Khoảng cách 1 mm.** Offset 0.5 mm mỗi mảnh là đúng về mặt toán học (xem §10). Nguồn thực nghiệm cần để lấy chuẩn là thư viện kiểu `jagua-rs`, vốn hỗ trợ `min_item_separation` [gardeyn2025jagua]. Lưu ý chiều cao: phép offset phải được xấp xỉ **ra phía ngoài** (outer approximation), không được làm co.

---

## 1. Typology và vị trí của bài toán

**[wascher2007]** Wäscher, Haußner, Schumann (EJOR 183(3), 2007, DOI 10.1016/j.ejor.2005.12.047).

- Hệ phân loại gồm: kiểu mục tiêu (output maximisation / input minimisation), và kiểu "assortment of small items" (identical, weakly heterogeneous, strongly heterogeneous). Đây là đặc trưng nổi tiếng của paper (kiến thức nền; abstract đã được xác minh).
- Ta thuộc nhóm **weakly heterogeneous** ở mức chi tiết: ≤16 loại mảnh, mỗi loại có nhiều bản sao. Điều này quan trọng cho thuật toán vì cache NFP theo loại.
- Bài toán gốc của cuộc thi: "tối đa số kit trong khổ vải 1500×6000" là **output maximisation** (kiểu knapsack/ placement). Quy đổi sang **open dimension problem** (strip packing) ℓ(n) là cách phổ biến trong cộng đồng nesting, tương ứng "irregular strip packing" ISP.
- Lưu ý: quan hệ ℓ(n) ≤ 6000 ⇒ n khả thi là *đơn điệu theo nghĩa thực tế* (bỏ bớt một kit không làm tệ đi), nhưng heuristic không đảm bảo ℓ(n) đơn điệu. Cần dò n (bước tăng), đừng chỉ nhị phân.

**Tutorial nền tảng:** [bennell2008] (hình học: NFP, IFP, raster, trigonometry, phi-function; EJOR 184(2), 397–415) và [bennell2009] (JORS 60 S1, S93–S105: tổng quan phương pháp giải). Hai paper này là điểm xuất phát bắt buộc.

---

## 2. Hình học: NFP, IFP, các cách sinh NFP

### 2.1 Định nghĩa toán học

Cho hai đa giác A (cố định) và B (di chuyển), điểm tham chiếu r(B). Với B đặt tại vị trí tịnh tiến t (nghĩa là B + t):

- A và B **chồng lấn** (interiors giao nhau) ⇔ r + t ∈ int(A ⊕ (−B)).
- **NFP_AB = A ⊕ (−B)** (tổng Minkowski của A và đối xứng của B qua gốc), trong đó A ⊕ C = {a + c : a ∈ A, c ∈ C}.
- Vị trí hợp lệ (không chồng) ⇔ t ∉ int(NFP_AB). Chạm biên được phép (ở đây ta dùng offset để có gap, xem §10).
- **IFP (inner-fit polygon)** của B trong container C: IFP = {t : B + t ⊆ C} = C ⊖ B (hiệu Minkowski). Với container chữ nhật W×L và B có bounding box w_B×h_B (đặt tham chiếu ở góc dưới trái bbox): IFP là hình chữ nhật [0, L − w_B] × [0, W − h_B]. Với ta đây là tính trực tiếp, không cần thuật toán phức tạp.
- Một vị trí đặt B hợp lệ cho cấu hình hiện tại ⇔ t ∈ IFP và t ∉ ∪_i int(NFP_{A_i B}).
- Tập ứng viên "điểm chạm đỉnh" (vertex candidates) gồm: đỉnh của IFP, đỉnh của từng NFP, và giao điểm cạnh–cạnh giữa các NFP (và cạnh IFP). Bài toán tối ưu hàm tuyến tính (ví dụ min x rồi min y, hoặc min ℓ) trên miền hợp lệ đạt tại một ứng viên như vậy (kiến thức nền, nhất quán với mô tả trong tutorial [bennell2008]).

### 2.2 Các cách sinh NFP

| Phương pháp | Ý tưởng | Điểm mạnh | Điểm yếu | Nguồn |
|---|---|---|---|---|
| Convex: tổng Minkowski hai đa giác lồi | Hợp nhất các cạnh theo góc cực | O(m+n), trivial | Chỉ cho lồi | [bennell2008] |
| Phân rã thành mảnh lồi + hợp các NFP | Triangulate / convex decomposition, NFP từng cặp, rồi union | Cài đặt thẳng, ổn định | Số cặp tăng bậc hai; union tốn; nhiều đỉnh sinh ra | [bennell2008], [cherri2016] (dùng NFP của phần lồi cho MIP) |
| Orbiting / sliding | Trượt B quanh A, luôn chạm không giao; theo dõi các cạnh "touching" | Chỉ sinh biên, nhanh với ít đỉnh | Trường hợp suy biến (rãnh hẹp, hố, khớp ghép/jigsaw) | [burke2007] chứng minh một phương pháp orbital "complete and robust"; mở rộng cho cung tròn: [burke2010] |
| Minkowski trượt cạnh (slope-diagram/ procedure "Bennell–Dowsland–Dowsland") | Dùng tổng Minkowski + xử lý lõm bằng cách sinh biên và lọc | Tổng quát, dễ dùng (theo tóm tắt của chính paper) | Cần lọc cạnh thừa | [bennell2001nfp] |
| Raster / pixel | Nhị phân hoá lưới | Không cần hình học phức tạp; xử lý xoay tuỳ ý | Độ phân giải vs. độ chính xác, không "exact" | [sato2019], xem §8 |
| Trigonometry / Phi-function | Dùng tọa độ + công thức, không NFP | Xoay liên tục, không cần NFP trước | Phi-function phức tạp; không nằm trong phạm vi tôi khảo sát | [bennell2008] (giới thiệu), [peralta2018] (separation lines) |

### 2.3 Pseudocode: NFP bằng phân rã lồi (an toàn, dễ test)

```text
NFP_convex_decomp(A, B):
    TA <- convex_decompose(A)            # ví dụ Hertel-Mehlhorn từ triangulation
    TB <- convex_decompose(-B)           # -B: đối xứng qua gốc
    parts <- []
    for a in TA: for b in TB:
        parts.append(minkowski_convex(a, b))      # O(|a|+|b|)
    return polygon_union(parts)          # robust union (Clipper2/CGAL/boost)
```

- Độ phức tạp: p·q lần Minkowski lồi + một phép union trên ≤ p·q mảnh. p, q là số mảnh lồi sau phân rã; với đa giác lõm 96 đỉnh, p ≈ vài chục (ước lượng, [CHƯA KIỂM CHỨNG]).
- **Cache bắt buộc:** chỉ có ≤16 loại hình. Với K góc xoay rời rạc, số NFP cần là ≈ (16·K)² / 2 ≈ 128 K² (đối xứng NFP_AB ↔ NFP_BA, vì NFP_BA = −NFP_AB). Với K = 24 → ~74k NFP; mỗi NFP có thể hàng trăm đỉnh. Không khả thi tính hết trước trong 120 s. Do đó: **tính lười (lazy) + LRU cache** và **chỉ tính cho góc thực sự dùng** (tính theo *góc tương đối*: NFP(A_θa, B_θb) phụ thuộc θb − θa sau khi xoay cả hệ, nên chỉ cần 16·16·K bản thay vì ·K²; ta tịnh tiến hệ toạ độ: NFP_{A_α,B_β} = R(α)·NFP_{A_0,B_{β−α}}). Đây là hệ quả hình học thẳng của phép xoay, an toàn, nên lưu theo (loại A, loại B, β − α).
- **Xoay liên tục [0,360)** là rào cản lớn của cách NFP: NFP là hàm của góc nên ta phải rời rạc hoá góc (hoặc tìm góc tinh chỉnh ở giai đoạn cải thiện). Tutorial [bennell2008] nêu rõ điều này như hạn chế của NFP.
- Robustness: [burke2007] nhấn mạnh các trường hợp suy biến (hố, lõm đan xen, jigsaw) làm vỡ các thuật toán NFP ngây thơ. Với đường cong dày đặc của quần (nhiều đỉnh gần thẳng hàng), cần tránh cạnh gần song song làm sai lệch số học.

### 2.4 Hệ quả cho bài toán ta

- Instance quần: đường cong là polyline dày → nhiều đỉnh, nhiều cạnh gần song song → phải làm sạch/simplify an toàn (xem §10) trước khi tính NFP.
- Hình tròn: NFP của hai đường tròn là đường tròn bán kính r1+r2 (+gap); xử lý riêng, không đưa vào pipeline đa giác (hoặc xấp xỉ ngoài bằng đa giác đều ngoại tiếp). [burke2010] cho thấy có thể xử lý cung tròn trực tiếp bằng NFP "line and arc".

---

## 3. Constructive placement: BL, BLF, TOPOS và các luật đặt

### 3.1 Bottom-Left (BL) và Bottom-Left-Fill (BLF)

- **BL**: đặt mảnh theo thứ tự cho trước, mỗi mảnh ở vị trí hợp lệ có x nhỏ nhất rồi y nhỏ nhất (hoặc ngược lại tuỳ hướng strip).
- **BLF** [burke2006]: giống BL nhưng cho phép lấp vào các "lỗ" đã bị bỏ qua giữa các mảnh trước đó (vì mảnh sau có thể nhỏ vừa vào khe). Paper dùng NFP kiểu orbital [burke2007 là bản robust sau]. Burke et al. 2006 báo cáo: thuật toán xử lý được đa giác với cung và lỗ, và bằng hill-climbing và tabu search trên thứ tự, tạo **25 lời giải tốt nhất mới trên 26 bài benchmark** đã công bố (theo abstract tìm được ở các trang nguồn, ví dụ https://www.stir.ac.uk/research/hub/publication/692392).
- Số liệu chi tiết (utilisation từng instance, thời gian chạy) không đọc được (PDF không tải được): **[CHƯA KIỂM CHỨNG]**.

### 3.2 TOPOS

**[oliveira2000topos]** (OR Spektrum 22(2), 263–284). Ý tưởng (kiến thức nền, nhất quán với tiêu đề/abstract): thay vì chỉ đặt mảnh vào vị trí BL tuyệt đối, TOPOS đánh giá các mảnh **chưa đặt** theo nhiều tiêu chí cục bộ (waste, độ vừa khít, độ dài/ chiều cao của "bao") để chọn *mảnh nào tiếp theo* và *đặt ở đâu*, nghĩa là thứ tự không cố định. Các tiêu chí (đã nêu trong bài, [CHƯA KIỂM CHỨNG chi tiết]): minimise waste, minimise length, maximise overlap giữa bbox, v.v.
Hệ quả cho ta: với 16 loại mảnh và nhiều bản sao, bước "chọn mảnh tiếp theo" là bước chọn *loại*, rẻ hơn nhiều so với chọn trong 480 mảnh khác biệt.

### 3.3 Pseudocode BLF tối thiểu có cache NFP

```text
BLF(sequence S, angleChoice, W, gap_offset):
    placed <- []
    for piece p in S:
        best <- null
        for theta in candidate_angles(p):
            P <- rotate(p, theta)
            IFP <- rectangle(P, container)            # O(1)
            cands <- vertices(IFP)
            for q in placed_near(P):                  # lọc theo lưới không gian
                cands += vertices(NFP(q, P))          # lazy+cache theo (loại, loại, dθ)
            cands += intersections(NFP edges, IFP edges)
            for c in cands (sort theo (x, y) tang dan):
                if inside_IFP(c) and not strictly_inside_any_NFP(c):   # kiem tra bang so hoc robust
                    best <- better(best, (theta, c)); break
        place best; placed.append(best)
    return (length used, placed)
```

- Độ phức tạp: với N mảnh đã đặt, mỗi mảnh mới xét O(N·E) ứng viên (E ≈ số đỉnh NFP trung bình), và kiểm tra mỗi ứng viên với O(N) NFP ⇒ O(N²·E) mỗi mảnh, O(N³·E) cho cả lời giải nếu ngây thơ. Với N=480, E~200: thô ~480³·200 ≈ 2·10¹⁰ phép (ước lượng sơ, **không phải số đo**). Phải dùng lưới không gian/ kiểm tra chỉ với các NFP gần ứng viên để về ~O(N·E·log) hay O(N·E·k).
- Điều này giải thích vì sao paper cổ điển dừng ở ≤100 mảnh, và vì sao SVGnest chậm khi nhiều mảnh.

### 3.4 Các luật đặt/tiêu chí đánh giá thường dùng

(tổng hợp từ [bennell2009]; chi tiết từng tiêu chí [CHƯA KIỂM CHỨNG])
- Bottom-left, min length (tăng chiều dài hộp bao ít nhất), min waste (diện tích lãng phí), max overlap (bbox/ convex hull overlap), "touching perimeter" (chu vi tiếp xúc).
- Hệ quả ứng dụng: tiêu chí "tiếp xúc nhiều" hợp với mảnh quần (lõm).

---

## 4. Metaheuristic dựa trên thứ tự (sequence-based)

Mô hình chung: lời giải = (thứ tự, [góc]) → bộ giải mã (decoder = BLF) → chiều dài ℓ. Metaheuristic tìm trên không gian thứ tự/góc.

| Phương pháp | Ý tưởng | Kết quả/ghi chú đã xác minh | Nguồn |
|---|---|---|---|
| GA + NFP (SVGnest/Deepnest) | Gen = thứ tự + góc; fitness = (mảnh không đặt, số tấm, chiều rộng); first-fit-decreasing | SVGnest: MIT; NFP orbital theo Burke 2006; GA toàn cục (README) | [svgnest] |
| 2-exchange | Láng giềng = hoán vị hai mảnh trong dãy; placement heuristic ở tầng dưới | Test trên 5 bộ dữ liệu (3 nhân tạo, 2 may mặc); "phần lớn trường hợp tốt hơn best-known" lúc đó (abstract) | [gomes2002] |
| Tabu + LP | Tabu trên thứ tự + LP để tối ưu cục bộ | Management Science 47(8); mô tả: lai tabu với hai thủ tục tối ưu dùng hai láng giềng khác nhau | [bennelldowsland2001] |
| Jostling | Đặt lại theo hướng ngược/ luân phiên để "rung" bố cục | JORS 49:647–658 (1998) | [dowsland1998] |
| Beam search | Đại diện đặt mảnh có thứ tự; giữ top-b nhánh tại mỗi tầng | Journal of Heuristics 16(2):167–188; biểu diễn lời giải là danh sách thứ tự đã giải mã bởi placement heuristic (abstract) | [bennellsong2010] |
| BLF + hill climbing / tabu | Metaheuristic trên thứ tự đối với BLF | 25/26 best-known mới | [burke2006] |
| Hyper-/others | — | không khảo sát | — |

**Pseudocode 2-exchange (kiểu [gomes2002]):**

```text
2exchange(S0):
    S <- S0 sorted by criterion (area desc, length desc ...)
    (ell, layout) <- BLF(S)
    repeat until time budget:
        for each pair (i, j) in neighbourhood(S):     # N^2/2 cặp -> cần lấy mẫu
            S' <- swap(S, i, j)
            ell' <- BLF(S')
            if ell' < ell: S, ell <- S', ell'; (first-improvement) restart
    return layout
```

**Đánh giá cho ta (nghiêm khắc):**
- Mỗi lần giải mã BLF đã tốn O(N²)+ ⇒ ≥ vài giây với N≈480 nếu ngây thơ. Trong 120 s chỉ làm được số lần decode rất ít. Neighbourhood O(N²) hoán vị là không khả thi.
- **Giải pháp thu gọn không gian:** ta chỉ có ≤16 loại, nên *thứ tự theo loại* (permutation 16 loại cộng quy tắc xen kẽ theo kit) thay cho permutation 480 mảnh. Không gian tìm kiếm nhỏ hơn nhiều, và có thể tìm hiệu quả bằng beam/greedy (**ý tưởng đề xuất của chúng ta**, chưa có trong văn bản đã xác minh).
- Xoay liên tục: các paper này thường dùng góc rời rạc (mảnh quần rất không đối xứng ⇒ góc tốt đa dạng). Cần chọn tập góc theo hình (ví dụ góc căn chỉnh cạnh dài với trục, góc tạo "khớp" cạnh–cạnh). Chi tiết [CHƯA KIỂM CHỨNG].

---

## 5. Compaction và separation bằng LP

### 5.1 Li & Milenkovic

**[limilenkovic1995]** (EJOR 84(3), 539–561). Định nghĩa: *compaction* = chuyển động trong không gian cấu hình không chồng; *separation* = từ cấu hình chồng đến không chồng. Paper nói rõ đã áp dụng cho marker-making (đóng gói mảnh đa giác lên vải khổ cố định để chiều dài tối thiểu). Đây là mốc nguyên thuỷ cho hướng LP.

### 5.2 Gomes & Oliveira 2006 (SAHA)

**[gomes2006]** (EJOR 171(3), 811–829). Lai simulated annealing (điều khiển tìm kiếm) với các mô hình LP (thực hiện compaction/separation) để sinh láng giềng. Đây là phương pháp mạnh một thời của ISP.

Mô hình LP (kiến thức nền chuẩn của họ, [CHƯA KIỂM CHỨNG chi tiết biến):

- Biến: toạ độ (x_i, y_i) của điểm tham chiếu từng mảnh, và chiều dài L.
- Ràng buộc không chồng giữa mỗi cặp mảnh (i,j) được tuyến tính hoá: (x_j − x_i, y_j − y_i) phải nằm ngoài NFP_ij, thay bằng một *nửa mặt phẳng* (một đường thẳng chứa một cạnh của NFP) để có LP. Đối với separation, nới lỏng bằng biến slack và tối thiểu hoá tổng slack.
- Mục tiêu: min L (compaction) hoặc min Σ slack (separation).
- Số ràng buộc ~ số cặp mảnh "gần nhau" (cần lọc), nên LP lớn nếu N lớn; paper vì vậy chỉ xét các cặp liền kề.

Kết quả số cụ thể (utilisation từng instance) không đọc được: **[CHƯA KIỂM CHỨNG]**.

### 5.3 Họ overlap minimisation

- **Egeblad, Nielsen, Odgaard** [egeblad2007] (EJOR 183(3), 1249–1266): fast neighbourhood search; ý tưởng nổi tiếng: tịnh tiến một mảnh theo trục và tìm vị trí giảm chồng lấn nhanh nhất theo phân đoạn (exact, tính theo hàm tuyến tính-từng-khúc), trong khung guided local search (nội dung chi tiết ngoài abstract: kiến thức nền, [CHƯA KIỂM CHỨNG]).
- **Imamichi, Yagiura, Nagamochi** [imamichi2009] (Discrete Optimization 6(4), 345–361): separation bằng NLP với penetration depth, và hoán đổi hai mảnh để chọn vị trí mới chồng lấn nhỏ nhất (abstract).
- **Umetani et al.** [umetani2009] (ITOR 16(6), 661–683): guided local search cho overlap minimisation (OMP), dùng làm bài toán con của ISP.
- **Leung, Lin, Zhang** [leung2012] (C&OR 39(3), 678–686): extended local search (ELS) dựa trên NLP.
- **Elkeran** [elkeran2013] (EJOR 231(3), 757–769): guided cuckoo search + pairwise clustering + GLS.
- **Sato et al.** [sato2019] (EJOR 279(2), 657–671): raster penetration map; "tốt hơn hoặc bằng ở 9/15 instance và cải thiện mật độ trung bình ở 13 instance" (abstract tìm được).
- **Sparrow** [gardeyn2025sparrow]: feasibility problems tuần tự + GLS + collision quantification; xem §9. Đây là SOTA mở hiện nay theo chính tác giả.

Các phương pháp này thuộc "overlap minimisation" (mảng khác trong dự án có thể được giao cho đồng nghiệp khác). Ở đây ta chỉ ghi lại để hệ thống hoá và rút bài học cho giai đoạn **cải thiện sau constructive**.

**Pseudocode kiểu LP compaction** (một vòng):

```text
LP_compact(layout):
    pairs <- near_pairs(layout, radius = R)            # chỉ cặp gần
    for (i, j) in pairs:
        choose half-plane h_ij from NFP_ij edge closest to current relative position
        add constraint  n_ij · (r_j - r_i) >= d_ij     # d_ij = offset cua canh NFP
    add bounds: 0 <= y_i <= W - h_i ;  x_i + w_i <= L ; 
    minimise L (possibly + eps * sum x_i)
    solve LP; update positions
    repeat until improvement < tol or time out
```

- Ưu điểm: giữ tính khả thi cục bộ (mọi nửa mặt phẳng nằm trong miền hợp lệ lồi lõm?). **Cảnh báo:** nửa mặt phẳng chọn từ NFP *chỉ là một phần của miền hợp lệ*, nên LP là *hạn chế* (restriction) ⇒ nghiệm LP luôn hợp lệ cho cặp đó (nếu đúng nửa mặt phẳng ngoại tiếp). Điều này tốt cho nhu cầu "một vi phạm là 0 điểm".
- Giới hạn: không đổi góc xoay; số nửa mặt phẳng tăng theo N; solver LP cần chạy nhanh (Simplex nhiều biến ~ 1000 biến thực tế ok, [CHƯA KIỂM CHỨNG] về thời gian).

---

## 6. Exact / MIP

| Mô hình | Ý tưởng | Quy mô giải đã xác minh | Nguồn |
|---|---|---|---|
| Fischetti & Luzzi | MIP dựa trên đề xuất Daniels–Li–Milenkovic, dùng nửa mặt phẳng/ "slices" và biến nhị phân phân tách | J. Heuristics 15:201–226; (kích thước giải không đọc được) | [fischetti2009] |
| Dotted-Board (DB) | Biến nhị phân cho mỗi (điểm lưới trên tấm, loại mảnh) | **34/45 instance giải tối ưu, 16–56 mảnh** (abstract) | [toledo2013] |
| Alvarez-Valdes et al. | Mô hình mới + B&B với chiến lược nhánh | **giải tối ưu đến 16 mảnh** (abstract) | [alvarezvaldes2013] |
| Cherri et al. | Hai MIP "robust": DTM (trigonometry trực tiếp) và NFP-CM (NFP của các phần lồi) | EJOR 253(3):570–583; sửa hạn chế xử lý hình học | [cherri2016] |
| Rodrigues & Toledo | Clique covering MIP (ràng buộc chồng bằng phủ clique) | C&OR 87:221–234 | [rodrigues2017] |
| Lastra-Díaz & Ortuño | NFP-CM-VS: phân rã miền hợp lệ theo "vertical slices", cắt khả thi; loại bỏ biến cho mảnh giống nhau | EJOR 313(1):69–91 (2024); preprint nêu có instance tới ~70 mảnh (theo tóm tắt, chưa xác nhận từng instance) | [lastradiaz2024] |
| Review | Thống nhất ký hiệu cho các mô hình | EJOR 282(3):803–822 | [leao2020] |
| Peralta et al. | NLP với free rotation + separation lines | arXiv 1707.07177 | [peralta2018] |

**Nhận xét nghiêm khắc:**
- Mọi MIP trên đều có biến cỡ O(N²) cặp cùng các nhị phân. N=480 nằm ngoài tầm với nhiều bậc, kể cả với solver thương mại (mức tối ưu thực tế chỉ ≤~60–70 mảnh).
- **Dùng được vào việc gì:**
  1. Làm **ground truth** trên instance cực nhỏ (ví dụ 1 kit, 9 mảnh) để kiểm tra khả năng của heuristic.
  2. Ý tưởng "loại bỏ biến cho mảnh giống nhau / symmetry breaking" [lastradiaz2024] tương thích với việc ta có nhiều bản sao cùng loại.
  3. Chứng cớ lý thuyết: LP/MIP liên kết thẳng với NFP, nên khi ta lồng LP compaction, dùng cùng cấu trúc nửa mặt phẳng.
- Dotted-board hữu ích để hiểu giới hạn rời rạc hoá nhưng không có xoay liên tục.

---

## 7. Phương pháp raster / pixel

- Nguyên tắc: biểu diễn mảnh bằng lưới pixel (hoặc "raster penetration map"); kiểm tra chồng bằng phép AND; tìm vị trí bằng quét/ tương quan.
- [bennell2008] liệt kê raster như một trong ba phương pháp hình học (raster, NFP, trigonometry).
- [sato2019] (EJOR 2019): dùng raster penetration map cho ISP; kết quả như trên. Trình bày của họ: "discrete placement strategies" hợp với nhiều ngành (dệt, đóng tàu, da) theo abstract.
- **Hạn chế đối với ta:** gap 1 mm với "một vi phạm = 0 điểm" ⇒ raster chỉ có thể dùng như **bộ lọc thô/ heuristic**, không phải bộ kiểm chứng. Độ phân giải để phân biệt 1 mm trên vải 1500×6000 mm: lưới 1 mm cho 9·10⁶ pixel/ tấm: quá lớn nếu kiểm tra từng cặp; khả thi nếu dùng đa độ phân giải. Dù vậy, mọi lời giải cuối **phải** được kiểm chứng bằng hình học chính xác.

---

## 8. Công cụ mã nguồn mở thuộc họ này

| Công cụ | Thuật toán | Giấy phép | Xoay/ khoảng cách | Đánh giá cho ta |
|---|---|---|---|---|
| **SVGnest** [svgnest] (Jack Qiao) | GA (gen = thứ tự + góc), NFP orbital theo Burke 2006, placement first-fit-decreasing; fitness = mảnh không đặt, số tấm, chiều rộng | **MIT** | Có tham số "space between parts" (README) | Chậm với nhiều mảnh (JS, "CPU intensive"); tham khảo ý tưởng, không dùng làm lõi |
| **Deepnest** [deepnest] | Bản phát triển từ SVGnest (desktop, tăng hiệu năng) | MIT (theo repo và các fork; chưa đọc trực tiếp trang gốc) | Như trên | Tương tự |
| **libnest2d** [libnest2d] (Tamás Mészáros; PrusaSlicer) | C++11, NFP placer + chiến lược first-fit/ selection; lấy cảm hứng từ SVGnest | **LGPLv3** | — | Gói C++ nhưng LGPL; vẫn tham khảo kiến trúc NFP placer; ít thích hợp xoay liên tục |
| **Sparrow** [gardeyn2025sparrow] | Nhóm overlap-minimisation (GLS), xem §9 | **MIT** (GitHub) | Hỗ trợ xoay rời rạc, theo bước và **liên tục**; có tham số `min_item_separation` | Gần như hợp nhất với yêu cầu; cần đánh giá cạnh tranh trong báo cáo khác (ngoài phạm vi 04a) |
| **jagua-rs** [gardeyn2025jagua] | Collision detection engine cho 2D irregular C&P | **MPL-2.0** | Xoay + tịnh tiến liên tục; hỗ trợ "minimum separation distance"; strip packing + bin packing | Có thể dùng làm engine kiểm tra khả thi |
| **Clipper2** [clipper2] | Clipping và offset đa giác (C++/C#/Delphi) | Boost Software License | Offset đa giác | Công cụ chuẩn để offset 0.5 mm và union NFP |

Ghi chú về giấy phép: LGPL của libnest2d yêu cầu chia sẻ nguồn nếu sửa thư viện. MPL-2.0 (jagua-rs) yêu cầu chia sẻ các file bị sửa. Cần kiểm tra luật cuộc thi về việc dùng thư viện bên thứ ba **trước** khi tích hợp (điểm cần Product Owner xác nhận).

---

## 9. Benchmark và số liệu đã xác minh

- **Bộ ESICUP** (nay ở https://github.com/ESICUP/datasets): nhiều instance nesting. Kết quả tìm kiếm cho biết SHIRTS có 99 mảnh, SWIM 48, TROUSERS 64. Bảng đầy đủ số loại/xoay/ khổ **chưa đọc được** (README con không tải được).
- **Bộ trong Sparrow** [gardeyn2025sparrow] (đã đọc từ bản html v3 qua công cụ tóm tắt):
  - 13 instance học thuật: ALBANO, DAGLI, FU, JAKOBS1, JAKOBS2, MAO, MARQUES, SHAPES0–2, SHIRTS, SWIM, TROUSERS; cộng 10 instance thực tế mới GARDEYN0–9.
  - Phần cứng AMD Ryzen 9 7950X, 3 luồng, giới hạn 20 phút mỗi lần chạy, 100 lần chạy độc lập mỗi instance học thuật.
  - So sánh với ROMA (Sato 2019), GCS (Elkeran 2013), FLD (Wang 2017), ELS (Leung 2012), PS (Fontan 2023, mã nguồn mở).
  - Tuyên bố: mật độ kỳ vọng cao hơn trên cả 13 instance; ví dụ SWIM 79.83% vs 75.94%, MARQUES +0.95%, TROUSERS +1.56%. (Số liệu từ tóm tắt công cụ; cần đối chiếu bản gốc, vì vậy dán nhãn **[CẦN ĐỐI CHIẾU]** trước khi trích.)
  - Xoay: học thuật dùng 90° rời rạc hoặc liên tục tuỳ biến thể instance.
- **Hệ quả cực kỳ quan trọng:** SOTA hiện nay dùng **20 phút × 3 luồng** trên ≤ ~100 mảnh. Ta có **120 s** và trung vị ~480 mảnh. Không thể kỳ vọng mật độ báo cáo trong paper; cần chiến lược cắt giảm.

---

## 10. Khoảng cách tối thiểu (min spacing / clearance)

**Reformulation của ta:** offset mỗi mảnh 0.5 mm, mở rộng vải 0.5 mm mỗi bên (khe 0 mm với mép = khoảng cách 0.5 mm từ mảnh gốc đến mép offset-container... cụ thể mảnh gốc có thể chạm mép vải: vải thực 1500 → khổ hiệu dụng 1501 cho các mảnh đã offset 0.5).

**Chứng minh ngắn:** với A, B compact, dist(A,B) ≥ 1 ⇔ int(A ⊕ D₀.₅) ∩ int(B ⊕ D₀.₅) = ∅, với D₀.₅ là đĩa bán kính 0.5. (Nếu hai tập offset giao nhau có điểm chung nội thì có điểm p cách A < 0.5 và cách B < 0.5 ⇒ dist(A,B) < 1; ngược lại, nếu dist < 1 thì điểm giữa đoạn nối hai điểm gần nhất nằm trong nội của cả hai.) Đây là phép suy luận toán học thẳng.
- Mép vải: A ⊆ [0,1500]×[0,L] ⇔ A ⊕ D₀.₅ ⊆ [−0.5,1500.5]×[−0.5,L+0.5] khi vùng chứa là hình chữ nhật trục-song-song (mọi điểm cách A ≤ 0.5 theo mọi hướng nằm trong hộp mở rộng; suy luận trực tiếp). Vì vậy đặt mảnh đã offset vào vải mở rộng 0.5 mm mỗi phía là đúng.
- **Offset với cung tròn → đa giác:** tại các đỉnh lồi, offset có cung tròn. Để giữ bất đẳng thức an toàn ta phải dùng **xấp xỉ ngoại tiếp** (polygon chứa trọn offset thật; ví dụ bán kính cung điều chỉnh r/cos(π/(2k))) hoặc join kiểu miter với giới hạn. Không dùng xấp xỉ nội tiếp: sẽ làm khe thực nhỏ hơn 1 mm tại các đỉnh nhọn.
- **Simplification an toàn:** đường polyline dày của quần có thể giảm đỉnh bằng một bước đơn giản hoá, nhưng phải đảm bảo đa giác sau đơn giản hoá **chứa** đa giác gốc (outer). Nếu không, hai mảnh đã tránh nhau nhưng mảnh gốc giao nhau là không thể xảy ra khi outer; còn inner thì có thể.
- **Sai số số học:** dùng dung sai nhỏ (ví dụ 1e-3 mm cộng vào offset, tức 0.5005) cộng kiểm tra cuối bằng số học chính xác hoặc số nguyên hoá toạ độ. (Khuyến nghị kỹ thuật của tôi, không có trong nguồn.)
- Nguồn đã xác minh về hỗ trợ min separation: jagua-rs hỗ trợ "minimum separation distance between an item and any hazard" [gardeyn2025jagua]; Sparrow có tham số `min_item_separation` (README repo [gardeyn2025sparrow]). SVGnest có tham số khoảng cách giữa mảnh [svgnest]. Tôi **không tìm được** paper học thuật chuyên đề về spacing trong nesting; đây là một khoảng trống mà tôi đánh dấu **UNVERIFIED** (không khẳng định tài liệu không tồn tại).

---

## 11. Biến thể "tối đa số bộ hoàn chỉnh" (kit/knapsack), cutting stock không đều, marker-making

| Chủ đề | Tài liệu đã xác minh | Nhận xét |
|---|---|---|
| Knapsack + cutting stock với mảnh irregular | [delvalle2012] Del Valle, de Queiroz, Miyazawa, Xavier, ESWA 39(16):12589–12598 | Heuristic cho 2D knapsack/cutting stock irregular. Chưa đọc được nội dung chi tiết. |
| Mọi bài toán nesting với container hữu hạn (placement, knapsack, cutting stock, bin packing) | [mundim2018] Mundim, Andretta, Carravilla, Oliveira, IJPR 56(1–2):709–732: heuristic tổng quát H4NP | Gần nhất với "số lượng nhiều" + "container hữu hạn"; hữu ích cho bố cục ý tưởng "đặt nhiều bản sao". |
| Marker-making | [limilenkovic1995] áp dụng compaction/separation cho marker-making; [gomes2002] dùng dữ liệu ngành may; [burke2006] benchmark may mặc (SHIRTS, TROUSERS, SWIM thuộc loại này, ESICUP); Albano & Sapuppo 1980 [albano1980] (nguồn thứ cấp) | Tài liệu học thuật; các hệ thương mại: AutoNester-T của Fraunhofer SCAI (trang sản phẩm xuất hiện trong tìm kiếm: https://scai.fraunhofer.de/en/products/software-autonester-t.html) — không có thuật toán chi tiết công khai trong nguồn tôi đọc. |
| "Tối đa số bộ hoàn chỉnh" (complete sets/kits) | **Không tìm được paper chuyên biệt** (đã tìm 2 truy vấn). | Đánh dấu UNVERIFIED. Khuyến nghị: coi là strip-packing với nhu cầu nhiều bản sao cùng bộ (n kit = n bản sao mỗi loại) và quét n. |

---

## 12. Áp dụng cụ thể cho bài toán của ta

### 12.1 Phân tích khả thi theo từng phương pháp (120 s, ~480 mảnh, xoay liên tục)

| Phương pháp | Quy mô công bố | Có dùng được trong 120 s với 480 mảnh? | Cách dùng/ sửa đổi |
|---|---|---|---|
| BL/BLF [burke2006] | ~≤100 mảnh/ phút–giờ | **Có**, nếu cài đặt đúng (lưới không gian, cache NFP theo (loại,loại,Δθ)) | Lõi constructive; tinh chỉnh bằng tiêu chí TOPOS |
| TOPOS [oliveira2000topos] | nhỏ | Có (chọn theo loại) | Chọn loại mảnh kế tiếp thay vì mảnh cụ thể |
| 2-exchange [gomes2002] | ≤~100 mảnh | **Không** nguyên bản (O(N²) láng giềng × decode đắt) | Thay bằng hoán vị trên 16 loại / điều chỉnh theo kit |
| Beam search [bennellsong2010] | ≤~100 mảnh | Một phần, với beam rất hẹp và decode tăng dần | Dùng beam ở mức "loại mảnh" hoặc "khối kit" |
| Tabu+LP [bennelldowsland2001] / SAHA [gomes2006] | ≤~100 mảnh, phút–giờ | Không nguyên bản. **Có** nếu chỉ chạy LP cục bộ trên cửa sổ trượt | LP compaction theo cửa sổ (chỉ ~30–60 mảnh một lần) |
| GLS/overlap minimisation (Egeblad, Imamichi, Umetani, Elkeran, Sparrow) | ≤~100 mảnh, 20 phút | Cần giảm quy mô mạnh | Thuộc mảng khác; nên chạy trên "dải" con hoặc dùng kết quả constructive làm khởi tạo |
| Exact MIP | ≤~56–70 mảnh | **Không** | Chỉ dùng làm oracle trên instance nhỏ |
| Raster | khác nhau | Làm bộ lọc thô/ đa độ phân giải | Không dùng để chứng nhận khả thi |
| SVGnest/Deepnest | JS, chậm | Không | Tham khảo |
| libnest2d | C++ | LGPL; NFP placer tham khảo | Tham khảo kiến trúc |

### 12.2 Đề xuất kiến trúc kết hợp (ý tưởng của chúng ta, chưa kiểm chứng bằng thực nghiệm)

1. **Tiền xử lý hình học an toàn**: simplify ngoại (outer) → offset 0.5 mm bằng Clipper2 (hoặc tương đương) → loại bỏ đỉnh thừa → chuẩn hoá thành số nguyên (ví dụ 1/1000 mm) để so sánh chính xác.
2. **Tập góc ứng viên theo loại mảnh** (ví dụ vài chục góc dựa trên hướng các cạnh dài/ hull edges ± bội 180°; cộng góc "khớp" với mảnh đã đặt). Chi tiết thiết kế cần thử nghiệm.
3. **Kit-level construction:**
   - Tạo trước "khối kit": đóng gói một hoặc hai kit đầy đủ thật chặt (bằng BLF + search kỹ, ngân sách vài chục giây), rồi **xếp lặp** khối theo chiều dài (translate/ xen kẽ lật 180° là xoay nên hợp lệ; mirror không cho phép).
   - Điểm yếu: khổ 1500 mm có thể không khớp bội số của chiều rộng khối; nên cho khối đa dạng (nhiều pattern) rồi chọn tổ hợp (một dạng knapsack/ DP trên chiều dài).
   - Đây là ý tưởng suy luận, chưa có trong văn bản đã xác minh; thử nghiệm bắt buộc.
4. **Phục hồi lỗ hổng**: sau khi chạy khối, dùng BLF-fill để lấp các mảnh nhỏ vào khe thừa (hợp với BLF [burke2006]).
5. **Cải thiện cục bộ có ngân sách**: LP compaction theo cửa sổ [gomes2006]/[limilenkovic1995] hoặc overlap minimisation cục bộ.
6. **Điều khiển n**: tăng n dần (n_max ≈ cận diện tích 21 ± vài); với mỗi n, kiểm tra ℓ(n) ≤ 6000. Chia thời gian: giữ lời giải khả thi tốt nhất hiện có; chỉ nâng n khi còn thời gian.
7. **Kiểm chứng cuối bằng số học chính xác**, phạt cứng cho bất kỳ vi phạm. Không dùng raster cho bước này.

### 12.3 Rủi ro lớn nhất và cách giảm

- Tốc độ NFP tại quy mô 480 mảnh: giảm bằng cache (loại,loại,Δθ), lưới không gian, và chỉ giải mã lại phần "đuôi" khi đổi thứ tự.
- Xoay liên tục: rời rạc hoá có chọn lọc; không có đảm bảo tối ưu.
- Nhiều đỉnh đường cong quần: simplify ngoại để NFP không phình ra.
- Các số liệu hiệu năng trong §3.3 là ước lượng bậc độ lớn của tôi, **không phải đo đạc**; cần benchmark thực tế.

---

## 13. Những điều chưa kiểm chứng / khoảng trống

- Không đọc được toàn văn: Burke 2006 (404), Gomes–Oliveira 2006 (lỗi kết nối), Bennell–Song (403), Egeblad (chỉ abstract metadata), Imamichi (403). Các mô tả thuật toán chi tiết ở trên cho các paper này dựa vào abstract được xác minh và kiến thức nền, và đã gắn nhãn **[CHƯA KIỂM CHỨNG]**.
- Không có số utilisation cụ thể trên SHAPES/SHIRTS/TROUSERS/SWIM cho các paper cổ điển (ngoài tuyên bố 25/26 và số của Sparrow).
- Không tìm được paper chuyên biệt về "tối đa số kit" và về "min spacing trong nesting" (UNVERIFIED trong ý nghĩa: không tìm thấy, chứ không khẳng định không tồn tại).
- Giấy phép Deepnest: chỉ xác minh gián tiếp (repo/fork).
- Albano & Sapuppo (1980) chỉ xác minh qua trích dẫn trong nguồn thứ cấp; DOI không có.
- Phi-function (Stoyan et al.) và các phương pháp đa độ phân giải nằm ngoài phạm vi của tài liệu này và không được đưa vào .bib vì chưa xác minh đủ.
