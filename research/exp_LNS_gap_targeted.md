# Exp LNS — gap-targeted Large Neighbourhood Search trên layout H3a (prototype)

Code: `experiments/lns/{lnslib,lns,lns2,ghfi,ghfi2,check}.py`, `runwin*.sh`; Rust patch: `external/sparrow_lns/` (bản copy của sparrow, patch ~40 dòng). Kết quả: `results/bench/lns_*.jsonl`, `results/bench/lns_win_pin2/set_000412/solution_lns.json`.

## 1. Engine: kết luận điều tra
| Engine | Kết quả |
|---|---|
| sparrow/jagua-rs gốc | **Không** có fixed obstacle/hazard trong format SPP (jagua-rs có hazard nhưng sparrow không expose). Máy không có `~/.cargo/bin`, nhưng toolchain ở `~/.rustup/toolchains/stable-aarch64-apple-darwin/bin`; `cargo build --release --offline` chạy được (~1 phút). |
| C engine (ovl.c) | Góc rời rạc 0.5 độ, không có "pinned"; layout H3a có góc liên tục -> không load được. Không chọn. |
| **Block re-solve** (sparrow chạy lại trên mảnh trong cửa sổ, rồi trượt cứng) | **Thất bại rõ ràng**: 13/13 cửa sổ tệ hơn 70–125 mm (set_000572, 000688). Nguyên nhân: block mới có biên trái/phải phẳng, mất interlock ~100–190 mm với hàng xóm (đo: bbox cửa sổ co 580 -> 477 mm nhưng sau ghép mid.x0 dịch +187 mm). Mỗi biên cứng tốn ≈ 50–100 mm. => bỏ. |
| **Sparrow vá "pinned items"** (chọn) | Mảnh có external id >= pin_from không bao giờ bị dời (worker.move_items, disrupt), bỏ qua loss pinned-pinned và pinned-container (khe 1.003 < SEP + simplification), `change_strip_width` luôn cắt trong cửa sổ => nhóm phải (pinned) trượt trái cứng khi strip co. Warm start từ layout hợp lệ, `-e 1 -c T-1`. SEP=1.0015 (khe nội bộ H3a 1.003). ~14 s wall cho T=10 (1 s load + ~3 s overhead). |

Pinned engine: mỗi mảnh pinned là một item riêng (demand 1) -> ~450 item/instance, vẫn chạy ổn.

## 2. Thiết kế LNS cuối cùng (lns2.py)
1. Layout H3a n kit + 1 kit "blk1" (block 1 kit sparrow đã lưu) trượt cứng vào đuôi => n+1 kit, x_max = 6000 + excess (21–83 mm cho 9 set tốt nhất; 100–700 mm cho các set còn lại).
2. Lặp: density map 50 mm -> chọn ngẫu nhiên trong 6 cửa sổ mật độ thấp nhất (300/500/800 mm) hoặc 30 % cửa sổ đuôi (500/800 mm) -> mảnh trong cửa sổ movable, phần còn lại pinned -> sparrow compress 10 s -> nhóm phải dịch trái, thêm trượt cứng -> chấp nhận nếu x_max giảm > 0.05 mm và min gap >= 1.0003 (full check) -> dừng khi x_max <= 6000.
3. Tức là "tiêm trước, co sau" (ngược thứ tự spec bước 7 nhưng cùng cơ chế): tiết kiệm được dồn về đuôi nhờ pinned right-shift (bước 5 miễn phí).

## 3. Kết quả (13 run, 8 instance; n_instances thử = 8, tất cả set có excess <= 83 mm; chưa chạy 30 set)
Tất cả run: LNS bắt đầu từ layout H3a đã lưu; (a) = trạng thái ở mốc 35 s LNS (H3a 85 s + 35 s = 120 s), (b) = 300 s.
| set | n0/UB | excess0 | (a) excess @35 s | (b) excess @300 s | kết quả |
|---|---|---|---|---|---|
| 000572 | 24/30 | 24.8 | 22.2 / 16.4 | 11.1 / 3.4 | miss |
| 000688 | 28/33 | 21.2 | 21.1 | 20.1 | miss |
| 000412 | 20/25 | 45.4 | 27.1 / 27.3 | 4.8 / **-0.5 (t=245 s)** | **+1 kit (21)** |
| 000400 | 31/36 | 47.6 | 47.5 | 40.8 | miss |
| 000693 | 33/38 | 49.9 | 49.5 | 45.7 | miss |
| 000590 | 14/17 | 52.7 | 42.7 / 35.7 | 1.7 / 6.6 | miss (1.7 mm!) |
| 000824 | 35/42 | 64.5 | 44.4 | 31.9 | miss |
| 000041 | 26/32 | 72.2 | 48.5 / 60.6 | 26.9 / 47.2 | miss |
| 000278 | 18/21 | 82.6 | 80.2 | 78.8 | miss |
(các ô có 2 số = 2 seed; run đầu 1 worker, các run sau 2 worker.)
- **(a) realistic 35 s: 0 / 8 instance +1.** Tiết kiệm sau 35 s: 0–25 mm (trung vị ~7 mm); chỉ ~2 cửa sổ chạy được.
- **(b) 300 s: 1 / 8 instance +1 (set_000412 20 -> 21), +2: 0.** Mean n/UB 8 set: +0.005 (một set +0.04); ngoại suy lên mini_30 ≈ +0.001.
- Chiều dài tiết kiệm sau 300 s (13 run): 1.1, 13.7, 40.5, 6.7, 4.3, 45.9, 51.0, 32.6, 45.3, 3.8, 46.1, 25.0, 21.4 mm (trung vị 25 mm; phương sai theo seed rất lớn).
- Acceptance: 133/276 cửa sổ được chấp nhận (48 %); ~14.5 s / iteration (10 s sparrow + ~4.5 s overhead: build 450 item type, JSON, simplification). Số iteration/300 s: 18–24.
- Rejection: chủ yếu `no_saving` (0 gap_violation). Diagnostics mỗi iteration (dens_bef/dens_aft, win_saved, dr, extra_slide) trong trường `events` của `lns_win_pin*.jsonl`.
- Hợp lệ: layout +1 duy nhất (set_000412) pass **exact validator và demo oracle** (min gap 1.0030); invalid = 0/1 (không cần repair).
- Phân bố excess ban đầu (b1-glue) cho thấy chỉ ~5 set có excess <= 50 mm là khả thi với ngân sách ~300 s.

## 4. Biến thể GHFI (Global Hole-Filling Insertion) — ghfi.py / ghfi2.py
- Inventory: free = box − union(buffer(1.004)) cho 30 set: free area 1.4–7.2 kit (nhưng rất phân mảnh), tail 0.02–1.12 kit.
- Greedy 1 kit vào lỗ + đuôi (36 góc, best-fit smallest component, leftmost): chỉ đặt được 0.003–0.80 kit-area, mảnh lớn không vào được; **0/30 +1**. Cho phép mở rộng hộp tới 7000 mm: x_max sau greedy vượt 6000 thêm 100–280 mm, **tệ hơn** b1-glue (21–83 mm).
- GHFI-2 (n+1 layout b1-glue -> dời mảnh nhỏ ở vùng đuôi vào lỗ bên trái -> sparrow pinned nén cửa sổ đuôi) trên set_000688: dời 11–15 mảnh (0.03–0.04 kit-area) nhưng x_max không đổi; 2 vòng, 0 mm tiết kiệm. => không có lợi ích đo được; lỗ nhỏ không gộp được thành vùng liền kề (đúng key insight "lỗ rải rác vô dụng").

## 5. Kết luận & caveat
- Gap-targeted LNS **có tín hiệu thật nhưng yếu**: với engine pinned, mỗi 300 s tiết kiệm trung vị ~25 mm (tối đa 51 mm) => cứu được instance có excess <= ~45 mm (~10–15 % set; 1/8 đo được). Với 35 s thì không đủ (0/8).
- Muốn đáng đưa vào Rust: (1) pinned items + window là patch nhỏ, nên làm native (bỏ overhead 4.5 s/iter và khởi động lại process: ~3x iteration/s), (2) chạy LNS **song song với H3a** thay vì sau (sparrow đã dùng hết 6 worker?), (3) giảm excess ban đầu bằng cách chọn block đuôi tốt hơn. Kỳ vọng thực tế: +1 kit trên ~5–10 % set => +0.002–0.004 mean n/UB — nhỏ so với 0.838.
- Caveat: mẫu nhỏ (8 set, 13 run, seed khác nhau), phương sai cao; run đầu dùng 1 worker; máy tải 5–10 trong lúc chạy; (a) tính 35 s LNS trên layout đã lưu (tổng 85.5 + 35 = 120.5 s sát giới hạn); chưa chạy 30 set; (a)/(b) lấy từ cùng một run (prefix) cho cùng seed; chưa cài time-sharing H3a/LNS. Tham số (cửa sổ 300–800, tw 10 s, SEP 1.0015) chưa tune.
