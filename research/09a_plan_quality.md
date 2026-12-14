# 09a — Kế hoạch Track 1: tối ưu CHẤT LƯỢNG thuật toán (nâng mean n/UB), 14–17/12/2026

Trạng thái: bản kế hoạch (chưa triển khai gì). Mọi con số lấy từ file nguồn ghi kèm.
Ký hiệu: **[E]** bằng chứng thực nghiệm · **[D]** suy diễn · **[H]** giả thuyết chưa kiểm. Mục nào không có [E] thì coi là [H].
Track 2 = binary Rust `kas` (research/08 §2). Track 1 chạy bằng harness Python hiện có (`experiments/h3e`, `experiments/h3f`) và chuyển kết luận thành tham số/spec cho Track 2.

---

## 0. Điểm xuất phát và những gì đã bị loại (không đề xuất lại)

**Baseline Track 1 = H3e + rot180** (0.8479 trên mini_30; H3e 0.8471, 600 kit; +rot180 601 kit) [E: exp_H3e, exp_H3f].

Quy đổi để đọc đúng độ lớn: trên mini_30, **+1 kit ở 1 set ≈ +0.0008–0.0016 n/UB** [E: H3e +8 kit = +0.0091; H3f +2 kit = +0.0032]. Hệ quả: mọi cải tiến dưới đây đều ở cỡ **+1 đến +5 kit trên 30 set**, tức nhỏ hơn nhiễu seed (±1 kit/set, [E: research_log "Vấn đề tái lập"]). Giao thức đánh giá (§3) vì vậy quan trọng hơn bản thân các ý tưởng.

Đã loại bằng bằng chứng, **không mở lại trừ khi có lý do mới được ghi rõ**:
| Ý tưởng | Bằng chứng | Trạng thái |
|---|---|---|
| Portfolio constructive (A/B/C), H1, H2 | 07 §L2: +0.0008; H1 0 ròng; H2 0.7927 | loại |
| H3b squeeze-warm-start n+1 toàn layout | 0/23 set (exp_H3) | loại |
| H3d khối tuần tự pinned (lấy lại ăn khớp ranh giới) | 0/6, width(k)=c·k+b với b≈−1 mm (exp_H3d) | loại |
| GHFI (lấp lỗ toàn cục) | 0/30 (exp_LNS §4) | loại |
| Thư viện DP giàu hơn (mọi seed, T10/20/40, k=3/4 của p3 ở T20) | n không đổi 600/600 (exp_H3f ý tưởng 1) | loại |
| Window-LNS ở 35 s | 0/8 (exp_LNS) | loại (xem Q8 cho phiên bản có điều kiện) |
| Block lớn hơn k≤6 ở T20, thêm thời gian cho block H3a | p4 0.836 ≤ p3 0.838 (exp_H3) | loại ở T20; Q4 hỏi lại ở T80 với lý do mới |

Dữ kiện nền cần nhớ:
- width/kit: T20→T80 giảm ~1% (S=1); best-of-4 seed thêm ~0.7%; k=2 rẻ hơn k=1 ~2% cùng T; nhiễu seed cv ~0.6% [E: exp_H3e].
- n của DP offline **không đổi** theo S=1/2/4 ở T80 (0.8471) nhưng **đổi tại các set cận n+1**: seed mới T80 cứu 925 và 693 (exp_H3f) ⇒ seed chỉ có giá trị ở near-miss.
- Phân bố `need%` (co block cần thiết để n+1): median 2.5%; ≤0.5%: 4/30; ≤1%: 8/30; ≤1.5%: 10/30; max 7.5% [E: exp_H3f]. Tỉ lệ đạt: ≤0.5% → 3/4; 0.5–1% → 1/4; >1% → 0/2 (mẫu **rất nhỏ**; Wilson 95% của 3/4 ≈ [0.30, 0.95]).
- Đường cong tính toán: b1+b2 DP: T20 S1 0.8388 → T80 0.8471 (4× tính toán = +0.0083) ⇒ ~+0.004 n/UB mỗi lần nhân đôi compute [E: exp_H3e; D: log-law]. Sparrow toàn cục: 1200 s×6 luồng mật độ 0.848 TB vs 0.826–0.835 ở 120 s trên cùng 8 set (+~2 điểm/10×) [E: results/bench/sparrow_s1/{ceil,a_s1,ceilfix}.jsonl; báo cáo S1 chưa có file `research/exp_S1_*.md`].
- Lịch H3e thực tế: 4 job × 2 worker × 80 s ≈ 85 s wall, dư ~25 s dưới trần 110 s; mọi số đo chịu tải CPU 6–10 (cận dưới).

**Trần kỳ vọng (thành thật):** Q1–Q5 cộng lại ≈ +0.003–0.008 (⇒ ~0.850–0.855 ở compute tương đương H3e). Nếu Track 2 cho 3–8× tìm kiếm hữu ích [H] thì theo log-law thêm ~+0.006–0.012 ⇒ **~0.86 là mục tiêu có căn cứ; 0.87–0.88 chưa có bằng chứng; 0.90 không khả thi** (07 §L0, L5).

---

## 1. Danh sách xếp hạng (theo kỳ vọng Δ ròng × xác suất ÷ chi phí, có tính rủi ro điểm số ẩn)

| # | Hạng mục | Δ n/UB kỳ vọng (mini_30-equivalent) | Chi phí | Rủi ro | Phụ thuộc Track 2 |
|---|---|---|---|---|---|
| Q0 | Robustness: tròn, 30 loại, 256 đỉnh, khoảng giá trị lạ, ít core | không đo trên dev; **bảo vệ khỏi n=0/fallback trên test ẩn** | Trung bình | Thấp | **Cao**: import hình tròn/đa giác, giới hạn thời gian là việc của Rust; Track 1 định nghĩa bộ test + tiêu chí |
| Q1 | rot180 (và biến thể hướng block) vào DP | +0.0008 [E, 1 set/30]; kỳ vọng eval ≈ +0.001 | ~0 compute | Thấp (oracle raw invalid 1 — repair OK) | Trung bình: compose Rust phải tính offset cặp (a,b,hướng) |
| Q2 | Thiết kế lại lịch 120 s để warm-compress vừa trần | cho phép Q3 (+0.0024 [E], nhưng 112 s) | Thấp–TB | TB (T70 làm xấu block ~0.2% [H]) | Trung bình: warm tiếp tục trong tiến trình (giữ GLS state) tốt hơn restart |
| Q3 | Chính sách target-width (n+1-driven) cho block | +0.0016–0.0032 [E 2 kit/30; H cho eval] | TB | TB (mẫu nhỏ) | Thấp (thử bằng Python `-i`), áp lịch cuối cần Rust |
| Q4 | Block k=3/4 ở T80 + khởi tạo phân cấp (k1→k2→k3 từ nhân bản) | 0 đến +0.003 [H] | Thấp (~20 phút/ thí nghiệm) | Thấp | Thấp |
| Q5 | Khởi tạo block từ B/NFP | ≤0 [H]; **chỉ thăm dò rẻ** | Thấp | Thấp | Không |
| Q6 | Block nửa chiều cao / hỗn hợp | **Loại** (lý do mục Q6) | — | — | — |
| Q7 | Tham số explore/compress, T pha 1 | ±0.001, không phân biệt được với nhiễu [E: s4 5 set] | Thấp | Thấp | Thấp |
| Q8 | LNS cửa sổ (pinned) nhìn lại | +0.002–0.004 theo ước lượng LNS, **chồng lên Q3** ⇒ gia tăng ròng ≈ 0–0.001 | Cao | Cao | **Bắt buộc Rust** |

Thứ tự thực hiện khuyến nghị: Q0 song song với Q1→Q4→Q2→Q3 (cùng harness), Q5/Q7 là thí nghiệm phụ khi CPU rảnh, Q8 chỉ khi đủ điều kiện cổng.

---

## 2. Chi tiết từng hạng mục

### Q0 — Robustness và tổng quát hoá (ưu tiên số 1 về rủi ro điểm số)

**Vì sao:** test ẩn "khác đường viền/khoảng giá trị", có hình tròn, ≤30 loại, ≤256 đỉnh [Fact/BTC: research_log]. Train không có hình tròn, tối đa 96 đỉnh, 6–16 loại. Một nghiệm invalid ⇒ n=0, nên đây là hạng mục có kỳ vọng thiệt hại lớn nhất, không phải lớn nhất về Δ trên dev.

**Hạng mục con:**
- Q0a Hình tròn = đa giác ngoại tiếp m-gon, bán kính r/cos(π/m). Mất diện tích 1/cos²(π/m)−1: m=16 ≈ 3.9%, m=32 ≈ 1.0%, m=64 ≈ 0.24% [D, tính tay]. Ngoại tiếp ⇒ khoảng cách thật tới tròn luôn ≥ khoảng cách tới đa giác (an toàn). **Cần kiểm [H]:** jagua-rs/sparrow có import circle gốc không (có primitive Circle trong jagua-rs nhưng chưa xác nhận import item) — đọc `external/sparrow*/` trước. Đầu ra cho piece tròn dùng `center` (research/03 §checker) và xoay vô nghĩa ⇒ có thể gán `rotation: none` cho tròn để thu hẹp không gian tìm kiếm [H].
- Q0b ≤30 loại: tạo kit bằng cách ghép piece type của 2–3 set train (tính lại UB, `quantity` giữ nguyên).
- Q0c 256 đỉnh: lấy mảnh train, làm mượt (Chaikin/spline) rồi lấy mẫu 256 điểm theo độ dài cung (KHÔNG chỉ chia nhỏ cạnh thẳng vì sparrow simplify tol 0.001 sẽ gộp lại, không kiểm tải thật).
- Q0d Khoảng giá trị lạ: nhân tỉ lệ mảnh ×0.5 (UB ~80+) và ×1.6 (UB ~5) để thử UB rất lớn/nhỏ; thử kit chỉ 1 loại số lượng lớn.
- Q0e Ít core / máy chậm: xem Q7b.

**Thí nghiệm:** sinh 12 set tổng hợp (4 tròn trộn 10–30% mảnh, 4 set 25–30 loại, 4 set mảnh 256 đỉnh) + 6 set scale ×0.5/×1.6 từ mini_30 (seed sinh cố định, lưu `results/bench/synth/`). Chạy pipeline H3e (Python) mỗi set 1 lần, 2 seed.
**Metric:** (i) 100% hợp lệ theo exact + demo oracle (+repair); (ii) wall ≤ 110 s; (iii) n/UB không dưới 0.75× sparrow thuần cùng thời gian (nếu dưới ⇒ có lỗi thiết kế, vd khối k=2 có >200 mảnh); (iv) bộ nhớ, thời gian import.
**Tiêu chí dừng/kết luận:** bất kỳ invalid hoặc quá giờ ⇒ ghi lỗi thành blocker cho Track 2 (không được tiếp tục tối ưu Δ trước khi vá). Tiêu chí đạt: 18/18 hợp lệ.
**Tái dùng:** `experiments/h3e/blkrun.py`, `build_final.py`, `nesting.validate`, `nesting.oracle_repair`, `experiments/harness/node_oracle.js`. **Lưu ý:** bộ test là proxy do nhóm tự dựng, không phải phân phối thật của BTC; không dùng để tuning, chỉ để phát hiện lỗi.

### Q1 — rot180 + biến thể hướng block

**Giả thuyết [E một phần]:** xoay cả block 180° quanh (cx, W/2) là hợp lệ (xoay tự do, không phản chiếu) và cho DP chọn xen kẽ A / A-quay: +1 set (set_000070 35→36), giảm excess vài mm ở set khác, compose ≤3.8 s (exp_H3f).
**Các biến thể thêm (mỗi biến thể là [H]):**
1. Thư viện {b1, b1', b2, b2'} (đã có) — baseline.
2. Cho DP cả thứ tự (A, A') lẫn (A', A) với offset tính riêng từng cặp có hướng (offset không đối xứng) — kiểm tra xem H3f đã làm chưa trong `experiments/h3f/off_rot.py`; nếu đã thì bỏ.
3. Dịch block theo y trong phần dư chiều cao (nếu bbox block < 1500−2·gap). Kỳ vọng nhỏ vì H3d đo lấy lại chỉ 4–13 mm/ranh giới [E]; chỉ làm nếu 1 + 2 xong sớm.
(Không có xoay 90°: block cao 1500 mm cố định; không phản chiếu.)
**Thí nghiệm:** offline DP trên thư viện block đã có (`results/bench/h3e/blocks.jsonl`, `results/bench/h3f/blocks`), mini_30 rồi dev-200 sau khi có thư viện L1 (§3). Không cần chạy sparrow ⇒ xác định, không nhiễu seed.
**Thành công:** tổng n ≥ H3e, 0 set giảm (DP là siêu tập nên không thể giảm nếu assemble đúng); mọi nghiệm cuối qua exact + oracle (+repair). **Dừng:** nếu >5% nghiệm cần repair thất bại ⇒ giới hạn hướng quay chỉ dùng ở set near-miss.
**Cảnh báo [E/D]:** hai bản sao cùng loại lệch đúng 180° chính là điều kiện kích hoạt false positive của checker demo (exp_oracle_repair §1); rot180 sinh ra nhiều cặp như vậy ⇒ tỉ lệ cần repair sẽ tăng; đo tỉ lệ và thời gian repair (~1 s/set).
**Tái dùng:** `experiments/h3f/{lib,off_rot,offline_lib,final}.py`, `nesting.oracle_repair`.
**Track 2:** compose Rust cần hàm offset cặp có hướng (Python dùng shapely distance + bisection) và `post::safety`.

### Q2 — Thiết kế lại lịch 120 s (để warm-compress vừa trần)

**Vấn đề [E]:** pha 1 T80 (85 s) + warm 28–30 s + compose ≈ 112 s > ngân sách 110 s; chưa đo ảnh hưởng của T70 (T40→T80 chỉ −0.4–0.5% width).
**Giả thuyết [H]:** (a) S=1 đủ cho n ở pha 1 (E: n bằng nhau S=1/2/4), nên 8 core nên chia theo "k1 S1 × 4 worker + k2 S1 × 4 worker" thay vì "k1×2 seed×2 worker + k2×2 seed×2 worker"; mức tăng nhờ worker: 2→6 luồng +0.5 điểm ρ [E: S1 speed, 1 set, 60 s]. (b) Dành 25–35 s cuối cho pha 2 chỉ ở set near-miss.
**Các ứng viên lịch (cùng trần 110 s wall, đã gồm overhead Python):**
| Lịch | Pha 1 | Pha 2 | Ghi chú |
|---|---|---|---|
| S-A (H3e+rot) | 4 job×2w×80 s | — | baseline, ~85 s |
| S-B | k1,k2 S1 ×4w, T=65 | near-miss: 4 job×2w warm 30 s | tổng ~100 s |
| S-C | 4 job×2w, T=70 (đủ seed) | near-miss: warm 28 s | giữ seed, giống đề H3f |
| S-D | S-B + chỉ chạy pha 2 sau khi có `need%` | đa seed warm cho dominant block | |
**Thí nghiệm:** mini_30, 2 seed/lịch (seed = tập seed block khác nhau, KHÔNG phải lặp cùng seed vì sparrow theo thời gian thực không tất định). Pha 1 chia sẻ cache giữa các biến thể có cùng pha 1; chỉ pha 2 chạy ở các set có `need% ≤ 1.5%` (~10/30). **Chi phí ước tính:** pha 1 = 30×65 s ≈ 33 phút chiếm cả máy cho mỗi biến thể pha 1; pha 2 ≈ 10×30 s×(4 job×2w/8) ≈ 5 phút.
**Metric:** n/UB; +1/−1 so với S-A+rot (cặp theo set); wall tối đa; số set được pha 2 cứu. **Thành công:** ≥ +2 kit ròng trên mini_30 cho cả 2 seed và 0 vượt 110 s. **Dừng:** nếu T65–70 làm mất ≥ 2 kit ở set không near-miss (width +0.2% đủ mất 1 kit ở set có excess nhỏ) ⇒ trở lại S-A + pha 2 giới hạn bởi dư 25 s.
**Tái dùng:** `experiments/h3f/{trun,wrun,final,targets,achieved}.py`; `experiments/h3e/blkrun.py`.
**Track 2:** trong tiến trình Rust, pha 2 là *tiếp tục* chuỗi GLS, không restart/đọc JSON (tiết kiệm ~1–4 s/lần và giữ trọng số phạt); hiệu quả này [H] không đo được bằng Python ⇒ chỉ khẳng định được ở Rust.

### Q3 — Chính sách target-width (n+1-driven) cho block

**Cơ chế [E+D]:** sau pha 1, với mỗi tổ hợp DP (k1/k2 × rot180) tính `excess` và `need% = excess / (số block trội) / width`; chọn tổ hợp cần co ít nhất; chỉ chi tiêu compute pha 2 khi `need%` đủ nhỏ.
**Quy tắc đề xuất ban đầu (từ đường cong hit-rate H3f [E mẫu nhỏ]):** `need% ≤ 0.5%` ⇒ ưu tiên cao nhất (hit 3/4); `0.5–1.0%` ⇒ chạy nếu còn core (hit 1/4); `>1.2%` ⇒ không chạy (hit 0/2) và dùng thời gian cho việc khác (không có gì tốt hơn ⇒ dừng sớm để chừa biên an toàn).
**Cảnh báo phê phán:** các ngưỡng này rút từ 10 set chọn *sau khi biết excess* và kết quả "đạt" lẫn warm (1) với seed mới T80 (2) mà seed mới là trần không vừa lịch. Phải ước lượng lại trên N lớn hơn trước khi chốt.
**Thí nghiệm Q3a — thu hit-rate đủ lớn:** dev-200 (không phải mini_30). Pha 1 chuẩn trên 200 set (thư viện L1, §3) ⇒ tính `need%` ⇒ chọn set `need% ≤ 2%` (dự kiến ~60–70 set) ⇒ chạy 4 nhánh pha 2 ngân sách ~30 s mỗi nhánh:
 - W: warm-compress best block của dominant (H3f);
 - F: seed mới ở T=P2 (rất rẻ, đa số kém nhưng best-of);
 - X [H, mới]: *squeeze-and-separate cố định tại target* — đặt strip co đúng `need%` và chỉ chạy separation (không explore), khác H3b vì tác động lên **một block** (≤160 mảnh) chứ không phải toàn layout; dựa trên quan sát compress chỉ co 0.01–0.08% khi block đã hội tụ (H3f);
 - K: chia `need%` giữa hai loại block (cả k1 và k2 co).
 **Metric:** hit-rate theo bin `need%` (≤0.5, 0.5–1, 1–1.5, 1.5–2), ước lượng logistic, khoảng tin cậy 95%; kit tăng ròng; thời gian. **Thành công:** hit-rate tổng ≥ 25% ở bin ≤1% và ≥ +0.003 trên dev-200 (≈ +6 kit/200? tính theo UB trung bình, ghi cả n/UB thật). **Dừng:** nếu hit-rate ≤ 10% trên ≥ 20 set bin ≤1% ⇒ bỏ Q3, chỉ giữ Q1.
 **Chi phí:** pha 1 trên dev-200 ≈ 2.2 giờ cả máy (200×2 job×80 s×2w/8 core = 8000 s); pha 2 ≈ 65 set×4 nhánh×30 s×(2w/8) ≈ 1 giờ. Chạy qua đêm 14→15/12.
**Thí nghiệm Q3b — chọn ngưỡng:** áp quy tắc đã khoá trên mini_30 và eval-200 (không tune trên eval).
**Tái dùng:** `experiments/h3f/{targets,achieved,wrun,trun}.py`.
**Track 2:** nhánh W/F/K cài được bằng Python gọi sparrow `-i` ngay; tích hợp lịch cuối (đồng thời nhiều job, tiếp tục không restart) cần Rust.

### Q4 — Thư viện block lớn hơn ở T80; khởi tạo phân cấp

**Lý do mới (không phải lặp lại H3a p4/H3f ý 1):** H3a p3/p4 và H3f đo k=3/4 chỉ ở T20, khi width/kit phẳng theo k (380.9/377.6/380.1/381.6 mm). H3e đo k=2 ở T80 rẻ hơn k=1 ~2% **cùng T** [E] ⇒ có thể quy mô k tối ưu dịch lên khi T lớn [H]. Chưa ai đo k=3/4 ở T80 [E: xác nhận bằng các bảng].
**Thí nghiệm Q4a:** k=3 và k=4, T=80, S=1, 2 worker, mini_30 ⇒ width/kit so với k=1,2 T80 (S=1 trong bảng H3e). DP offline với {b1,b2,b3(,b4)} + rot180. **Chi phí:** 30×2 k×80 s×2w/8 ≈ 20 phút cả máy. **Thành công:** width/kit(k=3) < width/kit(k=2) ít nhất 0.5% (trung vị) và DP ≥ +2 kit trên mini_30. **Dừng:** nếu không đạt ⇒ bỏ (không chạy k=4).
**Thí nghiệm Q4b — khởi tạo phân cấp [H]:** b2 khởi tạo bằng 2 bản b1 (hướng xen kẽ rot180) sau đó nén (b1 T30 → b2 warm T50 = 80 s tuần tự), so với b2 từ đầu T80. Khởi đầu hợp lệ (không squeeze) nên không mắc lỗi H3b; nén đơn điệu ⇒ b2 ≤ 2·b1 theo cấu trúc; câu hỏi là có tốt hơn b2 ngẫu nhiên 80 s không. **Thành công:** width(b2) giảm ≥0.5% trung vị trên mini_30. Tuần tự nên cần 4 core cho mỗi chuỗi, tương thích lịch Q2 (S-B).
**Rủi ro:** block lớn (k=3 rộng ~1100 mm) làm thô hạt phần dư; cần b1 lấp phần dư (DP đã lo). Thêm job ⇒ chiếm core của seed (Q2). Gán ngân sách theo kết quả Q2.
**Tái dùng:** `experiments/h3e/blkrun.py` (tham số k, T), `experiments/h3e/analyze.py`, `build_final.py`.

### Q5 — Khởi tạo block bằng B/NFP (constructive)

**Đánh giá:** B có ρ ≈ 0.794 trên nguyên layout, thấp hơn block sparrow đạt được (ρ khối 0.83–0.85 [E: 07 §L4]); H1 (B + nén) và H3b (warm + squeeze) đều âm [E]; nhiễu seed chỉ cv 0.6% ⇒ cơ sở rất mỏng [D]. Kỳ vọng ≤0.
**Thăm dò rẻ duy nhất:** k=1, 10 set bất kỳ của mini_30, B-start (n=1, chiều dài khởi đầu hợp lệ) rồi sparrow compress T40/2w so với sparrow mặc định T40/2w (đã có dữ liệu H3e). **Thành công:** width trung vị ≤ −1% **và** ≥ 7/10 set tốt hơn. Khác ⇒ dừng, không bàn tiếp. (Khởi tạo phân cấp Q4b thay thế B/NFP cho vai trò "khởi tạo tốt hơn".)

### Q6 — Block nửa chiều cao / hỗn hợp: LOẠI

**Nửa chiều cao (strip 750, hai làn):** một kit trong làn 750 dài ≈ 2×380 mm = 760 mm > slack đuôi 100–500 mm điển hình [E: slack H3e/H3f]; hai làn kề nhau chỉ tái tạo block k=2 cao 1500 (mật độ như nhau) ⇒ không thêm hạt mịn cho phần dư. exp_H3f ý 3 đã phân tích: co block đuôi cần median 53% [E]. Không có lý do mới.
**Block theo loại mảnh (lớn/nhỏ riêng):** là H2 đổi tên; H2 đã chứng minh mảnh lớn tự xếp chỉ 0.73–0.78 và nút thắt là mật độ mảnh lớn [E: 07 §L2, §L4b].
**Block k không nguyên (1.5 kit):** chỉ hợp lệ khi mọi q_i chẵn; trong train q_i lẻ phổ biến [H, chưa đếm — nếu muốn mở lại thì đếm `pieces.csv` trước (5 phút)]. Không ưu tiên.

### Q7 — Tham số phụ

- Q7a explore/compress: s4 đo 36/84: 0.8309, 60/60: 0.8303, 96/24: 0.8257 trên 5 set [E: sparrow_s1 s4_*.jsonl] — sai khác 36/84 vs 60/60 nằm trong nhiễu. Chỉ kiểm lại 25/75 vs 50/50 cho block k=2 T65 với 10 set trong thí nghiệm Q2 (không chạy riêng).
- Q7b Compute thấp/ít core (rủi ro máy chấm không rõ): dùng thư viện H3e có sẵn (T10/20/40/80) vẽ n/UB theo T tương đương compute: T20→0.8388, T80→0.8471 [E]; thêm điểm T10/T40 cho k=2 (thiếu trong H3e), và 1/2/4 worker. **Mục tiêu:** bảng "tính toán hiệu dụng → n/UB" để Track 2 chọn `--time`, `--threads` thích ứng; **không** phải đổi thuật toán. Chi phí thấp (dùng lại block có sẵn).

### Q8 — LNS cửa sổ (pinned) nhìn lại — CÓ ĐIỀU KIỆN

**Cổng (phải đạt cả ba mới bắt đầu):** (1) Rust in-process có engine pinned và đo được ≥3× vòng/giây so với 14.5 s/vòng [E: exp_LNS]; (2) Q3 đã hoàn tất và còn thời gian; (3) có ≥1 set near-miss mà Q3 không cứu được.
**Phê phán:** median tiết kiệm 25 mm/300 s trên layout 450 mảnh [E], trong khi co block thêm 0.5% cho ~30 mm tổng chiều dài [D: 0.5%×6000] với chi phí compute nhỏ hơn nhiều (block ≤160 mảnh). LNS và Q3 tấn công cùng tập set near-miss (excess ≤~45 mm) ⇒ gia tăng ròng ≈ 0–0.001 [D]. **Quyết định đề xuất:** không đưa vào lịch 14–17/12; ghi như hướng phát triển nếu lọt vào chung kết.
**Thí nghiệm nếu mở:** 8 set cũ của exp_LNS với Rust, ngân sách thực = dư pha 2 (≤30 s), 2 seed; thành công = ≥2/8 set +1 mà Q3 không cứu được.

---

## 3. Giao thức đánh giá

**Dữ liệu:** `results/dataset_analysis/split.json` (seed 42): `mini_30` (30), `dev` (200), `eval` (800).
- **mini_30 = vòng lặp nhanh** (≈ 33 phút/pha 1 cả máy). 30 set ⇒ hiệu ứng ≤0.002 không phân biệt được với nhiễu.
- **dev-200 = tập tinh chỉnh ngưỡng** (hit-rate Q3, T pha 1 Q2). Có sẵn từ split, tránh overfit vào 30 set.
- **eval-200 = xác nhận cuối, KHÔNG tuning:** `random.Random(20261214).sample(split["eval"], 200)` lưu `results/bench/eval200.json` ngay hôm nay trước khi xem bất kỳ kết quả nào; báo cáo theo bin UB (≤12, 13–20, 21–30, >30), vì lợi ích tăng theo UB [E: 07 §L4].

**Thư viện block cache (tiết kiệm compute lớn):** sinh một lần block {k=1,2 (+3 nếu Q4 đạt) × 4 seed × T65/T80 × 2 worker} kèm lịch sử width theo thời gian, rồi chạy mọi biến thể **mức DP/policy** (Q1, một phần Q3, bootstrap-seed) offline và xác định. Chi phí: dev-200 S1 ≈ 2.2 giờ; eval-200 S1 ≈ 2.2 giờ (S4 ≈ 4.4 giờ cả máy) [D từ 200×2 job×80 s×2w/8]. Ước lượng phương sai: lấy ngẫu nhiên 2 trong 4 seed (6 cặp) làm "giả lặp" — **không độc lập hoàn toàn**, ghi rõ trong báo cáo.

**Kiểm tra hợp lệ:** mọi nghiệm qua `nesting.validate(method="exact")` **và** `oracle_check_many` (demo checker, cả khi chưa/đã `oracle_repair`); báo cáo cả "raw invalid" lẫn "sau repair". Quy tắc cổng: 0 invalid sau repair; set còn invalid ⇒ fallback sang nghiệm trước hoặc loại cấu hình.

**Thống kê:**
- ≥3 seed cho cấu hình cuối: seed 0 trên cả 200 set; seed 1,2 trên tập con 60 set phân tầng theo UB (tính toán: Rust 110 s×200 = 6.1 giờ cả máy cho 1 seed; 3 seed đủ 200 = 18 giờ — **không khả thi** trong cửa sổ 16–17/12). Tổng ~10 giờ cho phương án này; nếu Rust trễ, dùng thư viện cache + DP offline (§trên) và ghi rõ giới hạn.
- So sánh **cặp theo set** (Δn per set), báo cáo trung bình Δ n/UB, bootstrap 95% CI trên set (10k lần), số set +1/0/−1, sd theo seed. Ngưỡng tuyên bố cải thiện: CI dưới > 0 và Δ ≥ +0.002. Nhiễu ước tính: Δ từng set ~±1 kit/UB≈20 ⇒ ~0.05 ở set đổi, SE trên 200 set ≈ 0.0013 ⇒ hiệu ứng 0.003 ≈ 2 SE; với mini_30 SE ≈ 0.004–0.005 ⇒ **mini_30 chỉ dùng để loại bỏ, không dùng để khẳng định**.
- Đối chứng A0 (sparrow thuần cùng thời gian): chỉ trên 60 set con (6.1 giờ cho 200 set là quá đắt); đã có mini_30 làm tham chiếu [E: 0.803].

**Lưu ý nhiễu:** mọi số hiện có đo khi CPU tải 6–10; các lần chạy cuối phải đo trên máy rảnh (đóng Track 2 build/test song song hoặc ghi `uptime` mỗi run như harness hiện có).

---

## 4. Thứ tự và time-box (14–17/12; chốt dữ liệu 17/12; nộp 20/12 23:59)

| Khi nào | Việc | Chờ Rust? |
|---|---|---|
| 14/12 chiều | Khoá `eval200.json`; đọc source sparrow/jagua-rs cho circle (Q0a, 1 giờ); Q1 offline DP trên mini_30 (kể cả biến thể hướng, ~2 giờ); chốt bộ synthetic Q0 (sinh dữ liệu ~2 giờ) | Không |
| 14/12 tối → 15/12 sáng | Thư viện block dev-200 (2.2 giờ) + Q4a (k=3/4 T80, 20 phút) + Q0 chạy 18 set synthetic | Không (Python harness) |
| 15/12 | Phân tích Q4 (giữ/loại); Q3a pha 2 trên dev-200 (1 giờ); Q4b; Q2 lịch S-A…S-D trên mini_30 (≈3–5 giờ cả máy, nên đặt sau khi Q3a có số liệu để thu hẹp biến thể); chuyển spec cho Track 2 (§5) | Q2/Q3 xác nhận thời gian thật **chờ Rust** |
| 16/12 | Rust tái hiện H3e (Track 2). Track 1: khoá tham số (T pha 1, ngưỡng need%, hướng block, k-set) từ dev; **eval-200 seed 0** (6.1 giờ) chạy đêm 16→17 | Có |
| 17/12 sáng | Seed 1,2 trên 60 set (3.7 giờ) nếu máy rảnh; Q7b bảng compute; chốt số liệu/ảnh đóng băng lúc cuối ngày | Có |
| 17/12 chiều | **Đóng băng dữ liệu đề xuất**; Q5/Q8 chỉ khi dư, khuyến nghị bỏ | — |
| 18–20/12 | Chỉ sửa lỗi/validity; không đổi thuật toán sau khi khoá | — |

**Khi nào cắt:** (i) nếu Rust chưa tái hiện được H3e vào 16/12 trưa ⇒ chạy eval bằng pipeline Python (85 s/instance, 8 core) và nộp H3e+rot180 (+Q3 nếu đạt) — vẫn hợp lệ; (ii) nếu Q0 phát hiện invalid ⇒ Q0 thắng mọi thứ khác.

---

## 5. Spec chuyển giao cho Track 2 (hợp đồng, do Track 1 chốt số liệu)

1. Thư viện block: {k=1,2,(3,4 nếu Q4 đạt)} × {0°,180°}; compose cần offset cặp có hướng và DP 1-D (max kit, ≤6000), `post::safety` bắt buộc (nhiều cặp 180° ⇒ nhiều false positive).
2. Lịch: pha 1 → tính `need%` → pha 2 có điều kiện; các tham số (T pha 1, ngưỡng need%, số job, worker) sẽ do Q2/Q3 đưa; chạy không restart tiến trình.
3. Hình tròn: đa giác ngoại tiếp (m theo Q0a), `rotation none`, đầu ra `center`; kiểm tra bắt buộc bằng exact validator f64 trên hình tròn thật.
4. Thích ứng core/thời gian: bảng Q7b; mặc định `--time 100–110`, đọc `available_parallelism`.
5. Dữ liệu cần Rust để **chứng minh** (không làm được bằng Python): giả thuyết 3–8× tìm kiếm hữu ích [H, 07 §L7]; lợi ích tiếp tục chuỗi GLS; A0–A5 chính thức.

---

## 6. Rủi ro và phê phán tự thân

- Mọi Δ ở trên là cỡ +1–5 kit trên 30 set; nguy cơ lớn nhất là **tin nhiễu** — hiệu ứng thật có thể bằng 0 trên eval-200; giao thức đo cặp + CI là cổng bắt buộc.
- Q3 dựa trên 10 set được chọn hậu nghiệm và 1 phép đo trần (seed mới 165 s); hit-rate thật có thể thấp hơn.
- Q2: nếu T65–70 kéo width xấu +0.2–0.3% thì mất cả set near-miss không-gặp-pha-2 (~[H]).
- Q4a/b chưa có tín hiệu trực tiếp (chỉ suy luận từ xu hướng k=2).
- Thư viện cache dùng sparrow chạy dưới tải CPU thay đổi ⇒ width là cận bi quan; Rust sẽ khác (cần chạy lại pha 1 ở máy rảnh trước khi khoá tham số).
- Máy chấm chưa biết (CPU/core): mọi con số 8-core là giả định; Q7b chỉ giảm rủi ro, không loại bỏ.
- Báo cáo S1 chính thức chưa ghi (`research/exp_S1_sparrow_compute_ceiling.md` chưa có); các số S1 trích ở đây tính trực tiếp từ jsonl và chỉ gồm 8 set (ceil) — khi báo cáo xong cần đối chiếu.
