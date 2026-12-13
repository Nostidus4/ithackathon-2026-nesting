# Exp D — sparrow làm benchmark tham chiếu (SOTA ISP solver)

Mục đích: đo coverage n/UB mà một solver strip packing SOTA đã công bố đạt được trên dữ liệu của mình (calibration, không phải lời giải của mình). Sản phẩm: `experiments/sparrow_ref/{convert,run,aggregate}.py`, `go.sh`; kết quả thô `results/bench/sparrow_ref/` (a120.jsonl, b600.jsonl, *_summary.jsonl, mỗi run có input/output sparrow và `solution_ours.json` cho run hợp lệ).

## 1. Công cụ
- **sparrow** v0.3.0 (Gardeyn, Vanden Berghe, Wauters 2025; commit `6186a79`), **licence MIT** (Copyright 2025 Jeroen Gardeyn, KU Leuven). Dependency `jagua-rs 2.0.0` (MPL-2.0, tải bởi cargo). Cài đặt: `brew install rustup` rồi `rustup default stable` (rustc 1.94.0 >= 1.90 yêu cầu), clone vào `external/sparrow`, `cargo build --release` thành công (1 phút 7 giây). Binary: `external/sparrow/target/release/sparrow`. Không dùng `simd`/nightly/`target-cpu=native` (build mặc định, có thể chậm hơn bản tối ưu một chút).
- CLI: `-i input.json -t <giây> --workers N -s seed [-x]`. Thời gian chia 80% exploration / 20% compression. Output `output/final_<name>.json` (cwd-relative). Mặc định 3 workers.
- Input (jagua-rs 2.0): `strip_height` (cố định, chiều y), chiều x (width) được tối thiểu hoá; mỗi item cần `orientation.rotation` = `continuous` | `stepped` | `discrete`; `min_item_separation` ở cấp instance; `demand`.

## 2. Chuyển đổi
- Instance + n -> sparrow: mỗi loại mảnh là một item (`id` = type_index), `demand = quantity * n`, `rotation: {"mode":"continuous"}`, không `reflection_axes` (không mirror), `strip_height = 1500 + 2*sep`, `min_item_separation = sep`.
- **Clearance**: `sep = 1.005` (1 mm + 0.005 mm margin cho f32 của sparrow). Sparrow inflate mỗi mảnh `sep/2` và **deflate container `sep/2` mọi phía** (đọc từ jagua-rs `import.rs`/`problem.rs`), tức khoảng cách mảnh-mép cũng >= `sep`, không phải 0. Cách xử lý: `strip_height = W + 2*sep` và tịnh tiến toàn bộ output `(-sep, -sep)`, nhờ đó khoảng cách tới mép của mình chính xác >= 0 (không mất 2 mm bề rộng). Chiều dài ℓ của mình = max x thực của các đỉnh sau khi tịnh tiến (trừ `sep` ở mép trái; `strip_width` của sparrow lớn hơn ~2.0 mm). Kiểm chứng: `strip_width - len` = 2.01 mm trong các run.
- Sparrow -> Solution: placement ngoài là `q = Rot(theta_deg)·p + t` áp lên polygon gốc (xoay ngược chiều kim đồng hồ rồi tịnh tiến; sparrow tự center về centroid bên trong nhưng export đã undo `pre_transform`). Công thức của mình: `Q = T + Rot(θ)(P−G)` nên `T = t + Rot(θ)·G`, θ = radians(rotation). Gán kit: placement thứ k của type i vào kit `k // quantity` (mọi cách gán đều hợp lệ vì các instance của cùng type là như nhau). Kiểm tra bằng `nesting.validate.validate` trên JSON output đã dựng lại từ (θ, T) bằng float64. Quy ước đúng được xác nhận thực nghiệm: các run feasible có `min_gap` nhỏ nhất 1.0045 mm và **0 lỗi** nào khác ngoài `OUT_OF_SHEET` (với run ℓ > 6000) trên tất cả 89 run; nếu sai chiều xoay/tịnh tiến sẽ có GAP_VIOLATION/overlap.
- Tiêu chí chấp nhận: ℓ <= 6000 **và** valid theo validator của mình. Mọi run feasible đều valid.
- Hệ quả bảo thủ đã biết: sparrow đơn giản hoá polygon (`poly_simpl_tolerance=0.001`) và đóng các hốc hẹp (narrow concavity) theo hướng inflate (conservative), và sep=1.005 thay vì 1.0; hai điều này làm sparrow hơi thiệt (vài phần nghìn).

## 3. Quy trình thực nghiệm
- mini_30 (`results/dataset_analysis/split.json`). Với mỗi instance, tìm n lớn nhất có run feasible: bắt đầu `n0 = floor(0.88·UB)`, sau mỗi run ước lượng `n_est = floor(n·6000/ℓ)`, tăng/giảm tới khi biên feasible/infeasible. Một seed (`-s 0`), **2 threads (workers=2)**, chạy tuần tự từng run một, `-t 120` (budget a) trên cả 30 instance (81 run, mỗi run ~122 s wall). Budget b: `-t 600` trên 5 instance (mỗi 6 instance của mini_30: set_000033, 101, 293, 572, 837), bắt đầu từ n_a+1 (n_a coi như đã feasible, không chạy lại), 8 run.
- Chỉ dùng 2 threads theo yêu cầu điều phối (máy 8 core bị nhiều agent chiếm). Một lần chạy ban đầu với 3 threads bị huỷ sau 2 instance và chạy lại từ đầu với 2 threads (dữ liệu huỷ trong `_aborted_3thread/`, không dùng).
- **Contention**: load average lúc bắt đầu các run a120: khoảng 4–193 (trung vị 12; lúc đầu các agent khác đang chạy rất nặng, sau đó thấp ~7–13); các run b600: ~7–26. Vì vậy thời gian CPU thực của sparrow thay đổi theo run; kết quả là cận dưới của năng lực sparrow, Opus sẽ chạy lại trong điều kiện kiểm soát.

## 4. Kết quả
Bảng mỗi instance (len(n) và density là của run feasible tốt nhất; "tried" liệt kê mọi n đã chạy ở 120 s kèm ℓ của run đó, ℓ > 6000 là infeasible; density = n·A_set/(ℓ·1500) với ℓ là chiều dài thực của run đó, **không** phải 6000):

| set | types/pieces per kit | UB | n@120s | n/UB | len(n) mm | density | wall s | valid | tried n (len mm) | n@600s | n/UB | len | density | wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| set_000033 | 16t/34p | 9 | 7 | 0.778 | 5344 | 0.818 | 122 | True | 7(5344), 8(6051) | 8 | 0.889 | 5910 | 0.845 | 603 |
| set_000037 | 10t/19p | 34 | 26 | 0.765 | 5963 | 0.765 | 126 | True | 29(6592), 26(5963), 27(6115) |  | | | | |
| set_000041 | 10t/21p | 32 | 25 | 0.781 | 5879 | 0.794 | 126 | True | 28(6560), 25(5879), 26(6123) |  | | | | |
| set_000048 | 7t/19p | 10 | 8 | 0.800 | 5807 | 0.810 | 122 | True | 8(5807), 9(6736) |  | | | | |
| set_000070 | 12t/25p | 41 | 33 | 0.805 | 5864 | 0.815 | 121 | True | 36(6395), 33(5864), 34(6060) |  | | | | |
| set_000096 | 14t/31p | 7 | 6 | 0.857 | 5760 | 0.796 | 121 | True | 6(5760), 7(6714) |  | | | | |
| set_000101 | 9t/20p | 35 | 28 | 0.800 | 5735 | 0.820 | 122 | True | 30(6180), 29(6027), 28(5735) | 29 | 0.829 | 5870 | 0.830 | 605 |
| set_000136 | 7t/15p | 35 | 28 | 0.800 | 5877 | 0.814 | 122 | True | 30(6349), 28(5877), 29(6056) |  | | | | |
| set_000249 | 15t/32p | 17 | 14 | 0.824 | 5867 | 0.820 | 122 | True | 14(5867), 15(6259) |  | | | | |
| set_000264 | 16t/30p | 11 | 9 | 0.818 | 5631 | 0.819 | 123 | True | 9(5631), 10(6323) |  | | | | |
| set_000270 | 9t/21p | 13 | 11 | 0.846 | 5989 | 0.810 | 121 | True | 11(5989), 12(6485) |  | | | | |
| set_000278 | 13t/30p | 21 | 18 | 0.857 | 5959 | 0.824 | 124 | True | 18(5959), 19(6200) |  | | | | |
| set_000293 | 15t/33p | 15 | 12 | 0.800 | 5656 | 0.801 | 123 | True | 13(6150), 12(5656) | 12 (=a) | 0.800 | - | - | - |
| set_000400 | 8t/18p | 36 | 29 | 0.806 | 5645 | 0.835 | 121 | True | 31(6039), 30(5781), 29(5645) |  | | | | |
| set_000412 | 8t/17p | 25 | 20 | 0.800 | 5849 | 0.813 | 121 | True | 22(6451), 20(5849), 21(6113) |  | | | | |
| set_000459 | 11t/22p | 16 | 12 | 0.750 | 5472 | 0.804 | 122 | True | 14(6364), 13(6046), 12(5472) |  | | | | |
| set_000486 | 8t/20p | 23 | 19 | 0.826 | 5842 | 0.822 | 121 | True | 20(6175), 19(5842) |  | | | | |
| set_000537 | 16t/28p | 9 | 8 | 0.889 | 5911 | 0.813 | 121 | True | 7(5149), 6(4409), 8(5911), 9(6634) |  | | | | |
| set_000572 | 9t/19p | 30 | 24 | 0.800 | 5970 | 0.787 | 122 | True | 26(6473), 24(5970), 25(6213) | 24 (=a) | 0.800 | - | - | - |
| set_000590 | 12t/28p | 17 | 14 | 0.824 | 5786 | 0.813 | 124 | True | 14(5786), 15(6163) |  | | | | |
| set_000688 | 14t/28p | 33 | 24 | 0.727 | 5214 | 0.824 | 122 | True | 29(6361), 27(5884), 26(5693), 25(5379), 24(5214) |  | | | | |
| set_000693 | 12t/29p | 38 | 31 | 0.816 | 5792 | 0.825 | 122 | True | 33(6219), 31(5792), 32(6020) |  | | | | |
| set_000787 | 10t/24p | 20 | 17 | 0.850 | 5996 | 0.824 | 122 | True | 17(5996), 18(6560) |  | | | | |
| set_000824 | 11t/22p | 42 | 32 | 0.762 | 5461 | 0.819 | 121 | True | 36(6125), 35(5956), 34(5810), 33(5651), 32(5461) |  | | | | |
| set_000837 | 11t/32p | 21 | 16 | 0.762 | 5456 | 0.815 | 121 | True | 18(6272), 17(5867), 16(5456) | 17 | 0.810 | 5763 | 0.820 | 603 |
| set_000853 | 6t/18p | 41 | 32 | 0.780 | 5869 | 0.788 | 122 | True | 36(6586), 32(5869), 33(6111) |  | | | | |
| set_000863 | 16t/38p | 19 | 15 | 0.789 | 5833 | 0.802 | 123 | True | 16(6164), 15(5833) |  | | | | |
| set_000903 | 12t/23p | 14 | 11 | 0.786 | 5728 | 0.784 | 122 | True | 12(6307), 11(5728) |  | | | | |
| set_000925 | 10t/21p | 20 | 17 | 0.850 | 5973 | 0.827 | 122 | True | 17(5973), 18(6317) |  | | | | |
| set_000979 | 7t/18p | 24 | 18 | 0.750 | 5700 | 0.782 | 121 | True | 21(6600), 19(6005), 18(5700) |  | | | | |

**Tổng hợp**
- **Mean n/UB @120 s (30 instance, 2 threads) = 0.803** (min 0.727, max 0.889; không instance nào đạt UB). Mean density của run feasible tốt nhất = 0.810; mean density toàn bộ 81 run = 0.809 (0.765–0.843), gần như không phụ thuộc cỡ instance (UB < 15: 0.807; 15–25: 0.809; > 25: 0.809).
- **Subset 5 instance: n/UB @120 s = 0.788, @600 s = 0.825** (+0.037; mean density @600 s = 0.832). 3/5 instance tăng thêm đúng 1 kit nhờ 600 s (033: 7->8, 101: 28->29, 837: 16->17); 293 và 572 không tăng (n+1 cho ℓ = 6070 và 6110, hụt 1–2%).
- Validity: 100% run feasible valid theo validator của mình; 41/81 run ở 120 s infeasible chỉ vì ℓ > 6000 (OUT_OF_SHEET), không có GAP_VIOLATION nào.
- Runtime: 121–126 s wall cho budget 120 s; 602–606 s cho budget 600 s.

## 5. Quan sát: cái gì giới hạn n
1. **Density là yếu tố chính**: n/UB ≈ density (0.803 vs 0.810), vì UB_area giả định density 100%. Sparrow ở 120 s đạt ~0.81 ± 0.02 trên garment thật với continuous rotation, thấp hơn E(ρ)=91.7% sparrow báo cáo cho ESICUP TROUSERS (20 phút, 3 thread, 100 run; chưa xác định nguyên nhân chênh: budget 10x nhỏ hơn, contention, instance khác; không kiểm chứng ở đây).
2. **Lượng tử hoá n**: slack trung bình (6000−ℓ)/6000 của run feasible tốt nhất = 4.0%; nếu bỏ lượng tử hoá (n_cont = n·6000/ℓ) thì mean n_cont/UB = 0.837, tức khoảng 0.034 điểm n/UB bị mất do phải làm tròn xuống số kit nguyên, lớn nhất ở UB nhỏ (UB = 7–11, một kit = 9–14% UB).
3. **Thêm thời gian giúp rõ rệt nhưng giảm dần**: 5x thời gian cho +0.037 n/UB và +0.02 density. Nhiều run ở ranh giới (ℓ = 6020–6070) hụt rất ít, nên kết quả nhạy với seed/nhiễu; một seed duy nhất nên n có sai số ±1 kit.
4. Điểm yếu chính tác giả nêu (không nhận cụm compact lặp lại) phù hợp bài toán n kit lặp: sparrow coi n·types item độc lập, không khai thác cấu trúc kit; đây là headroom cho phương pháp riêng (ví dụ ghép kit thành khối rồi lặp).

## 6. Caveats
- Chạy dưới CPU contention nặng (xem mục 3), chỉ 2 threads thay vì 3 mặc định của sparrow, một seed, không chạy SIMD/native build; con số là cận dưới thực tế.
- n tìm bằng bước lên/xuống thích ứng, không đảm bảo n* thật sự (n+1 có thể feasible với seed khác/thời gian lâu hơn; ngược lại n−1 chưa được xác nhận bằng run riêng nếu n lớn hơn infeasible ở ranh giới, nhưng n được báo luôn là n có run feasible valid cụ thể).
- Kết quả @600 s cho 5 instance dùng n_a làm cận dưới đã biết (không chạy lại n_a ở 600 s), nên n@600 s >= n@120 s theo cấu tạo.
- sep = 1.005 (thay vì 1.0) và simplification của sparrow làm sparrow hơi thiệt; edge = 0 mm đã xử lý chính xác nhờ strip_height = W + 2·sep.
- Tất cả run feasible đã validate; chưa chạy oracle node (`--oracle`) cho các nghiệm này.
