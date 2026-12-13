# Exp H3d — interlocking block packing (pinned-obstacle sparrow) — kết quả: NEGATIVE

Code: `experiments/h3d/{h3d.py,probe1.py,summ.py}`; engine: `external/sparrow_lns` (pinned patch, không sửa, không cần copy sparrow_h3d). Log: `results/bench/h3d_v1.jsonl`, `results/bench/h3d_probe/`.

## Cơ chế
Block 1 = sparrow tự do (k kit, 10 s) và dùng làm template. Mỗi block tiếp theo: template trượt cứng vào đuôi (rigid, như H3a), rồi sparrow pinned chạy `-e 1 -c tb` với các mảnh trong D=450 mm cuối (PINNED, tọa độ dịch về x0) + k kit tự do (movable) để nén strip -> free pieces nesting vào biên rách. Biến thể "fresh" (free pieces đặt shelf, không warm start) cho inc 683-728 mm/3 kit (tệ hơn standalone 672). Biến thể "overlap start" (đặt block chồng vào profile 15-150 mm): sparrow không tách được (loss 118K sau 4 s) -> infeasible.

## Phát hiện then chốt: premise "interface tốn 50-190 mm" không đúng với sparrow 20 s
Hồi quy width(k) = c·k + b trên 30 set (p3 stages, k=1..4): **b trung bình -4.7 mm, trung vị -1.1 mm**; mean width/kit: k=1 380.8 mm vs k=4 381.5 mm. Tức biên phẳng của block không tốn gì so với "interior" mà sparrow tìm được trong 20 s: giới hạn nằm ở chất lượng tìm kiếm của sparrow, không phải ở interface.

## Đo interlock thực
- Probe 1 interface (set_000037, k=3, D=450): gain so với rigid = 7 mm @8 s, 17 mm @40 s. set_000278 k=2 @12 s: 3 mm.
- Chạy 6 set (v1, k tự chọn ~9 block, D=450, budget 100 s): gain/interface = 8.2, 5.6, 6.0, 7.8, 3.5, 12.7 mm (so với ~0 của H3a) -> ~50-100 mm/instance < 1 kit.

| set | UB | H3a | H3d | k | xmax | wall |
|---|---|---|---|---|---|---|
| 000037 | 34 | 27 | 27 | 3 | 5985 | 96 |
| 000278 | 21 | 18 | 18 | 2 | 5899 | 94 |
| 000293 | 15 | 13 | 13 | 1 | 5940 | 94 |
| 000070 | 41 | 35 | 35 | 4 | 5961 | 103 |
| 000824 | 42 | 35 | 33 | 3 | 5509 | 97 |
| 000041 | 32 | 26 | 26 | 3 | 5964 | 103 |
+1: 0, +2: 0, -1: 0, -2: 1 (set_000824: block cuối bị reject/hết giờ, xmax 5509 dư 490 mm - lỗi điều khiển đuôi, không phải hình học). Exact validator: 6/6 valid; demo oracle: 5/6 (set_000824 fail, chưa repair vì đã thua H3a). Mean n/UB 6 set bằng H3a trừ 000824.

## Kết luận / caveat
Không chạy mini_30 (không có tín hiệu). Hướng khả dĩ duy nhất còn lại: dành nhiều thời gian hơn cho interlock (40 s -> 17 mm/interface vẫn << 100+ mm) — không khả thi trong 120 s. Caveat: máy tải ~6, 2 worker; tb chỉ 8-14 s/block; chưa tune D/k; 1 seed.
