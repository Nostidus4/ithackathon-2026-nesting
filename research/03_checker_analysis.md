# 03 — Phân tích checker chính thức (demo site)

Ký hiệu: **[FACT]** = thấy trực tiếp trong code đã tải; **[INFER]** = suy luận, chưa có bằng chứng trực tiếp.

## 1. Nguồn đã kiểm tra

Site https://it-hackathon-2026.vercel.app/ là SPA Vite + React (không có API route, không có URL ngoài trong bundle; mọi thứ chạy client-side). Raw download lưu ở `docs/competition/checker_site/`:

| File | Nội dung |
|---|---|
| `index.html` | shell, trỏ tới bundle |
| `index-DDIBCydP.js` (85 KB) | UI + bản sao checker chạy main thread + import/export + presets (5 bộ `set_0000..0004`) |
| `layoutAnalysis.worker-ClhI_8TV.js` (14.6 KB) | **Web Worker chứa checker** (hàm `xt` = validate, `Mt` = validate + tính điểm) |
| `RulesSlideshow-DkzS0aeR.js`, `InteractiveGuide-BMRXc4tG.js` | slide luật, ví dụ output format |
| `react-vendor.js`, `index.css` | không liên quan |

- Source map: `*.js.map` trả 404 -> không có source gốc. Bản prettify (prettier) để tham chiếu dòng: `experiments/checker_probe/pretty/` (số dòng dưới đây là của bản prettified; tên hàm là tên minified).
- GitHub `miqua2308` (read-only qua api.github.com): có repo `ITHackathon`, `projectHackathon`... Tôi **chưa đọc nội dung** các repo này (chỉ liệt kê). `data/official_repo/README.md` (bản local) chỉ mô tả input, không mô tả output/checker.
- Không có file checker Python / sample output tải được trên site.

## 2. Input mà demo chấp nhận (hàm `dt`, index.js:5343)

[FACT] `L` mặc định 6000, `W` mặc định 1500; `pieces[].id`, `quantity` (hoặc `count`, mặc định 1), `vertices` (>=3 điểm, số hữu hạn). Bỏ đỉnh liên tiếp trùng và đỉnh cuối trùng đỉnh đầu. Có hỗ trợ piece tròn (`radius`/`shape:"circle"`) — train set không có. Gap `g` = hằng `GAP_MM: 1` (index.js:51), checker nhận `g` trong problem object (`_n`).
[FACT] Giới hạn UI: `MAX_PLACED_PIECES: 400` (import > 400 placements bị từ chối ở UI) — chỉ là giới hạn UI, không chắc judge có.

## 3. Output format

### 3.1 Format demo xuất/nhập (`Bt`, index.js:4461; import `ct` ~4670; `rs` 5279)
[FACT] Xuất file `placements.json`:
```json
{"placements":[
  {"set_id":0,"piece_id":"A1","vertices":[[x,y],[x,y],...]},
  {"set_id":0,"piece_id":"A2","vertices":[...]}
]}
```
- `vertices` = **đỉnh đã biến đổi (tuyệt đối)**, cùng thứ tự và cùng số đỉnh với polygon input (sau khi lọc đỉnh trùng). Làm tròn 6 chữ số thập phân (`Se`).
- `piece_id` = **mã chữ theo chỉ số loại mảnh trong input** (`displayCode`: A, B, ..., Z, AA...) + số thứ tự trong cùng `set_id` (A1, A2...). Không phải `id` gốc như `piece0`. Slide luật xác nhận: "A có quantity 2 nên xuất hiện thành A1 và A2", ví dụ `"piece_id":"D1"`, mảnh tròn `{"piece_id":"C1","center":[260,50]}`.
- `set_id` = số nguyên >= 0 (kit index).
- Import (`is`): khớp `piece_ref`/`piece_id` theo id đầy đủ, hoặc `id`/`label` (nếu duy nhất), hoặc `displayCode+digits`. Tức import chấp nhận cả `piece0`-style lẫn `A1`-style.
- Import **khôi phục phép biến đổi từ vertices chỉ cho góc 0/90/180/270** (`rs`: thử 4 góc, so khớp từng đỉnh sai số < 1e-5). Nếu không khớp, fallback đọc các field `rotation`, `x`, `y` (độ, x/y xem 3.2). Nếu cũng không có -> "outputImportInvalid". **Probe xác nhận**: vertices xoay 37° -> import trả `null`; vertices lật gương -> `null`.
- Dòng slide: "xoay ngược chiều kim đồng hồ quanh G (trọng tâm); góc 0° đến <360°; gốc dưới-trái, X phải, Y lên; ô đặt mỗi mảnh là hình vuông cạnh 2R tâm tại G, x,y là góc dưới-trái ô".

### 3.2 Mô hình nội bộ của checker (placement)
[FACT] Checker nhận `{piece, kit, rot, x, y}`; hình học đặt mảnh (`F`, worker:52):
```js
// F(polygon, rotDeg, x, y):  (gx,gy)=centroid (diện tích, tt), radius = max |v - G|
 g = x + radius; h = y + radius;
 out = [ g + dx*cos - dy*sin , h + dx*sin + dy*cos ]   // dx = vx-gx, dy = vy-gy; xoay CCW quanh centroid
```
=> `(x,y)` = góc dưới-trái của hình vuông cạnh 2R ngoại tiếp bao quanh centroid, **không phải** bbox/vertex đầu. Rotation là độ, kiểm `0 <= rot < 360` (`K`, worker:439).

### 3.3 Điều CHƯA xác định
[FACT/gap] Site không có bước "submit"; judge thật (nếu khác demo) không đọc được. [INFER] Output nộp thật rất có thể đúng format 3.1 (vertices tuyệt đối + `set_id` + `piece_id`), vì UI "Tải tệp" xuất đúng file đó và slide "Output" mô tả nó. Nhưng: (a) judge thật có kiểm tra vertices có đồng dạng (congruent) với input hay không, và nó khôi phục góc ra sao — **không thấy trong code demo** (demo chỉ khôi phục 4 góc vuông khi import; còn lại cần field `rotation,x,y`); (b) `piece_id` thật là `A1`-style hay `id` gốc — import chấp nhận cả hai, judge thật không rõ.

## 4. Thuật toán validate (`xt`, worker:466–690)

[FACT] Các bước, theo thứ tự:
1. **Problem hợp lệ**: `L,W` nguyên dương, `g` nguyên >= 0 (default 1) — nếu không -> `NON_INTEGER`. (Chú ý: `L,W,g` phải *nguyên*; `dt` không ép nguyên L,W nhưng `xt` có.)
2. **Piece def**: `count` nguyên > 0; polygon phải **simple** (`rt`): BigInt cho tọa độ nguyên, float cho còn lại; cấm đỉnh trùng, 3 đỉnh thẳng hàng quay đầu (spike), diện tích 0 (|2A| <= 1e-12 khi float), tự cắt (`ct`/`lt`, eps 1e-12/1e-9). -> `NOT_SIMPLE`.
3. Mỗi placement: piece tồn tại (`UNKNOWN_PIECE`); `0 <= rot < 360` finite (`BAD_ROTATION`); `x,y` finite, `kit` nguyên >= 0 (`NON_INTEGER`).
4. **Trong vải** (worker ~570): bbox của polygon đã biến đổi phải thỏa
   `minX >= -1e-6, minY >= -1e-6, maxX <= L+1e-6, maxY <= W+1e-6` (`OUT_OF_SHEET`). **Không yêu cầu cách mép**; chạm mép OK.
5. **Khe tối thiểu** cho mọi cặp placement (kể cả khác bộ), (worker:592–640): `a = max(0, g - 1e-6)` (= 0.999999 khi g=1). Loại nhanh bằng bbox: bỏ qua cặp nếu `u.maxX + a <= I.minX` (hoặc 3 hướng còn lại). Còn lại gọi `nt(P,Q,g,1e-6)`:
   - Nếu cả hai polygon đều **toàn tọa độ nguyên** (`E`: `Number.isInteger`, nên `37.0` cũng tính là nguyên): giao nhau/chạm/chứa -> fail (BigInt exact); rồi với mọi đỉnh của P tới mọi cạnh của Q và ngược lại, bình phương khoảng cách (hữu tỉ BigInt) phải `>= a²`.
   - Ngược lại (đường **float**, hầu hết mảnh đã xoay): `ut(P,Q,a)`: (i) `at` = giao cạnh-cạnh (`ft`, eps bbox 1e-5, eps tham số 1e-9/1e-12) hoặc đỉnh đầu nằm trong polygon kia (ray cast, chạm cạnh tính "trong") -> fail; (ii) với mọi cặp (đỉnh, cạnh) hai chiều: `sqrt(dist²) + 1e-10 < a` -> fail.
   - => ngưỡng hiệu dụng **0.999999 mm** (+1e-10). Khoảng cách chỉ đo **đỉnh–cạnh** (đúng với polygon không giao nhau). Không dùng buffer/Clipper/turf/jsts; **hình học tự viết**, float64 + BigInt cho nhánh nguyên.
   - Kết quả cache theo chữ ký `(piece|rot|x|y)` của cặp.
6. **Đủ bộ** (worker:~645): gom theo `kit`; mỗi `kit` phải có đúng `count` mảnh cho **từng** loại và không loại lạ; `kit < 0` -> lỗi. -> `INCOMPLETE_KIT`.
7. Nếu có bất kỳ lỗi nào: `valid:false, n:0, util:0` (**một lỗi làm mất toàn bộ điểm**, kể cả bộ đầy đủ khác).
8. Hợp lệ: `n = số kit_id khác nhau`, `A = Σ count*area(polygon)` (shoelace, `Z`), `WA = L*W - n*A`, `util = n*A/(L*W)`.

Ghi chú: `Mt` (dùng cho UI, có `sources` = nhiều bộ mẫu và `cutItems`) tính `WA = L*W - tổng diện tích mọi mảnh đã đặt` và `n` = số kit đủ mảnh — với 1 source thì trùng `xt`.

## 5. Tính điểm

[FACT] Demo chỉ hiển thị: số bộ `n` ("Bộ đã cắt"), số mảnh, `WA` (vải thừa), tỷ lệ thừa `WA/(L*W)*100`, diện tích vải, thời gian xếp (stopwatch tay, chỉ để hiển thị), trạng thái HỢP LỆ/KHÔNG. Luật trong UI: "Khi hợp lệ: WA = L×W − n×A_bộ". Không có tie-breaker nào trong code. [INFER] Điểm chính = `n` (tối đa), phụ = `WA` nhỏ nhất, nhưng thứ tự/ trọng số thật của giải **không có trong code**.

## 6. Demo có chạy solver baseline không?
[FACT] Không có solver. "+ Thêm" (`ut` ~index.js:947, `fn` ~1000) chỉ đặt mảnh kéo-thả/gợi ý kiểu MaxRects trên bbox với góc {0,90,180,270}, bước snap 5 mm — công cụ thủ công, không phải baseline thi.

## 7. Probe local (experiments/checker_probe/)
`probe.js` nạp **nguyên bản** worker (không sửa) vào node và gọi `xt`. Kết quả (`probe_output.txt`):
- Naive 1 bộ `set_000000` (12 mảnh, rot 0, lưới shelf, margin 5): **VALID n=1**.
- Chồng nhau: GAP_VIOLATION; x<0: OUT_OF_SHEET; thiếu 1 mảnh: INCOMPLETE_KIT; rot=360 hoặc -1: BAD_ROTATION; piece lạ: UNKNOWN_PIECE+INCOMPLETE_KIT; rot 37.5 hợp lệ.
- Gap 2 hình vuông 100x100: 0, 0.5, 0.999, **0.9999989 -> INVALID**; **0.9999991 -> VALID**; 1, 1.0001 VALID (cả rot 0 và rot 90). Tức ngưỡng ~0.999999 đúng như phân tích.
- Biên: bbox.minX = -1e-7 VALID, -2e-6 INVALID; maxX = L+5e-7 VALID, L+2e-6 INVALID.
- Flip: không biểu diễn được trong mô hình placement (chỉ rot); ở lớp import, vertices lật gương -> không khớp -> null (reject).
- `example_output_set_000000.json`: output mẫu đúng format 3.1 (12 placements, `piece_id` A1, A2, ...).
Chưa chạy trên browser; không cần vì worker chạy được trong node.

## 8. Mâu thuẫn / mơ hồ
1. Format nộp thật chưa chắc = format demo; demo import chỉ phục hồi 4 góc vuông từ vertices.
2. `piece_id`: demo xuất `A1` (mã chữ + số), không phải `piece0`. Nên xuất theo `A1` nhưng test thêm với id gốc nếu có cách.
3. Kiểm tra congruence của vertices nộp: **không có** trong checker worker (checker làm việc trên `(rot,x,y)`, tự dựng lại đỉnh). Judge thật phải tự suy ra rot/x/y từ vertices hoặc kiểm đồng dạng — chưa biết dung sai.
4. `L,W` phải nguyên trong `xt` (ok với 6000x1500).
5. Gap eps: 1e-6 (nội bộ) — nghĩa là 0.9999995 mm được chấp nhận.

## 9. Trường hợp pass validator của ta nhưng có thể fail ở judge
- Khe 0.999999–1.0 mm (ta cần >= 1.0 chặt hơn; nên đặt biên an toàn >= 1.0+1e-3 vì làm tròn 6 chữ số khi xuất).
- Vertices xoay góc bất kỳ chỉ có `vertices` (không `rotation,x,y`) — import demo sẽ fail; judge thật có thể cũng cần khôi phục.
- Sai thứ tự/ số lượng đỉnh so với input (demo yêu cầu `vertices.length == polygon.length` và đúng thứ tự khi khôi phục).
- Polygon đầu vào có đỉnh trùng liên tiếp: demo lọc trước khi so khớp -> xuất theo polygon đã lọc.
- Cặp khác bộ cũng phải cách >= g (checker xét mọi cặp).
- Một bộ thiếu mảnh làm invalid **cả file** (không phải chỉ bỏ bộ đó) -> solver phải chỉ xuất các bộ đủ.
- `set_id` phải nguyên >= 0; làm tròn 6 chữ số có thể làm gap rơi dưới ngưỡng.
- Mảnh chạm mép nhưng vượt 1e-6.

## 10. Khuyến nghị validator của ta
- Port nguyên `xt` logic (đã có chạy được trong `probe.js`; có thể gọi trực tiếp file worker gốc bằng node làm oracle).
- Dùng `g_eff = 1.0 + 1e-3` khi sinh nghiệm; validator báo lỗi nếu dist < 0.999999 (khớp checker), cảnh báo nếu < 1.0.
- Xuất `vertices` làm tròn 6 chữ số rồi **validate lại chính file đã xuất** (đã làm tròn).
- Xuất thêm `rotation` (độ, CCW quanh centroid), `x`, `y` (theo `F`) cạnh `vertices` — demo ignore field thừa và dùng làm fallback; chưa biết judge thật có chịu field thừa không (cần xác nhận với BTC).
- Đặt bộ đủ mảnh duy nhất; đánh số `set_id` liên tục từ 0; `piece_id` = `A1`-style.
- Kiểm đồng dạng: vertices xuất phải = `F(polygon, rot, x, y)` với sai số < 1e-5.

## 11. [BỔ SUNG 2026-12-13, Opus] Lỗi báo sai (false positive) của checker demo
**[FACT, tái hiện được]** Hàm `ft` (giao đoạn thẳng): khi hai đoạn song song (|cross| ≤ 1e-12) nó rơi vào nhánh "thẳng hàng" `X(...)` chỉ kiểm tra bbox của đầu mút, **không kiểm tra hai đoạn có cùng đường thẳng**. Do đó hai cạnh xiên song song, cách nhau vài mm nhưng bbox chồng nhau, bị coi là cắt nhau ⇒ `GAP_VIOLATION`.
- Tái hiện: set_000270 (H3 p3), piece8 ở 90°/270°, khoảng cách thật 7.78 mm, `at()` trả true. Script: scratchpad dbg270.js.
- Hay xảy ra khi hai bản của cùng loại mảnh xoay cùng góc hoặc lệch đúng 180°.
- Ảnh hưởng đo được trên kết quả tốt nhất mỗi họ (oracle invalid / tổng): A 30/30, C 22/30, H2 1/30, sparrow 3/31, H3 1/23, B 0/30. Tất cả các cặp bị báo có khoảng cách thật ≥ 1.04 mm (validator chính xác: hợp lệ).
- Hệ quả: mọi nghiệm phải qua **cả hai** checker. Khắc phục dự kiến: xoay rất nhỏ (Δ ~1e-8 rad) quanh trọng tâm để phá song song tuyệt đối (src/nesting/oracle_repair.py).
- **[?] Câu hỏi cho BTC:** checker chấm thật có dùng cùng hàm `ft` không? Nếu có, đây là lỗi làm hỏng nghiệm hợp lệ.
