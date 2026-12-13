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
