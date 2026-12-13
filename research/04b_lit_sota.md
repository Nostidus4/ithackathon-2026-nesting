# 04b. Literature review: State-of-the-art, overlap minimisation, continuous rotation, learning, open source

Phạm vi: các phương pháp *overlap-minimisation* (Egeblad, Umetani, Imamichi, Leung, Elkeran, Sato, Wang, Gardeyn/Wauters), phi-functions, hướng *learning*, GPU, apparel/marker making, và các implementation open-source chạy được. Mọi tham chiếu nằm trong `references_b.bib` (đã đối chiếu Crossref/arXiv/GitHub; chú thích `verified via` trong từng mục). Số liệu chỉ lấy từ nguồn đã đọc; phần "ước lượng của mình" được gắn nhãn riêng. Mục nào chỉ đọc abstract hoặc không đọc được full text được ghi rõ.

---

## 0. Tóm tắt điều hành

1. **Sparrow (Gardeyn, Vanden Berghe, Wauters 2025) là SOTA hiện tại và là phương pháp duy nhất vừa SOTA vừa open-source** (Rust, MIT). Nó hỗ trợ `continuous` rotation và `min_item_separation` ngay trong input. Trên ba instance garment của ESICUP (20 phút, 3 thread, Ryzen 9 7950X, 100 run): TROUSERS E(ρ)=91.73 %, SHIRTS 89.66 %, SWIM 78.26 % (best-ever 92.62 / 90.92 / 79.83 %). Cải thiện so với best-known cũ: +0.7 % (trousers), +0.8 % (shirts), +5 % (swim) (Gardeyn et al. 2025, Table 2-3).
2. Mọi phương pháp mạnh trước đó (Egeblad, Umetani, Imamichi, Leung, Elkeran, Wang, Sato) đều cùng một họ **"cho phép chồng lấn tạm thời rồi tối thiểu hoá overlap trong container cố định, co strip dần"** (Gardeyn et al. 2025, mục 3). Khác nhau ở cách đo overlap, cách duyệt vị trí và cách thoát local optimum.
3. **Không có kết quả public nào cho ≈500 mảnh, 120 s, free rotation, gap 1 mm.** ESICUP garment lớn nhất là SHIRTS với 99 mảnh, và rotation chỉ 0°/180° (Umetani et al. 2009, Table 1). Mọi ngoại suy sang bài của mình là ước lượng, không phải số đã đo.
4. **Learning (RL/GNN/diffusion) chưa cạnh tranh được** ở bài strip packing thực tế. Bài mới nhất (Lehuger & Henon-Just 2026) tự thừa nhận Sparrow thắng 13/15 instance ở 8 polygon, chênh 3.40 điểm occupancy.
5. **Điểm yếu đã được chính tác giả Sparrow nêu và trùng với bài của mình:** Sparrow "thiếu cơ chế nhận ra và lặp lại cụm mảnh compact" trong instance đồng nhất (GARDEYN4, 5, 7). Bài kit lặp lại n lần chính là loại này. Đây là khoảng trống có thể khai thác (xem mục 9).

---

## 1. Ký hiệu và bài toán chuẩn

Strip packing (2DISPP) theo Gardeyn et al. 2025: cho tập item $I$ với shape $S_i$ (simple polygon), tìm biến đổi cứng $t_i=(x_i,y_i,\theta_i,r_i)$ sao cho

$$\min \ \ell \quad \text{s.t.}\quad t_i(S_i)\subseteq[0,w]\times[0,\ell],\quad t_a(S_a)\cap t_b(S_b)=\emptyset\ \ (a\ne b)$$

Mật độ (density) $\rho = 100\sum_i \mathrm{area}(S_i)/(w\,\ell)$.

Trong bài của mình: $w=1500$ mm (cạnh 1500 là chiều cố định; Sparrow gọi là `strip_height`, tên trường JSON cần xác nhận lại từ `data/input/*.json`, **UNVERIFIED**), $\ell\le 6000$ mm. Cần $\max n$ sao cho $\ell(n)\le 6000$, với $n$ kit nguyên. Gap 1 mm = offset 0.5 mm mỗi mảnh (hoặc dùng `min_item_separation`).

Dạng chung của mọi họ overlap-minimisation (OMP):

$$\min_{x,o}\ F(x,o)=\sum_{i<j} f_{ij}(x,o)+\sum_i g_i(x,o)$$

với $f_{ij}$ đo mức chồng lấn cặp, $g_i$ đo mức nhô ra ngoài container (Imamichi thesis, công thức 2.3).

Khung vòng ngoài (chung cho cả họ):

```
OMP-STRIP(P, W):
  L <- length of a feasible constructive layout (BLF)
  repeat until time out:
     L <- L * (1 - r_dec)            # co strip, các mảnh bên phải bị đẩy vào -> chồng lấn
     layout <- MINIMIZE_OVERLAP(layout, W, L)
     if overlap(layout) == 0:  best <- layout ; (tiếp tục co)
     else:  L <- L * (1 + r_inc) / hoặc khôi phục best (tuỳ thuật toán)
```

---

## 2. Các phương pháp cốt lõi

### 2.1 Egeblad, Nielsen, Odgaard 2007: Fast neighbourhood search (2DNest)

- **Bài toán / ý chính.** Guided Local Search (GLS) với neighbourhood là *mọi vị trí đạt được bằng dịch chuyển ngang hoặc dọc* một polygon. Tìm vị trí tối thiểu hoá tổng diện tích chồng lấn theo một trục, chính xác, rất nhanh.
- **Toán.** Hàm diện tích chồng lấn của hai polygon khi một cái tịnh tiến theo $t$ là piecewise-polynomial (bậc 2 với tịnh tiến). Các breakpoint nằm khi đỉnh của polygon này chạm cạnh polygon kia. Từ báo cáo DIKU (tiền thân bản journal, đã đọc): với hai polygon có $n$ và $m$ cạnh, số breakpoint $k=O(nm)$, tổng thời gian $O(nm+k^2)$, tệ nhất $O(n^2m^2)$; có Lemma 3: nếu tồn tại vị trí không chồng lấn thì thuật toán tìm được hoặc nó nằm sát biên vùng cho phép. Báo cáo cũng mô tả mở rộng sang *rotation* (vector field xoay) nhưng đó là lý thuyết ở báo cáo 2003; bản journal 2007 chủ yếu thực nghiệm với rotation rời rạc.
- **GLS.** Phạt các feature (cặp mảnh) có overlap; $\mathrm{cost}=\sum_{ij} f_{ij}(1+\lambda\, p_{ij})$, $p_{ij}$ tăng cho cặp có utility $= f_{ij}/(1+p_{ij})$ lớn nhất tại local optimum.
- **Kết quả (từ bảng của Umetani et al. 2009, Table 2, hiệu suất best/avg %):** TROUSERS 89.84/89.29, SHIRTS 86.33/85.73, SWIM 71.53/70.27 (20 run, limit 600 s/run, Pentium4 3.0 GHz, theo Table 3 của Umetani et al.). Không đọc được số trong chính bài journal (paywall); các số này là qua bên thứ ba.
- **Điểm mạnh.** Neighbourhood chính xác theo 1D, độ phức tạp thấp, là nền cho toàn họ sau này.
- **Hạn chế.** Overlap = *diện tích* nên cặp thâm nhập sâu nhưng mảnh hẹp bị đánh giá thấp; rotation rời rạc; không có free rotation thực sự; $O(n^2m^2)$ tệ nhất tệ khi mảnh có 96-256 đỉnh.
- **Áp dụng cho bài mình.** Ý tưởng "tối thiểu hoá overlap theo 1D bằng cách quét breakpoint" áp dụng được cho phần *tinh chỉnh tịnh tiến* nhưng với đa giác dày 96 đỉnh và 480 mảnh thì chi phí NFP/breakpoint lớn, và không giải quyết free rotation. Giá trị chủ yếu là khái niệm (GLS + co strip).

### 2.2 Umetani et al. 2009: GLS cho OMP (FITS)

- **Lưu ý đính chính.** Brief giao việc nói "ray-casting". **Bản đã đọc (METR 2008-22) KHÔNG dùng ray-casting**: nó dùng *directional penetration depth* + *no-fit polygon* và phân hoạch hình thang (trapezoid) NFP để tìm vị trí overlap nhỏ nhất theo một hướng cho trước.
- **Ý chính.** Đo overlap cặp bằng penetration depth theo hướng (ngang/dọc). Local search dịch chuyển một polygon luân phiên ngang/dọc; mỗi lần tìm vị trí tối thiểu hoá $\sum_j w_{ij}f_{ij}$ ($w_{ij}$ là trọng số GLS). Tham số: $r_{dec}=0.02$, $r_{inc}=0.005$, max_iter=200 (Table đã đọc).
- **Độ phức tạp.** Với NFP có $q_{kj}$ cạnh: dịch trái nhất khả thi $O(q_k\log k)$ khi dùng danh sách khoảng đã sắp xếp (trích mục 5 báo cáo).
- **Kết quả.** Hiệu suất FITS best/avg: TROUSERS 89.40/88.78, SHIRTS 86.92/86.13, SWIM 74.54/72.97; time limit 1200 s, Xeon 2.8 GHz, 10 run (Table 2-3 của METR 2008-22).
- **Hạn chế.** Orientation cố định từ tập rời rạc (Table 1: trousers/shirts/swim chỉ 0°,180°); phụ thuộc NFP nên khó mở rộng cho free rotation (số NFP bùng nổ).
- **Áp dụng.** Chủ yếu tham khảo thiết kế vòng ngoài (r_dec/r_inc và khôi phục). Không dùng làm engine chính.

### 2.3 Imamichi, Yagiura, Nagamochi 2009: ILS + NLP separation (ILSQN)

- **Ý chính.** Fix orientation $o$; coi vị trí $x\in\mathbb{R}^{2n}$ là biến, giải **unconstrained NLP** $\min F(x)=\sum f_{ij}(x)+\sum g_i(x)$ bằng quasi-Newton (L-BFGS) để *tách đồng thời mọi mảnh*; sau đó **swap hai mảnh** (đổi vị trí và orientation) bằng thủ tục tìm vị trí tốt nhất; bọc trong Iterated Local Search `MinimizeOverlap`. Overlap đo bằng penetration depth tính từ NFP (trong thesis có dạng $[\delta]^2$, công thức ở chương 3 của thesis cho bài khác; dạng bình phương ở bài strip cần xác nhận, **UNVERIFIED**).
- **Pseudocode (theo mô tả thesis/abstract):**

```
MinimizeOverlap(P, O, C(W,L), x, o):
   x <- Separate(x, o)            # L-BFGS trên F(x) (chỉ tịnh tiến)
   repeat:
      choose two polygons (i,j); (x', o') <- Swap(i, j)   # tìm vị trí+orientation ít overlap nhất
      x' <- Separate(x', o')
      if F(x') < F(x): accept
   until no improvement / max iter
```

- **Kết quả.** (Umetani Table 2) ILSQN TROUSERS best 89.79, avg 88.69; SHIRTS best 88.78, avg 88.12; SWIM best 75.29, avg 74.62; 10 run, giới hạn 1200 s/run với ba instance này (Xeon 2.8 GHz; Table 3 của Umetani et al.).
- **Điểm mạnh.** Gradient-based separation đồng thời: rất hợp để *polish* và co strip tinh.
- **Hạn chế.** NFP + rotation cố định → không free rotation; thesis khẳng định tác giả xử lý *translation only* trong NLP và dùng swap để đổi orientation (đã đọc). Cần cài NFP cho mọi cặp (tập orientation) → nhiều bộ nhớ khi 480 mảnh.
- **Áp dụng.** Ý tưởng "separation by smooth NLP" có thể bổ sung cho Sparrow ở pha compression: sau khi layout gần feasible, chạy L-BFGS với penalty mượt để nén sát. Nhưng cần hàm overlap khả vi với rotation; phi-function (mục 2.8) là cách.

### 2.4 Leung, Lin, Zhang 2012: Extended Local Search (ELS)

- **Ý chính (từ abstract, full text không đọc).** Hai neighbourhood: *swap hai polygon* và *đặt một polygon vào vị trí mới*; dùng **tabu search** tránh local minimum; thuật toán `compact` để cải thiện; nền là NLP separation kiểu Imamichi.
- **Kết quả.** Theo Gardeyn et al. 2025 Table 2: ELS E(ρ) TROUSERS 88.29, SHIRTS 87.20, SWIM 74.10; Table 3 chỉ ra ELS giữ best-known cũ cho một số instance (nhãn `l`).
- **Áp dụng.** Tương tự 2.3; không có số liệu cho >100 mảnh.

### 2.5 Elkeran 2013: Guided Cuckoo Search + Pairwise Clustering (GCS)

- **Ý chính (từ abstract; paywall nên *không đọc được thuật toán chi tiết*).** Lai Cuckoo Search với GLS; **pairwise clustering** gom các cặp polygon khớp tốt thành cụm (cluster) rồi coi cụm là một mảnh lớn hơn. Nhờ vậy giảm số "mảnh" và tận dụng ghép hình học cục bộ tốt.
- **Kết quả.** (Gardeyn et al. 2025, Table 2) E(ρ) TROUSERS 89.02, SHIRTS 87.59, SWIM 74.49. Table 3 gán best-known SHIRTS 88.96 và SWIM 75.94 cho Elkeran (nhãn `e`; SHIRTS còn cả `w`).
- **Áp dụng cho bài mình: rất liên quan về ý tưởng** (clustering mảnh theo cặp thành *super-piece*). Với kit lặp, ta có thể *gom cả kit hoặc nửa kit* thành một template và lặp. Tuy nhiên bài báo không báo cáo gì về 500 mảnh; và pairwise clustering của Elkeran gom *theo hình học 2 mảnh*, không phải theo cấu trúc kit. Cần tự thiết kế (mục 9).

### 2.6 Sato, Martins, Tsuzuki: Collision-free region, SA, raster penetration map

- **2010-2012.** Dùng *collision free region* (vùng phi-chồng lấn do NFP của các mảnh đã đặt) kết hợp Simulated Annealing cho rotation (Sato et al. 2010 IFAC; Sato et al. 2012 CAD, "exact fitting placement"). Full text không đọc.
- **2019 (ROMA).** *Raster penetration map*: raster hoá để đo overlap và dùng nó để tối thiểu hoá overlap; E(ρ) TROUSERS 90.48, SHIRTS 87.62, SWIM 74.29 (Gardeyn Table 2). Được Gardeyn xếp là SOTA học thuật trước Sparrow và giữ nhãn `s` cho best-known TROUSERS 91.06.
- **2022 GPU.** Sato et al. nghiên cứu tăng tốc GPU cho packing 2D irregular (abstract qua web search: raster phù hợp song song; speed-up nêu trong snippet tìm kiếm là *tới 16x* cho song song hoá local search, và *tới 4.5x* khi áp dụng vào thuật toán packing; số này lấy từ snippet tìm kiếm, **chưa kiểm chứng trong full text**).
- **2023.** Thuật toán separation và compaction cho two-open-dimension nesting dùng penetration-fit raster + obstruction map (Sato et al. 2023); không đọc.
- **Hạn chế cho bài mình.** Raster có độ phân giải hữu hạn; gap 1 mm trên fabric 1500×6000 mm cần ≥ ~0.25 mm/pixel cho an toàn → lưới 6000×24000 và mỗi mảnh nhiều bản xoay → bộ nhớ và thời gian lớn; và raster không bảo đảm feasibility tuyệt đối (jagua-rs tác giả cũng nêu raster/NFP "unavailable due to robustness requirements"). Với luật "một vi phạm → 0 điểm", cần bước kiểm hình học chính xác sau cùng.

### 2.7 Wang, Xiao, Wang 2017 (FLD)

- "Flexible labour division" dựa trên space allocation. Chỉ biết số từ Gardeyn Table 2: E(ρ) TROUSERS 89.17, SHIRTS 88.21, SWIM 74.66. Nhãn `w` trong Table 3 cho best-known SHIRTS. Không đọc full text.

### 2.8 Phi-functions (Stoyan, Romanova, Chernov, Pankratov, Bennell)

- **Ý chính.** Phi-function $\Phi_{AB}(u_A,u_B)$ là hàm *khả vi từng khúc* của tham số vị trí/góc sao cho $\Phi>0$ nếu hai vật tách, $=0$ nếu chạm, $<0$ nếu chồng lấn. Cho phép *mô hình hoá chính xác* free rotation + tịnh tiến thành NLP: $\min \ell\ \text{s.t.}\ \Phi_{ij}\ge 0\ \forall i<j$, $\Phi_{i,\text{container}}\ge0$ (Stoyan et al. 1996 cho polygon không lồi định hướng; Chernov et al. 2010, 2012 cho đoạn thẳng và cung tròn).
- **Quasi-phi-function (Stoyan, Pankratov, Romanova 2016)** nới lỏng điều kiện, giảm số biến phụ nhưng chỉ còn "đủ" (sufficient) để tách; dùng cho ellipse và polygon (Pankratov et al. 2020 ACIT).
- **Điểm mạnh.** Exact đối với rotation liên tục; cho nghiệm cục bộ chính xác với NLP solver (IPOPT/LANCELOT trong các bài của họ).
- **Hạn chế.** Số ràng buộc $O(n^2)$ và mỗi phi-function của polygon lõm cần phân rã thành lồi (decomposition); số biến phụ lớn; chủ yếu giải các bài **vài chục** vật (trong các bài Stoyan thường ≤ vài chục mảnh). Tôi **không** tìm thấy kết quả phi-function cho ≈500 polygon trong 120 s. Cũng không có phi-function bản open-source hoàn chỉnh mà tôi xác minh được.
- **Áp dụng.** Dùng ở mức *ý tưởng*: tạo smooth overlap measure theo $\theta$ để thực hiện polishing cục bộ trên cụm nhỏ (ví dụ 2-6 mảnh quanh vùng chưa nén tốt), không cho toàn layout.

### 2.9 Gardeyn, Vanden Berghe, Wauters: jagua-rs + sparrow

**jagua-rs (collision detection engine).** Rust, MPL-2.0 (repo page). INFORMS JoC 38:1761-1775, 2026 (DOI 10.1287/ijoc.2024.1025; arXiv 2508.08341).
- *Quadtree* broad phase lưu hazard ở các độ phân giải; *fail-fast surrogates*: **poles** (hình tròn nội tiếp lớn nhất, tính theo polylabel) và **piers** (đoạn thẳng nằm trong shape); narrow phase kiểm tra giao cạnh + inclusion test (ray crossing).
- **Polygon simplification** có bảo đảm an toàn: item chỉ được *phình ra* (S' ⊇ S), container chỉ được *co vào*. Tức một nghiệm feasible với shape đã đơn giản hoá là feasible với shape gốc. Ngưỡng $\alpha$ giới hạn độ lệch; paper nêu giảm 66 % và 88 % số cạnh ở các cấu hình α khác nhau (Fig 15) trên dữ liệu leather của Baldacci et al. 2014. Đây là điểm *rất hợp* với polyline dày 96-256 đỉnh của bài mình.
- Hỗ trợ **continuous rotation**, reflection, **minimum separation distance** và holes. "Exact fits are deemed infeasible": mọi collision gần sát đều bị báo conflict (an toàn phía bảo thủ) nên *không bao giờ sinh nghiệm chạm chính xác*.
- Hạn chế (tự nêu): "No rotation freedom support during simplification preprocessing", hiệu năng phụ thuộc số cạnh.

**sparrow (heuristic).** arXiv 2509.13329 (cs.CG, 5 Sep 2025; bản mới nhất ghi 6 Oct 2026 trên trang arXiv). Mã: github.com/JeroenGar/sparrow, MIT, Rust ≥ 1.90.

Thuật toán (Algorithm 1-13 trong paper):

```
solve_ispp:   s* <- explore ; s* <- compress(s*)               # 80 % / 20 % thời gian

explore:
  s* <- BLF construction, shrink strip by R_x = 0.1 %
  while time < TL_x:
     s <- separate(K_x=3, N_x=200)
     if s feasible: s* <- s ; shrink strip by R_x ; pool <- {}
     else: pool += s ; pick s_hat from pool (xác suất lớn hơn nếu z nhỏ) ;
           s' <- swap two LARGE items in s_hat ; restore s'
compress(s*):
  while time < TL_c:
     r <- R_sc + (R_ec - R_sc) * tau/TL_c      # 0.05 % -> 0.001 %
     restore s*, shrink by r, s' <- separate(K_c=5, N_c=100)
     if feasible: s* <- s'

separate(k_max, n_max):                          # GLS
  w_ab <- 1 for all pairs
  while strikes < k_max and z* > 0:
     restore s* ; n <- 0
     while n < n_max and z* > 0:
        move_items_multi        # N_WORKERS lần move_items (3 thread), chọn z nhỏ nhất
        update_weights          # cặp còn va chạm: w *= U(1.2, 2.0); cặp hết va chạm: w *= 0.95 (sàn 1)
        if z < z*: s* <- s ; z* <- z ; n <- 0
     strikes++  (reset nếu s* đổi)

move_items:  for i in colliding items (random order): t <- search_position(i); move_item(i, t)
search_position: sample uniform in container (T_div) U sample near current pos (T_foc);
                 refine best few (đa dạng) bằng adaptive coordinate descent;
                 cost f(i,t) = sum_j w_ij * quantify_collision(i,j)
```

Đo mức va chạm (đây là phần "sáng tạo" của paper, và hỗ trợ free rotation vì không cần NFP):

$$\alpha=\sum_{(p_a,p_b)\in P(S_a)\times P(S_b)} \delta'(p_a,p_b)\cdot\min(\mathrm{diam}(p_a),\mathrm{diam}(p_b)),$$
$$\delta'=\begin{cases}\delta & \delta>\varepsilon\\ \dfrac{\varepsilon^2}{-\delta+2\varepsilon} & \text{otherwise}\end{cases},\qquad \varepsilon=R_\varepsilon\cdot\max(\mathrm{diam}(S_a),\mathrm{diam}(S_b)),\ R_\varepsilon=1\%$$

$$\text{quantify\_collision}(S_a,S_b)=\sqrt{\alpha}\cdot\lambda_{ab},\quad \lambda_{ab}=\sqrt{\lambda_a\lambda_b},\ \lambda_a=\sqrt{\mathrm{area}(\mathrm{hull}(S_a))}$$

$\delta$ = penetration depth giữa cặp pole (tổng bán kính trừ khoảng cách tâm). Mỗi shape cần 8-16 pole. Hàm mục tiêu $z=\sum_{a\ne b}$ evaluate_item_pair$(a,b)\cdot w_{ab}$ theo Eq. 8 (paper định nghĩa $z$ là tổng đánh giá cặp; các trọng số $w$ nhân vào lúc chọn vị trí, chi tiết trọng số nằm trong Algorithm 7/8).

Setup thực nghiệm (Section 11): Ryzen 9 7950X, **3 thread active**, 20 phút, tham số cố định cho mọi instance (đã tối ưu bằng Hyperopt), 100 run/instance, ≈2.4 triệu mẫu/giây ở SWIM.

**Kết quả (Gardeyn et al. 2025, Table 2, E(ρ), 20 phút):**

| Instance | #items (ESICUP) | Sparrow E(ρ) | Sparrow best-ever | ROMA (Sato 2019) | GCS (Elkeran) | FLD (Wang) | ELS (Leung) | PS (Fontan) | best-known cũ |
|---|---|---|---|---|---|---|---|---|---|
| TROUSERS | 17 shapes / 64 | **91.73** | 92.62 | 90.48 | 89.02 | 89.17 | 88.29 | 89.30 | 91.06 (Sato) |
| SHIRTS | 8 / 99 | **89.66** | 90.92 | 87.62 | 87.59 | 88.21 | 87.20 | 85.99 | 88.96 (Elkeran/Wang) |
| SWIM | 10 / 48 | **78.26** | 79.83 | 74.29 | 74.49 | 74.66 | 74.10 | 71.44 | 75.94 (Elkeran) |

(#items từ Umetani et al. 2009 Table 1. Với rotation: trousers/shirts/swim đều 0°, 180° trong các bài cũ. Bản Sparrow dùng tập orientation của instance ESICUP; **paper không nêu rõ có thử continuous rotation trên ba instance này**.)

**Mở rộng độ nhạy thời gian.** Fig 11 của paper chỉ ra Sparrow đạt gần ("within a couple of percentage points") chất lượng 20 phút ngay sau thời gian ngắn, và còn tiếp tục cải thiện sau 20 phút (đến 60 phút). **Không đọc được số theo từng mốc**; số ở 120 s là **UNVERIFIED**.

**Bộ instance mới GARDEYN0-9** (paper, mục 12): GARDEYN0-3 trích từ dữ liệu Lectra (ngành thời trang, Lallier et al. 2022); 4-8 từ AlmaCAM (kim loại/đóng tàu); 9 từ Tetrinest (in DTF). Mỗi instance có hai biến thể: xoay 90° và **continuous rotation**. Dữ liệu và kết quả nằm trong repo (`data/input`, `data/experiments`), *không* có trong paper; tôi chưa đọc số liệu GARDEYN0-3, nên **chưa biết mật độ Sparrow đạt trên fashion với free rotation**. Việc này nên làm trong benchmark ngoài (mục 7).

**Điểm yếu được nêu rõ.** (i) Không tạo nghiệm "exact fit" (chạm); (ii) "lacks a mechanism to repeat compact patterns" → mất cấu trúc trong instance đồng nhất; paper tin rằng "vastly superior solutions are attainable" nếu khai thác được.

**Nhận xét phản biện.**
- Các số 20 phút/3 thread; ở 120 s chạy trên M1 Pro (8 core), chất lượng thấp hơn là chắc chắn, mức độ chưa đo.
- Instance ESICUP có ≤ 99 mảnh; bài mình ~480 mảnh trung vị (tới 1428) → số lần `move_items` mỗi mảnh trong 120 s giảm cỡ 5-15 lần so với 64-99 mảnh. Tác giả khẳng định thuật toán "relatively insensitive to the complexity and the number of shapes" (mục 5, Section 4), nhưng chưa có thí nghiệm >100 mảnh trong paper (instance GARDEYN lớn hơn có thể cho thấy, chưa đọc).
- GLS trọng số theo *cặp* $O(n^2)$ nhưng chỉ cặp va chạm có ý nghĩa; Sparrow dùng $N_{workers}=3$ cho song song; trên 8 core có thể tăng (`--workers`), hiệu quả chưa đo.

### 2.10 Các phương pháp cổ điển và exact (để định vị)

| Nhóm | Đại diện (verified) | Nhận xét cho bài mình |
|---|---|---|
| Constructive + metaheuristic ordering | TOPOS (Oliveira et al. 2000, nguồn gốc TROUSERS/SHIRTS/SWIM), Burke et al. 2006 BLF, Gomes & Oliveira 2006 (SA + LP), Bennell & Song 2010 beam search, BRKGA (Mundim 2017, Amaro 2017) | Chất lượng "lags significantly behind" theo Gardeyn (mục 3): thứ tự mảnh thay đổi nhỏ làm kết quả hỗn loạn. Dùng cho *khởi tạo* (BLF) thì được |
| Jostle / local improvement | Dowsland et al. 1998; Abeysooriya et al. 2018 (free rotation, bin packing) | Free rotation bằng nhiều góc rời rạc; kết quả có trên bài bin packing, chưa đọc số |
| Free rotation bằng separation lines | Peralta et al. 2018 | Giải strip packing free rotation bằng đường tách, instance nhỏ |
| Compaction/separation bằng LP | Li & Milenkovic 1995 | Cơ sở lý thuyết cho "separation" |
| Exact / MIP | Fischetti-Luzzi, Toledo 2013, Cherri 2016, Leao 2020 (review), Lastra-Díaz & Ortuño 2024 (EJOR 313), Jones 2014 | Chỉ cho vài mảnh; Gardeyn nói "impractical for many academic instances" |
| Reviews | Bennell & Oliveira 2008 (geometry tutorial), Guo et al. 2022 (Frontiers) | Tham khảo nền |

---

## 3. Learning / GPU / quy mô lớn (2020-2026)

| Công trình | Bài toán | Quy mô | Kết quả (từ nguồn) | Dùng được cho ta? |
|---|---|---|---|---|
| Yang et al. 2023 (TOG 42(6)) | UV-chart packing (đồ hoạ), RL chọn patch gom thành "super patch" gần chữ nhật + pose | hàng trăm patch (ví dụ 200 polygon theo Lehuger) | tăng packing ratio 5-10 % so với baseline (XAtlas...) (abstract/mục 1 đã đọc) | Không: dựa raster, không có strip 1500 mm, không open-source theo Lehuger 2026 |
| Xue et al. 2023, GFPack (SIGGRAPH Asia) và GFPack++ (arXiv 2406.07579, ICCV 2025) | diffusion/gradient field cho irregular packing, GFPack++ có continuous rotation | tới hàng chục-trăm mảnh trong bài gốc (chưa đọc số) | "higher space utilization", "orders of magnitude faster" (abstract) | Không có so sánh với Sparrow trong abstract; code công khai (licence UNVERIFIED); chất lượng tuyệt đối chưa rõ, rủi ro feasibility |
| Fang et al. 2023 (Mathematics 11(2):327) | Hybrid RL (MC, Q-learning, Sarsa) packing | nhỏ | rotation chỉ góc trực giao (theo Lehuger 2026) | Không |
| Abdou et al. 2025 (J Intell Manuf 37) | Vision-based DRL, rotational placement | không đọc | không đọc được (paywall) | Không đánh giá được |
| Lehuger & Henon-Just 2026 (arXiv 2606.10611, v3 13 Oct 2026) | Unconstrained nesting (không cố định chiều rộng), Polygons Transformer + CORL, PCB-kit ≤ 8 polygon | 4 và 8 polygon | P4: PoT 81.18 vs Sparrow 81.07 vs SVGNest 72.28; P8: PoT 81.79 vs **Sparrow 85.19** vs SVGNest 68.59; Sparrow chạy 1 h trên 364 CPU, PoT 10 h trên 8 GPU | Không: bài khác (bbox tối thiểu), quy mô 4-8 mảnh; nhưng là **bằng chứng độc lập, gần đây, rằng Sparrow là SOTA khi so với learning** |
| Lallier et al. 2024 (J Intell Manuf 35) + dataset Zenodo 7030786 | GNN *dự đoán* hiệu suất nesting (100.000 task từ khách hàng Lectra) | 100.000 task | chỉ ước lượng hiệu suất, không phải solver | Hữu ích để biết phân bố thực tế, **không** cho solver; dữ liệu pickle gz |
| Sato et al. 2022 (IJCIM 35) GPU | raster + GPU cho overlap | – | speed-up đã nói ở 2.6 (số từ snippet) | Raster/GPU không hợp gap 1 mm + M1 (không CUDA) |

Kết luận: **không có công trình learning nào đã chứng minh vượt Sparrow trên strip packing thực với hàng trăm mảnh.** Nên bỏ hướng này trong 120 s/instance.

**Large-scale thật sự.** Tôi không tìm được bài 2020-2026 được xác minh nào nêu rõ SOTA cho *strip packing irregular hàng trăm mảnh polygon thực* ngoài Sparrow. Các snippet tìm kiếm nhắc tới "chia bài toán lớn thành nhiều bài nhỏ" nhưng không xác minh được nguồn cụ thể nên **không đưa vào**.

---

## 4. Apparel / marker making và mức utilisation công khai

- **Dữ liệu học thuật định lượng duy nhất đã xác minh** là ESICUP: TROUSERS/SHIRTS/SWIM (xuất xứ từ TOPOS, Oliveira et al. 2000). Best-known sau Sparrow: **92.62 % (trousers), 90.92 % (shirts), 79.83 % (swim)** (best-ever; kỳ vọng 91.73/89.66/78.26).
- **Các instance này rất khác bài của mình:** ≤ 99 mảnh, orientation 0°/180° (không free rotation), mỗi shape lặp nhiều lần (trousers 17 shapes → 64 mảnh), có bảng đo trên polygon số nguyên, **không có gap**. Swim (21.9 đỉnh trung bình, mảnh cong) khó nhất vì nhiều đỉnh/cong → thấp nhất (78-80 %).
- **Số công khai của thương mại (Gerber AccuMark/AccuNest, Lectra Diamino/Flex Offer):** Tôi **không tìm được số utilisation công khai đáng tin cho trousers markers**. Xác minh được: (i) ElShishtawy, Sinha, Bennell 2021 (review, peer-reviewed): lãng phí vải ở khâu cắt ước lượng "almost 15 %" tổng lượng vải trong sản xuất (trích WRAP 2019); (ii) trang marketing của Lectra: "fabric waste in cutting rooms typically ranges between 10 % and 20 %" (vendor, không có số marker efficiency cho trousers). Có một blog (ifactoryapp.com) khẳng định trousers: tay 76-82 %, CAD nesting 81-85 %, AI nesting 89-93 %; đây là **nguồn không kiểm chứng được và là blog thương mại → không dùng làm bằng chứng**, chỉ để biết thang gần đúng. Dải 83-90 % trong thực tế marker nên coi là *thông tin truyền miệng, UNVERIFIED*.
- **Hàm ý hiệu chuẩn:** thương mại thường *có ràng buộc* (grainline, độ lệch góc ±, notch, kích cỡ trộn), nên utilisation công bố thấp hơn benchmark thuần hình học. Bài thi của mình là hình học thuần (free rotation, không mirror), nên *chặn trên thực tế gần với số ESICUP* hơn là số marker công nghiệp.

### Ước lượng n (số kit) từ utilisation, đây là tính toán của mình, KHÔNG phải số đo

Với $W\ell=1500\times6000=9\times10^{6}$ mm² và diện tích kit $A$ (từ `02_dataset_analysis.md`: set area min 201 518, **median 420 050**, max 1 350 210 mm²; bound diện tích median 21):

$$n_{\max}\approx\left\lfloor \frac{\rho\cdot 9\times10^{6}}{A_{\text{off}}}\right\rfloor,\quad A_{\text{off}}\approx A+0.5\,P_{\text{kit}}+\dots$$

Gap 1 mm làm *diện tích hiệu dụng* mỗi mảnh tăng khoảng $0.5P$ ($P$ chu vi). Với mảnh trung vị 7 925 mm² (ví dụ hình tròn tương đương: $P\approx315$ mm, $0.5P\approx158$ mm²) mất khoảng 2 %, mảnh không lồi/nhỏ hơn mất 3 % hoặc hơn (ước lượng tay, chưa tính trên dữ liệu thật).

| ρ trên diện tích gốc (đã trừ ảnh hưởng gap) | n (A=201 518) | n (A=420 050, median) | n (A=1 350 210) |
|---|---|---|---|
| 100 % (bound) | 44 | 21 | 6 |
| 92 % | 41 | 19 | 6 |
| 90 % | 40 | 19 | 5 |
| 88 % | 39 | 18 | 5 |
| 85 % | 37 | 18 | 5 |
| 80 % | 35 | 17 | 5 |

(Tính: $\lfloor\rho\cdot9\times10^6/A\rfloor$ với $A$ là diện tích gốc; nên đọc cột này là *ρ đã tính theo diện tích gốc, tức đã gồm ảnh hưởng gap*.) Với ρ thực tế 85-90 % cho 480 mảnh, kỳ vọng **n khoảng 2-3 kit dưới bound diện tích** ở trung vị (18-19 so với 21); mỗi 1 điểm % ρ ≈ 0.2 kit ở trung vị, ≈ 0.4 kit ở set nhỏ. **UNVERIFIED**: không có số đo cho 480 mảnh/120 s; cần benchmark ngoài (mục 7).

---

## 5. Phân tích: vì sao Sparrow thắng và điều gì dịch được sang bài mình

| Thành phần | Tác dụng | Tương thích bài mình |
|---|---|---|
| Collision detection chính xác bằng hình học (không NFP/raster) | Free rotation không tốn bộ nhớ; không sai số raster; có simplification an toàn | Rất tốt: 96-256 đỉnh, gap 1 mm, 0 vi phạm. Phù hợp luật "1 vi phạm = 0 điểm" |
| Overlap proxy bằng pole | O(poles²) thay vì giao polygon; không phụ thuộc số đỉnh | Tốt; 8-16 pole/shape, ≤16 shape khác nhau → cache được |
| GLS trọng số cặp + `move_items_multi` | Thoát local optimum, đẩy "va chạm" sang cặp khác | Tốt; cần kiểm khi 480 mảnh (số cặp lân cận nhỏ, ổn) |
| Sampling liên tục + coordinate descent | Duyệt vị trí/góc tuỳ ý | Free rotation tự nhiên; chi phí/mẫu thấp |
| Co strip 0.1 % rồi 0.05 → 0.001 % | Số bước nhiều ở strip dài | Với 120 s phải rút ngắn: warm start gần đáp án (xem mục 8) |
| Không hiểu cấu trúc lặp | Mất lợi thế ở instance đồng nhất | **Điểm yếu trúng bài mình** |

---

## 6. Phê bình các số liệu và khả năng so sánh

- Mọi số ESICUP ở trên là **mật độ trên diện tích gốc, không có gap, rotation 0/180** (trừ nếu Sparrow chạy biến thể khác); không so thẳng với bài mình.
- Các bảng của Egeblad/Umetani/Imamichi dùng CPU Pentium 4/Xeon 2.8 GHz, thời gian 600-1200 s; khó so với M1 Pro ngày nay. Sparrow dùng 7950X + 3 thread + 20 phút. Chưa có bảng 120 s.
- Số "best-ever" của Sparrow *không nhất thiết thuộc* tập 100 run của E(ρ) (paper ghi rõ). Kỳ vọng thực tế dùng E(ρ).
- Số của Elkeran, Wang, Leung, Sato lấy từ bảng của Gardeyn (paper ghi "Values taken from their respective publications"), nên tôi không kiểm lại được số gốc cho từng bài (paywall).
- Thiếu hoàn toàn dữ liệu cho: rotation liên tục trên garment lớn, gap tối thiểu, 500+ mảnh.

---

## 7. Open-source chạy được: benchmark tham chiếu ngoài

| # | Repo | Ngôn ngữ / Licence | Build | Input | Min spacing | Free rotation | Ghi chú cho benchmark |
|---|---|---|---|---|---|---|---|
| 1 | **github.com/JeroenGar/sparrow** | Rust ≥ 1.90, **MIT** | `cargo run --release -- -i in.json -t 120`; nhanh hơn với nightly + `RUSTFLAGS='-C target-cpu=native'` + `--features=simd,only_final_svg`; có `--workers N` | JSON jagua-rs; mỗi item cần `orientation.rotation` = `discrete`/`stepped`/`continuous` | **Có** (`min_item_separation` trên instance) | **Có** (`continuous`) | **Tham chiếu chính.** Mặc định 600 s, 80 % explore/20 % compress, `-t` đặt giới hạn, `-s` seed, `-x` early termination, Ctrl+C chuyển pha. Máy dev **chưa có cargo/rustc** (đã kiểm `which cargo` → không có) nên cần cài rustup. Một bản web (sparrowstudio.app) chạy cục bộ nhận SVG/DXF, theo README |
| 2 | github.com/JeroenGar/jagua-rs | Rust, **MPL-2.0** | cargo | JSON | Có | Có | Dùng làm *thư viện* collision checker/verifier độc lập; simplification an toàn |
| 3 | github.com/fontanf/packingsolver | C++ (CMake) + Python ≥ 3.12, **MIT** (README) | cmake | CSV/JSON, `packingsolver_irregular` CLI | Có (item-item, item-bin, item-defect) | Có (rời rạc và liên tục theo README) | Có mục tiêu *open dimension*. Trong paper Sparrow, PS đạt TROUSERS 89.30, SHIRTS 85.99, SWIM 71.44 (chạy 1 lần, cùng điều kiện 20 phút) → yếu hơn nhiều, "cannot consistently compete" (Gardeyn). Chỉ là baseline thứ hai |
| 4 | github.com/Jack000/SVGnest | JavaScript, **MIT** | trình duyệt (không CLI) | SVG | Có (spacing) | Rotation rời rạc (số bước đặt được) | NFP+GA; trong Lehuger 2026 chỉ đạt 72.28 % (P4), 68.59 % (P8) so với Sparrow 81.07/85.19. Chỉ cho sanity check |
| 5 | github.com/tamasmeszaros/libnest2d | C++11, **LGPL-3.0** | CMake + Clipper, NLopt, Boost | Geometry tuỳ chọn | Có (tham số) | Có | README: hoạt động tốt nhất với *polygon lồi*; không hợp polygon lõm. Không khuyến nghị |
| 6 | github.com/TimHsue/GFPack-pp | Python (learning) | cần GPU | – | – | Có (theo abstract) | Licence **UNVERIFIED**, research code; không dùng làm baseline production |
| – | Deepnest | JS/Electron + C++ | – | SVG/DXF | – | – | Licence và CLI **UNVERIFIED** (không có thông tin đủ tin cậy) |

**Dataset để hiệu chuẩn:** ESICUP datasets (CC0-1.0, github.com/ESICUP/datasets), OR-Datasets (JSON + DXF cho TROUSERS/SHIRTS/SWIM), và `data/input/` của sparrow (có `swim.json` và GARDEYN0-9 biến thể continuous rotation theo paper).

**Quy trình benchmark gợi ý (chưa chạy):**

```
for each instance S (kit) with n_candidate in {n_UB-3 .. n_UB}:
    build jagua-rs JSON: items = kit pieces, demand = n_candidate (hoặc nhân bản),
                         orientation.rotation = continuous,
                         min_item_separation = 1.0,  strip fixed side = 1500
    cargo run --release -- -i S_n.json -t 120 -s <seed>
    verify with independent exact checker (shapely): pairwise distance >= 1.0 mm - 1e-6, inside [0,1500]x[0,L]
    record L(n); coverage = max n with L(n) <= 6000
```

Các tên trường JSON (`strip_height`, `demand`...) cần lấy từ file mẫu trong repo (**UNVERIFIED**; chưa tải repo). Container: cần xác nhận `min_item_separation` có áp dụng cả vào biên container không; luật bài thi cho phép chạm biên (0 mm), nên nếu áp dụng thì mất ~1 mm chiều rộng (~0.07 %).

---

## 8. Áp dụng cụ thể cho bài (≈500 mảnh, 120 s, free rotation, gap 1 mm, kit lặp)

**Top 5 phương pháp (xếp theo giá trị cho bài của mình):**

1. **Sparrow/jagua-rs** (Gardeyn 2025). Chỉ giải pháp SOTA có thể chạy hôm nay với continuous rotation + separation + 480 mảnh; collision exact + simplification an toàn phù hợp luật 0 vi phạm. Dùng làm (a) baseline ngoài; (b) nguồn ý tưởng cho solver của mình (pole proxy, GLS, sampling + coordinate descent).
2. **Khung "co strip + OMP + GLS" (Egeblad 2007, Umetani 2009).** Là bộ xương của mọi thuật toán top; r_dec nhỏ + khôi phục khi thất bại.
3. **Clustering/pairing của Elkeran 2013** (ý tưởng, chưa đọc chi tiết). Mở rộng thành *kit-aware clustering*: ghép các mảnh vào "super-piece" (cặp ống quần, thân trước+sau...) và/hoặc tile theo cả kit.
4. **ILS + NLP separation (Imamichi 2009, Leung 2012).** Pha polish gradient-based đồng thời; cần hàm overlap khả vi với góc xoay.
5. **Phi-function/quasi-phi (Stoyan, Romanova, Chernov, Pankratov).** Exact mô hình hoá free rotation; chỉ dùng cho tinh chỉnh cục bộ nhóm nhỏ, không scale cho 480 mảnh trong 120 s.

**Điều chỉnh đề xuất (ý kiến của mình, chưa kiểm chứng bằng thực nghiệm):**
- *Warm start theo kit.* Dùng Sparrow/solver cho **1 kit** (9-40 mảnh) hoặc 2-3 kit để tìm "tile" compact, sau đó tái sử dụng tile theo lưới trên strip 1500 mm (n/tile hàng, tile liên tiếp), rồi để GLS tinh chỉnh vùng biên. Lý do: Sparrow tự nhận không lặp pattern; instance ≤16 shape, ≥3 bản mỗi shape.
- *Giảm cạnh bằng simplification an toàn (inflate)* cho polyline 96-256 đỉnh, rồi *kiểm lại bằng hình học gốc* trước khi nộp.
- *Offset 0.5 mm* vs `min_item_separation=1`: hai cách tương đương về mặt hình học nhưng khác nhau về kiểm tra; offset (buffer) trước, rồi coi khoảng cách 0 là hợp lệ, cho phép dùng collision test thuần.
- *Ngân sách 120 s:* phần exploration (80 %) khó co strip từng 0.1 % từ BLF cho 480 mảnh; nên khởi tạo từ chiều dài dự đoán (từ ρ ≈ 85-88 %) và tập trung vào tìm feasible cho $n$ rồi $n+1$.
- *Parallelism:* M1 Pro 8 core; Sparrow mặc định 3 worker. Tăng worker/chạy nhiều seed song song để chọn $n$ — chưa đo hiệu quả.
- *Bảo đảm an toàn nộp bài:* luôn có bước checker độc lập; jagua-rs thiên về bảo thủ (báo va chạm khi sát nhau), đúng hướng cho luật 0 vi phạm.

---

## 9. Khoảng trống nghiên cứu liên quan trực tiếp

- **Pattern-repetition** (Gardeyn et al. 2025, mục 12): chưa có phương pháp công bố nào khai thác tính lặp trong strip packing irregular. Cho kit lặp n lần, một tile-based/lattice-based construction + GLS hiệu chỉnh có triển vọng lớn nhất.
- **Dữ liệu trực tiếp:** instance GARDEYN0-3 (Lectra, continuous) là tập gần nhất với bài thi; nên đo Sparrow trên đó trước để hiệu chuẩn ρ cho free rotation và fashion.

---

## 10. Những gì KHÔNG xác minh được (minh bạch)

- Số utilisation công khai của Gerber AccuMark/AccuNest hoặc Lectra Diamino cho trousers: **không tìm thấy** nguồn đáng tin; chỉ có blog/marketing (đã gắn nhãn).
- Nội dung chi tiết (full text) của Elkeran 2013, Leung 2012, Wang 2017, Sato 2010/2012/2019/2022/2023, Stoyan 1996, Chernov 2010/2012, Abdou 2025, Xue 2023: **chưa đọc** (paywall/403); chỉ xác nhận metadata và dùng số liệu của họ qua Gardeyn 2025.
- Bài journal Egeblad 2007: không đọc; phần mô tả thuật toán lấy từ báo cáo kỹ thuật DIKU 2003 (tiền thân). Số kết quả lấy qua Umetani 2009.
- Dạng bình phương của overlap trong Imamichi 2009 cho strip packing: chưa xác nhận.
- Hiệu năng Sparrow ở 120 s, trên M1 Pro, với 480 mảnh, free rotation, gap 1 mm: **chưa đo**, không có nguồn.
- Tên trường JSON chính xác của sparrow/jagua-rs cho strip packing, và việc `min_item_separation` có áp dụng vào biên container: chưa kiểm.
- Licence của Deepnest và GFPack++: chưa xác minh.
- Trạng thái xuất bản journal của paper Sparrow: chưa xác minh (arXiv preprint).
- Mọi bảng "ước lượng n" ở mục 4 là tính toán của mình dựa trên diện tích, không phải kết quả solver.
