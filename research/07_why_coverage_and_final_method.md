# 07 — Vì sao độ phủ chưa cao, và lập luận cho thuật toán cuối (v1, 2026-12-13 23:45)

Trạng thái: **v1** dựa trên mọi thí nghiệm đến 23:30. Mục L5 (trần chất lượng) chờ run 20 phút qua đêm; mục L6 (ablation chính thức nhiều seed, eval 800 set) là kế hoạch.
Ký hiệu: **[E]** bằng chứng thực nghiệm (file nguồn) · **[D]** suy diễn toán học · **[H]** giả thuyết chưa kiểm.
Mọi số đo trên mini_30, 120 s/instance trừ khi ghi khác; nhiều run chịu tải CPU (load 4–190) ⇒ là cận dưới.

---

## L0. Mô hình định lượng: n/UB phụ thuộc vào gì

Gọi ρ = mật độ đạt được trong phần chiều dài đã dùng, c = L·W / A_bộ (số bộ "liên tục"), UB = ⌊c⌋.

[D] n = ⌊ρ_eff · c⌋ với ρ_eff là mật độ hiệu dụng trên toàn tấm 6000 (gồm cả đuôi trống). Do đó

  n/UB ≈ ρ_eff · c/⌊c⌋ − (phần lẻ bị làm tròn)/UB.

Hệ quả:
1. **Mục tiêu n/UB ≥ 0.90 đòi hỏi ρ_eff ≈ 0.89–0.91** (vì c/⌊c⌋ ≈ 1.02–1.05 bù lại phần mất do làm tròn ~0.5 bộ). Đây là mức ngang **kỷ lục thế giới trên TROUSERS (91.7%, 20 phút, 64 mảnh, không có khe)** [E: 04b, Gardeyn 2025 Table 2].
2. Với instance nhỏ (UB ≤ 12) mỗi bộ = 8–14% n/UB ⇒ cực kỳ "bậc thang"; ở instance lớn (UB > 30) mỗi bộ ≈ 2.5–3%.
3. [E: sparrow_ref] Làm tròn xuống số bộ nguyên tốn trung bình ≈ 0.034 n/UB (mật độ liên tục 0.837 vs n/UB thực 0.803).

## L1. Vải thừa nằm ở đâu [E: results/bench/waste_decomposition.csv]

| Nguồn | Tỉ lệ | Có thể giảm? |
|---|---|---|
| Khe dao 1 mm (chu vi × 0.5 / A_bộ) | ~1.6% | Không (luật) |
| Đuôi vải trống (6000 − x_max) | 1–3% | Có — chính là phần lẻ của bộ (L0.3) |
| **Khoảng trống giữa các mảnh (1 − ρ)** | **~17–23%** | **Đòn bẩy chính** |

⇒ Câu hỏi đúng không phải "thuật toán nào nhanh hơn" mà "thuật toán nào làm ρ cao hơn trong 120 s".

## L2. Vì sao các phương pháp xếp tuần tự (constructive) kẹt ở ρ ≈ 0.77–0.80

[E] A (NFP-BLF) 0.779, B (module tiling) 0.794, C (overlap-min tự viết) 0.755, H2 (lớn trước–lấp hốc) 0.793, H1 (B + nén bằng engine C) 0.797 ≈ nhiễu của B.
- [E] Portfolio max(A,B,C) = 0.795 (+0.0008) ⇒ các phương pháp này **cùng một chế độ thất bại**.
- [E] Thêm thời gian không giúp: B@30 s 0.790 vs @120 s 0.794; tăng số góc > 4 ≈ 0.
- [D+E] Nguyên nhân chung: mỗi mảnh được đặt **một lần, theo quy tắc tham lam cục bộ, không bao giờ được dời lại**. Lỗi sớm (khe hở giữa các mảnh lớn) bị "đóng băng"; B còn nhân bản lỗi đó × n (ảnh set_000249).
- [E] H2 chứng minh lấp hốc tách riêng vô ích: B (sắp theo diện tích giảm dần) đã ngầm lấp hốc; mảnh lớn tự xếp chỉ đạt 0.73–0.78.
- [E] H1 chứng minh "nén" chỉ hiệu quả khi engine nén đủ mạnh: engine C (≈1000 moves/s) chỉ +0.8 điểm ρ trong khi cần +3.4.

## L3. Vì sao sparrow (nén liên tục) tốt hơn, và vì sao vẫn ~0.80

Cơ chế [E: 04b §2.9]: rút ngắn dải → chồng lấn → gỡ bằng GLS (lấy mẫu vị trí/góc liên tục, trọng số phạt cặp va chạm tăng dần) ⇒ **mọi mảnh đều có thể bị dời lại**; đo va chạm bằng poles nên nhanh và cho phép xoay tự do.
- [E] 120 s: n/UB 0.803, ρ 0.810 (30 set). 600 s (5 set): 0.788 → 0.825, ρ 0.832 ⇒ **còn tăng theo thời gian, chưa hội tụ**.
- [E: log a120] ρ vẫn tăng đến giây cuối; pha compress +1.3–2 điểm trong 24 s.
- [E: sparrow_s1 speed] build native/SIMD ≈ 0; 2 → 6 luồng: +0.5 điểm ρ ⇒ **song song hoá có lợi ích giảm dần**; tăng sức tính thô không đủ.
- [D] Giới hạn bản chất: bài toán ~480 mảnh, không gian tìm kiếm lớn gấp ~7× benchmark paper (≤ 99 mảnh) trong 1/10 thời gian; và sparrow **không biết các bộ lặp lại** (tác giả tự nêu).

## L4. Vì sao khai thác cấu trúc bộ lặp (H3a) vượt được [E: research/exp_H3_kit_aware_sparrow.md, results/bench/h3/p3.jsonl]

H3a: sparrow nén **khối k bộ** (k = 1..4, 20 s/khối) → ghép khối bằng trượt cứng sang trái tới khe 1.003 mm (có ăn khớp ở biên khối) → **quy hoạch động (DP)** chọn chuỗi khối tối đa số bộ với tổng dài ≤ 6000; phần dư lấp bằng khối nhỏ.

| | n/UB (30 set) | ρ TB | vs sparrow |
|---|---|---|---|
| sparrow thuần 120 s | 0.803 | 0.810 | — |
| sparrow thuần 600 s (5 set) | 0.825 | 0.832 | — |
| **H3a (≤ 85.5 s)** | **0.838** | **0.831** | **+18 / =12 / −0** |

Lập luận vì sao nó hoạt động:
1. [D] **Chia để trị**: bài toán khối 1–4 bộ (9–160 mảnh) nằm đúng vùng quy mô sparrow được thiết kế; cùng thời gian, mỗi mảnh nhận nhiều lượt tìm kiếm hơn ~n/k lần ⇒ ρ khối cao hơn. [E: survey_k] độ dài/bộ của khối nhỏ ≤ của sparrow toàn cục ở 9/17 set.
2. [D] **DP trên chiều dài** giải chính xác bài toán "ghép khối" (1-D knapsack) ⇒ **giảm phần mất do làm tròn ở đuôi** (L0.3): có thể chọn khối 1 bộ để lấp phần dư.
3. [E] Lợi ích tăng theo quy mô (đúng như lập luận 1):

| UB | #set | gain TB vs sparrow (bộ) | n/UB H3a |
|---|---|---|---|
| ≤ 12 | 5 | +0.2 | 0.848 |
| 13–20 | 9 | +0.4 | 0.841 |
| 21–30 | 6 | +0.7 | 0.826 |
| > 30 | 10 | **+1.9** | 0.837 |

4. [E] Kết quả âm: khối lớn hơn / thêm thời gian (p4: k ≤ 6, 18 s/khối) **không** tốt hơn (0.836 ≤ 0.838); warm-start n+1 (H3b) 0/23 set tăng ⇒ ρ ≈ 0.83 là giới hạn của **chất lượng khối** chứ không phải của cách ghép.

## L5. Trần thực tế và tính khả thi của 0.90 — CHỜ SỐ LIỆU

[H] Từ L0: 0.90 cần ρ_eff ≈ 0.89–0.91. Hiện ρ khối ≈ 0.83–0.85; ρ sparrow 600 s ≈ 0.83. Run 20 phút qua đêm (sparrow_s1 CEILING) sẽ cho biết ρ tối đa của khối/toàn cục khi có nhiều sức tính. Kịch bản quyết định:
- ρ_ceiling ≥ 0.88 ⇒ 0.90 khả thi nếu ta đưa hiệu suất tìm kiếm/giây lên gần mức đó (Rust in-process, xem L7).
- ρ_ceiling ≈ 0.85 ⇒ mục tiêu thực tế ~0.86–0.87; đặt lại mục tiêu theo bằng chứng.

## L6. Thuật toán ứng viên cuối và các thành phần phải được chứng minh (kế hoạch ablation)

Ứng viên: **KAS — Kit-Aware Sparrow** = H3a + phân bổ thời gian theo H4 + oracle-safe post-processing.

| Thành phần | Giả thuyết đóng góp | Thí nghiệm chứng minh (sẽ chạy) |
|---|---|---|
| Khối k bộ + DP | +0.035 n/UB vs sparrow toàn cục | KAS vs sparrow cùng 120 s, 5 seed, mini_30 + eval 800 |
| Thư viện khối đa dạng (nhiều seed/góc) | +? (dùng ~35 s còn dư) | có/không, cùng ngân sách |
| Ăn khớp biên khối (trượt cứng) | + | trượt vs xếp khối rời |
| H4 (dồn thời gian vào n+1 khi gap ρ < 3.5 điểm) | +? | policy vs phân bổ đều |
| Tỉ lệ explore/compress trong khối | +0.5 điểm ρ? [E sơ bộ: 60/60 > 96/24 trên 1 set] | 3 tỉ lệ |
| oracle_repair + kẹp biên | 0 về n, **bắt buộc** cho hợp lệ | demo oracle 100% |

Tiêu chí "tốt nhất khi chạy chính thức": (a) n/UB trung bình cao nhất trên **eval 800 set** (tách khỏi dev), (b) **0 nghiệm invalid** theo cả hai checker, (c) phương sai theo seed nhỏ, (d) chừa biên thời gian cho máy chấm chậm hơn (≤ 90 s trên M1 Pro).

## L7. Vì sao chuyển lõi sang Rust (không phải toàn bộ code)

[E] H3a hiện là Python điều khiển binary sparrow: khởi động lại tiến trình cho mỗi khối, ghi/đọc JSON, **mất trạng thái tìm kiếm** giữa các bước; còn ~35 s/120 s chưa dùng.
[D] Đưa điều phối vào cùng tiến trình Rust (dùng sparrow/jagua-rs như thư viện — MIT/MPL-2.0) cho phép: (i) song song các khối trên 8 lõi thay vì tuần tự; (ii) tiếp tục tối ưu khối tốt nhất thay vì chạy lại; (iii) ghép khối + DP + H4 trong bộ nhớ; (iv) một binary tự chứa, không phụ thuộc Python khi chấm.
Phạm vi Rust: chỉ **đường chạy chính thức** (input → KAS → repair → validate → output). Python giữ cho nghiên cứu/benchmark/validator đối chứng.
[H] Kỳ vọng: cùng 120 s, số lượt tìm kiếm hữu ích tăng 3–8× (song song khối + bỏ overhead) ⇒ theo đường cong L3, +1–3 điểm ρ.

## L8. Rủi ro đã biết
- Checker demo có false positive (cạnh song song) — đã có oracle_repair, 100% pass sau sửa [E: exp_oracle_repair.md]; checker chấm thật chưa biết.
- Sai số f32 trong sparrow làm lệch biên ~7e-4 mm — đã co container 2×0.003 mm [E: exp_H3].
- Nhiễu ±1 bộ/set giữa các lần chạy ⇒ kết luận cần nhiều seed.
- Test ẩn có thể có hình tròn, tới 30 loại, 256 đỉnh — KAS phải hỗ trợ (jagua-rs có circle? cần kiểm).

## L4b. [Bổ sung 2026-12-14 ~01:00] Vì sao LNS cửa sổ và GHFI thất bại, và phát hiện về ranh giới khối

**LNS cửa sổ** [E: research/exp_LNS_gap_targeted.md]: engine sparrow vá thêm "mảnh cố định" (pinned). Chấp nhận 48% cửa sổ nhưng mỗi vòng ~14.5 s; tiết kiệm trung vị ~25 mm / 300 s, trong khi cần 21–83 mm để thêm 1 bộ. 35 s: 0/8 set; 300 s: 1/8 (+1 bộ ở set_000412). Đối chiếu giả thuyết:
- G4 (mỗi vòng quá đắt) **ĐÚNG** — cơ chế có tác dụng nhưng bị giới hạn bởi tốc độ ⇒ Rust in-process + song song cửa sổ có thể nhân ~3–8× số vòng.
- G5 (khoảng cách tới n+1 quá lớn) **ĐÚNG một phần** — chỉ set có excess ≤ ~45 mm là khả thi.
- G1 (tiêu chí khắt khe) **SAI** — tỉ lệ chấp nhận 48%, lý do từ chối chủ yếu "không tiết kiệm".
- G3 **ĐÚNG cho biến thể "giải lại khối"**: 13/13 tệ hơn 70–125 mm vì mỗi biên cứng mới mất 50–190 mm khả năng ăn khớp.

**GHFI (lỗ toàn cục)** [E]: 0/30 set +1. **Đính chính ước lượng của Opus** ("lỗ chứa 0.08–0.72 bộ"): ước lượng đó đếm nhiều bản sao của mảnh nhỏ, nhưng bộ n+1 chỉ có q bản mỗi loại; mảnh nhỏ chỉ ~20% diện tích bộ, ~80% còn lại là mảnh lớn cần vùng liền ở đuôi. Dời mảnh nhỏ từ đuôi vào lỗ để lại lỗ rải rác ở đuôi ⇒ 0 mm tiết kiệm. ⇒ **Nút thắt là mật độ của mảnh lớn, không phải tổng diện tích trống.**

**Phát hiện then chốt [E, Opus đo trên 30 set p3.jsonl]:** chiều dài ghép H3a = tổng chiều rộng khối đứng riêng + ~1 mm/ranh giới ⇒ **ăn khớp ở ranh giới khối = 0**. Nguyên nhân [D]: sparrow xếp mỗi khối sát vách trái ⇒ biên trái phẳng, không lồng vào biên phải răng cưa của khối trước. Trung bình 8.7 khối/set ⇒ ~7.7 ranh giới phẳng; nếu mỗi ranh giới lấy lại được dù chỉ 30–100 mm ⇒ 230–770 mm/set ≈ +1–3 bộ. ⇒ Thí nghiệm **H3d** (xếp khối tuần tự, mảnh cuối của khối trước làm vật cản cố định để khối sau lồng vào) đang chạy.

## L4c. [Bổ sung ~01:30] H3d âm tính — đính chính suy luận về ranh giới khối
[E: exp_H3d_interlocking_blocks.md; Opus kiểm trên p3.jsonl] Chiều rộng/bộ gần như không đổi theo k (k=1: 380.9 mm, k=2: 377.6, k=3: 380.1, k=4: 381.6). Hồi quy width(k) = c·k + b: b ≈ −1 mm ⇒ **ranh giới phẳng không tốn gì so với phần bên trong mà sparrow (20 s) tìm được**. H3d lấy lại 4–13 mm/ranh giới (~50–100 mm/set, < 1 bộ); 6 set: +0 ở 5, −2 ở 1 (lỗi điều khiển đuôi).
**Đính chính:** suy luận L4b "mỗi ranh giới mất 50–190 mm" là sai — con số đó so với layout đã tối ưu, không phải so với chất lượng sparrow đạt được trong thời gian giới hạn.
⇒ **Nút thắt là chất lượng (chiều rộng) của khối lặp lại.** Giả thuyết mới H3e: dồn ~100 s × nhiều nhân vào tối ưu MỘT khối (nhiều seed song song, ưu tiên compress) thay vì chia 20 s cho 4 cỡ khối. Đang chạy.
