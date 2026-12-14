# 12. Vị trí của AI trong giải pháp: bằng chứng và cách định vị trung thực

Phạm vi: trả lời 4 câu hỏi (learning vs SOTA trên irregular nesting; ML cho algorithm selection; LLM-driven heuristic discovery; khung AI cổ điển). Mọi tham chiếu nằm trong `references_c.bib` (mục mới) hoặc `references_b.bib` (mục đã có, ghi rõ). Quy ước: **[nguồn]** = nêu trong nguồn đã đọc; **[suy luận]** = suy luận của nhóm, không phải phát biểu của nguồn.

## 1. Learning/RL có ngang hoặc hơn metaheuristic SOTA trên irregular nesting không?

**Kết luận ngắn:** Không có bằng chứng đã công bố rằng ML/DL/RL ngang hoặc hơn SOTA metaheuristic (Sparrow) trên benchmark ESICUP (TROUSERS, SHIRTS, SWIM...) hay trên strip packing hàng trăm mảnh. Bằng chứng gần nhất cho thấy ngược lại: khi so trực tiếp, Sparrow thắng ở quy mô lớn hơn. Đây là tìm kiếm trong phiên làm việc này, không phải khảo sát có hệ thống; **[suy luận]** "không có bằng chứng" nghĩa là chúng tôi không tìm thấy, không chứng minh là không tồn tại.

| Công trình | Phương pháp | Bài toán | Benchmark | Kết quả so với SOTA | Mức đã đọc | Link |
|---|---|---|---|---|---|---|
| Lehuger & Henon-Just 2026 (`lehuger2026`) | Polygons Transformer + CORL (RL liên tục), chọn pose | Unconstrained nesting (tối thiểu bbox), 4 và 8 polygon | Dataset mới từ contour địa lý (do tác giả tạo), không phải ESICUP | P4: PoT 81.18 vs Sparrow 81.07; P8: PoT 81.79 vs **Sparrow 85.19**. Abstract: "marginally outperforms Sparrow on small instances, though a gap persists on larger problems". Sparrow 1 h/364 CPU; PoT 10 h huấn luyện/8 GPU (số theo `04b_lit_sota.md`) | Abstract đọc lại; số liệu từ 04b (PDF đã đọc ở phiên trước) | https://arxiv.org/abs/2606.10611 |
| Abdou et al. 2025 (`abdou2025`) | Hybrid vision-based DRL (policy học cho rotational placement + 2 rule-based policy + module hình học DL) | Nesting 2D irregular, sheet metal | Dataset sheet metal; không rõ ESICUP | Abstract: giảm 97% thời gian tính và tăng 11% sử dụng vật liệu **so với phần mềm nesting open-source**; "competitive" với thuật toán đã có nhưng nhanh hơn nhiều. Không so với Sparrow (Sparrow ra sau) | Chỉ abstract + Crossref; full text không đọc được | https://doi.org/10.1007/s10845-025-02620-6 |
| Du et al. 2026, GeoNest (`du2026geonest`) | RL graph policy (PPO) chọn neighbourhood sửa chữa cho LNS; PackingSolver thực hiện | Irregular **knapsack** trong container **tròn** | CircleNest-Bench: 2.391 instance (từ ESICUP, synthetic, Gardeyn, CAD công nghiệp) | +0,6% đến +1,0% utilization so với baseline hình học mạnh nhất, cùng ngân sách thời gian; +~0,9% trung bình, +~0,6% tập công nghiệp. Mức tăng nhỏ, bài toán khác (container tròn) | Text HTML đọc (tóm tắt, bảng split, intro); chưa đọc bảng kết quả chi tiết | https://arxiv.org/abs/2609.38863 |
| Yang et al. 2023 (`yang2023`, trong refs_b) | DRL chọn patch + pose | Đóng gói UV-chart (đồ hoạ) | Dataset UV chart | +5-10% packing ratio so với XAtlas v.v. (theo 04b); không phải garment nesting | PDF đã đọc (04b) | https://arxiv.org/abs/2309.10329 |
| Xue et al. 2023 GFPack; 2024 GFPack++ (`xue2023gfpack`, `xue2024gfpackpp`) | Gradient field/diffusion, attention | Irregular packing, dữ liệu tổng hợp/đồ hoạ | Không phải ESICUP (theo 04b) | Abstract: "higher space utilization, orders of magnitude faster"; không có so sánh Sparrow trong abstract | Chỉ abstract | https://arxiv.org/abs/2406.07579 |
| Fang et al. 2023 (`fang2023`) | Hybrid RL (MC, Q-learning, Sarsa) | Irregular packing, nhỏ | Không ESICUP (theo 04b) | Rotation hạn chế góc trực giao (theo Lehuger) | Metadata Crossref | https://doi.org/10.3390/math11020327 |
| Lallier et al. 2024 (`lallier2024`) | GNN **dự đoán** hiệu suất nesting | Estimation, không phải solver | 100.000 task Lectra | Không phải solver; có thể là nền cho feature/algorithm selection | Theo 04b | https://doi.org/10.1007/s10845-023-02084-6 |

**Tương phản ngắn (hình chữ nhật/3D, không phải irregular):** Hu et al. 2017 (`hu2017drl3dbpp`) dùng DRL kiểu Pointer Network để sắp thứ tự item cho 3D bin packing, báo ~5% tốt hơn heuristic thông thường [abstract]. Các bài RL cho rectangle/3D thường so với heuristic đơn giản, không phải metaheuristic SOTA chạy dài; **[suy luận]** vì vậy thành công của chúng không chuyển trực tiếp sang irregular nesting có rotation tự do và gap 1 mm.

**Diễn giải cho đội mình [suy luận]:** (i) Mọi học-based đã tìm thấy đều ở quy mô 4-8 mảnh hoặc dataset/container khác, chưa ai báo cáo ~480 mảnh trên ESICUP. (ii) Hướng hiệu quả nhất theo bằng chứng là *lai*: dùng learning để chọn thao tác cho solver hình học mạnh (GeoNest: tăng vài phần trăm), không thay solver. (iii) Giải pháp của ta (sparrow + block decomposition + DP) thuộc nhóm metaheuristic/search, nên định vị là "AI cổ điển (search & optimization) + kỹ thuật hình học", không tuyên bố "deep learning".

## 2. ML cho algorithm selection / configuration trong cutting & packing

- Alissa, Sim & Hart 2023 (`alissa2023`, J. Heuristics 29(1)): RNN chỉ nhìn chuỗi kích thước item để chọn 1 trong 4 heuristic cho **online 1D bin packing**; đạt trong 5% oracle ở 80,88% đến 97,63% instance tùy dataset, hơn mô hình ML cổ điển dựa feature; cũng chỉ ra cần đủ "structure" trong instance thì algorithm selection mới có lợi [abstract]. Không phải irregular.
- López-Camacho, Terashima-Marín, Ross & Ochoa 2014 (`lopezcamacho2014`, ESWA 41(15)): khung hyper-heuristic thống nhất cho bin packing 1D/2D (hình chữ nhật). Chỉ đã xác minh metadata Crossref; nội dung kết quả chưa đọc, không nêu số.
- **[suy luận]** Chưa tìm thấy bài algorithm selection kiểm chứng cho irregular nesting quy mô lớn. Với ta, ý nghĩa thực tế là: chọn tham số/chiến lược theo đặc trưng instance (số mảnh, tỉ lệ kit, độ dài vải), tức per-instance configuration; nếu đội có làm, ghi là kỹ thuật dựa trên tinh thần của hướng này, không phải kết quả đã công bố cho nesting.
- Lallier 2024 (`lallier2024`) cho thấy ML dự đoán hiệu suất nesting khả thi, có thể làm cơ sở feature [theo 04b].

## 3. LLM-driven heuristic discovery

- **FunSearch** (`romera2023funsearch`, Nature 625, 2023): tiến hoá hàm Python (priority/heuristic) bằng LLM + evaluator. Online bin packing, phần excess bins so với lower bound L2: OR1 5,30% (first fit 6,42%, best fit 5,81%), OR4 2,47% (5,23%, 4,94%); Weibull 100k: 0,03% (4,00%, 3,79%) [Table 1 đã đọc]. Là **online 1D**, không phải nesting.
- **EoH** (`liu2024eoh`, ICML 2024): thoughts bằng ngôn ngữ tự nhiên + code; bài báo nói chỉ cần vài nghìn query LLM so với ~1 triệu của FunSearch; trên Weibull 5k cùng 0,80% excess với FunSearch, tổng quát hoá tốt hơn ở một số cỡ (ví dụ 1k item, cap 500: 2,13% vs 6,75%) nhưng thua ở 10k item (0,61% vs 0,33%) [html v3 đọc].
- **ReEvo** (`ye2024reevo`, NeurIPS 2024): LLM hyper-heuristic với reflection; abstract: 5 loại thuật toán, 6 COP, "state-of-the-art and competitive" với metaheuristic và neural solver, hiệu quả mẫu hơn LHH trước đó [abstract; số liệu chưa đọc].
- **AlphaEvolve** (`novikov2025alphaevolve`, arXiv 2506.13131, 2025): coding agent tiến hoá cả chương trình. Về packing: xếp 11 và 12 hexagon đơn vị vào hexagon lớn, cải thiện cạnh ngoài từ 3,943 xuống 3,931 và từ 4,0 xuống 3,942 [Appendix B.7 đã đọc]; có heuristic cho scheduling Borg [abstract]. Đây là toán học/hạ tầng, không phải nesting công nghiệp.
- Đánh giá độc lập, thận trọng: Quan et al. 2025 (`quan2025llm3d`): LLM dựng solver 3D packing, heuristic ngang heuristic tham lam do người thiết kế, khi gắn vào metaheuristic của người thì ngang solver có sẵn, hiệu quả giảm khi ràng buộc chặt [abstract]. Huq et al. 2025 (`huq2025llm2dbp`): LLM + EA cho 2D bin packing hình chữ nhật, giảm bin 16 → 15, utilization 0,76-0,78 → 0,83 [abstract; quy mô nhỏ, tự báo cáo].
- **[suy luận]** Chưa tìm thấy bài dùng LLM-evolved heuristic cho irregular nesting vượt Sparrow. Nếu đội dùng LLM trợ giúp thiết kế heuristic (scoring, ordering rule), chỉ mô tả là quy trình phát triển, và phải có số đo của chính mình.

## 4. Khung AI cổ điển

Russell & Norvig, *Artificial Intelligence: A Modern Approach* (4th US ed., `russell2021aima`), Chương 4 "Search in Complex Environments", mục 4.1 "Local Search and Optimization Problems" (hill-climbing, simulated annealing, local beam search) [mục lục đã xác minh trên aima.cs.berkeley.edu]. **[suy luận]** Metaheuristic overlap-minimisation kiểu sparrow (local search trên hàm penalty chồng lấn, khám phá/khai thác) nằm đúng trong nhóm "local search and optimization" của AI cổ điển. Chưa xác minh số trang hay mục con nào nhắc tới "evolutionary" (mục 4.1.4 có trong mục lục nhưng chưa đọc tiêu đề đầy đủ).

## (c) Đoạn dán vào proposal: "Vị trí của AI trong giải pháp"

Giải pháp của chúng tôi thuộc nhánh AI cổ điển về tìm kiếm và tối ưu: nesting được xem là bài toán local search trên không gian bố trí, nơi hàm mục tiêu là mức chồng lấn giữa các mảnh \cite{russell2021aima}. Lõi là metaheuristic overlap-minimisation sparrow \cite{gardeyn2025sparrow}, được mở rộng bằng phân rã theo khối (block decomposition) và quy hoạch động (DP) để khai thác cấu trúc lặp của bộ rập may. Chúng tôi không tuyên bố đây là học sâu, vì các tìm kiếm của nhóm cho thấy chưa có công bố nào cho thấy RL hoặc deep learning ngang SOTA metaheuristic ở quy mô vài trăm mảnh: công trình RL gần nhất chỉ xử lý 4-8 mảnh và vẫn thua Sparrow khi tăng kích thước \cite{lehuger2026}, còn các hướng khác báo cáo trên dataset hoặc bài toán khác \cite{abdou2025,du2026geonest}. Học máy hiện chủ yếu hữu ích khi gắn vào solver hình học, như chọn neighbourhood cho LNS với mức cải thiện khoảng 0,6-1,0% \cite{du2026geonest}. Với algorithm selection và việc LLM sinh heuristic \cite{alissa2023,romera2023funsearch,liu2024eoh}, bằng chứng đã công bố nằm ở bin packing một chiều hoặc hình chữ nhật, chưa phải nesting dạng tự do, nên chúng tôi coi đó là hướng mở rộng, không phải đóng góp đã chứng minh. Đóng góp "Kỹ thuật & AI" của chúng tôi do đó là kỹ thuật search có kiểm chứng: mọi kết quả được đo trên bộ dữ liệu cuộc thi, với checker độc lập.

## (d) BibTeX

Xem `research/references_c.bib` (12 mục mới). Các khoá `lehuger2026`, `yang2023`, `xue2023gfpack`, `xue2024gfpackpp`, `fang2023`, `lallier2024` nằm ở `references_b.bib`; `gardeyn2025sparrow` ở cả a và b.

## Phần chưa xác minh / bỏ

- Kaleta & Śliwiński 2026 (Neural Comput. Appl. 38(9)), "Improving neural-based heuristics for 2D strip packing through local search in heuristic space": chỉ thấy tên + DOI 10.1007/s00521-026-12013-2 qua Crossref; abstract không đọc được. Là strip packing hình chữ nhật. **Không đưa vào bib**.
- Số liệu chi tiết ReEvo, GeoNest (bảng baseline), Abdou (dataset, baseline cụ thể) chưa đọc.
- Câu "việc ML-lai đã được báo cáo chỉ vài phần trăm" dựa trên 1 bài (GeoNest) và bài toán container tròn; không khái quát hoá.
