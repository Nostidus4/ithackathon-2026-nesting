# REQUIREMENTS CHECKLIST - IT HACKATHON 2026

**Last Updated:** 2026-12-13  
**Status:** Based on official documents (de_thi, the_le, ho_so_dang_ky)  
**Language:** Vietnamese (official), with English clarifications

---

## 1. INPUT FORMAT

### 1.1 File Format
- **Format:** JSON
- **Source:** de_thi.md, "DỮ LIỆU ĐẦU VÀO"
- **Status:** ✅ Fully specified

### 1.2 File Structure
```json
{
  "L": <integer>,        // chiều dài vải (mm)
  "W": <integer>,        // chiều rộng vải (mm)
  "pieces": [
    {
      "id": "<string>",           // tên loại mảnh
      "quantity": <integer>,      // số lượng loại này trong 1 bộ
      "vertices": [[x,y], ...],   // đa giác: đỉnh (x,y) ngược chiều kim đồng hồ
      // HOẶC
      "radius": <integer>         // hình tròn: bán kính (mm)
    }
  ]
}
```
- **Source:** de_thi.md, "VÍ DỤ ĐỊNH DẠNG"
- **Status:** ✅ Fully specified

### 1.3 Coordinate System
- **Origin:** (0, 0) ở góc dưới-trái
- **X-axis:** Hướng sang phải (chiều dài L)
- **Y-axis:** Hướng lên (chiều rộng W)
- **Rotation convention:** Positive = ngược chiều kim đồng hồ
- **Source:** de_thi.md, "QUY ƯỚC HÌNH HỌC"
- **Status:** ✅ Fully specified

### 1.4 Vertex Ordering
- **Order:** Ngược chiều kim đồng hồ (counter-clockwise)
- **Precision:** Tối đa 6 chữ số thập phân
- **Source:** de_thi.md, "DỮ LIỆU ĐẦU VÀO"
- **Status:** ✅ Fully specified

---

## 2. OUTPUT FORMAT

### 2.1 File Format
- **Format:** JSON (placements array)
- **Required:** YES
- **Source:** de_thi.md, "DỮ LIỆU ĐẦU RA"
- **Status:** ✅ Fully specified

### 2.2 Placement Entry (Polygon)
```json
{
  "set_id": <integer>,        // số thứ tự bộ (1-indexed)
  "piece_id": "<string>",     // tên loại mảnh từ input
  "vertices": [[x,y], ...]    // vị trí đỉnh sau cùng trên tấm vải
}
```

### 2.3 Placement Entry (Circle)
```json
{
  "set_id": <integer>,
  "piece_id": "<string>",
  "center": [x, y]            // tâm hình tròn
}
```

### 2.4 Output Example
- **Source:** de_thi.md, "VÍ DỤ ĐẦU RA (n = 1)" và "(n = 2)"
- **Status:** ✅ Fully specified with worked example

### 2.5 Output Precision
- **Decimal places:** ≥ 9 (khuyến cáo)
- **Safety margin:** Lớn hơn ε = 0.000001 mm
- **Source:** de_thi.md, "ĐỘ CHÍNH XÁC"
- **Status:** ✅ Specified

---

## 3. HARD CONSTRAINTS (GEOMETRY)

### 3.1 Fabric Dimensions
- **Length (L):** 6000 mm (cố định)
- **Width (W):** 1500 mm (cố định)
- **Total area:** 9,000,000 mm²
- **Source:** de_thi.md, "GIỚI HẠN"
- **Status:** ✅ Specified

### 3.2 Piece Placement (Must Fit Inside Fabric)
- **Requirement:** Toàn bộ hình nằm trong [0, L] × [0, W]
- **Tolerance:** Checker chấp nhận ±ε = ±0.000001 mm
- **Actual check range:** [−ε, L + ε] × [−ε, W + ε]
- **Touching edges:** ĐƯỢC PHÉP (chạm mép vải)
- **Source:** de_thi.md, "RÀNG BUỘC VỀ VỊ TRÍ", "NẰM TRONG VẢI"
- **Status:** ✅ Fully specified

### 3.3 Minimum Gap Between Pieces
- **Minimum gap (g):** 1 mm (cố định, không ghi trong file JSON)
- **Applied to:** Tất cả cặp mảnh, kể cả cùng bộ
- **Tolerance:** Checker chấp nhận ≥ g − ε = ≥ 0.999999 mm
- **Gap between piece and fabric edge:** KHÔNG áp dụng (không cần 1 mm)
- **Source:** de_thi.md, "RÀNG BUỘC VỀ VỊ TRÍ", "KHE CẮT"
- **Status:** ✅ Fully specified

### 3.4 Distance Measurement (Euclidean)
- **Metric:** Khoảng cách Euclid nhỏ nhất (minimum Hausdorff distance hoặc tương tự)
- **Between two polygons:** Nhỏ nhất giữa tất cả cặp điểm
- **Between polygon and circle:** Minimum distance from polygon boundary to circle boundary
- **Between two circles:** Distance between centers minus sum of radii
- **Source:** de_thi.md, "KHE CẮT"
- **Status:** ⚠️ Definition for polygon-circle and circle-circle KHÔNG rõ trong tài liệu

### 3.5 Piece Shapes: Convex vs Concave
- **Allowed:** Đa giác đơn (simple polygon)
  - Các cạnh không tự cắt nhau
  - Có thể lõm (concave)
  - Không có lỗ (no holes)
- **Not allowed:** Tự giao (self-intersecting), lỗ
- **Source:** de_thi.md, "ĐỀ BÀI"
- **Status:** ✅ Specified

### 3.6 Piece Shapes: Circles
- **Allowed:** Hình tròn
- **Input:** radius (integer ≥ 1 mm)
- **Output:** center [x, y]
- **Source:** de_thi.md, "DỮ LIỆU ĐẦU VÀO", "HÌNH TRÒN"
- **Status:** ✅ Fully specified

### 3.7 Concave Pieces and Nesting Inside Concavities
- **Allowed:** Một mảnh được phép nằm trong chỗ lõm (concavity) của mảnh khác
  - Ví dụ: Hình L, chữ T, hình sao lõm
- **Condition:** Khoảng cách vẫn phải ≥ 1 mm
- **Source:** de_thi.md, "RÀNG BUỘC VỀ VỊ TRÍ", "MẢNH LÕM"
- **Status:** ✅ Specified

### 3.8 Rotation: Free vs Discrete
- **Allowed:** Xoay tự do từ 0° đến dưới 360° (0 đến dưới 2π rad)
- **Discrete angles:** KHÔNG (continuous rotation)
- **Source:** de_thi.md, "QUY ĐỊNH ĐẶT MẢNH"
- **Status:** ✅ Fully specified

### 3.9 Flipping / Mirroring
- **Allowed:** KHÔNG được phép (not allowed)
- **Specification:** Mỗi mảnh đối xứng (nếu cần) phải là loại riêng
- **Example:** Thân áo trái ≠ thân áo phải (hai loại khác nhau)
- **Source:** de_thi.md, "QUY ĐỊNH ĐẶT MẢNH", "CAM KẾT VỀ DỮ LIỆU"
- **Status:** ✅ Fully specified

### 3.10 Scaling
- **Allowed:** KHÔNG được phép
- **Source:** Implied in geometry specification (không có scaling parameter)
- **Status:** ⚠️ NOT explicitly stated, but implied

### 3.11 Complete Sets Only
- **Requirement:** Không được xếp bộ dở dang (incomplete sets not counted)
- **Definition:** Mỗi bộ phải có đủ mọi loại mảnh với đúng quantity
- **Scoring:** n = số bộ hoàn chỉnh, số bộ dở dang = 0
- **Source:** de_thi.md, "RÀNG BUỘC VỀ VỊ TRÍ", "BỘ"
- **Status:** ✅ Fully specified

### 3.12 Rigid Body Transformation (Rotation + Translation Only)
- **Allowed transformations:**
  - Rotation: góc θ bất kỳ
  - Translation: vectơ dời T bất kỳ
- **Formula:** Qi = T + Rot(θ) · Pi (or with centroid)
- **Not allowed:** Scaling, flipping, skewing
- **Source:** de_thi.md, "BẢN SAO CỨNG"
- **Status:** ✅ Fully specified

---

## 4. OBJECTIVE & SCORING

### 4.1 Primary Objective
- **Goal:** Maximize number of complete sets (n)
- **Equivalent to:** Minimize waste area (WA)
- **Formula:** WA = L × W − n × A_bộ
- **Source:** de_thi.md, "CÔNG THỨC ĐÁNH GIÁ"
- **Status:** ✅ Fully specified

### 4.2 Waste Area Calculation
- **Formula:** WA = L × W − n × A_bộ (mm²)
- **L × W:** Tổng diện tích vải
- **A_bộ:** Tổng diện tích tất cả mảnh trong 1 bộ
- **n:** Số bộ hoàn chỉnh
- **Source:** de_thi.md, "CÔNG THỨC ĐÁNH GIÁ"
- **Status:** ✅ Fully specified

### 4.3 Waste Area Tolerance
- **Tolerance:** 0.01 mm²
- **Meaning:** Hai giá trị WA chênh nhau < 0.01 mm² → coi là bằng nhau
- **Source:** de_thi.md, "CÔNG THỨC ĐÁNH GIÁ"
- **Status:** ✅ Specified

### 4.4 Tie-Breaking: Speed
- **If WA equal:** Lời giải chạy nhanh hơn thắng
- **Timing method:** "Sẽ được công bố sau" (NOT SPECIFIED YET)
- **Source:** de_thi.md, "XẾP HẠNG"
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Timing method not yet announced

### 4.5 Scoring Breakdown (For Final Submission)
- **Dimension 1 (Problem solving):** WA, n, utilization ratio
- **Dimension 2 (Code quality, creativity, etc.):** Điều 15, Thể lệ
- **Source:** de_thi.md (problem), the_le.md Điều 15 (overall judging)
- **Status:** ⚠️ Scoring weights for problem-solving vs code quality **NOT SPECIFIED** in this round

---

## 5. RUNTIME & HARDWARE LIMITS

### 5.1 Time Limit Per Test Case
- **Limit:** 2 phút (120 seconds) cho mỗi bộ test
- **Exceeding:** Bộ test bị tính WA = L × W (tương đương n = 0)
- **Source:** de_thi.md, "GIỚI HẠN"
- **Status:** ✅ Fully specified

### 5.2 Hardware Specifications
- **Hardware:** KHÔNG được nêu rõ trong tài liệu
- **Source:** Implied to be standard competition environment
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Hardware not specified

### 5.3 Programming Language
- **Allowed languages:** KHÔNG nêu rõ trong tài liệu
- **Source:** Hồ sơ đăng ký (B5.2) và quy định trong Thể lệ không giới hạn ngôn ngữ
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Có thể dùng bất kỳ ngôn ngữ nào, miễn là output JSON

### 5.4 Libraries and Frameworks
- **External libraries:** ĐƯỢC PHÉP
- **Restriction:** Phải tuân thủ giấy phép mã nguồn mở (nếu dùng)
- **Source:** the_le.md Điều 9.3
- **Status:** ✅ Specified

### 5.5 Submission Environment
- **Testing environment:** Sẽ được BTC công bố (not yet specified)
- **Source:** de_thi.md "Cách đo thời gian chạy sẽ được công bố sau"
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Environment TBD

---

## 6. CHECKER / PRECISION

### 6.1 Checker: What It Does
1. Kiểm tra mọi ràng buộc (constraints)
2. Trả về:
   - Hợp lệ hay không (valid flag)
   - n (số bộ)
   - WA (mm²)
   - Utilization ratio (%)
   - Danh sách lỗi

### 6.2 Checker: Missing Vertices
- **Rule:** Bắt buộc có TẤT CẢ đỉnh của 1 mảnh
- **Penalty:** Thiếu 1 đỉnh → bộ đó KHÔNG TÍNH (coi như bộ dở dang)
- **Source:** de_thi.md, "CHƯƠNG TRÌNH CHẤM"
- **Status:** ✅ Specified

### 6.3 Numerical Tolerance (ε)
- **Value:** ε = 0.000001 mm (1 × 10⁻⁶ mm)
- **Applied to:**
  - Matching submitted vertices to input geometry: lệch không quá ε
  - Gap check: khoảng cách ≥ g − ε
  - Fabric boundary check: [−ε, L + ε] × [−ε, W + ε]
- **Source:** de_thi.md, "ĐỘ CHÍNH XÁC"
- **Status:** ✅ Fully specified

### 6.4 Rounding Errors
- **Policy:** Sai số làm tròn khi in số KHÔNG BƯỞI TÍNH là biến dạng hình
- **Why:** Checker tìm phép xoay khớp nhất trước, sau đó kiểm tra độ lệch
- **Source:** de_thi.md, "CÁCH CHECKER KIỂM TRA"
- **Status:** ✅ Specified

### 6.5 Matching Algorithm (Rotation + Translation)
- **Method:** Checker tìm phép xoay θ và dời T khớp nhất
- **Process:**
  1. Tính trung bình các đỉnh nộp
  2. Dùng phép quay số phức (complex rotation) tìm θ tối ưu
  3. Check mọi đỉnh lệch không quá ε từ bản khớp
- **Source:** de_thi.md, "CÁCH CHECKER KIỂM TRA"
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Implementation details of matching algorithm not specified

### 6.6 Validation of Circle
- **Input:** Chỉ cần nộp tâm [x, y]
- **Check:** Hình tròn với tâm đó, bán kính từ input
- **Source:** de_thi.md, "HÌNH TRÒN"
- **Status:** ✅ Fully specified

### 6.7 Checker Output Structure
- **Field 1:** valid (boolean)
- **Field 2:** n (number of complete sets)
- **Field 3:** WA (waste area in mm²)
- **Field 4:** utilization_ratio (from 0 to 1)
- **Field 5:** errors (list of error messages)
- **Source:** de_thi.md, "CHƯƠNG TRÌNH CHẤM"
- **Exact format:** ⚠️ **KHÔNG RÕ trong tài liệu** - Exact JSON structure NOT specified

---

## 7. DELIVERABLES PER ROUND WITH DEADLINES

### 7.1 Vòng Loại (Qualification Round)

#### Timeline
- **Registration:** 03/12/2026 – 20/12/2026 (23:59 VN time)
- **Vòng loại evaluation:** 21/12/2026
- **Results announced:** 22/12/2026

#### Deliverables for Qualification
- **Proposal (Đề cương):** Sections B1-B6 of registration form
- **Source:** the_le.md Điều 8, ho_so_dang_ky.md
- **Status:** ✅ Specified

#### Qualification Judging Criteria
- Tiêu chí 1: Tính sáng tạo (20 điểm)
- Tiêu chí 2: Kỹ thuật & AI (25 điểm)
- Tiêu chí 3: Tính khả thi & giá trị ứng dụng (20 điểm)
- Tiêu chí 4: Sản phẩm & demo (15 điểm)
- Tiêu chí 5: Thuyết trình & phản biện (10 điểm)
- Tiêu chí 6: AI có trách nhiệm & tuân thủ (10 điểm)
- **Source:** the_le.md Điều 15
- **Status:** ✅ Fully specified

#### Selection for Finals
- **Number of teams:** Tối đa 10 đội vào Vòng Chung kết
- **Selection method:** BTC chọn dựa trên chất lượng sản phẩm Vòng loại
- **Source:** the_le.md Điều 8, Điều 6.3
- **Status:** ✅ Specified

### 7.2 Vòng Chung Kết (Final Round)

#### Timeline
- **Opening & problem announcement:** 08:00 26/12/2026
- **Coding period:** 09:00 26/12 – 11:00 27/12/2026
- **Submission deadline:** 11:15 27/12/2026
- **Final presentation:** 13:00 27/12/2026
- **Award ceremony:** 14:30 27/12/2026
- **Duration:** 24+ giờ (exact duration TBD by BTC)
- **Source:** the_le.md Điều 8, Điều 9.7
- **Status:** ⚠️ Exact +hours NOT specified yet

#### Deliverables for Finals
1. **Code repository with README**
   - New repository created after problem announcement
   - Read access granted to BTC
   - Regular commits (recommended: at least every 2 hours)
   - **Source:** the_le.md Điều 9.2
   
2. **Submission package (before 11:15 on 27/12):**
   - Link to source code repository + README
   - Presentation slide (max 12 pages)
   - Demo video (max 3 minutes)
   - **Source:** the_le.md Điều 12.1
   
3. **Official submission (must be tagged):**
   - Code tagged at time deadline
   - Commits after deadline NOT considered
   - **Source:** the_le.md Điều 12.3

4. **Presentation + Q&A:**
   - Presentation: max 5 minutes
   - Q&A: max 3 minutes
   - Absent teams without valid reason: NO presentation score
   - **Source:** the_le.md Điều 12.2

#### Technical Requirements for Vòng Chung Kết
- **Code requirement:** Tất cả code phải được viết trong 24+ giờ thi
- **Inheritance:** Sản phẩm phải kế thừa từ Vòng loại + phát triển thêm
- **Additional requirements:** Sẽ được công bố trước khi bắt đầu Vòng Chung kết
- **Source:** the_le.md Điều 9.1
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Specific "phát triển thêm" requirements TBD

---

## 8. AI / OPEN-SOURCE / CODE-REUSE RULES

### 8.1 AI Tools (Công Cụ AI)

**Allowed:** ✅ YES
- Teams can use AI tools (LLMs, code assistants, generative models)
- **Source:** the_le.md Điều 10.1

**Disclosure Required:** ✅ YES
- **What to disclose:**
  - Tool name
  - Scope of use
  - Purpose of use
- **Declaration form:** BTC sẽ công bố trên fanpage
- **Source:** the_le.md Điều 10.1

**Penalty for non-disclosure:**
- Not disclosing or disclosing falsely = violation
- Penalty: Trừ đến 30 điểm hoặc truất quyền thi
- **Source:** the_le.md Điều 32

**No point deduction if disclosed:**
- Using AI tools does NOT reduce creativity/technique points if declared
- **Source:** the_le.md Điều 10.1

### 8.2 Responsible AI Requirements

For products with AI components, must comply with **Luật Trí tuệ nhân tạo số 134/2025/QH15:**

1. **Prohibited behaviors:**
   - Don't create AI systems for illegal acts
   - Don't manipulate human cognition/behavior
   - Don't infringe on rights/interests of individuals/organizations
   - **Source:** the_le.md Điều 10.3.1

2. **Disclosure to users:**
   - Must inform users when interacting with AI
   - Must label/identify AI-generated content (text, image, audio, video)
   - Especially important when AI content could be mistaken for real
   - **Source:** the_le.md Điều 10.3.2

3. **Human oversight:**
   - Must have human monitoring/intervention for decisions affecting user rights
   - Must not alter mandatory notices/warnings
   - **Source:** the_le.md Điều 10.3.3

4. **Deepfakes prohibition:**
   - Cannot create AI-generated deepfakes of real people's faces/voices
   - Unless explicit consent from person
   - **Source:** the_le.md Điều 10.3.4

### 8.3 Data Privacy with AI

**Prohibited:**
- Inputting personal data of others into external AI tools without consent
- Inputting confidential data provided by NTT
- Inputting state secrets
- **Source:** the_le.md Điều 10.4

**Exception:** Data belonging to team members or with explicit documented consent

### 8.4 Open-Source Libraries & Frameworks

**Allowed:** ✅ YES
- Public libraries, frameworks, models
- Publicly licensed open-source
- NTT-provided resources
- **Source:** the_le.md Điều 9.3

**Requirement:**
- Must declare openly available pre-written code
- Must comply with open-source licenses (MIT, Apache-2.0, GPL, etc.)
- **Source:** the_le.md Điều 9.3, Điều 22.1, Điều 22.2

### 8.5 Pre-Written Code Reuse

**Before-the-competition code:** Allowed ONLY if:
1. Already publicly available before competition start date (26/12/2026)
2. Fully declared
3. **Consequence:** This code is NOT COUNTED in creativity/technique scoring
- **Source:** the_le.md Điều 9.3

### 8.6 Disclosure Form

- **Template:** Provided by BTC on fanpage
- **Requirement:** True and complete disclosure
- **Penalty for violation:** Trừ đến 30 điểm hoặc truất quyền
- **Source:** the_le.md Điều 10.1
- **Status:** ⚠️ **KHÔNG RÕ trong tài liệu** - Exact form template NOT YET PROVIDED

---

## 9. AMBIGUITIES & UNCLEAR POINTS

### 9.1 Technical Ambiguities

| Issue | Detail | Source | Status |
|-------|--------|--------|--------|
| **Timing measurement** | How exactly is execution time measured? (wall-clock, CPU time, specific test framework?) | de_thi.md "Cách đo thời gian chạy sẽ được công bố sau" | ⚠️ NOT SPECIFIED YET |
| **Hardware specs** | What is the reference hardware for 2-minute time limit? | Implied | ⚠️ NOT SPECIFIED |
| **Distance metric for circle-polygon** | Exact definition of minimum distance between circle and polygon boundary | de_thi.md, "KHE CẮT" | ⚠️ AMBIGUOUS - Only Euclidean mentioned generally |
| **Polygon intersection detection** | Exact algorithm for checking if polygons intersect or touch | de_thi.md | ⚠️ IMPLEMENTATION DETAIL not specified |
| **Matching algorithm precision** | Details of "phép xoay số phức" (complex rotation matching) | de_thi.md, "CÁCH CHECKER KIỂM TRA" | ⚠️ IMPLEMENTATION DETAIL not fully specified |
| **Checker output format** | Exact JSON structure of checker output (fields, naming, error message format) | de_thi.md, "CHƯƠNG TRÌNH CHẤM" | ⚠️ NOT FULLY SPECIFIED |

### 9.2 Data & Input Ambiguities

| Issue | Detail | Source | Status |
|-------|--------|--------|--------|
| **Training data size** | "1000 files" mentioned but exact format/quality unclear | de_thi.md, "DỮ LIỆU HUẤN LUYỆN" | ⚠️ PARTIALLY SPECIFIED |
| **Training data characteristics** | Min/max polygon complexity beyond the given ranges? | de_thi.md, "DỮ LIỆU HUẤN LUYỆN" | ⚠️ LIMITS GIVEN but extremes unclear |
| **Polygon vertex limits** | "3–256 đỉnh" but what about practical limits for near-degenerate cases? | de_thi.md, "GIỚI HẠN" | ⚠️ SPECIFIED but edge cases unclear |

### 9.3 Round Specifications Ambiguities

| Issue | Detail | Source | Status |
|-------|--------|--------|--------|
| **Vòng Chung kết "phát triển thêm"** | EXACT additional requirements NOT YET announced | de_thi.md, the_le.md | ⚠️ **TO BE ANNOUNCED** before final round starts |
| **Additional challenge for finals** | Will there be a separate scoring problem or just problem-solving? | de_thi.md, the_le.md | ⚠️ **LIKELY** but NOT EXPLICITLY stated |
| **Final judging weights** | Are the Điều 15 scoring weights applied to both rounds or just finals? | the_le.md Điều 15 | ⚠️ LIKELY both rounds but NOT explicitly clarified |
| **24+ duration exact length** | What does "+" mean exactly? (e.g., 24-27 hours? 24-48?) | the_le.md Điều 9.6, 9.7 | ⚠️ **KHÔNG RÕ** - "do BTC quyết định và thông báo" |

### 9.4 Practical/Operational Ambiguities

| Issue | Detail | Source | Status |
|-------|--------|--------|--------|
| **Solver environment** | Can code run on participants' own machines or only on BTC infrastructure? | the_le.md, de_thi.md | ⚠️ NOT SPECIFIED - Implied local development but final testing TBD |
| **Internet access during competition** | Allowed or not? (Affects ability to use cloud APIs) | the_le.md Điều 9.3 | ⚠️ NOT EXPLICITLY stated - Implied YES for public APIs but risky |
| **Collaboration during competition** | Can teams discuss with others outside their team? | the_le.md | ⚠️ GENERAL "no cheating" but specifics unclear |
| **Offline vs online submission** | Will final testing happen on BTC infrastructure or submitted code run locally? | de_thi.md | ⚠️ NOT SPECIFIED |

### 9.5 Penalty/Violation Ambiguities

| Issue | Detail | Source | Status |
|-------|--------|--------|--------|
| **Late submission grace period** | "trễ dưới 15 phút" = 5-15 point deduction. What about ≥15 minutes late? | the_le.md Điều 32 | ⚠️ NOT SPECIFIED - Assumed automatic disqualification but unclear |
| **Checker timeout handling** | If timeout, is it automatic n=0 or is there re-submission chance? | de_thi.md, the_le.md | ⚠️ UNCLEAR - Seems automatic but not stated explicitly |

### 9.6 IP & Code Reuse Ambiguities

| Issue | Detail | Source | Status |
|-------|--------|--------|--------|
| **Internal framework reuse** | If team built framework before competition, how much of "pre-written code" is allowed? | the_le.md Điều 9.3 | ⚠️ GREY AREA - "public before competition" but boundary unclear |
| **Library version** | If using library updated during competition, does that count as new work? | the_le.md Điều 9.3 | ⚠️ NOT SPECIFIED |

---

## 10. CONSTRAINT COVERAGE SUMMARY

### ✅ FULLY SPECIFIED
- Fabric dimensions (6000 × 1500 mm)
- Rigid transformation (rotation + translation only, no flipping/scaling)
- Minimum gap = 1 mm (not gap to edge)
- Free continuous rotation
- Complete sets requirement
- Input/output JSON format
- Coordinate system and vertex ordering
- Waste area formula and tolerance
- Polygon shapes (simple, possibly concave, no holes)
- Circle support with radius
- Numerical tolerance ε = 0.000001 mm
- Time limit per test: 2 minutes
- Rules for AI disclosure
- 24+ hour competition duration dates
- Scoring criteria and weights (for final judging)

### ⚠️ PARTIALLY SPECIFIED / AMBIGUOUS
- Hardware specifications
- Exact timing measurement method
- Final round additional requirements ("phát triển thêm")
- Exact +hours beyond 24
- Checker output JSON structure
- Matching algorithm implementation details
- Late submission penalties beyond 15 minutes
- Internal code reuse boundary (% or threshold)

### ❌ NOT SPECIFIED / TBD
- Reference hardware for benchmarking
- Exact computation environment (local or BTC servers)
- Timing methodology (will be announced later)
- Final-round specific requirements (will be announced later)
- Exact checker algorithm for distance calculations
- Programming language preferences (if any)
- Final problem or additional challenges (if any)

---

## 11. OFFICIAL SOURCES & CITATIONS

### Documents Used
1. **de_thi.md** - 02 - Đề thi IT Hackathon 2026.docx (Read 100%)
2. **the_le.md** - 03 - Thể lệ IT Hackathon.docx (Read 100%)
3. **ho_so_dang_ky.md** - 01 - Hồ sơ đăng ký IT Hackathon.doc (Read 100%)

### Primary References
- Official demo: https://it-hackathon-2026.vercel.app/
- Official dataset: https://github.com/miqua2308/ITHackathon.git

### Official Communication Channels
- **Email:** ityouthunion@iuyouth.edu.vn
- **Fanpage:** https://www.facebook.com/cseiu.info

---

## 12. VERSION HISTORY

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-12-13 | Initial checklist based on official documents |

---

## APPENDIX: TOP 10 MOST CRITICAL FACTS

1. **Fabric fixed:** 6000 mm × 1500 mm (không thay đổi)
2. **Gap rule:** Tối thiểu 1 mm giữa các mảnh, NHƯNG KHÔNG giữa mảnh và mép vải
3. **Rotation:** Xoay tự do (continuous), KHÔNG được lật/phản chiếu
4. **Complete sets only:** Các bộ dở dang KHÔNG được tính vào n, không tính vào WA
5. **Waste area formula:** WA = 6000 × 1500 − n × A_bộ; nhỏ nhất tốt
6. **Time limit:** 120 giây/bộ test; vượt → n = 0, WA = 9,000,000 mm²
7. **Output format:** JSON với set_id, piece_id, vertices (đa giác) hoặc center (hình tròn)
8. **Tolerance:** ε = 0.000001 mm cho tất cả kiểm tra
9. **AI & code reuse:** Được phép nếu khai báo; không khai báo = vi phạm (trừ ≤30 điểm hoặc truất quyền)
10. **Vòng Chung kết:** Yêu cầu "phát triển thêm" sẽ công bố sau, sản phẩm phải kế thừa từ Vòng loại

---

**End of Requirements Checklist**
