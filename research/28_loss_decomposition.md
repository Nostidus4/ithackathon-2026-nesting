# 28 — Phân rã tổn thất: cơ sở để chọn thuật toán

Ngày 23/12/2026. Bản đầu. Mọi con số đều có nguồn ở cuối mỗi mục; chỗ nào là ước lượng thì ghi rõ.

## 1. Mục đích

Thay cách "đề xuất hướng rồi thử" bằng một bảng kế toán: diện tích tấm được chia thành các phần rời nhau, tổng đúng bằng 1. Với mỗi phần ta ghi giá trị hiện tại, giới hạn dưới đã chứng minh (nếu có), và các giả thuyết đã bị bác bỏ. Một hướng thuật toán chỉ được chạy khi nó nêu trước: giảm phần nào, tối đa bao nhiêu, và phép đo nào bác bỏ nó.

## 2. Đẳng thức

```
1 = mảnh (util) + dải khe 1 mm + phần dư số kit nguyên
    + khoảng trống hẹp (<10 mm) + vừa (10–40 mm) + rộng (≥40 mm)
```

Mỗi loại khoảng trống lại chia theo hàng xóm: giữa hai mảnh lớn (LL), cạnh mảnh nhỏ (LS), sát mép tấm. "Mảnh lớn" = loại mảnh chiếm ≥ 8 % diện tích kit. Diện tích theo bề rộng là chính xác (shapely); cách chia theo hàng xóm dùng lưới 2 mm và là phần duy nhất gần đúng. Sai số tổng lớn nhất 4.4e-15.

## 3. Bảng số (bản bundle, 300 s, 5 luồng; điểm phần trăm diện tích tấm)

| Phần | dev-50 | 10 set yếu | 5 set mạnh | Yếu − mạnh |
|---|---|---|---|---|
| Mảnh (util) | 83.85 | 80.60 | 87.92 | −7.31 |
| Dải khe 1 mm | 1.35 | 1.20 | 1.66 | −0.47 |
| Phần dư số kit nguyên | 0.42 | 1.34 | 0.03 | +1.31 |
| Hẹp: LL / LS / mép | 1.10 / 1.54 / 0.21 | 0.78 / 1.15 / 0.21 | 1.55 / 2.49 / 0.22 | −2.13 |
| Vừa: LL / LS / mép | 4.40 / 4.69 / 0.67 | 5.25 / 5.16 / 0.83 | 2.23 / 3.46 / 0.28 | +5.26 |
| Rộng: LL / LS / mép | 0.80 / 0.82 / 0.15 | 1.52 / 1.71 / 0.26 | 0.04 / 0.11 / 0.00 | +3.34 |

10 set yếu: 227, 441, 596, 621, 232, 438, 021, 422, 513, 847. 5 set mạnh: 101, 070, 648, 173, 295.

Nguồn: `results/dataset_analysis/loss_decomposition.csv`, `experiments/analysis/loss_decomposition.py`, `research/exp_V3_L1_loss_decomposition.md`.

## 4. Từng phần: đã chứng minh gì, đã bác bỏ gì

### 4.1 Dải khe 1 mm — 1.35 điểm — ở mức sàn
Đo 1.33, công thức (chu vi × 0.5 mm + π·0.25 mỗi mảnh) cho 1.34. Giới hạn gần đúng (mép tấm không cần khe). **Dư địa ≈ 0.**

### 4.2 Phần dư số kit nguyên — 0.42 điểm (yếu: 1.34)
Giới hạn dưới = 0. Trung bình chỉ 0.084 chiều dài kit, thấp hơn nhiều mức 0.5 của một solver "mật độ liên tục", tức DP và bước ép cuối đã lấy gần hết. Phần còn lại tập trung ở vài set sát ngưỡng (227: 4.95 điểm, 0.68 chiều dài kit).
- Công cụ: ép plan n+1 bằng LP → SLP có xoay, nhiều giá trị biên mép trái (D21, D25).
- Đã chứng minh ngoại tuyến: 227 lên 14 kit hợp lệ (0.792 → 0.853); 847 và 021 lên trong lần chạy 300 s.
- Tầm với: plan thô thừa ≤ ≈70 mm. **Dư địa tối đa trên dev-50: +0.35 đến +0.42 điểm** (số học, nếu lấy hết).

### 4.3 Khoảng trống hẹp — 2.85 điểm — không phải mục tiêu
Set mạnh có nhiều khe hẹp hơn set yếu (4.3 so với 2.1). Khe hẹp là dấu hiệu xếp khít. Xoay nhỏ chỉ cứu được 0.79 điểm (R6b). **Không đầu tư.**

### 4.4 Mép tấm — 1.03 điểm — loại
Hai nguồn độc lập: phân rã (mép < 1 điểm ở mọi lớp) và phép thử dải 3000 mm (596: +0.3 điểm; 227: −0.4 điểm; ngưỡng đặt trước 3 %). **Bề ngang 1500 mm không phải thủ phạm.**

### 4.5 Khoảng trống vừa và rộng — 11.5 điểm — chỗ mất chính
Chia gần đều: LL 5.2, LS 5.5. Đây cũng là phần giải thích chênh lệch yếu–mạnh (+8.6 điểm).

Đã bác bỏ, bằng số:

| Giả thuyết | Phép đo | Kết quả |
|---|---|---|
| Solver thiếu thời gian tìm kiếm | Mảnh lớn riêng, 1200 s so với 300 s | 596: −0.6 %; 227: +0.6 % (ngưỡng 2 %) |
| Bề ngang tấm | Dải 3000 mm | xem 4.4 |
| Solver không ghép mảnh với bản xoay 180° | Đếm hàng xóm cùng loại | 596: 43–51 % đã đối đầu; vài loại 100 % |
| Lưới đôi ở thân + solver xử lý chỗ nối thì ngắn hơn | D29, 596 mảnh lớn | 2 kit: 764.6 so với 733.2 mm; 15 kit: 5511 so với 5499 mm; 227 thua rõ |
| Thay nhóm mảnh, dời mảnh theo ô trống | D23 | không khác baseline |
| Chọn thuật toán theo file | P0 | 0–0.21 điểm |

Đã chứng minh (cận dưới của cái đạt được, bằng cách dựng kiểm chính xác): trong thân tuần hoàn, mảnh lớn đạt 0.848 (596), 0.855 (227), 0.846 (232), 0.850 (441), 0.884 (295), so với solver 0.79 (596) và 0.82 (227) trên khối 2 kit. Nhưng chi phí chỗ nối giữa các đoạn (372 mm sau khi xử lý, ở 15 kit) ăn hết phần lợi ở số kit thật.

Hệ quả: **dư địa ở phần LL là có thật trong thân (3–6 điểm mật độ mảnh lớn) nhưng chưa có cách nào đổi thành kit.** Muốn dùng được cần một cách nối các đoạn với hao phí dưới ≈150–250 mm (khi tính cả mảnh nhỏ), tức tốt hơn gấp đôi mức hiện đạt.

### 4.6 Mảnh nhỏ
Mảnh nhỏ làm khối dài thêm 0.64 (596) và 0.74 (227) lần phần diện tích của chúng: chúng lấp được một phần khoảng trống giữa mảnh lớn (8–10 điểm) nhưng không miễn phí. Lấy hết mảnh nhỏ khỏi layout 227 rồi nén: rút 278.8 mm (4.9 %), nhưng chỉ đặt lại được 83/130 mảnh. Chưa có nhóm đối chứng ngẫu nhiên. **Chưa có giới hạn dưới cho phần LS; đây là ô còn trống lớn nhất của bảng.**

## 5. Kết luận tạm thời

1. Phần duy nhất có đường đi đã chứng minh tới kit là phần dư số kit nguyên: tối đa ≈ +0.4 điểm, đang triển khai.
2. Phần lớn nhất (khoảng trống vừa, ≈ 10 điểm) chưa có giới hạn dưới nào ngoài cách dựng lưới đôi, và mọi cách tấn công đã thử đều hoà hoặc thua solver.
3. Ước lượng (không phải chứng minh): trần của cách tiếp cận hiện tại ≈ 0.86–0.87; chưa có bằng chứng nào cho 0.89–0.90 trên bộ dữ liệu này.

## 6. Việc tiếp theo, theo thứ tự dư địa

| Mục tiêu | Phần của bảng | Tối đa | Phép đo bác bỏ |
|---|---|---|---|
| Bước ép cuối trong 300 s | phần dư số nguyên | +0.4 điểm | dev-50: số set thêm kit < 3, hoặc có set mất kit |
| Giới hạn dưới cho LS: mảnh nhỏ cần bao nhiêu chiều dài khi mảnh lớn đã cố định | LS vừa + rộng (6.3 điểm) | chưa biết | đối chứng ngẫu nhiên cùng diện tích cho kết quả bằng nhóm mảnh nhỏ |
| Chỗ nối giữa các đoạn lưới | LL vừa + rộng (5.2 điểm) | 3–6 điểm mật độ mảnh lớn | hao phí nối không xuống dưới 250 mm ở số kit thật |
| Biến đối ngẫu LP | chọn mảnh giữ chiều dài | chưa biết | 227: mọi mảnh đều tới hạn (một lần đo, tín hiệu suy biến) |

## 7. Giới hạn của tài liệu này

- Mỗi cấu hình mảnh lớn chỉ có một seed; mức nhiễu ≈ 0.5 %.
- Chỉ 596 và 227 có phép thử mảnh lớn; 295, 232, 441 chưa chạy.
- Tham chiếu solver ở 15 kit là suy từ khối 2 kit, chưa đo.
- Cách chia LL/LS là gần đúng.
- Chuỗi xử lý chỗ nối của D29 dừng khi chưa hội tụ (sparrow không nạp lại được layout sau LP).

## Nguồn

`exp_V3_L1_loss_decomposition.md`, `exp_V3_D27_large_only_density.md`, `exp_V3_M2_large_piece_density_proof.md`, `exp_V3_D29_double_lattice_seams.md`, `exp_V3_R6b_parallelism_defect.md`, `exp_V3_R8_instance_upper_bounds.md`, `exp_V3_M1_weak10_math.md`, `exp_V3_P0_portfolio_replay.md`, và các nhánh `algo/v3-d21-near-miss`, `algo/v3-d25-void-rebuild`.
