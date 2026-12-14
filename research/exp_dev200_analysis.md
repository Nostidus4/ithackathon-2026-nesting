# exp_dev200_analysis — kas "new" vs "base" trên dev200 (seed 0, --time 100) (2026-12-15)

Dữ liệu: `results/bench/dev200/s0/summary.jsonl` (400 run + ALLDONE), `{new,base}/<set>.json|.log`, input `data/official_repo/train/<set>.json`.
Nhãn: **[M]** đo trong phân tích này (script đã chạy) · **[E]** từ thí nghiệm trước · **[H]** giả thuyết/ước lượng. Mọi con số [M] đến từ các script single-thread, `nice -n 15`, không chạy solver.

Tái lập (từ repo root):
```
PYTHONPATH=src .venv/bin/python experiments/dev200/features.py   # -> results/bench/dev200/analysis/features.json
PYTHONPATH=src .venv/bin/python experiments/dev200/analyze.py    # -> per_set.json, classes.json, report.txt
.venv/bin/python experiments/dev200/analyze2.py                  # subgroup + timing   -> report2.txt
.venv/bin/python experiments/dev200/analyze3.py                  # density + near-miss -> report3.txt
```
(`common.py` = parser log/summary + suy luận block từ thứ tự output.)

Kiểm tra tính hợp lệ: cả 400 run `rc=0`, `rust_validate.valid=true`, và `n` trong log "done" == `rust_validate.n` (danh sách bất thường rỗng). Wall lấy từ log: new = 97.1 s (mọi set), base = 80.1 s (max 80.2). Không set nào đạt UB (n = UB không xảy ra ở cả hai config).

## 1. Kết quả paired trên 200 set [M]

| | Σn | mean n/UB | ghi chú |
|---|---|---|---|
| new | **3797** | **0.84381** | Σ UB = 4485 |
| base | 3793 | 0.84360 | |
| max(new,base) (portfolio) | 3805 | 0.84598 | xem §4 |

* W/T/L (new so với base): **12 / 180 / 8** (180 set hoà đúng n).
* Hiệu n/UB paired (new − base): **+0.00020** (= +0.02 điểm %), bootstrap 95 % CI (10 000 resample, seed 12345) **[−0.00210, +0.00239]**; hiệu theo kit: +0.020 kit/set, CI [−0.025, +0.065].
* Sign test hai phía (bỏ hoà): 12 vs 8, **p = 0.503**; Wilcoxon signed-rank p = 0.837.
* sd của hiệu paired = 0.0162 → se = 0.00114; với 200 set chỉ phát hiện được |hiệu| ≳ 0.0032 (≈ 0.3 điểm n/UB, power 80 %).
* **Kết luận: new KHÔNG tốt hơn base một cách có ý nghĩa thống kê** (điểm ước lượng +0.02 điểm, hoàn toàn trong nhiễu). Cũng không có bằng chứng base tốt hơn.

Theo UB (hiệu n/UB, new − base): UB<25 (130 set) −0.0012 (3W/5L), UB ≥ 25: +0.0028 (70 set, 9W/3L, CI [−0.0001, +0.0058], sign p = 0.146) — gợi ý nhưng chưa chứng minh được (subgroup đặt sau khi thấy dữ liệu).

| UB | sets | new | base | diff | W/T/L |
|---|---|---|---|---|---|
| <15 | 44 | 0.8371 | 0.8383 | −0.0012 | 1/42/1 |
| 15–24 | 86 | 0.8406 | 0.8417 | −0.0012 | 2/80/4 |
| 25–39 | 58 | 0.8515 | 0.8485 | +0.0030 | 8/47/3 |
| ≥40 | 12 | 0.8545 | 0.8526 | +0.0019 | 1/11/0 |

## 2. Vì sao mỗi config thua ở đâu [M]

**Log chỉ cho**: dòng fallback, `plan`, mốc `commit n=…` (thời điểm, n), dòng `phase B: n=… excess=… mm`, dòng `done`. **Thành phần/k của các block không được log**; tôi suy ra block từ thứ tự placement (block k kit = k·Q placement, set_id ∈ [a, a+k−1]; `common.infer_blocks`, kiểm tra phủ hết 400 output) rồi lấy độ rộng từng block = maxx − minx. Seed/job (k1s1 hay k2s0…) của từng block **không suy ra được** → không tách "seed noise" khỏi "mất seed thứ 2" ở mức từng set; chỉ tách được ở mức quần thể (xem dưới).

Thành phần cuối cùng (kit share) [M]: new k1 29.2 %, k2 34.7 %, k3 22.0 %, k4 14.2 % (k3/k4 xuất hiện ở 52/27 set; 71/200 set dùng ≥1 block k3/k4); base k1/k2 (không có k3/k4). Độ rộng/kit trung bình: new k1 406.1, k2 289.6, k3 273.3, k4 244.5 mm; base k1 406.6, k2 262.1 (khác tập set nên chỉ tham khảo). Trong 43 layout của new có cả k12 lẫn k34, block k3/k4 hẹp hơn k1/k2 trung bình **0.95 %/kit**.

Timeline: sau phase A (t=80 s) new có Σn = 3791 (mean n/UB 0.84268), base 3793 (0.84360) → **new thua −2 kit sau phase A, phase B (tail) cộng +6 kit ở 6 set → +4 kit cuối**. Tail chỉ có thể cộng (dùng thời gian dư sau phase A, ngân sách job phase A = 80 s ở cả hai config).

### 2a. 8 set new < base (new thua)
| set | UB | new | base | kit k3/k4 trong new | n/kit rộng k12: new vs base (mm) | new commit cuối / base commit cuối (s) |
|---|---|---|---|---|---|---|
| 258 | 36 | 31 | 32 | 0 | 193.1 / 186.8 (+3.4 %) | 9 / 56 |
| 408 | 20 | 16 | 17 | 0 | 371.1 / 352.8 (+5.2 %) | 5 / 54 |
| 499 | 8 | 6 | 7 | 0 | 910.9 / 857.2 (+6.3 %) | 2 / 57 |
| 680 | 18 | 15 | 16 | 0 | 390.8 / 375.0 (+4.2 %) | 2 / 37 |
| 718 | 15 | 12 | 13 | 0 | 485.4 / 460.5 (+5.4 %) | 2 / 52 |
| 810 | 27 | 23 | 24 | 0 | 258.0 / 249.0 (+3.6 %) | 3 / 60 |
| 858 | 37 | 29 | 30 | 0 | 204.4 / 199.4 (+2.5 %) | 2 / 17 |
| 982 | 22 | 18 | 19 | 0 | 331.7 / 315.2 (+5.2 %) | 2 / 64 |

Phân loại (counterfactual n ∝ 1/độ-rộng-trung-bình-mỗi-kit; `analyze.py`):
* (a)/(b) **chênh độ rộng block k1/k2** (cùng k, khác seed/job): **8/8** (script: 7 "a_seed_noise_k12" + 1 "d_other" = set 499, UB = 8, cũng k1-only, new rộng hơn 6.3 % → thực chất cùng loại; tôi gộp = 8).
* (c) tail/phase B: **0/8** (phase B không cộng kit nào ở các set này, và về nguyên tắc không thể làm hại).
* (d) khác: 0 (sau khi gộp 499).
* Tách (a) và (b): ở **cả 8 set** layout cuối của new không có block k3/k4 nào, tức hai job k3s0/k4s0 "trắng tay", trong khi base có bốn job k1/k2 (hai seed mỗi k) và commit cuối muộn (≥17 s, 7/8 ≥ 37 s) còn new dừng sớm (≤9 s) — khớp với cơ chế **(b) k3/k4 chiếm chỗ seed thứ hai k1/k2**. Bằng chứng quần thể: trên 129 set mà new không dùng k3/k4, độ rộng/kit của new rộng hơn base **+0.357 %** (CI bootstrap [+0.12, +0.61] %), sd 1.42 %; từ sd này suy ra σ độ rộng/1 run ≈ 1.00 %, kỳ vọng best-of-2 hẹp hơn 1 seed = 0.57 % — cùng bậc với +0.36 % quan sát được. Ngược lại trên 71 set có k3/k4, new **hẹp hơn** base −0.377 % [−0.72, −0.06]. Vậy hiệu ứng (b) có thật nhưng nhỏ (~0.4 % độ rộng ≈ 0.3 điểm n/UB), còn từng set thua cụ thể là nhiễu seed lớn (2.5–6 %) chồng lên.
* Lưu ý selection: chia nhóm theo "new có dùng k3/k4 hay không" là điều kiện hậu-điều-trị (nhóm có k34 được chọn vì k34 tình cờ tốt) nên các hiệu trong từng nhóm (−6 kit ở 129 set không-k34; +10 kit ở 71 set có-k34; tổng +4) là một phép kế toán, không phải hai thí nghiệm độc lập.

### 2b. 12 set new > base (new thắng)
| set | UB | new/base | cơ chế |
|---|---|---|---|
| 409, 414, 445, 596, 693, 801, 903 | 14–44 | +1 mỗi set | **(b) k3/k4 block quyết định** (409: 40/40 kit trong k4; 445: k4; 596, 903: k3 toàn bộ; 414, 693: ≥ 90 % k3/k4; 801: 32/34 k4) — block k3/k4 hẹp hơn k2 của base 2.0–5.4 %/kit |
| 193, 504 | 27, 28 | +1 | **(c) tail/phase B**: sau phase A new = base−0 (23, 24) rồi phase B +1 (excess logged 52 mm, 20 mm) |
| 281, 412, 562 | 16, 25, 33 | +1 | (a) nhiễu seed (281: k1-only, new hẹp hơn base 5.5 %; 412, 562: k2 + chỉ 3 kit k3) |

Tóm lại: **12 thắng = 7 (b) + 2 (c) + 3 (a)**; **8 thua = 8 (a/b, thiếu seed thứ hai)**. Hoà 180/200 set (90 %) → hai config gần như cho cùng n; khác biệt nằm ở ±1 kit ở 10 % set.

### 2c. Phase B (tail) [M]
Phase B cộng +6 kit ở 6 set (= +0.0014 n/UB toàn tập, hiệu duy nhất không âm). Hiệu quả tập trung ở set mà `excess` (mm vượt 6000 mà plan n+1 kit rẻ nhất cần, log "next plan excess") nhỏ: excess ≤ 30 mm: 18 set, phase B chuyển 5; 30–60 mm: 19 set, chuyển 1; > 60 mm: 163 set, chuyển 0. Median excess = 143 mm = 2.39 % của 6000.

Mean n/UB theo thời gian (kit đã có ở t): new 0.8182 (5 s), 0.8227 (10 s), 0.8272 (20 s), 0.8323 (40 s), 0.8406 (60 s), 0.8427 (80 s), 0.8438 (97 s); base 0.8199, 0.8241, 0.8287, 0.8355, 0.8429, 0.8436 (80 s). Median thời điểm commit cuối chỉ 7.9 s (new)/6.3 s (base) nhưng đuôi dài (p90 = 50 s/48 s); 152/200 (new) set đã đạt n cuối ở t ≤ 40 s — nhưng trung bình vẫn tăng +0.010 từ 40 s → 80 s do ~25 % set còn tiến triển muộn.

## 3. KAS yếu ở đâu [M]

Phân bố n/UB (quantile 0/5/10/25/50/75/90/100): new 0.750/0.793/0.800/0.8235/0.8462/0.8644/0.8824/0.9091; base gần giống (0.769/0.793/0.800/0.823/0.846/0.864/0.882/0.909). 9 set có best-of-two < 0.80, 39 set < 0.82, 25 set ≥ 0.88. Mật độ ρ = n·A_kit/(xmax·1500) của best-of-two: mean 0.8282, sd 0.025.

Tương quan Spearman (best-of-two), n = 200:

| feature | ρ với n/UB | ρ với mật độ ρ |
|---|---|---|
| concavity (A/hull) | **+0.44** (p 6e-11) | **+0.52** |
| UB | +0.18 (p 0.011) | +0.49 |
| kit area (% sheet) | −0.19 | −0.49 |
| max piece area / kit area | +0.26 | **+0.55** |
| max bbox dim / 1500 | +0.16 | – |
| #types | −0.04 (ns) | −0.16 |
| pieces/kit Q | 0.00 (ns) | −0.15 |
| tail-gap (new) | −0.16 | – |

(big_share = phần diện tích kit có bbox > 750 mm: hằng số 0 ở cả 200 set — không có mảnh nào lớn hơn nửa chiều cao tấm, nên "mảnh lớn gây block xấu" không áp dụng ở dev200; max bbox ≈ 0.3·1500 mọi set.)
OLS chuẩn hoá (n/UB ~ 1/UB, Q, types, maxdim, concav, kit_frac) R² = 0.45; hệ số lớn nhất: kit_frac −0.21, 1/UB +0.19 (hai đại lượng cộng tuyến, cùng đo "UB nhỏ").

Theo UB (best n/UB; mật độ): UB<12: 0.843 (sd 0.041; ρ=0.807, 25 set); 12–19: 0.836 (ρ=0.8175, 62 set); 20–29: 0.850 (ρ=0.835); ≥30: 0.856 (ρ=0.844, 48 set). Mật độ thấp ở UB nhỏ (ρ 0.807–0.818 so với 0.844): nhiều dải bị "lãng phí" ở viền (seam/edge, xem research/10) được chia cho ít kit hơn, và hạt lượng tử 1/UB = 0.11 (UB<12) làm n/UB nhảy 0.1.

Bottom-20 theo best n/UB (set, UB, n_new, n_base, best/UB, Q, types, kit % tấm, concav, tail-gap %):

| set | UB | n | n/UB | Q | types | kit % | concav | tailgap % |
|---|---|---|---|---|---|---|---|---|
| 974 | 13 | 10/10 | 0.769 | 35 | 15 | 7.69 | 0.867 | 6.3 |
| 798 | 13 | 10/10 | 0.769 | 28 | 14 | 7.57 | 0.890 | 7.6 |
| 512 | 9 | 7/7 | 0.778 | 39 | 16 | 10.71 | 0.893 | 5.6 |
| 806 | 9 | 7/7 | 0.778 | 29 | 15 | 10.72 | 0.894 | 7.5 |
| 287 | 14 | 11/11 | 0.786 | 18 | 7 | 7.00 | 0.892 | 6.4 |
| 448 | 19 | 15/15 | 0.789 | 17 | 10 | 5.24 | 0.899 | 4.9 |
| 245 | 19 | 15/15 | 0.789 | 20 | 10 | 5.23 | 0.868 | 4.9 |
| 979 | 24 | 19/19 | 0.792 | 18 | 7 | 4.13 | 0.850 | 4.2 |
| 181 | 29 | 23/23 | 0.793 | 30 | 13 | 3.38 | 0.833 | 3.6 |
| 397 | 20 | 16/16 | 0.800 | 24 | 11 | 4.98 | 0.872 | 4.8 |
| 341 | 10 | 8/8 | 0.800 | 37 | 16 | 9.48 | 0.882 | 10.9 |
| 888 | 15 | 12/12 | 0.800 | 23 | 10 | 6.53 | 0.908 | 6.3 |
| 83 | 10 | 8/8 | 0.800 | 40 | 15 | 9.83 | 0.891 | 7.7 |
| 212 | 15 | 12/12 | 0.800 | 34 | 16 | 6.57 | 0.877 | 6.5 |
| 583 | 10 | 8/8 | 0.800 | 39 | 16 | 9.18 | 0.883 | 5.0 |
| 954 | 15 | 12/12 | 0.800 | 32 | 16 | 6.60 | 0.861 | 6.8 |
| 48 | 10 | 8/8 | 0.800 | 19 | 7 | 9.80 | 0.881 | 8.7 |
| 795 | 15 | 12/12 | 0.800 | 38 | 16 | 7.40 | 0.869 | 7.4 |
| 968 | 10 | 8/8 | 0.800 | 31 | 15 | 9.94 | 0.856 | 11.7 |
| 853 | 41 | 33/33 | 0.805 | 18 | 6 | 2.41 | 0.839 | 2.9 |

Chẩn đoán: bottom-20 có UB trung vị 14 (14/20 set có UB ≤ 16), mật độ trung bình 0.790 so với 0.828 toàn tập, concavity 0.875 (toàn tập 0.885), max-piece 9.1 % kit vs 13.7 %. Phần lớn là **rounding + UB nhỏ**: kit chiếm 5–11 % tấm, n+1 cần thêm 5–12 % chiều dài (tail-gap) nên n kẹt ở 0.8·UB (8/10, 12/15, 7/9…). Ở UB nhỏ mỗi kit = 7–11 điểm n/UB nên 1 kit lệch là đủ để vào bottom-20. Xếp theo **mật độ** (không bị lượng tử) thì 20 set thấp nhất (ρ 0.768–0.792) có UB trung bình 13.2 (toàn tập 22.4), concavity 0.875 vs 0.885, Q 31 vs 25, max-piece 8.1 % vs 13.7 % kit — tức set nhiều mảnh nhỏ/nhiều type và ít mảnh chủ lực cho block hiệu quả kém (khớp [E] research/10: mảnh nhỏ chịu phần lãng phí không tương ứng). Hai set UB lớn trong bottom-20 (181: concav 0.833, 853: 0.839) là trường hợp concavity thấp. Ba tercile concavity cho ρ = 0.816 / 0.824 / 0.845 (biên 0.78–0.881–0.896–0.937): ~3 điểm mật độ giữa nhóm lõm nhất và nhóm lồi nhất.

## 4. Mức tốt nhất đạt được hiện tại và near-miss [M]

* Portfolio max(new, base): **Σn = 3805, mean n/UB = 0.84598** (+0.0022 so với new, +0.0024 so với base; new thắng 12, base thắng 8, hoà 180). Đây là cận mà "2× tài nguyên" (hai config song song hoặc thêm seed) có thể cho: ≈ +0.2 điểm n/UB. Khớp kỳ vọng nhỏ của best-of-2 seed (§5).
* **Near-miss, ước lượng từ log (tốt hơn)**: dòng phase B của new cho `excess` (mm cần thêm trên 6000 để lắp n+1 kit từ thư viện block hiện có, DP): quantile 0/10/25/50/75/90/100 = 0.6/33/76/143/247/387/808 mm. Số set cách n+1 trong:
  | excess ≤ | % của 6000 | sets (/200) | n/UB tăng nếu chuyển hết |
  |---|---|---|---|
  | 30 mm | 0.5 % | 18 | +0.0034 |
  | 60 mm | 1.0 % | 37 | **+0.0087** |
  | 90 mm | 1.5 % | 61 | +0.0140 |
  | 120 mm | 2.0 % | 81 | **+0.0189** |
  | 180 mm | 3.0 % | 121 | +0.0271 |
  Tức block hẹp hơn đều 1 % sẽ thêm ≈ 0.87 điểm n/UB (xấp xỉ [E] "1 % ≈ +1 điểm"), 2 % ≈ +1.9 điểm.
* Ước lượng thô từ xmax (script yêu cầu: shrink = (xmax·(n+1)/n − 6000)/6000): cho kết quả **bi quan** — thu 1 % chỉ thêm 0 kit, 2 % thêm 2 kit (new)/8 (base), 3 % thêm 31/35, 5 % thêm 113/116 kit; median shrink cần cho +1 kit = 4.78 % (quantile 10 % = 2.6 %). Lý do: xmax·(n+1)/n giả định kit thứ n+1 rộng bằng kit trung bình kể cả khe seam/tail, trong khi DP chọn tổ hợp block rẻ nhất cho n+1 (excess median chỉ 2.4 %). Tôi coi số từ log (excess) là đúng hơn và nêu số xmax chỉ như cận trên của độ khó.
* Đếm khoảng cách theo best-of-two (xmax-based) cũng bi quan tương tự (1 %: +0 kit; 2 %: +2; 3 %: +30).
* Tính rời rạc: 42 set có n = UB−2, 12 set n = UB−1 (không set nào đạt UB).

## 5. Khuyến nghị

**Config mặc định chính thức: giữ `new`** (k2s0,k1s0,k3s0,k4s0 + tail), với lý do dựa trên số:
1. Không có bằng chứng base tốt hơn: +4 kit, +0.02 điểm, p = 0.50 (không thể phân biệt, đúng như dự báo [E] exp_kas_m9 "suggestive, not established").
2. Bóc tách: phase A thuần mất −2 kit so với base (k3/k4 chiếm chỗ seed hai: 8 set thua, độ rộng k1/k2 +0.36 %), k3/k4 thắng 7 set, **tail cộng +6 kit** (chắc chắn không âm). Gain của new đến từ tail và từ các set có block k3/k4; thua mất do thiếu seed thứ hai. Hai hiệu ứng triệt nhau ~ 0.
3. Lai `k2s0,k1s0,k1s1,k3s0` (+tail) **không được kỳ vọng tốt hơn** [H]: nó khôi phục ~½ seed hai (nửa số 8 thua), nhưng bỏ k4 (3–4 trong 7 thắng của k34 liên quan k4: 409, 445, 801, một phần 693) → kỳ vọng ~ 0, không đáng đổi cấu hình khi chưa có bằng chứng; chỉ nên thử nếu còn quỹ chạy (200 set ≈ 2 h), và phải đo bằng paired ≥ 2 seed vì mức phát hiện tối thiểu 0.3 điểm.
4. Rủi ro vận hành: new chạy 97.1 s (mọi set) trên ngân sách 100 s → dư 2.9 s; base 80 s dư 20 s. Nếu giới hạn thời gian cứng là 100 s thì cần xác nhận lề này chịu được tải máy chấm.

**Một thay đổi đơn lẻ có khả năng nâng n/UB nhất trong 100 s/8 core** [H]: dùng thời gian phase B (hoặc sớm hơn, khi job k1/k2 đã dừng cải thiện) để nén có mục tiêu các block trong plan n+1 cho nhóm set **excess ∈ (30, 120] mm (63 set, 31 %)**; hiện chỉ chuyển 1/63 (nhóm ≤ 30 mm chuyển 5/18 = 28 % dù chỉ 17 s). Mỗi kit chuyển ở nhóm này trị giá +0.0155/63 ≈ +0.00025 n/UB mỗi set → nếu tăng tỉ lệ chuyển lên ~20 % (13 kit) thì ≈ **+0.003 n/UB (+0.3 điểm)**, ngang mức phát hiện tối thiểu (0.32 điểm) của 200 set paired. Bằng chứng ủng hộ: (i) tail đã chứng minh chuyển được set ≤ 30 mm; (ii) mean n/UB còn tăng 0.010 từ 40 → 80 s nên block còn dư địa nén; (iii) 1 % block hẹp ↔ +0.87 điểm. Bằng chứng chống: nhóm 30–120 mm cần 0.5–2 % co block (đã tới ranh giới độ lệch seed σ = 1 %), và 17 s warm-compress chưa từng chứng minh ở độ rộng đó (0/44 ở 60–120 mm). Phương án thay thế "thêm seed": best-of-2 → 0.57 % hẹp hơn (≈ +0.5 điểm), best-of-4 → 1.0 % (+0.9 điểm), best-of-8 → 1.4 % (+1.2 điểm) theo σ = 1.0 % [M] + hệ số 0.87 điểm/%, nhưng cần ×2–×8 CPU; portfolio thực nghiệm 2-config chỉ cho +0.22 điểm, thấp hơn dự báo 0.5 do lượng tử hoá n. Trên 8 core hiện tại chỉ có thể lấy seed bằng cách rút từ ngân sách k3/k4 — chính là hoán đổi bị đo ở §2 (≈ 0). **Kết luận trung thực: không có thay đổi nào đã được chứng minh đo được; ứng viên tốt nhất (nén có mục tiêu cho near-miss 30–120 mm) có kỳ vọng ≲ +0.3 điểm, tương đương ngưỡng nhiễu của dev200, nên cần ≥ 2 seed paired mới xác nhận được.**

## Phụ lục — lưu ý và giới hạn
* Block suy ra từ thứ tự output; thuật toán cho phủ kín 400 output (assert không lỗi) nhưng seed/job gốc của block không có trong log → (a) và (b) chỉ tách ở mức quần thể.
* Counterfactual n ∝ 1/độ-rộng-mỗi-kit bỏ qua tính rời rạc của DP; dùng để phân loại, không phải dự báo.
* Wall bị đảo bởi macOS sleep ở 3 run đã được thay bằng giá trị trong log ("wall=").
* File: `experiments/dev200/{common,features,analyze,analyze2,analyze3}.py`; kết quả thô `results/bench/dev200/analysis/{features.json,per_set.json,classes.json,report.txt,report2.txt,report3.txt}`.
