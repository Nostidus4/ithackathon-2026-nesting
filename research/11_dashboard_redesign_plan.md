# 11. Kế hoạch redesign dashboard KAS (web-react)

Trạng thái: **KẾ HOẠCH, chưa đổi code**. Mọi con số trong tài liệu lấy từ `web-react/public/data/summary.json` (sinh lúc 2026-12-14 19:54) và các file layout; không có số bịa. Ảnh audit: `web-react/screenshots/audit/` (5 trang x light/dark x desktop 1440x900 [`_fold` = màn đầu, không hậu tố = full-page 2600 px] x mobile 390). Ảnh tham chiếu: `web-react/screenshots/refs/`.

Số thật dùng cho mockup (mini_30 trừ khi ghi khác):
- n/UB trung bình: **KAS mới seed 0 = 0.851** (seed 1 = 0.853), KAS cơ sở 0.847, KAS H3e 0.847, **sparrow 120 s = 0.803**, Baseline B (module tiling) 0.797, A (NFP+BLF) 0.779, C (overlap-min) 0.755, shelf 0.351.
- KAS vs sparrow theo instance: thắng 23, hòa 7, thua 0 / 30; chênh trung bình +1.27 kit/instance. Caveat bắt buộc: sparrow 2 luồng/120 s/1 seed, KAS 8 luồng/`--time 100` -> chưa cùng ngân sách.
- 0 / 348 nghiệm không hợp lệ (validator của solver); wall tối đa 97.1 s; 133 instance (mini_30 30, dev-200 80, circles 20, q0 18).
- Ví dụ viewer `set_000278`: UB 21; KAS 19 kit, sparrow 18, Baseline B 17; mật độ 0.864, xmax 5996 mm, đuôi 4 mm. `commits` của KAS: (0.008 s, 4) -> (0.11 s, 16) -> (1.66 s, 18) -> (65.13 s, 19).
- Loss anatomy (ACC-2, mini_30): mảnh 83.0 %, trống 15.7 %, kerf 1.32 %; điểm trống: giữa các hull 8.42, trong hull 7.79, tổng 16.21. Độ nhạy: nén 4 % độ rộng khối -> n/UB 0.8496 -> 0.8847.
- Circles: KAS 0.823, shelf 0.358, hex-packing 0.665 (6 instance có hex).
- Layout lớn nhất: **1296 mảnh** (một run); file layout lớn nhất 333 KB; tổng `public/data` 8.1 MB, `summary.json` 96 KB; bundle JS hiện 607 KB.

---

## 1. UX audit hiện trạng

Nguồn: 30 ảnh chụp + đọc `src/App.tsx`, `pages/*`, `components/*`, `styles.css` (73 dòng CSS).

**Lưu ý kỹ thuật khi audit:** headless Chrome có chiều rộng cửa sổ tối thiểu (~500 px) nên ảnh mobile 390 bị cắt ngang; kết luận về tràn ngang trên mobile cần xác nhận lại bằng DevTools device mode/Playwright trước khi sửa. Hai điểm đã xác nhận được từ ảnh: nav xuống 3 dòng, và bảng/biểu đồ rộng không có chiến lược co.

### Danh sách vấn đề (mức độ: P0 = chặn ấn tượng/ demo, P1 = nghiêm trọng, P2 = đáng sửa, P3 = nhỏ)

| # | Mức | Nhóm | Vấn đề | Bằng chứng |
|---|---|---|---|---|
| 1 | P0 | Thông điệp 5 s | Trang đầu mở bằng đoạn văn định nghĩa (kit, n/UB, UB, khe 1 mm). Giám khảo không thấy **bố cục thật** hay con số thắng ngay. Hero là chữ, không có hình. Sản phẩm là hình học trực quan nhưng ảnh đầu tiên lại là cột bar. | `overview_light_desktop_fold.png` |
| 2 | P0 | Viewer | Bố cục chỉ là 1 khung trong "Card" dưới thanh điều khiển 6 control + 6 ô stats + note; hình bị ép nhỏ (cao ~330 px ở 1440 px), 570-1296 mảnh khó nhìn; không có full-screen, không minimap, không sidebar thông tin mảnh, không chọn kit, không reset bằng phím, không pan bằng bàn phím. Zoom chỉ 1 đến 40 và không thu nhỏ dưới home. Màu theo kit dùng 30+ màu neon không có hệ -> như "kẹo", không đọc được kit nào ở đâu. | `viewer_light_desktop.png` |
| 3 | P0 | Phong cách | Giống báo cáo in: nền xám + thẻ trắng viền mảnh, chữ hệ thống 14 px, mọi thẻ cùng trọng lượng, không có focal point; chú thích nguồn (`results/bench/...`) nằm giữa nội dung. Không có hình ảnh/illustration/motion; dark mode chỉ là đảo màu. | mọi trang |
| 4 | P1 | Phân cấp thông tin | Overview có 6 KPI ngang hàng (0.851, 0.803, 0.797, "0 / 348", "97.1 s", "133") nhưng chỉ 1 con số là thông điệp (KAS > sparrow). KPI "Wall tối đa" kèm chú thích 3 dòng về macOS ngủ; lỗi phép đo thành tiêu điểm. Cảnh báo công bằng nằm cuối thẻ, màu cam, dễ bị bỏ qua hoặc ngược lại làm yếu thông điệp. | `overview_light_desktop.png` |
| 5 | P1 | Điều hướng / luồng demo | Nav phẳng 5 mục, không có thứ tự kể chuyện (vấn đề -> ý tưởng -> kết quả -> bằng chứng). Không có "đi tới bố cục đẹp nhất/ví dụ chốt" từ Overview. Link instance ở Compare mở viewer nhưng mất trạng thái bộ dữ liệu A/B. Không có palette lệnh/phím tắt. | `App.tsx` |
| 6 | P1 | Biểu đồ | Bar ngang n/UB trục 0 đến 1: chênh 0.851 vs 0.803 (khoảng 6 %) gần như không thấy vì cả 3 cột KAS dài như nhau (0.847/0.850/0.851). 11 phương pháp, 11 màu độc lập, không phân nhóm; xanh KAS 5 sắc gần nhau. Waterfall ở Analysis thực ra không phải waterfall (cột trống = tổng, không nối). Chart anytime: 5 đường chồng nhau (gần như trùng), legend tràn, trục x log nhưng nhãn 0.1/1/10/100 không có lưới phụ. Bar circles 60 nhãn xoay. | `compare_light_desktop.png`, `analysis_light_desktop.png` |
| 7 | P1 | Mật độ / typography | Bảng 12.5 px, KPI sub 11.5 px, tiêu đề thẻ 16 px; tỉ lệ chữ phẳng (26/16/14/12). Tiếng Việt + thuật ngữ ("n/UB", "ACC-2", "gate 2", "kerf") không có tooltip giải thích; người ngoài không hiểu "KAS ACC-2 (gate 2)". Số tabular nhưng không căn dấu thập phân. | CSS, `Compare.tsx` |
| 8 | P1 | Mobile | Nav quấn 3 dòng, chiếm gần 1/4 màn đầu; chart ngang dùng `width=170` nhãn trục Y cố định; viewer không có chế độ xoay/tối ưu cảm ứng (pinch có `touch-action:none` nhưng không có pinch handler: chỉ wheel + pointer drag một ngón). (Cần xác minh thêm: tràn ngang thật hay chỉ do headless.) | `overview_dark_mobile.png`, `LayoutView.tsx` |
| 9 | P2 | Tương tác Compare | Không sắp xếp/lọc được, "dumbbell" 30 hàng là hình duy nhất cho từng instance; không bảng số, không search, không sparkline, không hover liên kết với viewer (preview). Phải đổi 2 `<select>` để so cặp khác; không "so với tốt nhất". | `Compare.tsx` |
| 10 | P2 | Trạng thái rỗng/tải | "Đang tải dữ liệu…" là chữ trơn (không skeleton), layout nhảy; lỗi dữ liệu hiện hướng dẫn chạy Python cho giám khảo (không thích hợp); không có empty state cho dev-200 (đang chạy). Upload không có dữ liệu mẫu 1-click. | `App.tsx`, `Upload.tsx` |
| 11 | P2 | Accessibility | Có `:focus-visible`, `aria-label` cho SVG (tốt) nhưng: SVG viewer không điều khiển được bằng phím; màu là kênh duy nhất phân biệt kit (không có pattern/nhãn); text-muted `#5d6676` trên nền `#f5f6fa` ~5.2:1 OK nhưng 11 px; badge xanh/đỏ chỉ dựa vào màu; không `prefers-reduced-motion` (hiện chưa có motion). Chưa đo Lighthouse. | CSS |
| 12 | P2 | Hiệu năng | 1 bundle JS 607 KB (recharts đầy đủ), không code-splitting; viewer SVG dùng `<use>` cho tối đa 1296 mảnh + state hover re-render từng pointer move (setHover) + `setView` mỗi pointermove -> React render mỗi frame; hover dựa vào `getAttribute('data-i')` trên SVG (hit-test của trình duyệt, chậm khi nhiều mảnh). Chưa đo 60 fps. Layout JSON nạp nguyên bản mỗi instance (OK ở 333 KB). | `LayoutView.tsx` |
| 13 | P3 | Nhất quán | `Seg` dùng `.on` xanh đặc ở mọi nơi (tab, toggle, theme) nên không phân biệt điều hướng vs bộ lọc; icon là ký tự Unicode (▲ ☾ ☀ ⟲); footer dài về nguồn dữ liệu. | `App.tsx` |

### Điểm đã tốt (giữ lại)
- Dữ liệu minh bạch, có caveat trung thực, validator-first (0/348 invalid) -> **là lợi thế tin cậy, giữ nhưng chuyển sang "Evidence drawer"**.
- Viewer đã có zoom neo con trỏ, tooltip mảnh, đồng bộ view 2 khung, URL state (`?ds=&set=&a=&b=`), dark mode theo OS.
- Số liệu được tính từ data (không hard-code) -> giữ nguyên nguyên tắc "mọi số truy vết được".

---

## 2. Nghiên cứu tham chiếu

Đã fetch trực tiếp (có tóm tắt từ trang): shadcn dashboard, Distill momentum, Linear redesign, Tremor, Ciechanowski, Vercel Web Interface Guidelines, PostHog, SVGnest. Các mục đánh dấu (*) dựa trên kiến thức có sẵn, **chưa fetch/xác minh trong phiên này** - nên mở lại xem trước khi bắt chước.

| # | Tham chiếu | URL | Nên mượn | Nên tránh |
|---|---|---|---|---|
| 1 | shadcn/ui Dashboard example | https://ui.shadcn.com/examples/dashboard (ảnh `refs/shadcn_dashboard.png`) | Sidebar trái + header mỏng; 4 KPI card với **badge delta** (+12.5 %) và dòng 1 câu diễn giải ("Trending up this month"); bộ chọn khoảng thời gian dạng segmented; bảng có chọn cột, phân trang; nền trung tính, token màu qua CSS variables. | Bản "SaaS doanh thu" chung chung: không có hình đặc thù miền (nesting). KPI giống hệt nhau về trọng lượng. |
| 2 | Linear (UI redesign) | https://linear.app/now/how-we-redesigned-the-linear-ui (ảnh `refs/linear_home.png`) | Hệ màu sinh từ **3 biến** (base, accent, contrast) trong LCH; chữ & icon trung tính đậm hơn ở light, sáng hơn ở dark; giảm sắc xanh để "trung tính, lâu dài"; font Inter (heading dùng bản Display); mật độ cao nhưng căn lề dọc/ngang nhất quán. | Mức tinh chỉnh quá sâu (không cần tự xây theme engine); giới hạn 1 accent. |
| 3 | Vercel Web Interface Guidelines | https://vercel.com/design/guidelines | Danh sách kiểm thu cụ thể: mọi luồng điều khiển bằng phím (WAI-ARIA), focus ring luôn thấy, **URL là state**, trễ 150-300 ms trước spinner, skeleton khớp kích thước nội dung (không nhảy layout), tôn trọng `prefers-reduced-motion`, touch target 44 px, ảo hoá danh sách dài. | Không phải mẫu hình ảnh; chỉ dùng làm checklist. |
| 4 | Tremor | https://www.tremor.so/ (ảnh `refs/tremor.png` chụp lỗi, chỉ 10 KB) | Bộ thành phần đúng mục đích dashboard: KPI card, **SparkChart**, **BarList** (nhãn + thanh + số, thay bar chart cho xếp hạng), Tracker, DataBar. BarList là mẫu tốt cho "11 phương pháp". | Phụ thuộc Tailwind + recharts nội bộ, style hơi chung; chỉ lấy ý tưởng thành phần, tự dựng. |
| 5 | Distill.pub "Why Momentum Really Works" | https://distill.pub/2017/momentum/ (ảnh `refs/distill_momentum.png`) | **Điều khiển nằm trong dòng văn** cạnh hình (không ở sidebar); nhiều hình liên kết cập nhật đồng thời; **demo trước, công thức sau**; chú thích ngay trên hình ("dead zone") gắn với đoạn văn bên cạnh. -> mẫu cho scrollytelling "vì sao kit-aware". | Bố cục cột chữ hẹp, hợp bài viết nhưng không hợp dashboard; nặng chữ. |
| 6 | Bartosz Ciechanowski, "Gears" | https://ciechanow.ski/gears/ (ảnh `refs/ciechanowski_gears.png`) | Animation là nội dung cốt lõi (play/pause), slider tham số, **màu cố định theo vai trò khái niệm** xuyên suốt bài, nét vẽ vệt chuyển động còn lại trên hình; mở rộng độ phức tạp từng bước. -> mẫu cho "replay xếp bố cục" và "khối lặp". | Chuẩn mực khó đạt; nhóm không có thời gian tự code WebGL tay -> chỉ lấy nguyên tắc: 1 hình, 1 ý, 1 control. |
| 7 | SVGnest | https://svgnest.com (ảnh `refs/svgnest.png`), repo https://github.com/Jack000/SVGnest | Trang đích tối giản: logo là **chính bài toán** (hình tròn nhồi hình tròn), 4 nút hành động (Demo / Upload SVG / GitHub / FAQ). Bài học: hình nesting tự nó đã đủ hấp dẫn làm hero. | Giao diện demo chỉ có UI tối thiểu; không có KPI/so sánh; (không xác minh được UI chạy demo - README không mô tả). |
| 8 | PostHog | https://posthog.com | Ảnh sản phẩm thật nhúng trong trang với **cặp light/dark**, giọng điệu thân thiện; mỗi tính năng 1 ảnh UI thật. | Mascot/hài hước quá mức không hợp chủ đề kỹ thuật thi đấu. |
| 9 (*) | Stripe Dashboard / Stripe Docs | https://stripe.com/docs (không fetch) | Số liệu lớn tabular, nhãn nhỏ muted, sparkline inline trong bảng, hover hàng liên kết với biểu đồ; trạng thái rỗng có minh họa + CTA. | Gradient trang trí hạng nặng. |
| 10 (*) | Grafana / Observable Plot | https://observablehq.com/plot (không fetch) | Biểu đồ tối giản, **faceting/small multiples**, tooltip chồng đồng bộ, brush chọn khoảng; Plot cho dumbbell/ridgeline gọn. | Giao diện Grafana dày đặc, nhiều panel -> không hợp 3 phút demo. |
| 11 (*) | Lectra Diamino / Gerber AccuMark / Optitex Marker | https://optitex.com/products/marker/ (trang tổng quan đã tìm thấy; trang Help bị redirect, **chưa xem được UI**); ảnh sản phẩm trên trang của họ | Mô hình quen thuộc của người trong ngành: **marker = dải vải dài** với thước đo, thanh **hiệu suất (efficiency %) + chiều dài marker** hiển thị cố định, danh sách mảnh theo size/màu; có "auto-compaction" và các chỉ báo. -> dùng ngôn ngữ "marker efficiency" để giám khảo ngành may nhận ra ngay. | Giao diện CAD desktop cũ, toolbar dày; không bắt chước. Không có ảnh thật nên chỉ rút ra khái niệm chứ không mô phỏng pixel. |
| 12 (*) | deck.gl / tldraw (canvas-first) | https://deck.gl, https://tldraw.com (không fetch) | Canvas toàn màn hình + panel nổi, minimap, zoom "fit", chọn đối tượng, phím tắt (F fit, +/-); deck.gl cho bài học "dữ liệu lớn trên GPU". | Quá tải tính năng chỉnh sửa; không cần chọn/chỉnh mảnh. |

### Quy luật rút ra (dùng làm nguyên tắc thiết kế)
1. **Hình đặc thù miền làm hero** (SVGnest, Ciechanowski): bố cục vải thật là hình duy nhất của sản phẩm; mọi thứ khác phụ trợ.
2. **Một thông điệp = một con số lớn + một câu diễn giải + delta** (shadcn KPI): bỏ 6 KPI ngang hàng.
3. **Màu theo vai trò, không theo dữ liệu** (Ciechanowski/Linear): KAS luôn 1 accent; sparrow 1 màu trung tính ấm; baseline xám.
4. **Điều khiển gắn cạnh hình, URL là state, skeleton khớp layout** (Distill/Vercel).
5. **Bằng chứng nằm ngăn kéo, không nằm giữa nội dung** (caveat/nguồn dữ liệu vẫn truy cập được 1 click).

---

## 3. Kế hoạch redesign

### 3.1 Mục tiêu & câu chuyện

Mục tiêu: một **sản phẩm demo** (không phải báo cáo) khiến giám khảo hiểu và tin trong vài phút; đồng thời là khung nền cho **vòng chung kết 3D**.

| Mốc | Giám khảo phải nhận được |
|---|---|
| **5 s** | Hero là bố cục thật đang "tự xếp" (hoặc ảnh tĩnh nếu giảm chuyển động) cùng 1 câu: "Xếp nhiều bộ rập hơn trên vải 6000x1500" + số lớn **0.851 vs 0.803 (sparrow)** và "**0 / 348** nghiệm không hợp lệ". CTA: "Xem demo 60 s" và "Mở bố cục". |
| **30 s** | Biết bài toán (kit, UB, n/UB), thấy KAS thắng ở **23/30** instance, hòa 7, thua 0 (kèm chip "ngân sách chưa cùng"), thấy một bố cục tốt (set_000278: 19/21 kit so với sparrow 18, baseline B 17) cạnh nhau. |
| **3 min** | Hiểu "vì sao" (khai thác tính lặp: khối nhỏ + DP theo chiều dài), thấy bằng chứng (so sánh theo instance, loss anatomy: 83.0 % mảnh, 15.7 % trống), tự khám phá được 1 instance bất kỳ trong viewer, biết giới hạn trung thực (compute budget, cận UB theo diện tích). |

### 3.2 Information architecture & điều hướng

App shell: **thanh trên mỏng (56 px)** + nội dung; không dùng sidebar rộng (chỉ có 5 đích). Desktop: logo | **Story · Compare · Viewer · Insights · Try it** | `⌘K` search | theme toggle | "Evidence" (ngăn kéo nguồn dữ liệu). Mobile: tab bar dưới (4 mục) + Viewer full-screen.

| Route (hash, giữ tương thích) | Vai trò | Ghi chú |
|---|---|---|
| `#/` (Story, thay Overview) | Câu chuyện 4 màn cuộn: Problem -> Idea -> Result -> Proof | Chế độ **Demo mode** (phím `D`/nút "Demo 60 s"): tự cuộn/animate theo kịch bản, có thể tạm dừng; dùng khi thuyết trình |
| `#/compare` | Bảng xếp hạng + bảng instance có sắp xếp | Giữ 2 chế độ: "tổng thể" và "từng instance" |
| `#/viewer?ds=&set=&a=&b=&mode=` | **Canvas-first hero** | Giữ query hiện có; thêm `mode=replay|ab|diff` |
| `#/insights` (thay Analysis) | Scrollytelling: loss anatomy, độ nhạy, anytime, circles | Mỗi mục: 1 câu kết luận làm tiêu đề, hình, "xem số liệu" |
| `#/try` (thay Upload) | Tải input/output để kiểm tra + nút "Dùng ví dụ" | Giữ logic `analyse()`; thêm mẫu 1-click |
| Palette `⌘K` | Nhảy tới instance (`set_000278`), phương pháp, trang | Fuzzy search trên `summary.instances`; phím tắt toàn cục: `G V` viewer, `F` fit, `T` theme |
| Evidence drawer (từ mọi trang) | Nguồn dữ liệu, thời điểm sinh, caveat ngân sách, `warnings` | Thay footer; mỗi số có link "provenance" |

### 3.3 Hệ thống hình ảnh & lựa chọn công nghệ

**Stack đề xuất** (giữ Vite + React 18 + TS; thêm):

| Hạng mục | Chọn | Lý do | Phương án loại |
|---|---|---|---|
| Style | **Tailwind CSS v3/v4 + CSS variables token** | Đã quen, nhanh, token cho light/dark; thay 73 dòng CSS thủ công | CSS thủ công (khó đạt nhất quán), CSS-in-JS |
| Component | **shadcn/ui (Radix primitives, copy-in)** + **cmdk** (palette) + **lucide-react** icon | Accessible sẵn (focus, aria, keyboard), không khoá phụ thuộc runtime; đúng mẫu tham chiếu #1 | MUI/Ant (nặng, khó kiểu hoá) |
| Motion | **Framer Motion** (`motion`) cho chuyển cảnh/KPI count-up, tôn trọng reduced-motion; scrollytelling bằng `IntersectionObserver` + `useScroll` | Nhẹ để tích hợp; đủ cho Story | GSAP (license/dư thừa) |
| Chart thường (bar/line/dumbbell/step) | **Giữ recharts cho cái đã chạy tốt, nhưng bọc bằng component riêng; chuyển các hình then chốt sang SVG tự vẽ với `visx`-style scale (d3-scale)** | Dumbbell, BarList, sparkline, waterfall cần chính xác kiểm soát; recharts đủ cho line/step đơn giản. Cân nhắc **ECharts** chỉ nếu cần brush/zoom lớn - nhưng ~1 MB, nên **không chọn**. | ECharts (nặng), Plotly (nặng) |
| Font | **Inter** (hoặc Inter Variable) + **JetBrains Mono** cho số/ID; self-host (tránh phụ thuộc mạng khi demo) | Hỗ trợ tiếng Việt; tabular-nums | Font hệ thống như hiện tại |
| State/URL | Giữ route hash tự viết (nhỏ) hoặc `wouter`; state viewer trong URL | Đủ dùng | React Router (không cần) |

**Viewer: SVG hay canvas/WebGL?** Quyết định có tính đến vòng 3D:
- **Giai đoạn 1 (redesign, ~1 ngày): chuyển viewer sang Canvas 2D** (path2D cache theo loại mảnh) + 1 lớp SVG mỏng cho overlay (thước, đường xmax, viền kit/khối được chọn, tooltip). Lý do: 1296 mảnh với `<use>` + React re-render mỗi pointermove là nút thắt; Canvas 2D đạt 60 fps dễ ở quy mô này, dựng đơn giản, hit-test tự làm bằng **spatial index theo hộp bao + point-in-polygon** (hoặc ảnh "id buffer" ẩn). Không cần thư viện mới.
- **Giai đoạn 2 (chung kết 3D): `three.js` qua `@react-three/fiber`** - mảnh = `ExtrudeGeometry`/`InstancedMesh` theo loại (13 loại mảnh/ bộ -> instancing hiệu quả), vải = mặt phẳng; cùng **interface dữ liệu** `Drawable {defs, items, blocks, xmax}` nên đổi renderer không đụng UI. Thiết kế `LayoutRenderer` là **interface**: `render(drawable, {colorBy, highlightKit, view})` + `hitTest(x,y)`. Canvas2D hiện tại và three.js sau này cùng implement.
- Không chọn pixi/regl ngay: thêm phụ thuộc mà Canvas 2D đã đủ; three.js sẽ phải học dù sao cho 3D, nên bỏ qua bước trung gian.

**Token màu** (light / dark; chốt bằng LCH theo hướng Linear, 3 biến nền + accent):

| Token | Light | Dark | Dùng cho |
|---|---|---|---|
| `--bg` | #fafafa | #0b0d12 | nền trang |
| `--surface` | #ffffff | #12151c | card/nổi |
| `--line` | #e6e8ee | #232836 | viền, lưới |
| `--text` | #0f1420 | #eef0f6 | chữ chính |
| `--muted` | #5b6475 | #9aa3b5 | chữ phụ (>=4.5:1) |
| `--kas` (accent) | #2563eb | #6ea0ff | **chỉ** KAS / hành động chính |
| `--rival` | #e8812b | #f6a04d | sparrow (đối thủ) |
| `--base` | #8b93a5 | #6b7387 | baseline (xám, 1 sắc) |
| `--good/--bad/--warn` | #17824f/#c93c3c/#b7791f | #3ccf91/#ff6b6b/#e0a63a | trạng thái (luôn kèm icon + chữ) |
| Kit palette (viewer) | **1 gam tuần hoàn 8-10 sắc dịu, độ bão hoà thấp**, kit lân cận khác sắc; khi hover/select 1 kit: các kit khác giảm 70 % alpha | | thay palette neon hiện tại |

Quy tắc: KAS luôn xanh dương, sparrow luôn cam, baseline luôn xám (một sắc, phân biệt bằng nhãn trực tiếp) -> bỏ 11 màu độc lập. Các biến thể KAS (seed, cơ sở) phân biệt bằng **độ đậm/nét viền**, không bằng sắc mới.

**Typography**: Inter; thang 12/14/16/20/28/44/72 px; hero số 72 px tabular-nums, `letter-spacing:-0.03em`; nhãn nhỏ uppercase 11-12 px chỉ cho nhóm (tránh hàng loạt chữ 11 px); chiều cao dòng 1.5 cho đoạn văn, 1.1 cho số lớn. **Spacing**: lưới 4 px; section cách 96-128 px ở Story, 24 px ở trang công cụ; card bo 12-16 px, hạn chế viền, ưu tiên nền khác tông. **Motion**: 150-250 ms ease-out cho UI; count-up 800 ms cho KPI; replay 6-10 s; tắt khi `prefers-reduced-motion`.

**Bộ component (inventory)**: AppShell/TopBar, CommandPalette, ThemeToggle, EvidenceDrawer, HeroStat (số lớn + delta + diễn giải), KpiCard, Badge (valid/caveat), BarList (xếp hạng phương pháp), DumbbellChart, Sparkline, StepChart (anytime), StackedBar (loss anatomy), DataTable (sort/filter/sticky header/virtual), SegmentedControl, Tabs, Select/Combobox (instance), Tooltip, Popover, Skeleton, EmptyState, Toast, StoryStep (scroll section), LayoutCanvas + LayoutToolbar + Minimap + PieceInspector + KitList, ReplayControls, DiffToggle/Swipe.

### 3.4 Wireframe từng trang

#### Story (`#/`)
```
┌────────────────────────────────────────────────────────────────────────────┐
│ ▲KAS   Story  Compare  Viewer  Insights  Try it         ⌘K   ☾   Evidence │
├────────────────────────────────────────────────────────────────────────────┤
│  Xếp nhiều bộ rập hơn                                                       │
│  trên mỗi tấm vải.                  ┌────────────────────────────────────┐ │
│  0.851 n/UB (KAS)  vs 0.803 (sparrow)│  [bố cục set_000278 thật, 19/21 kit│ │
│  0 / 348 nghiệm không hợp lệ        │   kit xếp lần lượt từ trái -> phải]  │ │
│  [▶ Demo 60 s]  [Mở bố cục]         └────────────────────────────────────┘ │
│  * sparrow 2 luồng/120 s, KAS 8 luồng/100 s - chưa cùng ngân sách (i)      │
├─ 1 Bài toán ─────────────────────────────────────────────────────────────┤
│  [hình: 13 loại mảnh của 1 kit] -> [kit x n trên vải 6000x1500]  UB=21 (i) │
├─ 2 Ý tưởng ──────────────────────────────────────────────────────────────┤
│  sticky figure: mỗi bước cuộn làm sáng 1 phần: khối 1-4 kit -> nén -> DP   │
├─ 3 Kết quả ──────────────────────────────────────────────────────────────┤
│  BarList (KAS xanh, sparrow cam, baseline xám) | dumbbell 30 instance      │
│  "23 thắng · 7 hòa · 0 thua so với sparrow"                                 │
├─ 4 Bằng chứng ───────────────────────────────────────────────────────────┤
│  loss anatomy 83.0 % mảnh · 15.7 % trống · 1.32 % kerf  | circles 0.823    │
│  [Mở Viewer với ví dụ tốt nhất]  [Tự kiểm tra bằng Upload]                  │
└────────────────────────────────────────────────────────────────────────────┘
```
Tương tác: count-up số lớn; kit "đổ vào" từ trái sang phải (reveal theo xmax, **ghi chú rõ đây là hoạt cảnh dựng lại, không phải quỹ đạo solver**, trừ khi có dữ liệu thật - xem 3.5); BarList hover -> tooltip chi tiết; click dòng -> sang Compare với bộ lọc; Demo mode = chạy tuần tự 4 phần, điều khiển `Space`/`←→`.

#### Viewer (`#/viewer`) - trang hero
```
┌ nav mỏng ─────────────────────────────────────────────────────────────────┐
│ set_000278 ▾  UB 21 · 13 loại · 30 mảnh/kit     A: KAS mới s0 ▾  B: — ▾    │
├───────────────────────────────────────────────────────────┬────────────────┤
│                                                           │ KAS mới s0     │
│   ░░ canvas toàn khung (full-bleed, nền lưới mờ) ░░░░░░   │ 19 / 21 kit    │
│   [tấm vải 6000x1500 vừa khít chiều rộng, thước 0..6000]  │ n/UB 0.905     │
│   [vùng đuôi tô sọc; đường xmax đứt nét]                  │ mật độ 0.864   │
│                                                           │ xmax 5996 mm   │
│                         ┌ toolbar nổi ───────────────┐    │ ✓ hợp lệ       │
│                         │ ✋ Fit  +  -  Màu▾ Khối  ⛶ │    │ ──────────────│
│  minimap ┌─────┐        └────────────────────────────┘    │ Kit #7 (hover) │
│          │▭    │         ▶ Replay  ──●────── 65.13 s      │ 30 mảnh, 3 loại│
│          └─────┘        (thanh thời gian anytime)           │ Danh sách kit  │
├───────────────────────────────────────────────────────────┴────────────────┤
│ chế độ:  [Một] [A/B cạnh nhau] [Vuốt A|B] [Diff]     phím: F fit · ? help   │
└────────────────────────────────────────────────────────────────────────────┘
```
Tính năng và ưu tiên:
- **Full-bleed canvas** (chiều cao = viewport - 56 px), panel phải ẩn/hiện được; thông tin mảnh/kit trong panel thay cho tooltip trôi nổi (tooltip nhẹ vẫn giữ).
- **Kit highlight**: hover mảnh -> toàn kit sáng, kit khác mờ; click khóa chọn; danh sách kit ở panel (click -> bay tới).
- **Zoom/pan** 60 fps: pinch (2 pointer), wheel, kéo, double-click zoom, `F` fit, mũi tên pan; giới hạn zoom có thể nhỏ hơn "fit" chút. **Minimap** dải vải dài với khung nhìn.
- **Màu**: theo kit (palette dịu) / theo loại mảnh / **theo khoảng trống (heat khe)** nếu dữ liệu có (nice-to-have).
- **Ranh giới khối** (blocks) vẽ làm dải nền xen kẽ nhẹ + nhãn "block 1..m" (hiện chỉ có cho ACC-2 / mini_30; nếu thiếu hiện chip "không có dữ liệu khối" thay vì checkbox vô hiệu).
- **A/B**: cạnh nhau (đồng bộ view) / **vuốt (swipe slider)** / **diff** (kit có ở A mà B không + thêm xmax/đuôi); cặp mặc định = KAS vs sparrow để thấy 19 vs 18 kit.
- **Replay "anytime"**: thanh thời gian log-scale 0.008 s -> 97 s đánh dấu các commit thật `(t, n)` (ví dụ 0.008 s: 4; 0.11 s: 16; 1.66 s: 18; 65.13 s: 19). **Với dữ liệu hiện có chỉ hiển thị được số kit n theo thời gian** (không có bố cục trung gian) -> phiên bản 1 = đồ thị + highlight "n kit" tương ứng thời điểm, tô sáng n kit đầu tiên theo thứ tự x; ghi nhãn rõ "kit thứ i theo vị trí, không phải thứ tự solver". Bố cục trung gian thật cần đổi solver (xem 3.5).
- **Phím tắt/accessibility**: Tab vào canvas, mũi tên pan, `+/-` zoom, `[`/`]` kit trước/sau, Esc bỏ chọn; mô tả `aria-live` cho kit đang chọn; phiên bản "bảng" (list kit) thay thế cho người dùng không nhìn được.
- **Mobile**: canvas full-screen xoay ngang được, panel thành bottom sheet, toolbar ở góc, pinch/pan.

#### Compare (`#/compare`)
```
┌ Bộ dữ liệu: [mini_30 30] [dev-200 80] [circles 20] [q0 18] ─ lọc: ○ chỉ cùng instance ┐
│ Xếp hạng (BarList)                         │ So sánh A ▾ vs B ▾   23 thắng 7 hòa 0 thua  │
│ KAS mới s0   ████████████ 0.851  ▃▅▇ spark │ [dumbbell, hàng click -> viewer]            │
│ KAS cơ sở s0 ███████████▌ 0.847            │                                             │
│ sparrow 120s ██████████▏ 0.803  (i) ngân sách│                                            │
│ Baseline B   ██████████ 0.797              │                                             │
│ ...Shelf     █████ 0.351                   │                                             │
├────────────────────────────────────────────────────────────────────────────┤
│ Instance ▲▼ │ UB │ KAS n │ sparrow n │ Δ │ n/UB (spark/mini-bar) │ wall │ ✓ │ [Mở] │
│ set_000278  │ 21 │ 19    │ 18        │+1 │ ▇▇▇▇▇▇▇▇▇ 0.905        │ 97 s │ ✓ │ ↗    │
│ (search, sort theo mọi cột, lọc thắng/hòa/thua, sticky header)                   │
└────────────────────────────────────────────────────────────────────────────┘
```
Điểm mới: bar trục **bắt đầu tại 0.70** cho nhóm trên (nhãn "trục cắt" rõ) hoặc **hiển thị delta so với sparrow** để chênh 6 % thấy được; Shelf tách thành dòng "mốc sàn" riêng thay vì kéo giãn trục; sắp xếp/lọc bảng; hover hàng -> thumbnail bố cục nhỏ (nice-to-have); xuất CSV.

#### Insights (`#/insights`) - scrollytelling
Mỗi mục: tiêu đề là **kết luận** + hình sticky + chú thích bên cạnh cuộn:
1. "83.0 % vải là mảnh, 15.7 % trống, 1.32 % khe" - StackedBar; cuộn -> tách 15.7 % thành "giữa hull 8.42 / trong hull 7.79".
2. "Nén 4 % độ rộng khối cộng thêm +3.51 điểm n/UB (0.8496 -> 0.8847)" - line + bảng ẩn dưới "Xem số liệu".
3. "Phần lớn kit có trong dưới 2 s, phần còn lại là tinh chỉnh" - anytime: **1 đường trung bình + dải min-max** thay 5 đường trùng nhau; tooltip theo thời gian.
4. "Hình tròn: 0.823 so với shelf 0.358 và hex 0.665" - dot plot theo instance, nhóm theo tỷ lệ tròn; bảng gập.
Mọi mục có nút "Xem nguồn" -> Evidence drawer (file nguồn + dòng).

#### Try it (`#/try`)
Dropzone lớn 2 ô (input.json / output.json) + nút "Dùng ví dụ" (nạp set_000278 từ layouts); kết quả: danh sách kiểm tra có icon (đủ kit/ ngoài vải/ chồng/ khe) + LayoutCanvas ngay trên cùng; lỗi hiển thị dạng danh sách có thể nhảy tới mảnh sai.

### 3.5 Thay đổi data contract (`experiments/dashboard/build_data_v2.py`)

Bắt buộc (nhỏ):
1. `summary.json` thêm khối **`story`**: `{headline: {kas_nub, rival_nub, base_nub}, wins/ties/losses (kas vs sparrow), invalid_total, runs_total, hero_instance: "set_000278", fairness_note}` để Story không phải tính phía client và mọi số truy vết (đi kèm `source` path). Hiện đã tính ở client trong `Overview.tsx`; giữ tính toán nhưng đưa ra build để một nơi duy nhất.
2. `methods[*]` thêm `role` (`kas|rival|base`) và `group`/`short_label` (nhãn tiếng thường: "KAS", "sparrow 120 s", "Module tiling") + `description` để palette/tooltip giải thích "ACC-2 (gate 2)".
3. `instances[*]` thêm `n_pieces` (đã suy ra được) và `thumb` (đường dẫn SVG tĩnh nhỏ) nếu làm thumbnail trong bảng.
4. Layout JSON: thêm trường `kits_order` hoặc để client tính; thêm `bbox` cho mỗi `defs` (tiết kiệm cho hit-test); không bắt buộc.
5. Nén: layout `gzip` đã có ở server tĩnh? (`http.server` không nén). Khi triển khai demo dùng `vite preview` hoặc host có gzip; không đổi định dạng.

Tùy chọn (nice-to-have, **cần quyết định**, đụng solver):
6. **Replay thật**: solver ghi snapshot bố cục tại mỗi commit (`results/.../snapshots/{t}.json`) -> `layouts/{set}.json` có `runs[k].snapshots: [{t, n, pl}]`. Hiện chỉ có `commits: [[t, n]]`. Chi phí: sửa Rust solver (ngoài phạm vi redesign), dung lượng x3-5. Chỉ làm nếu muốn hoạt cảnh thật cho chung kết.
7. Dữ liệu 3D cho vòng chung kết (độ dày/loại vải) chưa tồn tại; chưa đặt contract.

### 3.6 Tiêu chí chấp nhận (đo được)

| # | Tiêu chí | Cách đo |
|---|---|---|
| A1 | Lighthouse (desktop, `vite preview`, ở mọi route chính) **Performance >= 90, Accessibility >= 90, Best Practices >= 90** | `npx lighthouse` / Chrome DevTools, lưu báo cáo vào `web-react/screenshots/lighthouse/` |
| A2 | **0 console error/warning** khi duyệt 5 trang x 2 theme (kể cả load instance 1296 mảnh) | Playwright/DevTools console log |
| A3 | **60 fps pan/zoom** (frame time p95 <= 16.7 ms) trên layout 1296 mảnh (`set_000070`/run lớn nhất) ở 1440x900, laptop thường | Chrome Performance panel / `requestAnimationFrame` đo trong 5 s kéo; ghi kết quả |
| A4 | Hoạt động ở **390 px**: không tràn ngang (`scrollWidth == innerWidth`), touch target >= 44 px, viewer pinch/pan được | Playwright viewport 390x844 + kiểm tra thủ công trên điện thoại thật |
| A5 | **First meaningful paint < 1.5 s** local (hero có số + khung bố cục), Story LCP < 2.0 s | Lighthouse / Performance panel |
| A6 | **Mọi số hiển thị truy vết được**: có thể bấm ra nguồn (file + khóa trong `summary.json`); test tự động: số trong DOM của Story = số tính lại từ `summary.json` | Script kiểm tra (Playwright + so với JSON); không có số hard-code trong JSX |
| A7 | Điều hướng bằng bàn phím hoàn toàn (Tab/Enter/Esc/phím tắt), focus ring thấy rõ; tương phản chữ >= 4.5:1 ở cả 2 theme | axe-core + thử thủ công |
| A8 | `prefers-reduced-motion` tắt mọi animation tự động | DevTools emulate |
| A9 | Bundle JS ban đầu <= 250 KB gzip, mỗi route lazy-load; viewer chunk riêng | `vite build` report |
| A10 | Chạy offline từ `dist` (font self-host; không gọi mạng ngoài) | Ngắt mạng, tải trang |
| A11 | Demo mode chạy trọn 60-90 s không lỗi, có thể tạm dừng/thoát | Kiểm thử thủ công + Playwright |

### 3.7 Phân rã công việc & ước lượng

Ước lượng theo "agent-giờ" (Sonnet triển khai, Opus review); mục tiêu: **lõi redesign ~1 ngày agent** (khoảng 8-10 giờ), nice-to-have tách riêng.

**Giai đoạn 0 - Nền (1 giờ, Sonnet):** thêm Tailwind + shadcn/ui + lucide + framer-motion + cmdk + Inter self-host; token màu light/dark; AppShell + TopBar + route (giữ route cũ, redirect `#/overview`->`#/`, `#/analysis`->`#/insights`, `#/upload`->`#/try`).

**Giai đoạn 1 - Data (0.5 giờ, Sonnet):** cập nhật `build_data_v2.py` (mục 3.5 #1-3), chạy lại, kiểm tra diff `summary.json`; cập nhật `types.ts`.

**Giai đoạn 2 - Viewer canvas (3 giờ, Sonnet; Opus review kỹ):** `LayoutRenderer` interface + Canvas2D renderer + hit-test; toolbar nổi, minimap, panel, kit highlight, A/B cạnh nhau + swipe, phím tắt, pinch; đo FPS (A3). *Đây là rủi ro lớn nhất và là phần "hero".*

**Giai đoạn 3 - Story + Compare (2.5 giờ, 2 Sonnet song song, file tách bạch):** Story (hero, 4 phần, count-up, Demo mode); Compare (BarList, dumbbell mới, DataTable sort/filter).

**Giai đoạn 4 - Insights + Try it + Evidence + Palette (1.5 giờ, Sonnet/Haiku):** Insights scrollytelling (tái dùng dữ liệu `analysis`), Try (giữ `analyse()`, thêm mẫu), Evidence drawer, ⌘K (Haiku cho boilerplate).

**Giai đoạn 5 - Chất lượng (1.5 giờ, Opus + Haiku):** Lighthouse, axe, Playwright smoke (5 trang x 2 theme x 2 viewport), kiểm tra số liệu (A6), sửa lỗi; chụp lại ảnh `screenshots/`.

Tổng lõi: ~10 giờ agent (1 ngày). 

**Nice-to-have (tách riêng):**
| Hạng mục | Ước lượng | Điều kiện |
|---|---|---|
| Replay thật theo snapshot solver | 3-4 giờ + sửa Rust | cần quyết định về solver (3.5 #6) |
| Thumbnail bố cục trong bảng Compare (SVG tĩnh sinh sẵn) | 1.5 giờ | - |
| Heat-map khe hở / "gap" overlay | 2 giờ | cần dữ liệu `min_gap` theo cặp |
| Renderer three.js (3D) cho chung kết | 1-2 ngày | contract 3D chưa có; làm sau |
| Xuất ảnh/PNG, "Share link", chế độ trình chiếu fullscreen đa màn | 1 giờ | - |
| Test hồi quy ảnh (Playwright screenshot diff) | 1 giờ | - |

### 3.8 Rủi ro

| Rủi ro | Khả năng | Giảm thiểu |
|---|---|---|
| Canvas viewer tốn thời gian hơn dự kiến (hit-test, pinch) | Trung bình | Giữ renderer SVG cũ làm fallback sau cờ `?renderer=svg` cho đến khi Canvas đạt A3 |
| Thông điệp "KAS thắng sparrow" bị hiểu sai do ngân sách khác nhau | Cao (trung thực là điểm cộng) | Chip caveat luôn đi kèm con số, không giấu; nêu rõ trong Demo mode |
| Phụ thuộc mới (Tailwind/shadcn) làm vỡ build/ CSS cũ | Thấp-TB | Làm trên nhánh/bản sao `web-react-v2`; `dist` cũ vẫn chạy được |
| Replay bị hiểu là quỹ đạo thật | Cao | Nhãn "dựng lại từ vị trí" cho tới khi có snapshot thật |
| Dev-200 vẫn đang chạy, số liệu thay đổi | Trung bình | Mọi số đọc từ `summary.json`; hiển thị `generated` ở Evidence |
| Điều kiện máy demo (offline, màn chiếu độ phân giải thấp) | Trung bình | Font self-host, A10, kiểm thử 1280x720 |
| Điều khoản Điều 9.1 (quy tắc code) - phụ thuộc mới/ mã nguồn mở | Cần xác minh | Kiểm tra giấy phép các thư viện (MIT/Apache) và quy định đề thi trước khi nộp |

### 3.9 KHÔNG làm

- Không thêm số liệu/benchmark mới hoặc "làm tròn đẹp" để minh hoạ; không hard-code số vào JSX.
- Không giấu caveat ngân sách tính toán; không dùng ngôn ngữ "đánh bại SOTA" khi chưa cùng ngân sách.
- Không tự code engine theme/animation phức tạp; không dựng 3D trong đợt này.
- Không dùng ECharts/Plotly (nặng) và không thêm backend; vẫn là static site đọc `public/data`.
- Không bắt chước pixel giao diện Lectra/Optitex/Gerber (chưa xem được ảnh thật) hay thương hiệu của site tham chiếu.
- Không để màu là kênh duy nhất truyền thông tin (valid/invalid, thắng/thua phải có icon/chữ).
- Không sửa solver/ dữ liệu kết quả trong đợt redesign (chỉ `build_data_v2.py`).
- Không commit/push/triển khai nếu chưa được product owner đồng ý.

### 3.10 Câu hỏi mở cho Product Owner
1. Có làm **Demo mode tự chạy 60 s** (có kịch bản/ lời thoại) hay chỉ trang Story cuộn thủ công?
2. Có đồng ý sửa **solver để ghi snapshot** nhằm replay thật (chi phí Rust), hay chấp nhận replay "dựng lại"?
3. Ngôn ngữ: giữ **tiếng Việt** hoàn toàn hay song ngữ VI/EN (giám khảo có thể quốc tế)? Thuật ngữ nào giữ tiếng Anh?
4. Ví dụ "hero" mặc định: `set_000278` (19/21 vs 18 vs 17) hay instance khác? Có muốn đưa instance KAS **thua/hòa** để thể hiện trung thực?
5. Thông điệp so sánh với sparrow: nên chạy lại ở **ngân sách ngang nhau** trước ngày demo, hay chỉ dùng chip caveat?
6. Quy tắc Điều 9.1 và giấy phép: thư viện mã nguồn mở bên thứ ba (Tailwind/shadcn/Framer Motion) có được phép trong sản phẩm nộp? Có yêu cầu offline/không internet?
7. Ưu tiên giữa **viewer 2D tốt** và chuẩn bị sớm **3D** cho chung kết (làm renderer three.js ngay trong tuần này không)?
8. Thiết bị trình chiếu (laptop nào, độ phân giải, có mạng không) để chốt breakpoint và font self-host.
