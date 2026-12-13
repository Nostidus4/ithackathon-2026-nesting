# exp_oracle_repair: vá false positive của demo checker bằng "tilt" nhỏ

## 1. Bug
Worker demo (`docs/competition/checker_site/layoutAnalysis.worker-ClhI_8TV.js`), hàm `ft(t,n,e,s)` (segment intersection):

```js
const r = n[0]-t[0], c = n[1]-t[1], o = s[0]-e[0], f = s[1]-e[1], m = r*f - c*o;
if (Math.abs(m) > 1e-12) { ... tham số g,h ... }
return X(t,t,n,e,s) || X(n,t,n,e,s) || X(e,t,n,e,s) || X(s,t,n,e,s);   // nhánh "collinear"
```
Khi hai cạnh song song (|cross| <= 1e-12) code rơi vào nhánh "collinear" `X(...)`, chỉ kiểm tra một đầu mút có nằm trong bbox của cả hai đoạn hay không, KHÔNG kiểm tra hai đoạn có cùng một đường thẳng. Hai cạnh xiên song song nhưng cách nhau vài mm (bbox chồng nhau) bị báo là cắt nhau, kéo theo `GAP_VIOLATION` dù khoảng cách thật >= 1.04 mm. Xảy ra với hai bản sao cùng loại ở cùng góc quay hoặc lệch đúng 180 độ (0/90/180/270 rất phổ biến). Lưu ý: điều kiện cũng phụ thuộc rounding float (cos 90° = 6e-17), nên là "may rủi" theo toạ độ cụ thể; ví dụ cạnh dài ~30 mm ở toạ độ lớn thường có |m| ~ 1e-11 và thoát bug.

## 2. Fix
`src/nesting/oracle_repair.py`: xoay mảnh quanh area centroid một góc nhỏ Δ, sinh lại đỉnh chính xác `Q = T + Rot(θ+Δ)(P-G)` (làm tròn 10 chữ số). Khi đó cross ≈ |a||b| sin Δ >> 1e-12 (Δ >= 1e-9 đã đủ, cạnh ngắn nhất 0.056 mm). Dịch chuyển <= R·Δ (R <= 300 mm, Δ ~ 1e-8..5e-8 => <= 1.5e-5 mm). Nếu bbox mới vượt biên tấm, tịnh tiến T lại vừa đủ (không vượt quá mức vi phạm ban đầu).

- `repair(inst, out_json, max_rounds=5, seed=0) -> (fixed, report)`: chạy oracle (node, worker gốc) + `validate(method="exact")`; parse `#i ... #j` từ message (worker chỉ trả 5 lỗi/lần gọi nên lặp tới khi sạch); với mỗi cặp xoay 1 mảnh (ưu tiên mảnh chưa xoay, ít flag hơn) với Δ toàn cục phân biệt +1e-8, -1e-8, +2e-8, ...; chỉ chấp nhận khi CẢ HAI checker valid. Không sửa input; nếu thất bại trả về input gốc và `report["ok"]=False` (caller có thể bỏ kit). Input đã valid cả hai: trả nguyên.
- `preventive_jitter(inst, solution)`: mỗi mảnh một Δ trong [1e-8, 5e-8] (41 mức cách nhau 1e-9, tô màu tham lam để các mảnh có bbox gần nhau không trùng mức; không dùng hash thuần vì va chạm giữa hàng xóm đủ làm song song trở lại). Nhận dict output hoặc `Solution`.
- Lưu ý khi dùng: gọi jitter/repair SAU khi mọi mảnh đã chốt vị trí, rồi validate lại bằng exact.

## 3. Test (`tests/test_oracle_repair.py`)
Cả 7 test pass; toàn bộ suite `pytest tests -q`: 76 passed.
- set_000270 (H3, #199 và #205): oracle invalid trước, cả hai valid sau (1 mảnh xoay).
- Synthetic: hai tứ giác xiên rot 0 và 180, gap ~5 mm, bbox chồng: oracle invalid, exact valid (tái hiện bug), sau repair cả hai valid; input không bị mutate. Preventive jitter cũng sửa được.
- Property: trên các output thật (hybrid_h2_t80_bl, module_tiling_best120), repair/jitter không biến exact-valid thành invalid; output đã sạch được trả nguyên.

## 4. Kết quả trên results hiện có (số set oracle-invalid / tổng)
`experiments/oracle_repair/recheck.py`; CSV: `results/bench/oracle_repair_summary.csv`; bản sửa: `results/bench/<run>_repaired/` (gốc không đụng).

| run | oracle-invalid trước | sau preventive_jitter | sau repair | exact-invalid sau (jitter/repair) | số lần xoay (repair) | max dịch chuyển đỉnh (mm) |
|---|---|---|---|---|---|---|
| module_tiling_best120 | 0/30 | 0 | 0 | 0/0 | 0 | 0 |
| nfp_blf_c_R4_area_ls | 30/30 | 0 | 0 | 0/0 | 476 | 4.0e-5 |
| overlap_min_d4_t120 | 22/30 | 0 | 0 | 0/0 | 69 | 1.1e-5 |
| hybrid_h2_t80_bl | 1/30 | 0 | 0 | 0/0 | 1 | 1.4e-7 |
| sparrow_ref/a120 (best n) | 3/30 | 0 | 0 | 0/0 | 8 | 5.7e-6 |
| h3/p3 | 2/28 | 0 | 0 | 0/0 | 12 | 1.1e-5 |

Kết luận: `preventive_jitter` một mình loại bỏ toàn bộ false positive trên 178 output mà không làm hỏng exact validator, nên có thể áp dụng như bước cuối trước khi ghi output; `repair` là lưới an toàn (dịch chuyển rất nhỏ, tối đa ~4e-5 mm). Chưa kiểm chứng: chạy trên instance có mảnh chạm sát biên tấm ở mọi trường hợp, và checker chính thức (không phải demo) có thể có hành vi khác.
