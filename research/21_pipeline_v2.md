# 21 — Pipeline v2: trần chất lượng thật sự là bao nhiêu, và nên khám phá gì song song với KAS (2026-12-16)

Tài liệu NỘI BỘ. Trả lời câu hỏi của PO: *"Từ mọi thí nghiệm đã có, có thể thiết kế một pipeline MỚI với trần ~0.90–0.95 n/UB, chạy song song trong khi vẫn cải thiện KAS không?"*
Nhãn: **[M]** số đo/tính trực tiếp (nguồn kèm theo) · **[E]** kết quả thí nghiệm đã có trong repo · **[L]** số từ tài liệu đã công bố (có link) · **[H]** giả thuyết/ước lượng, không phải số đo.
Tài liệu này **không chạy solver**. Ba phép tính mới trong tài liệu (mục 1.1, 1.3, 1.4) là thống kê một luồng, vài giây, chạy với `nice -n 19`, đọc `results/bench/dev200/analysis/per_set.json` và `external/sparrow/data/input/{trousers,shirts,swim}.json`; được ghi là "[M-tính lại]".

## 0. Kết luận ngắn

1. **0.95 không khả thi**: không đạt trong 120 s, không đạt trong 20 phút, và theo mọi bằng chứng chúng tôi có thì không bao giờ đạt với dữ liệu này. Muốn 0.95 thì mật độ dải phải ρ ≈ 0.93–0.95. Khi đó vải trống còn ≈ 4–5 điểm, tức gần bằng phần "không tránh được" mà ta ước lượng (kerf, mép, sliver ≈ 4.7 điểm [E: research/10 §2]). Nếu quy về điều kiện không có khe, mức này tương đương 0.945–0.965, cao hơn kỷ lục best-ever trên TROUSERS (92.62 %, 64 mảnh, không khe [L]). Trong khi đó mảnh quần của ta lõm hơn rõ rệt: tỉ lệ piece/hull là 0.885 so với 0.943 của TROUSERS [M-tính lại].
2. **0.90 gần như không khả thi trong 120 s và 20 phút. Về lâu dài thì chỉ "có thể" nếu mảnh quần ăn khớp vào nhau giống SWIM**, mà dữ liệu của ta chưa cho thấy điều đó. Muốn 0.90 thì cần ρ ≈ 0.88–0.90, tức tăng 5–7 điểm ρ so với hiện tại (0.828). Tổng diện tích hull/dải phải ≥ 1.0, nghĩa là các mảnh láng giềng phải lấp được khoảng 50–65 % phần lõm của nhau, trong khi hiện tại chỉ lấp được khoảng 18 %. Theo quy luật compute hiện tại (+0.3–0.5 điểm n/UB mỗi lần gấp đôi), cần thêm 11–19 lần gấp đôi compute.
3. **Trần hiện thực [H]**: n/UB ≈ 0.85–0.86 ở 120 s và 0.86–0.875 ở 20 phút với một block compressor v2 tốt hơn. Trần "kiểu SOTA" (đạt được mật độ hull như sparrow 20 phút trên ESICUP, quy về độ lõm của ta) ≈ **0.87–0.89**.
4. **Pipeline v2 nên là block compressor thay thế (drop-in)**, giữ nguyên DP/safety/validator, vì mọi mất mát còn lại đều nằm trong block (12 điểm). Ưu tiên theo thứ tự: (V2-1) **throughput**, (V2-2) **hierarchical block k=4/8 khởi tạo ấm**, (V2-3) **concavity-aware sampling** (đặt mảnh nhỏ vào phần lõm của mảnh lớn). Mỗi hướng có kill test 1–2 luồng, đo bằng width/kit ở cùng compute. Trước hết nên chạy **K0** (hiệu chuẩn KAS-block trên TROUSERS, khoảng 15 phút CPU) để biết block của ta còn cách SOTA bao xa.

## 1. Phân tích trần trung thực

### 1.1 Cần mật độ bao nhiêu cho n/UB = 0.90 / 0.95 [M-tính lại + H]

Ký hiệu: c = L·W/A_kit, UB = ⌊c⌋, ρ = mật độ trên dải đã dùng (n·A/(xmax·1500)).
Số liệu dev-200 [M-tính lại, per_set.json]: c trung bình 22.95 (p10/p50/p90 = 11.7/21.3/37.0). Phân bố UB: 14 set < 10, 73 set 10–19, 65 set 20–29, 48 set 30–45. Trung bình UB·A/(L·W) = 0.9724, tức c/UB ≈ 1.028. Hiện tại (KAS new, 100 s): ρ = 0.827, n/UB = 0.8438.

Có hai mô hình để quy đổi mục tiêu n/UB sang mật độ cần đạt. Chúng cho hai cận:

| Mục tiêu (TB n/UB) | (a) Hệ số thực nghiệm n/UB ≈ 1.02–1.025·ρ (dev-200 hiện tại; DP elasticity research/10 §3: δ = 4 % ⇒ 0.885 tại ρ ≈ 0.863) | (b) Mô hình "capacity đồng đều" n = ⌊ρ·c⌋ trên 200 set | ρ cần (dải, có khe 1 mm) | Tương đương không khe (× 1.016, kerf/diện tích mảnh = 1.35/85.0 [E: research/10 §2]) |
|---|---|---|---|---|
| 0.86 | 0.84 | 0.860 | 0.84–0.86 | 0.85–0.87 |
| 0.88 | 0.86 | 0.882 | 0.86–0.88 | 0.87–0.90 |
| **0.90** | 0.88 | 0.901 | **0.88–0.90** | **0.89–0.915** |
| **0.95** | 0.93 | 0.949 | **0.93–0.95** | **0.945–0.965** |

Giải thích (b): giả sử có thể xếp ở mật độ ρ trên toàn tấm và bỏ qua đuôi, thì TB ⌊ρc⌋/UB = 0.8988 khi ρ = 0.90 và 0.9514 khi ρ = 0.95. Phần lẻ bị làm tròn xuống gần như bù đúng bằng hệ số c/UB.
**Lượng tử hóa n**: nếu bắt *mọi* set đều đạt ⌈0.90·UB⌉ thì TB n/UB thực tế sẽ là 0.925; với 0.95 thì là 0.978, và các set có UB = 7–9 phải đạt n = UB. Vì vậy "TB 0.95" bắt buộc nhiều set nhỏ phải đạt n/UB = 1.0. Riêng điều này đã loại 0.95.

### 1.2 Mức đó nghĩa là gì về vải trống [E + H]

Ngân sách hiện tại (30 set, research/10 §2): 85.0 (n/UB) + kerf 1.35 + free 16.2 + đuôi 0.8 − làm tròn 3.4 = 100. Phần free gồm: nội block 12.0 (lõm chưa lấp 6.4 + khe giữa các hull 5.6), seam 1.6 (phần vượt), mép trên/dưới 0.9 (phần vượt), sliver dưới 8 mm 2.4. Floor ước lượng là 4.7 điểm *tính cả* kerf.

* ρ = 0.89 ⇒ free ≈ 1 − 0.89 − 0.014 ≈ **9.6 điểm** (hiện tại 16.2). Phải gỡ được khoảng 6.6 trong 12–13 điểm có thể giải quyết, tức khoảng 50 % lượng trống trong block.
* ρ = 0.94 ⇒ free ≈ **4.5 điểm**, thấp hơn floor 4.7 (sliver + mép đã là 3.3). Phải xóa toàn bộ pool có thể giải quyết. **Không khả thi về vật lý** [H].

### 1.3 Ràng buộc từ độ lõm (concavity) [M-tính lại + E]

piece/hull trung bình của dev-200 là 0.885 (p10/p50/p90 = 0.852/0.891/0.909). Hiện tại tổng hull/dải = 0.938, phần các hull chồng lên nhau chỉ 2.0 điểm, tức láng giềng lấp khoảng 18 % của 10.9 điểm lõm [E: research/10 §2(d)].

* ρ = 0.89 ⇒ tổng hull/dải = 0.89/0.885 ≈ 1.006. Ngay cả khi hợp các hull phủ được 0.93–0.95 dải (hiện tại 0.918), các hull vẫn phải chồng 5.5–7.5 điểm. Tức láng giềng phải lấp **khoảng 50–65 %** phần lõm, gấp 3 lần mức hiện tại.
* ρ = 0.94 ⇒ tổng hull/dải ≈ 1.06, cần lấp khoảng 75 % phần lõm.
* Quan hệ giữa các set [E: research/10]: ρ = 0.903 − 0.638·(1 − piece/hull), r = −0.61. Ngay cả set ít lõm nhất cũng chỉ đạt ρ khoảng 0.86 với pipeline hiện tại.

### 1.4 So sánh với kết quả đã công bố trên ESICUP garment [L + M-tính lại]

Sparrow (Gardeyn, Vanden Berghe, Wauters 2025, arXiv 2509.13329, Table 2; https://arxiv.org/abs/2509.13329; đã đọc lại bản html v3): Ryzen 9 7950X, 3 thread, 20 phút, 100 run. E(ρ) TROUSERS **91.73 ± 0.05** (best 92.62), SHIRTS 89.66 ± 0.06 (90.92), SWIM 78.26 ± 0.09 (79.83). Bài báo viết: "Beyond 20 minutes, the expected solution quality continues to improve, albeit at a diminishing rate" và nêu hạn chế là sparrow "lacks a mechanism to repeat [compact patterns]" trên instance đồng nhất. Các thuật toán trước Sparrow (cùng Table 2, qua 04b): ROMA 90.48, GCS (Elkeran, *có pairwise clustering*) 89.02, FLD 89.17, ELS 88.29 trên TROUSERS.

Đặc trưng hình học [M-tính lại từ `external/sparrow/data/input/*.json`, shapely, một luồng]:

| Instance | #mảnh | piece/hull | Sparrow E(ρ) 20 phút | "Mật độ hull" = ρ / (piece/hull) |
|---|---|---|---|---|
| TROUSERS | 64 (17 type), xoay 0/180 | 0.943 | 91.73 | 0.973 |
| SHIRTS | 99 (8 type) | 0.929 | 89.66 | 0.965 |
| SWIM | 48 (10 type) | 0.755 | 78.26 | 1.037 |
| **Ta (dev-200)** | 25/kit (11–40), khoảng 530/tấm; block k=1..4 có 25–100 mảnh | **0.885** | KAS 100 s: ρ 0.827 (≈ 0.840 nếu quy về không khe) | 0.95 (không khe) |
| Ta, sparrow cả tấm 1200 s (8 set) [E: S1] | khoảng 500 | khoảng 0.885 | 0.848 (strip density của sparrow) | khoảng 0.96 [H] |

Đọc [H]:
* **Block của KAS có quy mô ESICUP** (25–100 mảnh), nên so sánh với các số này là hợp lý theo quy mô. Khác biệt nằm ở thời gian (80 s × 2 worker so với 20 phút × 3 thread, khoảng 4 lần gấp đôi), khe 1 mm, xoay tự do và độ lõm.
* Nội suy tuyến tính mật độ hull theo piece/hull giữa TROUSERS và SWIM, tại 0.885 ⇒ khoảng 0.99 ⇒ ρ không khe khoảng 0.88 ⇒ ρ có khe khoảng 0.865 ⇒ **n/UB ≈ 0.88**. Đây là trần "ngang SOTA 20 phút trên mỗi block" cho dữ liệu của ta, chỉ là ước lượng thô (3 điểm dữ liệu, xoay khác, kích thước mảnh tương đối khác: min-side lớn nhất/H là 0.28 ở TROUSERS so với 0.13 ở ta). Muốn 0.90 cần mật độ hull khoảng 1.01–1.03, tức pant pieces phải ăn khớp vào nhau gần như SWIM. Chưa có dữ liệu nào của ta cho thấy điều đó.
* Instance công bố thật đã có 0.90 là TROUSERS: 64 mảnh, ít lõm, không khe, 20 phút. Đòi 0.90 trên dữ liệu của ta là đòi **vượt** SOTA ở điều kiện khó hơn (lõm hơn, có khe, gấp 10 lần số mảnh, 1/10 thời gian).

### 1.5 Theo thời gian [E]

* KAS: khoảng +0.3–0.5 điểm n/UB mỗi lần gấp đôi compute, và giảm dần (mini_30 10→30→60→100 s: +0.46/+0.56/+0.27 mỗi lần gấp đôi [E: 20 §2]); width block −0.46 % mỗi lần gấp đôi [E: H3e].
* Sparrow cả tấm: +1.1 điểm ρ mỗi lần gấp đôi trong khoảng 120→1200 s, giảm dần; 1200 s cho n/UB 0.842 (validated) / 0.849 (implied) [E: S1 §5].

| Ngân sách | n/UB ước lượng với KAS hiện tại | Với v2 tốt nhất có lý [H] | 0.90? |
|---|---|---|---|
| 120 s | 0.842–0.851 (đã đo eval/mini) | 0.85–0.86 | Không (thiếu 11–19 lần gấp đôi) |
| 20 phút (khoảng 3.6 lần gấp đôi) | 0.855–0.862 [H, ngoại suy; WP1 sẽ đo t300/t600] | 0.86–0.875 | Không |
| "Không giới hạn" | ≤ 0.87 [H: 20 §2] | 0.87–0.89 (trần kiểu SOTA, 1.4) | Chỉ khi có cơ chế ăn khớp kiểu SWIM; 0.95: không |

**Trả lời thẳng cho PO**: 0.95 không thể đạt. 0.90 không phải mục tiêu có thể cam kết cho bất kỳ pipeline nào chúng tôi biết, trong 120 s hay 20 phút. Mục tiêu v2 có cơ sở là **0.86–0.88**.

## 2. Ứng viên v2: tấn công pool lớn nhất (mật độ trong block, 12 điểm)

Điểm cắm chung: `kas_blocks::run::run_block(inst, &BlockSpec, stop, deadline, on_improve) -> BlockResult` (`kas/crates/kas-blocks/src/run.rs:141`). Mọi ứng viên v2 là một **block compressor** khác hoặc nhanh hơn, nhận vào (k, seed, warm, budget, target) và trả về `BlockLayout`. Scheduler (`sched.rs`), DP compose, rot180, phase B, safety (clamp + jitter) và validator f64 giữ nguyên. Vì vậy v2 an toàn về tính hợp lệ: block nào không qua validator thì không được commit.
**Thước đo chung cho mọi kill test**: width/kit ở **cùng compute**, ghép cặp theo (set, k, seed), dùng harness `blk batch` sẵn có [E: exp_S_race, E1]. Quy đổi: −1 % width ≈ +0.87–1.0 điểm n/UB nếu mọi block cùng hẹp đi [E: research/10 §3, 20 §0]. Nhiễu seed: cv khoảng 0.7 %/run, nên cần ≥ 24 cặp để thấy được 0.3 %.
**Lịch chạy**: benchmark 12 h đang chạy, nên mọi kill test **chạy sau khi nó xong**. Nếu buộc phải chạy song song thì giới hạn 1 job × 2 worker và chạy cả hai nhánh xen kẽ trong cùng điều kiện tải (paired). Dù vậy, chạy sau vẫn là lựa chọn đúng.

### K0 — Hiệu chuẩn trước (không phải ứng viên, nhưng quyết định trần)
* **Câu hỏi**: block compressor của KAS (fork sparrow, 80 s, 2 worker) đạt bao nhiêu trên TROUSERS (0/180, không khe) so với 91.73 @ 20 phút?
* **Cách làm**: `external/sparrow/data/input/trousers.json`, 3 seed × {80 s, 300 s} × 2 worker; thêm một biến thể có `min_item_separation` quy đổi tương đương 1 mm/1500 mm theo H = 79 nếu tham số có trong format. **CPU ≈ 3·(80+300)·2 ≈ 38 CPU-phút** (≈ 19 phút wall ở 2 luồng).
* **Đọc kết quả**: nếu đạt ≥ 90–91 ở 300 s thì engine của ta đã gần SOTA, phần còn thiếu là do độ lõm/khe của dữ liệu, và mọi v2 "cùng họ GLS" chỉ thêm được ≤ 1–2 điểm ⇒ chốt mục tiêu 0.86–0.87. Nếu chỉ đạt ≤ 88 thì vẫn còn chỗ trong engine/cấu hình (V2-1/V2-3 có giá trị hơn).

### V2-1 — Throughput: cùng tìm kiếm, nhiều evaluation hơn
* **Cơ chế**: (i) build SIMD (S1 đo +35 % evals/s; fork kas đang build bằng stable, không có SIMD) [E]; (ii) profile `run_block` 30 s, 1 thread (`samply`/`cargo flamegraph`) để tìm hotspot trong CDE/separator; (iii) tune bộ surrogate: `n_pole_limits` [(64,0.0),(16,0.8),(8,0.9)], `poly_simpl_tolerance` 0.001, `narrow_concavity_cutoff_ratio` (0.01,0.01) (`kas/crates/sparrow/src/config.rs`); (iv) *coarse-to-fine*: explore với polygon đã simplify thô hơn (nhanh hơn, hơi phồng), compress với polygon chính xác; (v) bỏ overhead khởi tạo hoặc copy giữa các stage.
* **Bucket**: nội block 12 điểm, thông qua quy luật log.
* **Bằng chứng**: −0.46 % width mỗi lần gấp đôi [E: H3e]; SIMD +35 % ≈ 0.43 lần gấp đôi ≈ +0.2 điểm [E: S1 → H]; sparrow báo 2.4 M sample/s trên SWIM với 3 thread [L], ta đo 0.75 M evals/s với 2 worker trên máy có tải (đơn vị đếm có thể khác, nên không so trực tiếp) [E: S1].
* **Chống**: quy luật log nên ×2 throughput chỉ cho ≈ +0.4 điểm. Simplify thô làm phồng mảnh, tức mất đúng mật độ đang muốn lấy.
* **Gain [H]**: +0.2–0.6 điểm n/UB (ở 1.35–2.5× evals/s). **Effort**: S–M (SIMD: toolchain nightly, rủi ro ở máy chấm; tune: chỉ là cờ).
* **Kill test K-A** (1 job × 2 worker): (a) profile 1 thread 30 s (≈ 1 CPU-phút). (b) `blk batch` 6 set × k{1,2} × 4 seed × T80 cho mỗi biến thể (≈ 64 phút wall, 2 luồng). **Go** nếu evals/s ≥ 1.3× và median width ratio ≤ 0.997 (paired). **Kill** nếu evals/s < 1.15× hoặc width không giảm.

### V2-2 — Block lớn khởi tạo phân cấp (hierarchical k=4/8)
* **Cơ chế**: k=2 → (k2 ⊕ k2·rot180, đặt ở pair offset) → warm compress thành k=4 → tương tự lên k=8. Một block k lớn có ít tường trên mỗi kit, và *bắt đầu từ trạng thái đã tốt* thay vì LBF. Đây là chỗ fresh k=3/4 thất bại: không gian tìm kiếm lớn hơn nên ở T80 không hẹp hơn k2 [E: Q4a].
* **Bucket**: seam 1.6 điểm (số tường/kit giảm một nửa mỗi cấp) cộng một phần nội block (warm compress trên cấu hình lớn).
* **Bằng chứng ủng hộ**: k2 hẹp hơn k1 2–3 % vì chỉ có nửa số tường [E: research/10, H3e]; hier-k2 (k1 + rot180 + warm 40 s) hẹp hơn fresh k2 0.36 % (18/30) [E: Q4b, trong nhiễu nhưng cùng hướng]; k3/k4 đem lại hạt đuôi +0.004–0.007 [E: Q4].
* **Chống**: block đã "jammed": warm/target chỉ co 0.01–0.08 % trong 30 s [E: H3f], P1 cho P/w ≈ 1.002 [E]. Ghép hai block rồi compress có thể chỉ giữ nguyên tường giữa (đúng chế độ thất bại của H3d/P1).
* **Gain [H]**: +0.2–0.8 điểm. **Effort**: M (chủ yếu sched/job list; `BlockSpec.warm` đã có).
* **Kill test K-D** (2 luồng): 12 set × 2 seed, so hier-k4 (k2 T40 lấy sẵn + ghép + warm 40 s = cùng 80 s) với fresh k2 T80 về width/kit (≈ 24 × 80 s × 2 nhánh ≈ 64 phút wall). **Go** nếu median ≤ −0.5 %. **Kill** nếu ≥ 0. Tiêu chí thứ hai: DP offline n trên mini_30 ≥ +2 bộ khi thêm hier-k4 vào thư viện.

### V2-3 — Toán tử nén tốt hơn trong block: concavity-aware sampling (+ chia explore:compress)
* **Cơ chế**: separator của sparrow lấy mẫu vị trí theo `n_container_samples` 50 + `n_focussed_samples` 25 + coordinate descent (`config.rs`). Thêm một nhóm **mẫu "túi lõm"**: vị trí bên trong (hull − piece) của các mảnh lớn lân cận, ưu tiên cho mảnh nhỏ và vừa. Có thể làm *weighted overlap*: GLS đã tăng trọng số cho các cặp va chạm lâu, chỉ thêm prior cho phép chồng hull. Kết hợp với `--explore-frac 0.3` (WP3).
* **Bucket**: đánh thẳng vào **lõm chưa lấp 6.4 điểm** (pool lớn nhất có tên cụ thể).
* **Bằng chứng ủng hộ**: hiện tại chỉ lấp 18 % phần lõm [E]; SWIM cho thấy GLS *có thể* làm hull chồng nhiều (mật độ hull 1.037) [L + M-tính lại]; S1/S4: giai đoạn compress muộn cho +2.0 điểm, nhiều hơn explore +1.5 [E].
* **Chống**: hole-filling kiểu constructive thất bại (GHFI 0/30, R1) [E]. Cặp mảnh trượt thẳng không giảm lõm [E: R2]. Mảnh lớn quyết định mật độ, mảnh dưới 3 % kit chỉ chiếm 11.7 % diện tích [E: research/10]. Có thể sampler mặc định đã tìm thấy các vị trí đó và giới hạn thật nằm ở *thứ tự/tổ hợp*, không phải ở vị trí mẫu.
* **Gain [H]**: 0 đến +1.0 điểm (độ bất định lớn nhất trong ba ứng viên). **Effort**: M–L (patch Rust trong `sample/search.rs` của fork, sau cờ).
* **Kill test K-B**: cùng harness K-A, 6 set (chọn 3 set có concavity cao nhất) × k{1,2} × 4 seed × T80 (≈ 64 phút wall/biến thể, 2 luồng); thêm chỉ số hull-overlap của layout (script loss_anatomy có sẵn, chạy offline). **Go** nếu width ≤ −0.4 % và hull-overlap tăng. **Kill** nếu |Δwidth| < 0.2 %.

### V2-4 — Meta-pieces / clustering (Elkeran-style): **giữ trạng thái bác bỏ**, chỉ còn một biến thể
* **Kết luận cũ có vững không?** Vững đối với *dạng rẻ*, nhờ hai bằng chứng độc lập: (i) probe trượt thẳng với 24 góc × 48 hướng: cặp không làm giảm tỉ lệ hull (0.886 → 0.879 với self-pair; cross 0.846 so với 0.877) [E: research/10 R2]; (ii) clustering trong engine NFP-constructive làm *giảm* n/UB −0.009 (mild) / −0.026 (forced) [E: exp_B §2.2]. Thêm bằng chứng từ tài liệu: GCS của Elkeran (có pairwise clustering) đạt TROUSERS 89.02, thấp hơn sparrow (không clustering) 91.73 [L]. Clustering không phải yếu tố tạo ra SOTA.
* **Chưa bị bác**: cặp *ăn khớp sâu* tìm bằng chính GLS (không phải slide thẳng), hoặc **khai thác pose tương đối lặp lại trong các block tốt** (sparrow đã tạo 2.0 điểm hull-overlap) để làm warm start. Biến thể này gần với V2-2 (khởi tạo ấm), nên **gộp vào V2-2** thay vì làm meta-piece cứng (meta-piece cứng làm mất tự do và rotation, đúng nguyên nhân (iii)–(iv) trong exp_B).
* **Gain [H]**: 0–0.3. **Không đề xuất** làm riêng.

### V2-5 — Học máy (ML/RL guidance): **không đề xuất**
* Bằng chứng đã công bố: GeoNest (RL chọn neighbourhood cho LNS) tăng +0.6–1.0 % utilization trên knapsack container tròn [L: arXiv 2609.38863, research/12]. Chưa có công bố ML nào ngang sparrow ở hàng trăm mảnh [L: research/12]. Dữ liệu của ta: C1 algorithm selection có oracle chỉ +0.0022 và phần học được ≈ nhiễu [E]. Dự báo n (AI_forecast) hữu ích cho nghiệp vụ nhưng không làm tăng n [E].
* Kết luận: chi phí lớn, gain kỳ vọng nằm dưới nhiễu ở quy mô hackathon. Chỉ xét lại nếu V2-3 cho thấy "mẫu tốt" có cấu trúc học được.

### Đã bị bác: không đưa vào v2 (để PO thấy là đã xét)
| Ý tưởng | Bằng chứng |
|---|---|
| Periodic block / pinned 2 phía | P1: P/w median ≈ 1.002, KILL [E] |
| Interlock block 1 phía | H3d: 4–13 mm/biên, 0 set +1 [E] |
| LNS re-solve cửa sổ | 13/13 cửa sổ tệ hơn 70–125 mm (tường mới) [E: exp_LNS] |
| Hole-filling (GHFI) | 0/30; trần ≤ 0.12 kit [E: research/10 R1] |
| Module tiling / lattice / 2 hàng | exp_B 0.794; R3 [E] |
| Seed racing, ML chọn cấu hình | S: ≤ 0.2 % width; C1: ≈ nhiễu [E] |
| LP compaction (Li–Milenkovic) trên block đã hội tụ | block "jammed": target 0.15 % cũng không tách được trong 8 s [E: P1]; gain kỳ vọng ≈ 0 [H] |
| Rotation rời rạc | r4/r8/r16 kém hơn xoay liên tục [E] |

## 3. Kế hoạch v2 đề xuất

**Mục tiêu nói rõ**: v2 nhắm **0.86–0.88 n/UB** (eval), cụ thể 0.85–0.86 ở 120 s và tới 0.875 ở 20 phút. **Không nhắm 0.90–0.95.** Lý do: (1) 0.90 cần ρ = 0.88–0.90, tức mật độ không khe 0.89–0.915, ngang hoặc hơn E(ρ) của SOTA trên TROUSERS (91.73) trong khi mảnh của ta lõm hơn nhiều (0.885 so với 0.943), có khe 1 mm, nhiều mảnh gấp 10 lần và ít thời gian hơn 10 lần. (2) Quy luật compute đo được cần thêm 11–19 lần gấp đôi. (3) Mọi đòn bẩy cấu trúc rẻ (seam, hole, cặp, lattice) đã bị bác bằng dữ liệu. (4) 0.95 đòi vải trống dưới floor vật lý và đòi n = UB trên các set nhỏ.

Thứ tự (sau khi benchmark 12 h xong; WP1 vẫn là nguồn số cho Q-A/Q-B):
0. **K0 hiệu chuẩn TROUSERS** (≈ 40 CPU-phút). Kết quả quyết định nên đầu tư vào engine (V2-1/V2-3) hay chấp nhận trần 0.86–0.87.
1. **V2-1 throughput** (K-A: profile 1 phút + 1 h wall/biến thể ở 2 luồng). Rủi ro thấp, cộng dồn với mọi thứ khác, và cũng giúp KAS hiện tại.
2. **V2-2 hierarchical k=4/8** (K-D ≈ 1 h wall ở 2 luồng; cùng lúc thu thập pose lặp lại thay cho meta-piece).
3. **V2-3 concavity-aware sampling** (K-B ≈ 1 h/biến thể). Đây là hướng duy nhất có thể đẩy về phía 0.88+, nhưng bất định cao nhất. Chỉ làm nếu K0 cho thấy engine còn cách SOTA ≥ 2 điểm hoặc V2-1/V2-2 thành công.

Quy tắc chuyển: một biến thể qua kill test thì chạy mini_30 × 2 seed ở 100 s (cặp với binary đóng băng 715a2c49), rồi dev-200. Cộng dồn kỳ vọng [H]: V2-1 +0.2–0.6, V2-2 +0.2–0.8, V2-3 0–1.0. Các phần này không cộng tuyến tính (cùng đánh vào width block), nên tổng hiện thực ở 120 s ≈ **+0.5–1.5 điểm**, tức 0.847–0.857 trên eval (từ 0.842). Cộng thêm compute (20 phút) ≈ +1–1.5, tức tới khoảng 0.86–0.87.

## 4. Giả định và hạn chế
* Quy đổi n/UB ↔ ρ dùng hai mô hình (1.1). Hệ số thực nghiệm 1.02–1.025 đo tại điểm làm việc hiện tại và có thể đổi khi ρ tăng. Mô hình (b) bỏ qua đuôi.
* "Mật độ hull" của ESICUP chỉ có 3 điểm. TROUSERS/SHIRTS/SWIM xoay 0/180, không khe, nên nội suy về 0.885 là ước lượng thô. piece/hull được tính trên polygon gốc (shapely), có trọng số theo demand.
* Hệ số kerf 1.6 % đo trên 30 set mini (2 mm raster), giả định hằng.
* Gain của các ứng viên là [H]. Chỉ K0/K-A/K-B/K-D mới thay được chúng bằng số đo. Mọi số [E] lấy từ các file đã dẫn, nhiều số đo trên máy có tải (cận dưới).
* Không kiểm lại số trong Table 2 của sparrow ngoài bản html v3 (tài liệu 13_proposal_audit đã đối chiếu 18 ô).

## Nguồn
* Gardeyn, Vanden Berghe, Wauters 2025, "An open-source heuristic to reboot 2D nesting research", arXiv 2509.13329, https://arxiv.org/abs/2509.13329 (html v3: https://arxiv.org/html/2509.13329v3) — `gardeyn2025sparrow` (references_b.bib).
* Gardeyn et al. 2026, jagua-rs, INFORMS JoC, doi:10.1287/ijoc.2024.1025 — `gardeyn2026jagua`.
* Elkeran 2013, EJOR 231(3) 757–769, doi:10.1016/j.ejor.2013.06.020 — `elkeran2013` (chỉ đọc abstract; số liệu qua Gardeyn Table 2).
* Du et al. 2026 GeoNest, arXiv 2609.38863 — `du2026geonest` (references_c.bib).
* Repo: research/10, 20, exp_S1, exp_P1, exp_H3d, exp_H3e, exp_H3f, exp_Q4, exp_B, exp_LNS, exp_S_race, exp_E1, exp_C1, exp_AI_forecast, 04b, 07, 12.
