# 20 — Phân rã pipeline KAS theo thành phần: đóng góp, điểm mạnh/yếu, nơi còn mất điểm, ý tưởng xếp hạng (2026-12-16)

Tài liệu NỘI BỘ (không đưa vào hồ sơ dự thi), phục vụ vòng chung kết nếu vào được. Mục tiêu PO: đẩy **chất lượng** (n/UB) lên tối đa trước, thời gian tính tính sau.
Nhãn: **[M]** số đo trực tiếp (nguồn nêu kèm) · **[E]** từ thí nghiệm đã có trong repo · **[H]** giả thuyết/ước lượng (không phải số đo). Tài liệu này **không chạy solver**; các số mới tính ở đây chỉ là thống kê đọc từ `results/bench/dev200/analysis/per_set.json` (script một dòng, đọc-only), ghi rõ "[M-đọc lại]".

Số chốt hiện tại: eval-200 (held-out) n/UB **0.8422** (CI95 [0.838, 0.846]), dev-200 **0.8438**, mini_30 0.8521 (TB 2 seed). Mọi phép so sánh cấu hình "new" vs "base" trên dev-200: +0.0002, CI [-0.0021, +0.0024] (không phân biệt được) [E: exp_dev200_analysis].

## 0. Bản đồ mất điểm (waterfall) — đọc trước

Hai thang đo, đừng lẫn:
* **Thang mật độ (diện tích tấm 6000×1500)**, dev-200 best-of-two [M-đọc lại, report3]: UB-ceiling (floor(LW/A_kit)·A/LW) TB 0.9724; mật độ thực tế n·A/(6000·1500) = 0.8224; mật độ trên dải đã dùng ρ = n·A/(xmax·1500) = 0.8282. Tức: **làm tròn của chính UB 2.8 điểm** (không thể lấy lại) + **15.0 điểm** giữa UB-ceiling và kết quả.
* **Thang n/UB** (điểm thi): 0.8438 ⇒ mất 15.6 điểm n/UB; kỳ vọng thiếu 3.44 bộ/set so với UB (phân bố UB−n: 1:12, 2:42, 3:61, 4:41, 5:25, 6:15 set [M-đọc lại]).

Phân rã 17.6 điểm mật độ của các layout đã ghép (30 set mini, ACC-2) [E: research/10 §2]:

| Nguồn | điểm ρ | khả thi thu hồi? |
|---|---|---|
| kerf (vành 0.5 mm do luật khe 1 mm) | 1.35 | không (luật) |
| nội khối (free trong block, gồm khe giữa các hull 5.6 + lõm chưa lấp 6.4) | 12.0 | chỉ bằng tìm kiếm tốt hơn/ nhiều compute |
| vùng seam ±20 mm quanh biên khối (excess so với nội khối) | 1.6 | thử H3d/P1: âm tính ở ≤ 80 s |
| mép trên/dưới 30 mm (excess) | 0.9 | gần như không (đường cong vs tường thẳng) |
| đuôi (xmax < 6000) | 0.6–0.8 | chỉ qua n+1 |
| slivers < 8 mm | 2.4 | thực tế không lấp được |

**Floor ước lượng [H]**: kerf 1.35 + mép ~0.9 + sliver 2.4 ≈ 4.7 điểm gần như không tránh; pool "có thể giải quyết" ≈ 12–13 điểm, hầu hết nằm trong block (research/10 §2).
**Hệ số quy đổi quan trọng** (DP offline [E: research/10 §3] và độ phân phối excess dev-200 [M-đọc lại, exp_dev200_analysis §4]): block hẹp đều 1 % chiều dài ≈ **+0.87–1.0 điểm n/UB**; 2 % ≈ +1.9; 3 % ≈ +2.7 (excess ≤ 60/120/180 mm ⇒ 37/81/121 set trong 200 chuyển được thêm 1 bộ).

Hai con số về "độ xa n+1" (dev-200, new) [M-đọc lại từ per_set.json]:
* slack cuối tấm (6000 − xmax): TB 48 mm, trung vị 16.5 mm (≈ 0.11 chiều rộng 1 bộ);
* excess của phương án rẻ nhất n+1: trung vị 143 mm (= 0.48 chiều rộng một bộ = 2.4 % chiều dài), quantile 10/25/75/90 % = 33/76/247/387 mm.
=> Một nửa số set cần block hẹp ≥ 2.4 % mới lấy thêm 1 bộ; đây là lý do mọi cải tiến "vài mm" không thay đổi kết quả.

## 1. Từng thành phần

### 1.1 Input / tiền xử lý (parse, circle proxy, đơn vị)
* **Làm gì**: `kas_core::io::parse_instance`; mảnh tròn → đa giác ngoại tiếp đều m = 48 cạnh (tâm = trọng tâm; m tăng bước 8 nếu 2R > chiều rộng tấm); sparrow chỉ nhìn đa giác, còn output/validator dùng tròn chính xác. Guard: bỏ tìm kiếm nếu `ub·pieces_per_kit > 40000` hoặc `pieces_per_kit > 1500`. Tâm tọa độ lệch 1e5 vẫn đúng (q0_18).
* **Đóng góp [E: exp_kas_m9 §1, §4]**: instance có tròn từ chỗ "shelf" (q0_01..04: 5/3/3/2 bộ) lên 14/7/8/4 bộ; benchmark 20 set tròn: 20/20 hợp lệ, n/UB 0.78–0.89, kas > hex-reference 6/6 set toàn tròn.
* **Mạnh**: hợp lệ theo thiết kế (proxy ⊇ tròn thật ⇒ khe proxy ≥ 1.003 ⇒ khe thật ≥ 1.003).
* **Yếu**: (i) overhead diện tích 1/cos²(π/48) − 1 = 0.43 % diện tích tròn (≈ 0.1–0.4 điểm n/UB tùy tỉ lệ tròn) [M-công thức]; m chưa tune (32/64/96 chưa thử); (ii) chỉ test trên 4 + 20 set tròn tổng hợp, 1 lượt mỗi set; (iii) guard loại bỏ instance cực lớn (UB 90000) về shelf; (iv) set đơn type 1×40 (q0_15): block không thắng shelf (26 = 26/29) [E].
* **Còn mất ở đâu / ý tưởng**: m thích ứng theo bán kính tương đối (hoặc proxy tối ưu bằng polygon nội tiếp + bù đắp bằng kiểm tra chính xác) — **+0.0–0.3 điểm trên set nhiều tròn [H]**, effort thấp. Chưa có dữ liệu về hidden test (tròn lớn r~749). **Không ưu tiên** cho điểm trung bình vì dev/eval gần như không có tròn (dữ liệu chính thức là quần).

### 1.2 Fallback (shelf bbox, < 1 s)
* **Làm gì**: xoay từng mảnh về bbox nhỏ nhất (120 góc, hoặc tập góc cho phép), xếp theo shelf, khe bbox 1.01 mm, chỉ phát bộ đầy đủ; ghi file ngay.
* **Đóng góp [M-đọc lại]**: n/UB TB **0.273** trên dev-200 (new) — chỉ là lưới an toàn. Trên set đơn type nhiều mảnh lồi vẫn cạnh tranh với block (q0_15 shelf 26 vs kas 26).
* **Mạnh**: hợp lệ by-construction, bảo hiểm cho timeout/panic (e2e: SIGKILL/SIGTERM, panic injection vẫn hợp lệ) [E: exp_kas_gate2 §2].
* **Yếu**: gần như vô nghĩa về điểm số; không cải thiện kết quả cuối. Điểm rủi ro duy nhất: nếu máy chấm chỉ có 1 lõi chậm và phase A không kịp commit thì điểm ≈ fallback (~0.27 + vài chục điểm). Chưa đo `--threads 1/2` về chất lượng (chỉ kiểm hợp lệ/deadline).
* **Ý tưởng**: nâng fallback bằng một `k=1` block 5–10 s trước khi mở 4 job (đảm bảo ≥ 0.75 ngay cả khi máy yếu). Effort thấp, giá trị = bảo hiểm, **0 điểm kỳ vọng ở điều kiện bình thường**.

### 1.3 Xây khối (block construction) k = 1..4 bằng sparrow GLS
* **Làm gì**: mỗi job = sparrow (fork) tối thiểu hoá chiều rộng dải cho k bộ liên tiếp (strip height = 1500, khe SEP, f32 + biên an toàn 0.002 mm); explore 50 % / compress 50 % của `job_frac·time` (80 s ở --time 100), 4 job × 2 worker (E1: 4×2 tốt hơn 8×1 +0.69 % chiều rộng, ≈ 2×4). Job list mặc định `k2s0,k1s0,k3s0,k4s0`.
* **Đóng góp [E]**:
  * tăng T trên block: width/kit giảm chậm theo log T — k=1: 20→80 s −1 % (1 seed), best-of-4 seed thêm −0.7 %; k=2 đạt −3.4 % so với k=1 T20 S1 (H3e); ≈ **−0.46 % chiều rộng / lần gấp đôi compute** (research/10 §4).
  * k=2 hẹp hơn k=1 2–3 % ở cùng ngân sách (nửa số tường/kit): width-weighted ρ k=2 0.8344 vs k=1 0.8179 (research/10 §2).
  * k=3/k=4 **không** đặc hơn k=2 (Q4a: k3 rộng hơn k2 0.7 %, k4 0.4 %), giá trị chỉ là hạt đuôi (Q4: +0.004–0.007 n/UB offline, +3–6 bộ/600, 0 set thua nhưng compute +25–75 %). Ở thiết lập cùng compute (thay seed 2 của k1/k2 bằng k3/k4): dev-200 +4 bộ, +0.0002, **không có ý nghĩa thống kê**; phân rã: phase A −2 bộ, tail +6 [M: exp_dev200_analysis §2].
  * best-of-seed: nhiễu giữa seed chỉ cv ~0.7 % (S race; 6 set × 8 seed), best-of-2 hẹp hơn 1 seed ≈ 0.57 % (σ ≈ 1.0 %/run từ dev-200), best-of-4 thêm ≈ 0.2 %, best-of-8 ≈ 0.9–1.25 % so với 1 seed [E: exp_S_race "full-length best-of-n" +0.38/+0.54 % n=2; +0.68/+0.94 % n=4; +0.90/+1.25 % n=8].
  * Hiệu suất tính toán sparrow: SIMD nightly +35 % evals/s [E: S1] (≈ 0.43 lần gấp đôi ⇒ ≈ −0.2 % chiều rộng ⇒ +0.2 điểm [H]); fork kas build bằng stable, **không** có SIMD.
* **Mạnh**: là nguồn của mọi mật độ (0.829 ρ); ổn định (0 invalid/1200+ run; panic retry); 1 block chỉ cần 1 kit-pattern lặp lại nên giữ giảm chiều không gian (so với sparrow cả tấm 0.780 ở dev 113 set: kas 0.8398 vs sparrow 0.7801, 87/25/1 [E]).
* **Yếu / failure modes**:
  1. **Trần của sparrow GLS trên block**: −0.46 %/lần gấp đôi ⇒ để lấy 1 % chiều rộng cần ×4.5 compute; sparrow cả tấm 1200 s chỉ đạt mật độ 84.8 % (+3.5 điểm so với 120 s) [E: S1 §5].
  2. **Block "kẹt" (jammed)**: periodic/pinned đều cho P/w ≈ 1.000–1.002; target-mode giãn 0.15 % cũng không tách được (loss 133 K→5.7 K) [E: exp_P1] — không có cách rẻ để "lấy thêm vài mm" từ block có sẵn.
  3. **Nhiễu seed cao hơn hiệu cấu hình**: 13–17 % số set đổi n giữa 2 seed cùng cấu hình [E: C1]; hiệu config thường < nhiễu.
  4. **Thiếu seed khi k3/k4 chiếm chỗ**: 8/200 set thua base vì chỉ có 1 seed k1/k2 (−0.36 % chiều rộng k1/k2) [M].
  5. UB nhỏ (<12): 1 bộ = 8–11 điểm n/UB, ρ thấp (0.807 vs 0.844 ở UB ≥ 30) [M].
* **Mật độ theo đặc trưng [M: exp_dev200_analysis §3]**: ρ tương quan với concavity (+0.52), tỉ lệ mảnh lớn nhất/kit (+0.55), UB (+0.49); nhiều type/mảnh nhỏ (Q cao, max-piece 8 % kit) ⇒ ρ 0.77–0.79 (20 set thấp nhất).
* **Còn mất**: nội khối 12.0 điểm. Hướng duy nhất có bằng chứng là compute (log-law); hướng cấu trúc (cặp mảnh, hole-fill, 2 hàng, lattice) đã bị bác trong research/10 R1–R3.
* **Ý tưởng xếp hạng (xem §3)**: Q-A (nhiều compute/phase A dài), Q-B (nhiều seed hơn k1/k2 ở ngân sách lớn), Q-C (tỉ lệ explore:compress thiên về compress, cần patch Rust), Q-D (k3/k4/k5 có thể mở rộng khi T lớn).

### 1.4 Scheduler / phân bổ compute
* **Làm gì**: `plan_jobs(threads)`: T ≥ 8 → 4 job × 2 worker; T 4–7 → 2–3 job; T 2–3 → 2 job × 1; T = 1 → tuần tự k1 40 %/k2 60 %; T ≥ 16 → tối đa 8 job. Phase A = `job_frac` (0.8) × time; recompose sau mỗi cải thiện (≤ 1.5 s/lần); phase B = phần còn lại đến time − 3 s. Watchdog + SystemTime chống macOS sleep.
* **Đóng góp**: job-level vs worker-level (E1): giữ 4×2 [E]. Phân bố thời điểm commit [M-đọc lại, dev-200 new]: commit cuối ở phân vị 25/50/75/90/100 % = 3.2/7.9/34/50/91 s; 152/200 set đạt n cuối ở t ≤ 40 s; TB n/UB theo thời gian 0.8182 (5 s) → 0.8323 (40 s) → 0.8427 (80 s) → 0.8438 (97 s).
* **Mạnh**: đơn giản, deterministic về cấu trúc, robust (SIGTERM/panic).
* **Yếu / điểm lãng phí**:
  1. **Ngân sách tĩnh theo instance**: ~76 % set đã "xong n" ≤ 34 s nhưng vẫn dùng 97 s; block tiếp tục hẹp đi (vô hình vì n nguyên). Compute không chảy về nơi có giá trị: set có excess ≤ 120 mm (81/200) mới có cơ hội +1, set excess > 247 mm (25 %) khó có cơ hội với compute ×1.
  2. Không có hồi tiếp: phase A không biết "n+1 còn cách bao xa" cho tới khi hết; C2 thử kéo phase A xuống 60 % + cửa sổ 2 % + tail seeded: 63 near-miss 1289 vs 1288 (1 thắng/62 hoà/0 thua), targeted 49/63 nhưng chuyển 1 [E: logs/experiment_log.md 13:10 16/12] ⇒ trần là chất lượng nén khối, không phải lịch.
  3. Thử racing (S) âm tính: tương quan Spearman chiều rộng@t0 vs @80 s chỉ 0.08–0.62; mô phỏng equal-compute ≤ +0.2 % chiều rộng.
  4. Chưa đo `--threads` 2/4/16 về chất lượng.
* **Ý tưởng**: lịch **thích ứng theo excess** (dồn seed/thời gian vào instance gần n+1). Với compute cố định/instance thì không lợi (C2); với ngân sách lớn có thể (Q-E). Mọi ước lượng [H].

### 1.5 Thư viện khối (block library)
* **Làm gì**: giữ block tốt nhất theo khóa (k, seed); phase B thay bằng block hẹp hơn; DP chọn tổ hợp, `rot180` thêm bản quay 180° của mỗi block.
* **Đóng góp [E]**: rot180 (H3f) +1 bộ/30 (601 vs 600) tại cùng compute, set_000070 35→36; nhiều seed làm thư viện **không đổi n** (H3f idea 1: 600/600; "mix freedom" gần như không có), do đó seed chỉ có tác dụng qua block hẹp hơn chứ không qua đa dạng tổ hợp.
* **Yếu**: thư viện chỉ có tối đa 4–8 block, mỗi (k, seed) một block tốt nhất; không giữ nhiều ứng viên cùng độ rộng nhưng biên khác nhau (profile biên) để DP chọn khớp nhau.
* **Ý tưởng**: lưu **nhiều** block gần bằng nhau (top-m theo độ rộng) và để DP tối ưu offset cặp (pair slide) — vì offset cặp đo thực là ≈ 0 mm (xem 1.6) nên [H] lợi ≤ 0.1; không ưu tiên.

### 1.6 Ghép DP (compose): trượt cứng, rot180, offsets
* **Làm gì**: offset cặp (slide tới khe 1.003 mm giữa polygon của hai block), DP trên (số bộ, block cuối, hướng) tối thiểu độ dài; parent pointer O(kmax·ne²); `compose_best` lùi tối đa 3 lần nếu extent thực > L; pruned slide khi > 600 polygon.
* **Đo [M-đọc lại, dev-200, 4350 biên]**: chồng bbox giữa hai block liền kề TB **0.18 mm**, trung vị −0.43 mm (tức mặt biên phẳng, không đan xen); mean #block/set 10.9. Phù hợp [E]: "xmax − Σ chiều rộng block = −0.3 mm/biên" và "ghép không mất mát: ρ ghép 0.8288 vs ρ block có trọng số 0.8285".
* **Mạnh**: không mất gì của block; chính xác (offset DP = assemble thực, sai lệch 0 mm trên 12 instance); nhanh (≤ 4 s).
* **Yếu**: ghép **không thu thêm gì** từ interlock; mọi mất mát seam (1.6 điểm = 8.3 mm/biên, ≈ 100 mm/set) nằm ở tường phẳng của block. H3d (pinned neighbor 1 phía): 4–13 mm/biên, nhưng 0 set cải thiện trên 6 set (k, n/UB) [E]; P1 (periodic 2 phía): P/w median ≈ 1.002 ⇒ KILL [E]; LNS block re-solve: 13/13 cửa sổ tệ hơn 70–125 mm [E: exp_LNS].
* **Ý tưởng**: I2 (seam-band parallel window polish, research/10) **chưa test** — nhưng tốc độ của L4b (≈ 25 mm / 300 s / cửa sổ) cho thấy 3–5 mm/seam cần ≥ ~100 s mỗi cửa sổ; **với ngân sách chất lượng-trước (≥ 300 s, 8 lõi) thì khả thi** ⇒ kỳ vọng [H] +0.4–1.0 điểm nếu ≥ 3–5 mm/seam. Effort: trung bình (dùng `external/sparrow_lns` pinned qua Python, hoặc port P4 vào fork).

### 1.7 Đuôi — Phase B (target / warm compress)
* **Làm gì**: sau phase A, `plan_tail` tính excess e = độ dài rẻ nhất n+1 − L; nếu e ≤ 0.5 % L: nén warm có mục tiêu `w − (e/c + 0.3 mm)` trên block trội; ngược lại nén warm thường. Có cờ C2: `--tail-window/--tail-seeds/--tail-blocks/--tail-chain`.
* **Đo [M: exp_dev200_analysis §2c]**: +6 bộ ở 6/200 set (+0.0014 n/UB toàn tập); chuyển 5/18 khi excess ≤ 30 mm, 1/19 ở 30–60 mm, 0/163 ở > 60 mm. C2 (cửa sổ 2 %, nhiều biến thể): +1/63 near-miss, +1/−0 thuần; control 20 set 2/16/2 ⇒ **âm tính**. LNS gap-targeted 300 s: 1/8 set (+0.005 trên 8 set; ngoại suy +0.001 mini) [E].
* **Mạnh**: không bao giờ làm tệ (chỉ thay block bằng block hẹp hơn); đã chứng minh chuyển được ca ≤ 30 mm.
* **Yếu**: engine nén warm chỉ co 0.01–0.08 % chiều rộng trong ~17–30 s (block đã hội tụ) ⇒ chỉ ca excess < ~0.1–0.2 % chuyển được; không có "đòn bẩy" lớn hơn.
* **Ý tưởng**: dùng **nhiều seed mới** thay vì warm (H3f ceiling: seed mới T80 đạt need% ở 925 và 693 — nhưng ~2× compute) ⇒ tương đương Q-B. Dùng phase B dài hơn (kéo `job_frac` xuống 0.6) cho ngân sách lớn [H]: C2 đã thử ở 100 s, chưa thử ở 300–600 s.

### 1.8 Safety layer (clamp + micro-rotation)
* **Làm gì**: clamp vào tấm (≤ 4e-4 mm sparrow f32), `preventive_jitter` xoay mỗi mảnh 1e-8..5e-8 rad quanh trọng tâm để phá song song chính xác (checker demo coi cạnh song song bbox chồng là cắt), rồi `finalize_layout`.
* **Đóng góp [E]**: 0 invalid / 400 lượt dev-200 + 200 eval-200 + 18 q0 + 20 tròn, trên 3 checker (Rust exact, Python exact, node oracle). Tập góc lệch tối đa 5e-8 rad.
* **Yếu**: phụ thuộc giả thuyết về checker thật (chưa có checker chính thức khác bản demo); jitter có thể trong lý thuyết làm khe giảm ~1e-6 mm (ngưỡng 0.999999) — min gap thực đo 1.0030 mm, dư 0.003 mm.
* **Ý tưởng**: khe nội bộ SEP ≈ 1.003 mm = 0.3 % khe thừa; hạ về 1.0005 thu ≈ 0.2 % × (tỉ lệ khe/chiều rộng); **[H] ≤ +0.1 điểm** và tăng rủi ro invalid ⇒ **không làm**.

### 1.9 Validator chính xác f64 + output
* **Làm gì**: kiểm bounds/khe cặp/bộ đầy đủ bằng hình học chính xác; commit chỉ khi hợp lệ; ghi nguyên tử (`write_atomic`); đồng thời tồn tại `kas validate --json`.
* **Đóng góp**: gate đúng đắn — mọi 1000+ layout cuối hợp lệ; invalid duy nhất lịch sử là bug oracle ngoài (đã vá). Parity Rust↔Python↔oracle ≥ 250 layout (Cổng 1).
* **Yếu**: chỉ đúng nếu mô hình khớp checker thật (xem 1.8); chưa test input có rotation ràng buộc hay > 256 đỉnh thật ngoài q0_09.
* **Ý tưởng**: không có (đây là thành phần "đã xong").

## 2. "Quality ceiling" — những gì có thể đạt khi compute lớn (từ dữ liệu có sẵn)

| Dữ liệu | n/UB | nguồn |
|---|---|---|
| kas mini_30, `--time` 10 / 30 / 60 s | 0.8361 / 0.8434 / 0.8490 | `results/bench/compare/runs.jsonl` [M-đọc lại, 30 set, 1 seed] |
| kas mini_30, 100 s (new s0 / s1) | 0.8510 / 0.8531 | exp_kas_m9 §3 |
| kas dev-200 100 s (new) / eval-200 100 s | 0.8438 / 0.8422 | exp_dev200_analysis, log 16/12 |
| portfolio max(new, base) dev-200 (2× tài nguyên) | 0.8460 (+0.0022) | exp_dev200_analysis §4 |
| best-of-2 seed trên mini_30 | +0.0028 (new), +0.0034 (base) so với trung bình 1 run | exp_C1 §3 (ghi chú) |
| sparrow nguyên tấm 1200 s, 6 worker (8 set) | validated 0.842 (implied 0.849); mật độ 84.8 % (+3.5 điểm so với 120 s, ≈ 1.1 điểm/lần gấp đôi, giảm dần) | exp_S1 §5, §7 |
| H3f "ceiling" ≈ 2× compute (seed mới T80 cho near-miss) | 0.8529 vs 0.8471 H3e (+0.0058 trên mini) | exp_H3f |
| Q4 thư viện đầy đủ k1..k4+hier2+rot180, offline | 0.8545 (606 bộ) vs 0.8479 | exp_Q4 |
| offline DP, chiều rộng block × (1−δ) | δ=1 % 0.859, 2 % 0.8665, 3 % 0.876, 4 % 0.885 (mini ACC-2 nền 0.8496) | research/10 §3 |

Đọc:
* **Quy luật thời gian của kas**: theo đoạn 10→30 s (+0.0073, 1.58 lần gấp đôi), 30→60 s (+0.0056, 1 lần), 60→100 s (+0.002, 0.74 lần): ≈ **+0.0046, +0.0056, +0.0027 điểm n/UB mỗi lần gấp đôi** [M-đọc lại; 3 binary khác nhau có thể trộn, 1 seed ⇒ nhiễu ±0.003] ⇒ giảm dần.
* **Ngoại suy [H, không phải số đo]**: mỗi lần gấp đôi ngân sách phase A ≈ +0.003 điểm n/UB (+0.3 điểm) ⇒ 300 s ≈ +0.005, 600 s ≈ +0.008 (≈ n/UB mini_30 0.856–0.860). Theo hệ số chiều rộng (0.46 %/lần gấp đôi) và hệ số quy đổi 0.87 điểm/% ta được cùng bậc (+0.4 điểm/lần gấp đôi). Best-of-n seed nâng thêm ≈ +0.003–0.005 (n=2–4) trên cùng ngân sách ngang hàng [H].
* **Trần "tuyệt đối" với solver hiện tại [H]**: ~0.86–0.87 trên mini_30 (n/UB ≈ 0.85 + 1–2 % chiều rộng). 0.90 không khả thi (S1: cần mật độ 0.89–0.91, sparrow 1200 s chỉ 0.85).
* Dải nhiễu: sd của hiệu paired mỗi set = 0.0162, 200 set chỉ phát hiện |Δ| ≳ 0.0032; mini_30 (30 set) phát hiện ≳ 0.008 — tức các gain ≤ +0.005 **không thể xác nhận bằng mini_30 với một lượt**; cần ≥ 2–3 seed và/hoặc dev subset lớn hơn.

## 3. Ý tưởng xếp hạng (chất lượng trước, thời gian sau)

Quy ước: gain tính theo thang n/UB điểm trên dev/eval-200 [H trừ khi ghi E]; effort S/M/L; "bằng chứng" nêu nơi có số.

| # | Ý tưởng | Thành phần | Gain kỳ vọng | Effort | Bằng chứng / rủi ro |
|---|---|---|---|---|---|
| Q-A | **Ngân sách lớn: `--time` 300/600** (phase A dài, k1..k4 seed 0) | 1.3, 1.4 | +0.5 (300 s) / +0.8 (600 s) điểm | S (không code) | log-law [M-đọc lại] + 0.46 %/doubling [E]; diminishing; **thí nghiệm D2 sẽ đo** |
| Q-B | **Thêm seed** (best-of-n; hoặc nhiều job hơn mỗi k, 8 job với T ≥ 16) ở ngân sách lớn | 1.3, 1.5 | +0.3–0.5 điểm cho n=2–4; +0.5–0.9 n=8 [E: S race, exp_C1] | S (`--jobs`, `--seed`) | seed tốn compute tuyến tính; E1 cấm w=1; cần slot thêm ⇒ có thể là nhiều lượt chạy tuần tự, best-of (n/UB lấy max) |
| Q-I2 | **Seam-window polish** sau DP (pinned sparrow, cửa sổ ±60–100 mm quanh 10–12 biên, song song 8 lõi) | 1.6 | +0.4–1.0 nếu ≥ 3–5 mm/seam | M–L (Python pinned `external/sparrow_lns`, hoặc port P4) | tốc độ L4b ≈ 25 mm/300 s/cửa sổ ⇒ ~1 mm/14 s; chỉ khả thi ở ngân sách ≥ 300 s; [E] 48 % cửa sổ được chấp nhận |
| Q-C | **Tỉ lệ explore:compress 30:70** (hiện cứng 50:50) | 1.3 | +0.1–0.3 [H] | S–M (patch cờ trong sched/run, behind flag) | S4 trên cả tấm: 36/84 ≈ 60/60 (≈ +0.5 điểm mật độ so 80/20); S1 §5: compress thêm +2.0 vs explore +1.5 ở 600→1200 s; trên block chưa đo |
| Q-D | **k=3,4,(5,6) với T lớn** (k lớn có không gian tìm kiếm lớn hơn nên hưởng lợi nhiều từ compute?) | 1.3, 1.5 | +0.0–0.4 | S (`--jobs`) | Q4a: k3/k4 không hẹp hơn k2 ở T80; tăng T có thể đảo — **giả thuyết chưa kiểm** |
| Q-E | **Lịch thích ứng theo excess** (instance excess ≤ 120 mm nhận nhiều seed/warm; excess lớn không phí) | 1.4, 1.7 | +0.2–0.5 ở cùng tổng compute [H] | M | C2 âm tính ở 100 s; S race âm tính (dự đoán sớm kém). Chỉ đáng thử khi biết n+1 gần |
| Q-F | **SIMD build (nightly) cho fork** | 1.3 | +0.2 điểm ở cùng thời gian [H] | S–M (toolchain) | S1: +35 % evals/s đo thật; rủi ro toolchain ở máy chấm (rustup nightly) |
| Q-G | **Phase B dài hơn** (`--job-frac` 0.6 + `--tail-*`) ở T lớn | 1.7 | +0.1–0.2 | S | C2: 1/62 ở 100 s; ở 300–600 s chưa đo |
| Q-H | m-gon tròn thích ứng | 1.1 | +0–0.3 (chỉ set nhiều tròn) | S | công thức 0.43 % diện tích; không có dữ liệu thực |
| Q-I | Warm global compress sau DP (I4) | 1.6 | ≈ +0.1 | S | research/10 I4: kỳ vọng thấp |

**Đã bị bác (không làm lại)**: hole-filling then recompress (R1, GHFI 0/30), meta-pieces/cặp (R2), half-height/lattice (R3), periodic block (P1 KILL, P/w ≈ 1.002), pinned neighbor H3d (0 set), block re-solve LNS (13/13 tệ hơn), seed racing (S), ML chọn cấu hình (C1: oracle +0.0022 gần như toàn nhiễu), nhiều giá trị rotation rời rạc (r4/r8/r16 không tốt hơn liên tục), k3/k4 như một giải pháp cho mật độ (Q4a).

**Thứ tự ưu tiên đề xuất (nếu vào chung kết)**: Q-A + Q-B (miễn phí, đo ngay) → Q-I2 (nếu có ≥ 300 s và 1–2 ngày dev) → Q-C/Q-D (nhỏ, cần kiểm) → Q-F. Mục tiêu hiện thực với ngân sách 600 s & vài seed: n/UB ≈ 0.86 trên eval [H].

## 4. Giả định và hạn chế
* Số "excess" lấy từ log của new (n+1 plan, thư viện hiện có; đủ 200/200 set trong per_set.json), không phải từ lần chạy mới. Ngưỡng phát hiện mini_30 ≈ 2.8·0.0162/√30 ≈ 0.008 là suy ra từ sd paired dev-200 [H].
* Thang gain của các ý tưởng là **ước lượng**; hệ số 0.87–1.0 điểm/% chiều rộng chỉ đúng khi mọi block hẹp đều; ý tưởng cục bộ (seam, tail) chỉ giảm một phần chiều dài.
* Dữ liệu time-sweep mini_30 (compare/runs.jsonl) là 1 seed; thay đổi binary giữa các lần không được ghi chắc chắn.
* Lượt D2 (research/exp_Q_quality.md) sẽ thay các ước lượng Q-A, Q-B, Q-D bằng số đo.

## 5. Phân công thực nghiệm (work packages độc lập)

Quy ước chung cho mọi gói: binary kas đóng băng vào `results/bench/<gói>/bin/kas` (bản `results/bench/dev200/bin_m9_81c0773/kas`, sha256 715a2c49…, là mốc so sánh mặc định); mọi thay đổi Rust nằm sau cờ, làm trong git worktree riêng (không đụng build mặc định); đo **cặp** (cùng instance, cùng ngân sách) vs mặc định, báo W/T/L và Σn, 0 invalid trên `kas validate` (+ node oracle nếu có); chạy từng instance một, 8 luồng (xem cột máy). Instance: **mini_30** (danh sách 30 set trong `experiments/quality/run_cfg.sh`, nguồn `results/bench/kas_m9/mini_new_s0/summary.jsonl`); nhiễu: 1 bộ/set là bình thường, ngưỡng phát hiện mini_30 ≈ 0.008 n/UB một lượt ⇒ mọi kết luận về gain < 0.008 cần ≥ 2–3 seed **hoặc** dev-200 con (60 set UB ≥ 25, nơi hiệu ứng lớn nhất). "CPU-giờ" = giờ wall × 8 lõi trên Mac. Đã chuẩn bị (CHƯA chạy, hủy theo yêu cầu): `experiments/quality/run_cfg.sh NAME TIME SEED [flags]` (resumable, ghi `results/bench/quality/NAME/summary.jsonl`) và `queue.sh`; gói WP1 có thể dùng nguyên.

| Gói | Thành phần | File/crate được sửa | Máy |
|---|---|---|---|
| WP1 | 1.3/1.4 scale compute + seeds | không sửa Rust | Mac 8 lõi |
| WP2 | 1.6 seam polish (I2) | mới: `experiments/seam/` (Python) hoặc `kas-bench/src/bin/seam.rs`; đọc `external/sparrow_lns`; không sửa kas | Mac cho thử nghiệm; offline nên 4 vCPU cũng được nhưng chậm |
| WP3 | 1.3 explore:compress + SIMD | `kas-blocks/src/run.rs`, `kas/src/main.rs` (cờ), `kas/crates/sparrow/{Cargo.toml,src/config.rs}` | Mac (so sánh cặp cần 8 lõi) |
| WP4 | 1.3/1.4/1.5 job list + k lớn + lịch thích ứng | `kas/src/sched.rs` (`plan_jobs`, `ORDER_*`, cờ trong `Config`), `kas-compose/src/lib.rs` nếu kmax > 4 | Mac |
| WP5 | 1.7 phase B ở ngân sách lớn | không sửa Rust (cờ `--tail-window --tail-seeds --tail-blocks --tail-chain --job-frac` đã có) | Mac |
| WP6 | 1.1 vòng tròn m thích ứng + robustness hidden test | `kas-core/src/model.rs` (`circle_sides`), test tròn | **Kaggle 4 vCPU OK** (hợp lệ/so sánh n tại ngân sách nhỏ) |

Tránh xung đột: WP3 và WP4 đều chạm `kas/src/main.rs` (khai báo cờ) ⇒ WP3 chỉ thêm `--explore-frac`, WP4 chỉ thêm `--kmax`/`--jobs`; làm trong 2 worktree, Opus merge tay.

### WP1 — Quy luật compute × seed (không code)
* **Mục tiêu**: đo trần chất lượng của pipeline hiện tại theo thời gian và theo "sâu vs rộng" (1 lượt dài vs best-of-nhiều lượt ngắn), để quyết định cách dùng ngân sách ở chung kết.
* **Giả thuyết [H]**: mỗi lần gấp đôi ngân sách ≈ +0.003 n/UB (+0.0027..0.0056 theo time-sweep §2) ⇒ 300 s ≈ +0.005, 600 s ≈ +0.008 so với 100 s (0.851–0.853 mini_30); best-of-3 lượt 100 s (cùng compute 300 s) so với 1 lượt 300 s: không biết trước, đây là câu hỏi chính (S race: best-of-n full-length +0.4–0.9 % chiều rộng).
* **Thiết kế**: mini_30, cùng binary đóng băng; cấu hình `t100` seed 0/1/2, `t300` seed 0/1, `t600` seed 0 (+ tùy chọn `t300 --no-k34 --no-tail` để biết k3/k4 và tail có còn đáng ở T lớn). So sánh cặp: t300_s0 vs t100_s0 (cùng seed khác budget); best-of-3 t100 vs t300_s0 (cùng compute); best-of-2 t300 vs t600_s0 (cùng compute). Chỉ số: Σn, n/UB, W/T/L, kèm mean ρ=n·A/(xmax·1500) (kháng lượng tử hóa) và excess log.
* **Kill / quyết định**: nếu t600 − t100 < +0.003 (trong nhiễu) ⇒ pipeline đã bão hòa, bỏ hướng "chỉ thêm giờ" và dồn công vào WP2/WP3/WP4. Nếu best-of-3(100 s) ≥ t300 ⇒ ưu tiên chạy nhiều lượt ngắn (khai thác seed) thay vì 1 lượt dài.
* **CPU-giờ**: t100 0.83 h wall ×3 + t300 2.5 h ×2 + t600 5 h = 12.5 h wall ≈ **100 CPU-giờ** (tối thiểu 9 h wall nếu bỏ t100_s2 và t300_s1; tùy chọn base t300 +2.5 h).
* **Máy**: cần Mac 8 lõi; `--threads 4` thay đổi cấu hình job (T 4–7 → 2–3 job) nên không so sánh được với dữ liệu hiện có.

### WP2 — Seam-window polish (I2), bước hậu xử lý ngoài kas
* **Mục tiêu**: giảm xmax bằng cách nén lại ~10–12 vùng ±60–100 mm quanh biên block (pinned neighbours), cộng dồn tiết kiệm; lấy n+1 khi tổng tiết kiệm ≥ excess.
* **Giả thuyết [H]**: ≥ 3–5 mm/seam ⇒ +0.4–1.0 n/UB; bằng chứng ủng hộ: seam excess đo được 1.6 ρ-điểm ≈ 8.3 mm/biên, H3d thu 4–13 mm/biên ở 8–40 s (một phía), 48 % cửa sổ L4b được chấp nhận. Bằng chứng chống: L4b ≈ 25 mm/300 s/cửa sổ; P1/H3d 0 set +1.
* **Thiết kế**: bước 1 (kill test rẻ, 3 set × 12 seam × 1 vòng ≈ 3 giờ-lõi... ước 10–15 phút wall với 8 luồng): lấy output kas t100 hiện có (`results/bench/kas_m9/mini_new_s0/`), suy block từ thứ tự placement (như `experiments/dev200/common.infer_blocks`), pinned compress mỗi cửa sổ 10–15 s (`external/sparrow_lns`, SEP 1.0015), đo mm tiết kiệm/seam. Go nếu median ≥ 3 mm; kill nếu < 1.5 mm. Bước 2 nếu go: 8 set có excess ≤ 120 mm, 2 vòng quét ở ngân sách 300 s thêm; thành công = số set chuyển +1 (kỳ vọng 1–3/8). Chỉ số: Δxmax (mm), +1 kit, validate chính xác sau mỗi chấp nhận.
* **Kill criterion**: median < 1.5 mm/seam hoặc 0/8 chuyển ở 300 s.
* **CPU-giờ**: bước 1 ≈ 2; bước 2 ≈ 8 set × 300 s × 8 luồng ≈ 5 CPU-giờ ⇒ **≈ 7–10 CPU-giờ**.
* **Máy**: bước 1 chạy được trên Kaggle 4 vCPU (offline, cửa sổ độc lập); bước 2 cũng được nhưng ×2 thời gian wall. Cần build `external/sparrow_lns` (cargo 1 phút).

### WP3 — Tỉ lệ explore:compress và build SIMD cho sparrow fork
* **Mục tiêu**: (a) cờ `--explore-frac f` (hiện cứng 0.5) và (b) build nightly `simd` của fork để có +35 % evals/s; đo xem đạt chiều rộng block hẹp hơn ở cùng thời gian.
* **Giả thuyết [H]**: (a) 0.3 (30:70) ≥ 0.5 vì compress là phần ăn lợi lúc muộn (S1: 600–1200 s compress +2.0 điểm vs explore +1.5; S4 cả tấm 36/84 ≈ 60/60 và +0.5 điểm mật độ so 80/20), ⇒ +0.1–0.3 điểm n/UB; (b) +35 % evals ≈ −0.2 % chiều rộng ≈ +0.2 điểm. Chống: S4 trên cả tấm không phân biệt 60/60 với 36/84; trên block chưa đo.
* **Thiết kế**: bước 1 dùng `blk batch` (đã có `--t`, seed, `--workers 2 --jobs 4`; xem exp_S_race: 6 set × k{1,2} × 8 seed) đo **chiều rộng block** ở T80 cho explore-frac ∈ {0.3, 0.5, 0.7}, 6 set × k{1,2} × 4 seed = 144 run × 80 s ≈ 1.1 h wall / ... ; metric = log-tỉ lệ chiều rộng so với 0.5 (paired theo set/k/seed), CI bootstrap. Bước 2 nếu go (≥ 0.4 % hẹp hơn): mini_30 t100 hai seed. (b) tương tự: đo evals/s và chiều rộng ở T80, sau đó mini_30.
* **Kill**: |Δ chiều rộng| < 0.2 % (nhiễu seed cv ≈ 0.7 %, cần n ≥ 24 cặp).
* **CPU-giờ**: bước 1 ≈ 144 × 80 s × 2 luồng/4 job song song ≈ 2.5 h wall ≈ **20 CPU-giờ**; bước 2 ≈ 2 × 0.83 h × 8 = **13 CPU-giờ**.
* **Máy**: bước 1 đo chiều rộng block một mình nên chạy được trên 4 vCPU (2 job × 2 worker); SIMD cần toolchain nightly (kiểm tra cài được trên máy đích). Bước 2 cần Mac.

### WP4 — Job list ở ngân sách lớn, k lớn, lịch thích ứng
* **Mục tiêu**: tìm cách dùng 300–600 s cho kết quả tốt hơn "kéo dài mọi thứ": (i) thêm seed cho k1/k2 (8 job khi T ≥ 16 theo `plan_jobs`), (ii) khối k=5,6 (DP kmax), (iii) lịch: instance có excess ≤ 120 mm sau T/3 nhận seed/slot thêm.
* **Giả thuyết [H]**: (i) +0.3–0.5 (best-of-n seeds, E); (ii) k lớn nhiều khả năng hưởng lợi từ T lớn nhưng Q4a: k3/k4 không đặc hơn k2 ở T80 ⇒ +0–0.4, rủi ro cao; (iii) +0.2–0.5 ở cùng tổng compute nhưng C2 và S race âm tính ở 100 s ⇒ chỉ thử khi WP1 cho thấy còn dư địa.
* **Thiết kế**: cờ `--jobs k2s0,k1s0,k3s0,k4s0,k2s1,k1s1,k3s1,k4s1` ở `--threads 16` oversubscribe? **không** (E1: oversubscription chưa đo); thay vào đó chạy tuần tự 2 vòng phase A (cần `--rounds 2` trong sched.rs, mới). Đo trên mini_30 ở 300 s và 600 s, cặp vs t300/t600 mặc định của WP1 (nhập kết quả WP1, không tự chạy lại), 2 seed. Với kmax: thêm `--kmax 6` (kiểm tra DP/assemble tuyến tính theo k) và bước đo chiều rộng block k5,k6 bằng `blk` trước (rẻ).
* **Kill**: k5/k6 rộng/kit > k2 +0.5 % ở T300 ⇒ bỏ (ii); (i)/(iii) < +0.003 n/UB cặp trên 2 seed ⇒ bỏ.
* **CPU-giờ**: ≈ 2 seed × (2.5 + 5 h) × 8 = **120 CPU-giờ** nếu đủ; có thể rút 1 seed, 300 s: ≈ **20 CPU-giờ** cho bản tối thiểu.
* **Máy**: Mac (cùng lý do WP1).

### WP5 — Phase B/tail ở ngân sách lớn
* **Mục tiêu**: C2 âm tính ở 100 s (1/62); kiểm tra lại với 300–600 s và `--job-frac` 0.6 để phase B dài ≥ 100 s, `--tail-seeds --tail-blocks 3 --tail-chain`.
* **Giả thuyết [H]**: nếu phase B có 100–240 s thay vì 17 s, ca excess ∈ (30, 120] mm (31 % set, 63/200) chuyển ~10–20 % ⇒ +0.1–0.3; LNS 300 s đã thu 1/8 ⇒ cận trên thấp. Chống: C2 targeted 49/63 nhưng chuyển 1; warm co 0.01–0.08 %.
* **Thiết kế**: 63 set near-miss của C2 (`experiments/c2/instances.json`) hoặc mini_30 + dev-200 subset excess ≤ 120 mm; so sánh `--time 300 --job-frac 0.8` (mặc định) với `--job-frac 0.5 --tail-window 0.02 --tail-seeds --tail-blocks 3 --tail-chain` cùng 300 s; ghi nhận commit/thời điểm. Chỉ số: số set chuyển +1, W/T/L.
* **Kill**: ≤ 1 chuyển / 20 near-miss ở 300 s.
* **CPU-giờ**: 20 set × 300 s × 2 cấu hình × 8 = **≈ 27 CPU-giờ** (3.3 h wall).
* **Máy**: Mac.

### WP6 — Vòng tròn m thích ứng + robustness cho hidden test
* **Mục tiêu**: giảm overhead 0.43 % của proxy 48-gon bằng m theo bán kính/tỉ lệ; bổ sung test ngoài phân phối (30 type, 256 đỉnh, tròn lớn r ≈ 749, đơn type).
* **Giả thuyết [H]**: +0–0.3 điểm trên set nhiều tròn; không ảnh hưởng dev/eval (không có tròn). Giá trị chính là độ bền (0 invalid, không timeout) cho hidden test.
* **Thiết kế**: `data/synthetic_circles` (20 set) + `data/synthetic_q0` (18 set), m ∈ {32, 48, 64, 96} bằng cờ `--circle-sides`; so sánh cặp ở `--time 60`, chỉ số n, hợp lệ cả 3 checker; thêm 10 set tổng hợp mới (30 type, 256 đỉnh). Kill: m ≠ 48 không tăng Σn trên ≥ 3 set.
* **CPU-giờ**: 38 set × 60 s × 4 cấu hình ≈ 2.5 h wall ≈ **20 CPU-giờ**.
* **Máy**: chạy được trên Kaggle 4 vCPU (so sánh cặp nội bộ cùng máy; số n tuyệt đối sẽ khác Mac).

### Thứ tự gợi ý
WP1 chạy trước (không code, quyết định các gói còn lại: nếu bão hòa ⇒ ưu tiên WP2/WP3); WP2 bước 1 và WP6 chạy song song với WP1 trên máy khác (nhẹ); WP3/WP4/WP5 đợi khe Mac. Tổng CPU-giờ tối thiểu ≈ 100 (WP1) + 10 (WP2) + 33 (WP3) + 20 (WP4 min) + 27 (WP5) + 20 (WP6) ≈ **210 CPU-giờ** (~26 h wall trên 8 lõi nếu tuần tự).
