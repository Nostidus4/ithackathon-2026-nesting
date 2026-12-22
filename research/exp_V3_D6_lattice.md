# V3-D6 — Mật độ lattice / double-lattice chính xác theo từng loại mảnh

Issue #11 (tiếp nối #6/D1). Nhánh `algo/v3-d6-lattice`. Mã: `experiments/v3_d6/`. Số liệu: `results/bench/v3_d6/` (table.md, summary.json, validation.json, strips.png).

## 1. Câu hỏi
D1 đo sparrow trên strip đồng nhất (rho_t ~ 0.79-0.82, trung vị 0.796, thấp hơn rho_mix 0.836 là 0.040) nhưng sparrow không tìm được mẫu lặp đều, nên đó là chặn dưới của heuristic, không phải trần hình học. D6 tính trần hình học: mật độ lattice (P + i v1 + j v2) và double-lattice (ô gồm P và Q = rot180(P) + t) của từng loại mảnh, rồi hiện thực hoá trong strip hữu hạn 1500 x Wd.

## 2. Phương pháp [M = đã đo, H = giả thuyết]
- Khe hở: mỗi mảnh buffer 0.502 mm (mitre, mitre_limit 5) -> khe thật >= 1.004 mm; vùng no-fit U = hợp các tổng Minkowski của cặp tam giác (constrained Delaunay của mảnh đã buffer); kiểm tra trong/ngoài U co lại 0.002 mm. Lỗ nhỏ (< 5 mm^2) của U bị lấp (nhiễu số học); lỗ lớn (túi lõm thật) giữ lại nên các vị trí lồng nhau được tính.
- Single lattice: v1 lấy trên biên U (cách 1.8-7 mm + mọi đỉnh), v2 trên biên của U, U+v1, U-v1, chọn min |v1 x v2| với v2, v2-v1, v2+v1 ngoài int U và kiểm tra ĐẦY ĐỦ mọi điểm lattice (i,j) trong bán kính U (không chỉ 4 vector). Tinh chỉnh 3 mức (cửa sổ +-6 mm/0.4, +-0.8/0.04, +-0.1/0.005 mm theo tham số hoá biên).
- Double lattice: U_D = U_PP ∪ (N - t) ∪ (t - N) với N = P ⊕ P (Q = -P + t), t trên biên N (60 mẫu đều cho mảnh >= 3% diện tích bộ, 20 mẫu cho < 3%, rồi +-0.25/0.5 bước quanh 2 t tốt nhất), tinh chỉnh 5 ứng viên (2 với mảnh < 3%). Mật độ = 2A/|v1 x v2|. Không thử góc tương đối khác 180 độ.
- Strip hữu hạn: xoay lattice theo phi (quét 1 độ, cộng góc căn v1, v2, v1±v2 với trục x/y, tinh chỉnh 0.25/0.05 độ), lưới offset 10x10 (14x14 ở bước cuối), đếm các mảnh GỐC nằm trọn trong [0,Wd] x [0,1500] (bbox ⊂ chữ nhật là điều kiện đúng cho chữ nhật). Wd in {300, 600, 1200, 6000}.
- Kiểm chứng: dựng lại mảnh GỐC trong vá lattice và trong layout strip, đo khoảng cách từng cặp bằng shapely.

## 3. Kết quả
Dữ liệu: 110/122 loại mảnh (10 set của D1); 12 loại nhỏ nhất (mỗi loại <= 0.21% diện tích bộ, tổng <= 0.6% mỗi set; độ phủ mỗi set 99.4-100%) chưa chạy xong vì máy quá tải (load 25-33/8 nhân), bị dừng; harmonic tính trên các loại đã có, share chuẩn hoá lại. Mảnh < 3% dùng chế độ rẻ: ít mẫu t hơn, chỉ hiện thực strip cho lattice tốt nhất mỗi loại, quét phi 2 độ (số strip của chúng có thể thấp hơn tối ưu một chút).

`rho = 1/sum_t(share_t/rho_t)` (share = diện tích loại t / diện tích bộ). Cột: single_inf / lat_inf = mặt phẳng vô hạn (lat_inf = tốt nhất của single và double mỗi loại); strip300/600/1200/6000 = mật độ đếm được trong strip rộng Wd, lấy tốt nhất giữa mọi lattice; strip_adapt: Wd_t = 6000*share_t làm tròn XUỐNG lưới {300 (<600), 600, 1200, 6000}; best_of = max(600,1200,6000) mỗi loại.

| set | #loại | rho_mix | sparrow-homog (D1) | single_inf | lat_inf | strip300 | strip600 | strip1200 | strip6000 | strip_adapt |
|---|---|---|---|---|---|---|---|---|---|---|
| 000041 | 8* | 0.834 | 0.785 | 0.814 | 0.910 | 0.573 | 0.671 | 0.701 | 0.821 | 0.694 |
| 000159 | 12* | 0.851 | 0.798 | 0.839 | 0.920 | 0.635 | 0.667 | 0.723 | 0.843 | 0.696 |
| 000278 | 12* | 0.857 | 0.821 | 0.896 | 0.941 | 0.574 | 0.683 | 0.687 | 0.842 | 0.680 |
| 000408 | 12* | 0.834 | 0.792 | 0.852 | 0.928 | 0.671 | 0.669 | 0.702 | 0.816 | 0.679 |
| 000513 | 7 | 0.805 | 0.790 | 0.833 | 0.921 | 0.504 | 0.605 | 0.646 | 0.807 | 0.628 |
| 000595 | 11 | 0.838 | 0.805 | 0.850 | 0.931 | 0.551 | 0.643 | 0.685 | 0.809 | 0.674 |
| 000621 | 11 | 0.839 | 0.794 | 0.848 | 0.924 | 0.554 | 0.664 | 0.675 | 0.818 | 0.649 |
| 000705 | 10* | 0.820 | 0.800 | 0.839 | 0.922 | 0.575 | 0.657 | 0.704 | 0.822 | 0.670 |
| 000720 | 14 | 0.830 | 0.803 | 0.853 | 0.931 | 0.553 | 0.659 | 0.706 | 0.848 | 0.644 |
| 000883 | 13* | 0.865 | 0.794 | 0.856 | 0.927 | 0.522 | 0.647 | 0.700 | 0.830 | 0.657 |
| **trung vị** | | 0.836 | 0.796 | 0.849 | **0.926** | 0.564 | **0.662** | 0.701 | **0.821** | 0.672 |

(* thiếu 1-2 loại nhỏ; xem table.md để có cả best_of, single_strip600.)

Chênh so với rho_mix (trung vị): lat_inf **+0.090**; single_inf +0.013; strip6000 -0.015; strip1200 -0.136; strip600 **-0.174**; strip_adapt -0.164; strip300 -0.272.

Theo cỡ mảnh (trung vị theo loại; sparrow = rho_t của D1):

| cỡ (% diện tích bộ) | #loại | sparrow | single_inf | double_inf | lat_inf | strip300 | strip600 | strip6000 |
|---|---|---|---|---|---|---|---|---|
| <1% | 32 | 0.822 | 0.898 | 0.924 | 0.924 | 0.855 | 0.872 | 0.907 |
| 1-3% | 16 | 0.840 | 0.888 | 0.932 | 0.932 | 0.820 | 0.835 | 0.907 |
| 3-8% | 21 | 0.824 | 0.910 | 0.940 | 0.940 | 0.708 | 0.765 | 0.884 |
| 8-15% | 15 | 0.819 | 0.857 | 0.933 | 0.933 | 0.597 | 0.694 | 0.841 |
| >=15% | 26 | 0.787 | 0.819 | 0.916 | 0.916 | 0.536 | 0.633 | 0.817 |

Các nhận xét rút ra từ số liệu [M]:
1. Trần hình học trên mặt phẳng vô hạn cao: 109/110 loại có lat_inf > 0.836; double > single (hơn 0.005) ở 78% loại, nhất là mảnh lớn không đối xứng tâm (single_inf 0.82 -> double_inf 0.92). Ví dụ crescent set_000408_t8: sparrow 0.658, lattice vô hạn 0.896 (strip600 0.724); bar set_000705_t1: sparrow 0.872, lattice 0.925.
2. Nhưng tổn thất vô hạn -> strip hữu hạn rất lớn: trung vị theo loại 0.17 (Wd=600) và 0.057 (Wd=6000); với mảnh >= 8% là 0.28 và 0.10. Mảnh lớn (>= 15% bộ; ví dụ bar 459 x 162 mm ở set_000408_t3) trong strip cao 1500 chỉ có 3-9 hàng, phần cắt tường trên/dưới/biên + bước nguyên chiếm phần lớn tổn thất. Strip600 của mảnh lớn trung vị 0.65 (chỉ 7-17 mảnh một strip), thấp hơn cả sparrow-homog (~0.79).
3. Chỉ ở Wd = 6000 (cả tấm vải cho một loại, không thực tế vì phải đúng n*q_t và chung vải với các loại khác) strip lattice mới ~ ngang rho_mix (0.821 vs 0.836).

## 4. Kiểm chứng
- 40 (loại, lattice) ngẫu nhiên (25 single, 15 double), vá 8x8 ô (64 mảnh single / 128 double): khoảng cách nhỏ nhất giữa mọi cặp mảnh GỐC = 1.0021 mm >= 1.0 (40/40 hợp lệ).
- 12 layout strip ngẫu nhiên (Wd 300/600/6000) dựng lại từ (phi, offset) đã lưu: số mảnh khớp đúng số đếm, tất cả nằm trong chữ nhật, khoảng cách nhỏ nhất 1.0026 mm (12/12 hợp lệ). `results/bench/v3_d6/validation.json`.
- Chưa kiểm: so với một lattice-packer độc lập khác; tối ưu của tìm kiếm là gần đúng (lấy mẫu biên + tinh chỉnh cục bộ), nên mật độ là cận dưới của trần lattice thật.

## 5. Quyết định
Quy tắc: GO nếu trung vị rho_lat_strip >= rho_mix + 0.04; KILL nếu <= +0.015.
- Strip thực tế (Wd 300-1200, strip_adapt): trung vị -0.14...-0.27 so với rho_mix; ngay cả Wd = 6000: -0.015. **KILL cho hướng "type-column composer" thuần lattice** như đã mô tả (cột theo loại + lattice cắt thẳng).
- Nhưng kết quả KHÔNG phủ nhận trần: lat_inf = 0.926 (+0.090) và sparrow-homog thấp hơn trần 0.13. Phần mất 0.057-0.17 là tổn thất biên của một lattice cắt thô, không phải giới hạn hình học. Hướng tiếp theo đáng thử [H, chưa chạy]: (a) lattice ở phần lõi + lấp biên/tường bằng sparrow hoặc mảnh nhỏ (nhất là mảnh nhỏ <3%, đã đạt strip600 0.84-0.87); (b) khởi tạo sparrow bằng layout lattice (warm start) cho khối k bộ; (c) cho phép lattice biến dạng/đổi phi theo hàng gần tường. Đo trước bằng cách đếm số mảnh còn lấp thêm được vào phần dư của strip lattice.

## 6. Lệnh chạy
```
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d6
export PYTHONPATH=/Users/mac/Documents/ITHackathon/src
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
for s in 0 1; do $PY experiments/v3_d6/lattice.py experiments/v3_d6/plan.json $s 2 results/bench/v3_d6/types; done   # 2 tiến trình song song
$PY experiments/v3_d6/aggregate.py; $PY experiments/v3_d6/run_validate.py; $PY experiments/v3_d6/render.py
```
`plan.json` = danh sách loại từ `results/bench/v3_d1/results.json` (D1). JSON theo loại (`results/bench/v3_d6/types/`) chứa hình mảnh dữ liệu chính thức nên KHÔNG commit.

## 7. Hạn chế
- 12/122 loại nhỏ chưa chạy; chế độ rẻ cho mảnh < 3% (và 3 cấu hình t/step khác nhau do chỉnh tốc độ giữa chừng: 4 loại lớn đầu chạy với nt=100, phần còn lại nt=60).
- Tìm lattice là lấy mẫu biên + tinh chỉnh cục bộ, không chứng minh tối ưu; chỉ góc tương đối 180 độ trong double lattice.
- Strip: chỉ lattice nguyên (không cắt/biến dạng gần tường); lưới offset hữu hạn; không ràng buộc số lượng đúng n*q_t, phần dư, hay ghép các loại cạnh nhau (biên giữa các cột). Harmonic coi mỗi loại có strip riêng.
- Máy dùng chung (load 25+) nên thời gian chạy không đại diện.
