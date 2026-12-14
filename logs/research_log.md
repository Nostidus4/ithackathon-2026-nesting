# Research Log
Ghi nhận kiến thức và phát hiện quan trọng. Mỗi mục: ngày · nguồn · phát hiện · mức độ (Fact / Assumption / Hypothesis / Evidence).

## 2026-12-13
- [Fact] Repo dataset chính thức: 1000 file `train/set_000000..999.json`, fabric L=6000, W=1500 mm (README). Mảnh = simple polygon 4–96 đỉnh; 6–16 loại mảnh/set; 9–40 mảnh/set.
- [Fact] Drive BTC gồm 3 file: Đề thi (.docx), Thể lệ (.docx), Hồ sơ đăng ký (.doc).
- [Fact/CODE] Checker demo: khe hiệu dụng ≥ 1 − 1e-6 mm (đo min đỉnh–cạnh), biên [−1e-6, L+1e-6]; bất kỳ lỗi nào ⇒ toàn lời giải n=0. Probe node xác nhận (experiments/checker_probe).
- [Fact/BTC] Mục tiêu = max n (WA = LW − nA), tie-break thời gian; xếp hạng theo tổng WA trên test ẩn; invalid/quá 120 s ⇒ WA = LW.
- [Fact/BTC] Test ẩn có thể có hình tròn, ≤30 loại, 3–256 đỉnh; train không có hình tròn.
- [Fact/DATA] UB_area median 21 (6–44); layout tại UB có 180–1428 mảnh (median ~480).
- [Fact/BTC] Điều 9.1: mọi dòng code phải viết trong 24+ giờ; code có sẵn chỉ dùng nếu công khai trước khai mạc và khai báo, nhưng không tính điểm sáng tạo/kỹ thuật ⇒ ảnh hưởng chiến lược prototype.
- [Mâu thuẫn] Đề: "trừ các bộ vi phạm" vs "một vi phạm ⇒ n=0"; demo import chỉ khôi phục góc vuông; piece_id A1 (demo) vs id gốc (đề).
- [Review] Haiku tự thêm khuyến nghị độ dài trang và trọng tâm chấm vào ho_so_dang_ky.md; Opus đã đánh dấu là suy luận.
- [Review] UB_buffer ở 02 dùng mẫu số L·W, cần (L+1)(W+1) để là cận hợp lệ.
- [Evidence] Phân rã waste (mini_30, 120 s): khe 1 mm ≈ 1.6%, đuôi trống 1–3%, mật độ nội tại 0.77–0.81 là mất mát chính; cần +2–4 điểm mật độ cho n+1.
- [Evidence] Portfolio oracle max(A,B,C) = 0.7952 vs B 0.7944 ⇒ các họ constructive không bổ sung nhau.
- [Evidence] B ablation: module tiling ≈ greedy không module (0.788 vs 0.791); ghép cặp theo hull làm giảm.
- [Evidence] Sparrow 120 s (13 set) 0.810 vs B 0.800 trên cùng set.
- [Evidence] H1 (engine C compaction): mật độ chỉ +0.8 điểm (0.774→0.782) vs cần ~3.4; 2/31 thành công, lợi ích ròng 0 so với B@120 ⇒ dừng H1 với engine C; ý tưởng chuyển sang H3b (sparrow warm-start).
- [Evidence] Complementarity (23 set chung, 35 run): sparrow 0.8095 tốt nhất đơn lẻ; portfolio tất cả = 0.8195. Sparrow thắng B ở 8 set, B thắng sparrow ở 4 ⇒ sparrow và B BỔ SUNG nhau (khác A/B/C).
- [Tool] experiments/analysis/complementarity.py — chạy lại sau mỗi vòng cải tiến.
- [Evidence] H2 (lớn trước, nhỏ lấp hốc): 0.7927 vs B 0.7944 (+1/−3/=26). Mảnh lớn tự xếp chỉ đạt 0.73–0.78 mật độ riêng; mảnh nhỏ không lọt hết hốc. BL theo diện tích giảm dần của B đã ngầm lấp hốc ⇒ H2 hội tụ về B. Dừng H2.
- [Evidence] Log sparrow a120: mật độ vẫn tăng đến giây cuối (explore +0.5–1 pt/30 s cuối; compress +1.3–2 pt trong 24 s) ⇒ sparrow bị giới hạn bởi compute, chưa hội tụ. Lượng tìm kiếm/mảnh thấp hơn paper ~100–500 lần (2 phút vs 20, 2 thread dưới tải, ~480 vs ~64 mảnh). Chạy riêng n và n+1 lãng phí 1/2 ngân sách.
- [Evidence] H1 final: best 0.7970 vs B@120 0.7944 nhưng chênh lệch nằm trong nhiễu của B; H1 tự thêm +1 bộ chỉ 1/30 set; 3/59 lần thử n+1 thành công. Dừng H1.
- [Evidence] H4: khoảng mật độ dự đoán tương quan r=0.73 với độ thiếu chiều dài; không thành công nào khi gap ≥ 5 điểm (18 lần) ⇒ ngưỡng ~3.5 điểm (hậu kiểm, chưa chạy policy).
- [Vấn đề tái lập] B không tất định dù cùng seed: ±1 bộ/set giữa các lần chạy (search theo thời gian thực, phụ thuộc tải CPU) ⇒ so sánh chênh lệch < ~0.005 n/UB là nhiễu; cần nhiều seed/lần chạy cho kết luận chính thức.
- [Fact/CODE] Checker demo false positive: `ft` coi hai đoạn song song (|cross|≤1e-12) có bbox chồng nhau là cắt nhau. Oracle invalid: A 30/30, C 22/30, H2 1/30, sparrow 3/31, H3 1/23, B 0/30; mọi cặp bị báo có khoảng cách thật ≥ 1.04 mm. ⇒ Các tuyên bố "0 invalid" trước đây chỉ đúng theo validator chính xác của nhóm; phải qua cả oracle.
- [Evidence] sparrow tham chiếu xong: 120 s, 30 set n/UB 0.803 (mật độ TB 0.810); 600 s trên 5 set: 0.788 → 0.825 (+1 bộ ở 3/5 set), mật độ 0.832. Làm tròn xuống số bộ nguyên tốn ~0.034 n/UB. ⇒ Thêm thời gian CÓ giúp (đính chính nhận định sớm dựa trên 2 set).
- [Risk] Một run b600 (infeasible theo x) có maxY = 1500.00037 > W+1e-6 ⇒ quy đổi biên của sparrow có thể lệch ~4e-4 mm theo y; validator bắt được, nhưng pipeline cuối cần clamp/kiểm biên.
- [Evidence] H3a (kit-aware sparrow, khối k=1..4 + ghép trượt + DP): 30 set n/UB 0.838 (≤85.5 s) vs sparrow 0.803 (+18/=12/−0); lợi ích tăng theo UB (+1.9 bộ ở UB>30). H3b warm-start 0/23; p4 khối lớn hơn không tốt hơn. Mật độ H3a TB 0.831.
- [Derivation] n/UB ≥ 0.90 cần mật độ hiệu dụng ~0.89–0.91 ≈ kỷ lục TROUSERS (91.7%, không khe, 64 mảnh).
- [Evidence] Kiểm kê lỗ trống H3a p3 (sau buffer 1 mm): ~14% diện tích trong chiều dài đã dùng còn trống; ~91% nằm trong vùng thỏa điều kiện cần chứa mảnh nhỏ nhất. Greedy đặt thử (1 pose/lỗ, 36 góc): lỗ nội bộ chứa được 0.08–0.72 bộ (000037: 0.72; 000070: 0.37). ⇒ ủng hộ ý tưởng PO "LNS toàn cục": dời mảnh nhỏ từ đuôi/bộ mới vào lỗ toàn cục (GHFI), thay vì LNS cửa sổ.
- [Evidence] LNS cửa sổ (sparrow pinned): 35 s 0/8, 300 s 1/8 (+1 set_000412); ~14.5 s/vòng; G4 đúng (bị giới hạn tốc độ), G1 sai (chấp nhận 48%). GHFI 0/30 — đính chính ước lượng dung lượng lỗ của Opus (bộ n+1 chỉ có ~20% diện tích là mảnh nhỏ).
- [Evidence, then chốt] H3a: chiều dài ghép = tổng chiều rộng khối + ~1 mm/ranh giới ⇒ 0 ăn khớp ở ~7.7 ranh giới/set (biên trái phẳng do vách strip). Mỗi biên cứng mất 50–190 mm (đo bởi LNS agent). ⇒ H3d (khối tuần tự + vật cản cố định) đang chạy.
- [Evidence] H3d âm tính (0/6 tăng). Chiều rộng/bộ phẳng theo k (≈380 mm) ⇒ ranh giới phẳng ~0 tổn thất; nút thắt = chất lượng khối lặp. Đính chính L4b. ⇒ H3e (dồn compute vào 1 khối) đang chạy.
- [Evidence] H3e (2 seed k=1 + 2 seed k=2, 80 s, 2 workers mỗi seed, compress 50/50): 30 set n/UB 0.8471 vs H3a 0.8380 (+1 ở 9 set, −1 ở 1); Opus kiểm độc lập 30/30 exact + 30/30 oracle. Width/kit giảm ~1% (20→80 s), k=2 80 s ~3.4%; seed thêm không đổi n. Agent chỉ ra: nhiều set dư 100–500 mm cuối tấm ⇒ phần lẻ (granularity) là nút thắt tiếp theo.
- [Evidence] H3f: thư viện DP giàu hơn = 0 lợi; rot180 cả khối (DP chọn hướng xen kẽ) +1 set, chi phí ~0; warm compress 30 s +1 set (vượt lịch ~112 s nếu không giảm pha 1); fresh seeds chỉ là trần (165 s). Thực tế: 0.8479 (rot180), 0.8503 (rot180+warm, cần dời lịch). Tỉ lệ đạt mục tiêu co theo % cần co: ≤0.5% → 3/4; 0.5–1% → 1/4; >1% → 0/2. 0 invalid cả 2 checker.
- [Evidence] Trần sparrow 20 phút × 6 luồng (8 set): mật độ 0.833–0.863 (TB ~0.85), tăng ~2–3 điểm mỗi 10× thời gian ⇒ 0.90 n/UB không khả thi trong 120 s.
- [Evidence] S1 final: nightly+simd 1.35× evals/s (2 workers), 6 workers 1.93× (máy không sạch). b3 (1 run n+1, bỏ đúng 1 bộ, warm start) = chất lượng như chạy riêng n và n+1 với 1/2 thời gian. Trần 8 set: mật độ 79.9% (30 s) → 81.3% (120 s) → 84.8% (1200 s), ~1.1 điểm/lần nhân đôi thời gian; 0 run đạt ⌈0.9·UB⌉. 4/95 layout bị oracle loại (false positive / OUT_OF_SHEET 4e-4 mm) — đều sửa được bằng oracle_repair.
