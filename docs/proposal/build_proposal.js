// Build the proposal .docx from numbers.json. Run from repo root:
//   node docs/proposal/build_proposal.js
const fs = require("fs");
const path = require("path");
const D = require("docx");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, HeadingLevel, WidthType, ShadingType, BorderStyle, LevelFormat, PageNumber, PageBreak } = D;

const HERE = __dirname;
const N = JSON.parse(fs.readFileSync(path.join(HERE, "numbers.json"), "utf8"));
const OUT = path.join(HERE, "ThuyetMinh_ITHackathon2026_draft_v1.docx");
const FONT = "Times New Roman";
const BODY = 23; // 12 pt
const CW = 9355; // content width (A4, margins 2.5 / 2.0 cm)

// ---------- references / citations ----------
const refIndex = {}; N.references.forEach((r, i) => (refIndex[r.key] = i + 1));
const cited = new Set();
function cite(keys) {
  const ns = keys.split(",").map(k => { k = k.trim(); if (!refIndex[k]) throw new Error("unknown ref " + k); cited.add(k); return refIndex[k]; });
  return "[" + ns.join(", ") + "]";
}

// ---------- inline markup: **bold**, *italic*, [[placeholder]], {cite:k1,k2} ----------
function runs(text, base = {}) {
  text = text.replace(/\{cite:([^}]+)\}/g, (_, k) => cite(k));
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|\[\[[^\]]+\]\])/g;
  let last = 0, m;
  const push = (t, o = {}) => t && out.push(new TextRun({ text: t, font: FONT, size: BODY, ...base, ...o }));
  while ((m = re.exec(text))) {
    push(text.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith("**")) push(tok.slice(2, -2), { bold: true });
    else if (tok.startsWith("[[")) push("«" + tok.slice(2, -2) + "»", { highlight: "yellow" });
    else push(tok.slice(1, -1), { italics: true });
    last = m.index + tok.length;
  }
  push(text.slice(last));
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t, o.run), alignment: o.align ?? AlignmentType.JUSTIFIED,
  spacing: { before: o.before ?? 0, after: o.after ?? 100, line: o.line ?? 264 }, indent: o.indent, keepNext: o.keepNext });
const H1 = t => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const H2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = t => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (t, lvl = 0) => new Paragraph({ numbering: { reference: "bul", level: lvl }, children: runs(t), alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 276 } });
const CAP = t => new Paragraph({ children: runs(t, { run: { italics: false, size: 21 } }), alignment: AlignmentType.CENTER, spacing: { before: 60, after: 160 }, keepNext: t.startsWith("Bảng") });

const border = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(widths, rows, opt = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
    rows: rows.map((r, ri) => new TableRow({
      tableHeader: ri === 0 && opt.header !== false, cantSplit: true,
      children: r.map((c, ci) => new TableCell({
        width: { size: widths[ci], type: WidthType.DXA }, borders,
        shading: ri === 0 && opt.header !== false ? { fill: "D9E2F3", type: ShadingType.CLEAR, color: "auto" } : undefined,
        margins: { top: 50, bottom: 50, left: 90, right: 90 },
        children: [new Paragraph({ children: runs(String(c), { run: { size: opt.size ?? 21, bold: ri === 0 && opt.header !== false } }),
          alignment: (opt.center || []).includes(ci) ? AlignmentType.CENTER : AlignmentType.LEFT, spacing: { after: 0 } })],
      })),
    })),
  });
}
const gap = (n = 120) => new Paragraph({ children: [], spacing: { after: n } });
function img(file, wpx, hpx) {
  return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(HERE, "fig", file)), transformation: { width: wpx, height: hpx },
      altText: { title: file, description: file, name: file } })] });
}

// ---------- content ----------
const c = [];
// Cover
c.push(gap(600));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [new TextRun({ text: "ĐẠI HỌC QUỐC GIA TP. HỒ CHÍ MINH", font: FONT, size: 26, bold: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [new TextRun({ text: "TRƯỜNG ĐẠI HỌC QUỐC TẾ — KHOA CÔNG NGHỆ THÔNG TIN", font: FONT, size: 26, bold: true })] }));
c.push(gap(900));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 300 }, children: [new TextRun({ text: "HỒ SƠ ĐĂNG KÝ", font: FONT, size: 40, bold: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [new TextRun({ text: "IT HACKATHON 2026", font: FONT, size: 44, bold: true, color: "1F3864" })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: "THUYẾT MINH ĐỀ TÀI", font: FONT, size: 34, bold: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: "THAM GIA VÒNG LOẠI IT HACKATHON 2026", font: FONT, size: 30, bold: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 700 }, children: [new TextRun({ text: "(Mẫu S1)", font: FONT, size: 26, italics: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [new TextRun({ text: "KAS: Tối ưu sơ đồ cắt vải theo bộ sản phẩm lặp lại", font: FONT, size: 28, bold: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [new TextRun({ text: "bằng phân rã khối và tối thiểu hóa chồng lấn", font: FONT, size: 28, bold: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 700 }, children: [new TextRun({ text: "(tên đề tài đề xuất — nhóm có thể đổi)", font: FONT, size: 22, italics: true })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: runs("Nhóm: [[ĐIỀN: Tên nhóm]]") }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, children: runs("TP. Hồ Chí Minh, tháng 12 năm 2026") }));
c.push(new Paragraph({ children: [new PageBreak()] }));

// A
c.push(H1("A. THÔNG TIN CHUNG"));
c.push(H3("A1. Tên nhóm"));
c.push(P("[[ĐIỀN: Tên nhóm]]"));
c.push(H3("A2. Tên đề tài"));
c.push(P("**Tiếng Việt:** KAS: Tối ưu sơ đồ cắt vải theo bộ sản phẩm lặp lại bằng phân rã khối và tối thiểu hóa chồng lấn *(đề xuất, nhóm có thể đổi)*"));
c.push(P("**Tiếng Anh:** Kit-Aware Sparrow: Exploiting Repeated Garment Kits for 2D Irregular Marker Making *(đề xuất, nhóm có thể đổi)*"));
c.push(H3("A3. Nhóm trưởng"));
c.push(table([3000, 6355], [
  ["Mục", "Thông tin"],
  ["Họ và tên", "[[ĐIỀN: Họ và tên]]"], ["Khoa", "[[ĐIỀN: Khoa]]"], ["Trường", "[[ĐIỀN: Trường]]"],
  ["Mã số sinh viên", "[[ĐIỀN: MSSV]]"], ["Ngày, tháng, năm sinh", "[[ĐIỀN: dd/mm/yyyy]]"], ["Giới tính", "[[ĐIỀN: Nam/Nữ]]"],
  ["Địa chỉ", "[[ĐIỀN: Địa chỉ]]"], ["Điện thoại", "[[ĐIỀN: Số điện thoại]]"], ["Email", "[[ĐIỀN: Email]]"],
]));
c.push(gap());
c.push(H3("A5. Thành viên nhóm (không bao gồm nhóm trưởng; tối thiểu 2, tối đa 4)"));
const mrow = i => [String(i), "[[ĐIỀN: Họ và tên]]", "[[ĐIỀN: MSSV]]", "[[ĐIỀN: Khoa]]", "[[ĐIỀN: Trường]]", "[[ĐIỀN: Email]]", "[[ĐIỀN: SĐT]]"];
c.push(table([450, 1900, 1100, 1200, 1300, 1900, 1505], [["TT", "Họ và tên", "Mã SV", "Khoa", "Trường", "Email", "Số ĐT"], mrow(1), mrow(2), mrow(3), mrow(4)], { size: 18 }));
c.push(P("*Ghi chú: các ô đánh dấu vàng là thông tin cá nhân chưa có, cần điền trước khi nộp.*", { before: 80, run: { size: 21 } }));

// B1
c.push(H1("B. MÔ TẢ ĐỀ TÀI"));
c.push(H2("B1. Tổng quan tình hình nghiên cứu trong và ngoài nước"));
c.push(H3("B1.1 Bài toán và phân loại"));
c.push(P(`Bài toán của đề thi là lập sơ đồ cắt vải (*marker making*): xếp nhiều bản sao của một "bộ" mảnh rập đa giác (có thể lõm), cho phép xoay tự do và không lật, lên tấm vải 6000 × 1500 mm, với khe cắt tối thiểu 1 mm giữa hai mảnh, sao cho số bộ hoàn chỉnh n lớn nhất. Trong hệ phân loại của Wäscher và cộng sự {cite:wascher2007}, đây là bài toán cắt–xếp hình hai chiều với mảnh bất quy tắc (*2D irregular nesting*, thuộc nhóm *irregular knapsack / cutting stock* với một loại bộ lặp lại n lần). Các tổng quan về hình học nesting {cite:bennell2008} và về mô hình toán {cite:leao2020} cho thấy bài toán thuộc lớp NP-khó; các mô hình quy hoạch nguyên chỉ giải được cho số mảnh nhỏ, nên thực tế phải dùng heuristic.`));
c.push(H3("B1.2 Phương pháp xây dựng và metaheuristic"));
c.push(P(`Nhánh kinh điển dựa trên đa giác không vừa (*No-Fit Polygon*, NFP) và chiến lược xếp dần như Bottom-Left-Fill (BLF) {cite:burke2006,burke2007}; thuật toán xây dựng TOPOS {cite:oliveira2000topos} là nguồn gốc của các bộ dữ liệu may mặc TROUSERS, SHIRTS, SWIM. Các phương pháp này đặt mỗi mảnh một lần theo thứ tự đã chọn, nên chất lượng phụ thuộc mạnh vào thứ tự và được bọc bởi metaheuristic (mô phỏng luyện kim lai quy hoạch tuyến tính {cite:gomes2006}, v.v.). Trong thực nghiệm của nhóm (mục B3), các cách tiếp cận xây dựng thuần tuý dừng ở mật độ 0.78–0.80 so với cận diện tích.`));
c.push(H3("B1.3 Dòng tối thiểu hóa chồng lấn và hiện trạng (state of the art)"));
c.push(P(`Hướng hiệu quả nhất hiện nay cho strip packing là cho phép chồng lấn tạm thời rồi tối thiểu hóa: Egeblad và cộng sự {cite:egeblad2007} đề xuất tìm kiếm lân cận nhanh theo hướng này; Imamichi và cộng sự {cite:imamichi2009} dùng quy hoạch phi tuyến trong iterated local search; Umetani và cộng sự {cite:umetani2009} dùng guided local search (GLS) cho cực tiểu chồng lấn; các biến thể và mở rộng gồm {cite:leung2012,elkeran2013,wang2017,sato2019}. Gần đây, Gardeyn và cộng sự công bố *sparrow* {cite:gardeyn2025sparrow}, kết hợp GLS với bộ phát hiện va chạm *jagua-rs* {cite:gardeyn2026jagua} (mã nguồn mở: sparrow theo giấy phép MIT, jagua-rs theo MPL-2.0), hỗ trợ xoay liên tục và khoảng cách tối thiểu giữa mảnh, và cải thiện kỷ lục trên các bộ dữ liệu chuẩn.`));
c.push(P(`Bảng 1 tóm tắt mật độ sử dụng vải trung bình trên ba bộ dữ liệu may mặc của ESICUP {cite:esicupdatasets} theo bảng kết quả của Gardeyn và cộng sự {cite:gardeyn2025sparrow} (giới hạn 20 phút, 3 luồng; các số của phương pháp khác được trích lại từ bài này).`, { keepNext: true }));
c.push(CAP("Bảng 1. Mật độ sử dụng vải trung bình E(ρ) (%) trên các bộ dữ liệu may mặc chuẩn (nguồn: Gardeyn và cộng sự, 2025, Table 2). Không có khe cắt, xoay 0°/180°."));
c.push(table([3100, 1100, 1700, 1700, 1755], [
  ["Phương pháp", "Nguồn", "TROUSERS", "SHIRTS", "SWIM"],
  ["Số loại / số mảnh", "", "17 / 64", "8 / 99", "10 / 48"],
  ["Leung và cộng sự (ELS)", cite("leung2012"), "88.29", "87.20", "74.10"],
  ["Elkeran (GCS)", cite("elkeran2013"), "89.02", "87.59", "74.49"],
  ["Wang và cộng sự (FLD)", cite("wang2017"), "89.17", "88.21", "74.66"],
  ["Sato và cộng sự (ROMA)", cite("sato2019"), "90.48", "87.62", "74.29"],
  ["**sparrow (trung bình 100 lần chạy)**", cite("gardeyn2025sparrow"), "**91.73**", "**89.66**", "**78.26**"],
  ["sparrow (tốt nhất từng đạt)", cite("gardeyn2025sparrow"), "92.62", "90.92", "79.83"],
], { center: [1, 2, 3, 4] }));
c.push(gap(80));
c.push(H3("B1.4 Tình hình trong nước"));
c.push(P(`Theo khảo sát tài liệu của nhóm, các công bố công khai về tối ưu hóa sơ đồ cắt (marker making) bằng thuật toán tại Việt Nam còn hạn chế, và nhóm chưa tìm thấy công trình trong nước nào đã được xác minh để trích dẫn trong thuyết minh này. Trong thực tế sản xuất, các doanh nghiệp may chủ yếu dựa vào phần mềm CAD thương mại (như Gerber AccuMark hay Lectra) hoặc thao tác thủ công của nhân viên sơ đồ. Các số liệu hiệu suất sơ đồ của những phần mềm này không được công bố công khai theo cách có thể kiểm chứng, nên nhóm không so sánh trực tiếp với chúng. Ở cấp độ thế giới, mã nguồn mở đã tiến sát trình độ học thuật mới nhất {cite:gardeyn2025sparrow}; do đó khoảng cách đáng kể nằm ở khả năng tiếp cận và tùy biến thuật toán hơn là ở bản thân phương pháp.`));
c.push(H3("B1.5 Hạn chế và khoảng trống nghiên cứu"));
c.push(P("Đối chiếu với bài toán của đề thi, các kết quả chuẩn nói trên có những hạn chế sau:"));
c.push(B("**Quy mô.** Các bộ dữ liệu chuẩn có tối đa khoảng 100 mảnh (SHIRTS: 99 mảnh), trong khi bố cục tối ưu của một instance huấn luyện có từ 180 đến 1428 mảnh (trung vị khoảng 480). Nhóm không tìm thấy kết quả công bố nào cho cỡ 500 mảnh trong điều kiện tương tự."));
c.push(B("**Thời gian.** Kết quả kỷ lục dùng 20 phút × 3 luồng; đề thi giới hạn nghiêm ngặt 120 giây mỗi instance."));
c.push(B("**Ràng buộc.** Các bộ chuẩn không có khe cắt 1 mm và thường chỉ cho xoay 0°/180° (xoay tự do đã được nghiên cứu riêng, ví dụ {cite:peralta2018}); đề thi yêu cầu xoay tự do và khe 1 mm giữa mọi cặp mảnh (kể cả mảnh lõm lồng nhau)."));
c.push(B("**Cấu trúc lặp.** Chính các tác giả sparrow nêu rằng thuật toán thiếu cơ chế nhận ra và lặp lại các cụm mảnh nhỏ gọn trong những instance đồng nhất {cite:gardeyn2025sparrow}. Một bố cục gồm n bộ giống hệt nhau chính là trường hợp này. Theo khảo sát của nhóm, chưa có phương pháp công bố nào khai thác tính lặp của bộ sản phẩm trong strip packing bất quy tắc (đây là nhận định từ tìm kiếm tài liệu, không phải khẳng định tuyệt đối)."));
c.push(P(`**Khoảng trống:** thiếu một phương pháp tận dụng cấu trúc "n bộ giống hệt nhau" để mở rộng quy mô thuật toán tối thiểu hóa chồng lấn trong ngân sách thời gian ngắn.`, { before: 60 }));

// B2
c.push(H2("B2. Ý tưởng khoa học, tính cấp thiết và tính mới"));
c.push(H3("B2.1 Tính cấp thiết"));
c.push(P(`Vải là một trong những chi phí nguyên vật liệu lớn nhất của ngành may; lãng phí ở công đoạn cắt được ước tính vào khoảng 15% tổng lượng vải trong một tổng quan có bình duyệt {cite:elshishtawy2021} (trích WRAP 2019), và một tài liệu của nhà cung cấp phần mềm cho rằng phần vải thừa ở phòng cắt thường nằm trong khoảng 10–20% {cite:lectra2025waste} (nguồn thương mại, chỉ mang tính tham khảo). Dù con số cụ thể thay đổi theo doanh nghiệp, mỗi điểm phần trăm mật độ sơ đồ tăng thêm trực tiếp giảm lượng vải tiêu thụ và chi phí. Về mặt khoa học, việc giải bài toán cỡ hàng trăm mảnh trong vài phút cũng là điều kiện để đưa các thuật toán nesting vào quy trình thực tế, nơi sơ đồ phải được lập nhanh cho từng đơn hàng.`));
c.push(H3("B2.2 Ý tưởng khoa học: Kit-Aware Sparrow (KAS)"));
c.push(P(`**Quan sát cốt lõi.** Bố cục tối ưu của n bộ giống hệt nhau xấp xỉ là chuỗi các khối nhỏ (1–4 bộ) được nén rất chặt rồi ghép nối tiếp theo chiều dài tấm vải. Do đó nên dồn công sức tính toán vào chất lượng của vài khối lặp lại và ghép chúng tối ưu, thay vì tối ưu trực tiếp khoảng 480 mảnh. KAS gồm năm thành phần:`));
c.push(B("**(i) Phân rã theo bộ.** Bài toán được tách thành các khối gồm k bộ (k = 1…4, tức 9–160 mảnh), mỗi khối được nén bằng thuật toán tối thiểu hóa chồng lấn (sparrow/jagua-rs) trong vùng quy mô mà thuật toán này được thiết kế."));
c.push(B("**(ii) Ghép khối bằng quy hoạch động.** Các khối được trượt cứng sát nhau tới khe 1 mm; việc chọn chuỗi khối là bài toán ba lô một chiều theo chiều dài, giải chính xác bằng quy hoạch động (DP) để tối đa số bộ trong 6000 mm, đồng thời giảm phần mất do làm tròn ở đuôi tấm."));
c.push(B("**(iii) Dồn tính toán vào khối lặp.** Phần lớn thời gian dành cho một–hai khối (nhiều seed song song, ưu tiên pha nén), vì mọi lợi ích về chiều rộng của khối được nhân lên n lần."));
c.push(B("**(iv) Nhắm vào bộ thứ n+1.** Với phần dư cuối tấm gần đủ cho thêm một bộ, thời gian còn lại được dùng để nén khối trội về chiều rộng mục tiêu (ngưỡng quyết định dựa trên khoảng cách mật độ dự báo)."));
c.push(B("**(v) Hậu xử lý an toàn theo checker.** Kẹp biên, xoay vi mô để phá song song tuyệt đối và kiểm tra bằng validator chính xác trước khi ghi nghiệm (xem B3)."));
c.push(H3("B2.3 Phần kế thừa và phần đóng góp của nhóm"));
c.push(table([3200, 6155], [
  ["Kế thừa (mã nguồn mở, không phải đóng góp của nhóm)", "Đóng góp của nhóm"],
  ["Thuật toán nén bằng tối thiểu hóa chồng lấn và GLS của sparrow {cite:gardeyn2025sparrow} (giấy phép MIT)", "Ý tưởng phân rã theo bộ và quy hoạch động ghép khối theo chiều dài"],
  ["Bộ phát hiện va chạm jagua-rs {cite:gardeyn2026jagua} (giấy phép MPL-2.0)", "Chiến lược dồn tính toán vào khối lặp (seed song song, ưu tiên nén) và nhắm bộ n+1"],
  ["Ý tưởng chung về GLS cho cực tiểu chồng lấn {cite:umetani2009,egeblad2007}", "Hậu xử lý an toàn theo checker; validator độc lập; phát hiện và khắc phục lỗi báo sai của checker demo"],
  ["", "Hạ tầng đánh giá: baseline A/B/C tự cài, ablation, tách dev/eval, trực quan hóa"],
], { size: 20 }));
c.push(gap(80));
c.push(P(`Theo điều 9.1 của thể lệ, các thành phần mã nguồn mở bên ngoài phải được khai báo công khai; nhóm sẽ khai báo sparrow và jagua-rs cùng phiên bản sử dụng trong báo cáo kỹ thuật.`));
c.push(H3("B2.4 Tính mới"));
c.push(B("Khai thác tường minh cấu trúc lặp của bộ sản phẩm trong thuật toán tối thiểu hóa chồng lấn, lấp khoảng trống mà chính các tác giả sparrow đã nêu {cite:gardeyn2025sparrow}."));
c.push(B("Kết hợp tối ưu cục bộ cho khối (cỡ phù hợp) với quy hoạch động toàn cục theo chiều dài thay cho tối ưu trực tiếp toàn bộ ~480 mảnh."));
c.push(B("Phân bổ ngân sách thời gian cố định (120 s) theo giá trị biên của từng thành phần, được kiểm chứng bằng thực nghiệm âm tính (B3.4) thay vì giả định."));
c.push(B("Quy trình kiểm tra hai lớp (validator chính xác và checker demo) cùng cách khắc phục lỗi báo sai của checker demo."));
c.push(H3("B2.5 Lợi ích dự kiến"));
c.push(B("**Đối với ngành:** giảm lượng vải thừa nhờ sơ đồ chặt hơn trong thời gian tính toán ngắn; phương pháp áp dụng được cho mọi đơn hàng cùng một bộ rập lặp lại nhiều lần."));
c.push(B("**Đối với tổ chức chủ trì (Khoa CNTT, Trường ĐH Quốc tế):** một bộ mã nguồn, dữ liệu thực nghiệm và báo cáo tái lập được về tối ưu hóa tổ hợp và hình học tính toán, dùng cho đào tạo và nghiên cứu."));
c.push(B("**Đối với xã hội:** góp phần giảm lãng phí nguyên liệu và phát thải trong sản xuất may mặc."));

// B3
c.push(H2("B3. Kết quả nghiên cứu sơ khởi"));
c.push(P(`Các số liệu dưới đây là **sơ bộ**, đo trên tập phát triển *mini_30* (${N.dev_set}). Chỉ số là n/UB, trong đó UB = ⌊L·W / A_bộ⌋ là cận trên theo diện tích; n/UB trung bình trên 30 instance. Các kết quả KAS hiện được tạo bởi bộ điều phối Python gọi binary sparrow; bản cài đặt Rust tự chứa (kas) đang được phát triển (xem B5).`));
c.push(H3("B3.1 Dữ liệu"));
c.push(P(`Tập huấn luyện công khai có ${N.dataset.train_instances} instance, tấm vải ${N.dataset.fabric}; mỗi instance có ${N.dataset.types_per_set} loại mảnh, ${N.dataset.pieces_per_set} mảnh mỗi bộ, đa giác 4–96 đỉnh. Cận UB có trung vị ${N.dataset.UB_median} (khoảng ${N.dataset.UB_range}); bố cục tại UB gồm ${N.dataset.layout_pieces} mảnh. Bộ kiểm thử ẩn có thể có hình tròn, tới 30 loại mảnh và 256 đỉnh; nhóm đã chuẩn bị xử lý hình tròn bằng đa giác ngoại tiếp (an toàn nhưng tốn khoảng 1% diện tích với 32 cạnh).`));
c.push(H3("B3.2 So sánh các phương pháp"));
c.push(CAP("Bảng 2. n/UB trung bình trên mini_30 (120 s/instance, Apple M1 Pro, một seed, tải CPU không ổn định nên là cận dưới)."));
const r = N.results_table;
c.push(table([3100, 1200, 5055], [["Phương pháp", "n/UB", "Ghi chú"], ...r.map(x => [x.name, x.nub.toFixed(3), x.note])], { center: [1] }));
c.push(gap(60));
c.push(img("figA_method_bar.png", 520, 254));
c.push(CAP("Hình 1. n/UB trung bình của các phương pháp (xám: tự cài; cam: sparrow nguyên bản; xanh: KAS). Nguồn: mini_30, 120 s/instance, Apple M1 Pro. Giá trị tính lại từ các tệp kết quả thô (make_figs.py); KAS-H3e + rot180 (0.848) chưa vẽ do chưa có tệp CSV tương ứng."));
c.push(P(`Bốn họ phương pháp xây dựng/tối thiểu hóa tự cài đều dừng ở 0.75–0.80; danh mục tổ hợp tốt nhất theo từng instance chỉ đạt 0.795, tức chúng cùng một chế độ thất bại (mỗi mảnh được đặt một lần và không được dời lại). Sparrow nguyên bản đạt 0.803 và KAS tăng lên 0.838 (H3a) rồi 0.847 (H3e).`));
c.push(img("figB_paired.png", 430, 336));
c.push(CAP(`Hình 2. n/UB của từng instance: sparrow (cam) và KAS-H3e (xanh), sắp theo UB. Nguồn: mini_30, 120 s, Apple M1 Pro, 1 seed.`));
c.push(P(`So sánh cặp theo instance: KAS-H3e hơn sparrow ở ${N.computed.h3e_vs_sparrow.win} instance, hòa ${N.computed.h3e_vs_sparrow.tie} và không kém ở instance nào (trung bình +${N.computed.h3e_vs_sparrow.mean_gain_sets} bộ/instance); với KAS-H3a, kết quả là +${N.computed.h3a_vs_sparrow.win}/=${N.computed.h3a_vs_sparrow.tie}/−${N.computed.h3a_vs_sparrow.loss}. H3e so với H3a tăng thêm +1 bộ ở 9 instance và −1 ở 1 instance. Đây là một seed, nên cần kiểm chứng trên tập giữ lại (B3.6).`));
const gb = N.computed.gain_by_ub;
c.push(img("figC_gain_by_ub.png", 420, 222));
c.push(CAP("Hình 3. Số bộ KAS-H3e tăng thêm trung bình so với sparrow, theo quy mô instance (UB). Nguồn: mini_30, 120 s, Apple M1 Pro."));
c.push(P(`Lợi ích tăng theo quy mô: +${gb[0].mean_gain_sets} bộ khi UB ≤ 12 và +${gb[3].mean_gain_sets} bộ khi UB > 30. Điều này phù hợp với lập luận rằng khối 1–4 bộ nằm đúng vùng quy mô mà sparrow được thiết kế, còn bài toán nguyên bản (~480 mảnh) thì không. Tất cả nghiệm KAS đều hợp lệ theo validator chính xác của nhóm và theo checker demo của ban tổ chức (sau bước sửa, B3.5).`));
c.push(H3("B3.3 Trần của sparrow khi tăng tính toán và phân rã vải thừa"));
c.push(P(`Khi chạy sparrow 20 phút × 6 luồng trên 8 instance, mật độ đạt khoảng ${N.sparrow_ceiling.density_20min_6threads} (khoảng ${N.sparrow_ceiling.range}); mật độ tăng khoảng 1.1 điểm mỗi lần nhân đôi thời gian (79.9% ở 30 s, 81.3% ở 120 s, 84.8% ở 1200 s; Hình 4). KAS-H3e đạt n/UB 0.847 trong 120 s, cùng cỡ với trần này. Lưu ý đây là hai đại lượng khác nhau (n/UB và mật độ), nên so sánh chỉ mang tính chỉ báo: KAS có xu hướng đạt, trong 120 s, kết quả tương đương sparrow nguyên bản được cấp thời gian gấp khoảng 10 lần. Không lần chạy nào đạt ⌈0.9·UB⌉, nên nhóm đặt mục tiêu thực tế là n/UB ≈ ${N.target_nub} thay vì 0.90.`));
c.push(img("fig1_ceiling_density_vs_time.png", 470, 295));
c.push(CAP("Hình 4. Mật độ tốt nhất khả thi của sparrow theo thời gian chạy (thang log) trên 8 instance; vạch đứng: 120 s. Nguồn: thí nghiệm sparrow_s1 của nhóm, 6 luồng, Apple M1 Pro."));
c.push(img("fig2_kas_layout_set_000278.png", 624, 182));
c.push(CAP("Hình 5. Bố cục KAS-H3e cho instance set_000278: n = 19 bộ (UB = 21), gồm chuỗi khối lặp và phần đuôi; màu theo loại mảnh."));
const ws = N.computed.waste_share_of_sheet;
c.push(P(`Phân rã vải thừa (Hình 6): khe cắt 1 mm tốn khoảng ${N.waste.gap_pct_of_piece_area}% diện tích mảnh (≈${N.waste.gap_pct_of_sheet}% diện tích tấm, ước lượng theo chu vi × 0,5 mm), đuôi vải trống ${N.waste.empty_tail_pct}%, còn khoảng trống giữa các mảnh chiếm ${N.waste.interior_gap_pct}% diện tích tấm (sparrow: ${(ws.sparrow.voids*100).toFixed(1)}%; module tiling: ${(ws["B: module tiling"].voids*100).toFixed(1)}%). Mất mát chính vì vậy là mật độ, không phải khe cắt; nâng mật độ của khối lặp là đòn bẩy chính. Lưu ý: số liệu của sparrow trong phân rã này chỉ có 15 instance.`));
c.push(img("figD_waste.png", 520, 241));
c.push(CAP("Hình 6. Phân rã diện tích tấm vải theo họ phương pháp (trung bình theo instance). Nguồn: mini_30, 120 s, Apple M1 Pro; tệp waste_decomposition.csv."));
c.push(H3("B3.4 Kết quả âm tính (bằng chứng cho các lựa chọn thiết kế)"));
c.push(table([2300, 7055], [
  ["Thử nghiệm", "Kết quả (mini_30)"],
  ["H1: nén có khởi tạo (engine tự cài)", "0.797 so với 0.794 của B, nằm trong nhiễu; tự thêm 1 bộ ở 1/30 instance. Dừng."],
  ["H2: mảnh lớn trước, mảnh nhỏ lấp hốc", "0.793 so với 0.794 của B (+1/−3/=26). Hội tụ về B. Dừng."],
  ["H3b: khởi tạo nóng cho n+1", "0/23 instance tăng. Dừng."],
  ["Khối lớn hơn (k ≤ 6) hoặc thêm thời gian", "0.836, không vượt H3a (0.838)."],
  ["GHFI: dời mảnh nhỏ vào lỗ toàn cục", "0/30 instance tăng bộ; nút thắt là mật độ của mảnh lớn."],
  ["H3d: ăn khớp ở ranh giới khối", "0/6 instance tăng; chiều rộng/bộ gần như phẳng theo k (≈380 mm) nên ranh giới phẳng hầu như không tốn gì."],
  ["LNS theo cửa sổ (mảnh cố định)", "35 s: 0/8; 300 s: 1/8; mỗi vòng ≈14.5 s, bị giới hạn tốc độ."],
], { size: 20 }));
c.push(gap(60));
c.push(P(`Các kết quả này dẫn tới kết luận rằng nút thắt là chất lượng (chiều rộng) của khối lặp, dẫn đến H3e; chúng cũng cho thấy nhóm đã loại bỏ các hướng không hiệu quả bằng thực nghiệm thay vì suy đoán.`));
c.push(H3("B3.5 Lỗi báo sai của checker demo và cách khắc phục"));
const dr = N.computed.demo_checker_rejections;
c.push(P(`Khi đối chiếu với checker demo của ban tổ chức, nhóm phát hiện hàm kiểm tra giao đoạn thẳng coi hai đoạn song song có hộp bao chồng nhau là cắt nhau, dù hai cạnh cách nhau vài mm, và báo sai lỗi khe cắt (GAP_VIOLATION). Vì một lỗi làm cả lời giải thành n = 0, đây là rủi ro lớn. Hình 7 cho thấy số nghiệm bị checker demo loại trên kết quả tốt nhất của từng họ: A ${dr["A: NFP + BLF"].before_repair}/${dr["A: NFP + BLF"].n_sets}, C ${dr["C: overlap-min"].before_repair}/${dr["C: overlap-min"].n_sets}, sparrow ${dr.sparrow.before_repair}/${dr.sparrow.n_sets}, KAS-H3a ${dr["KAS-H3a"].before_repair}/${dr["KAS-H3a"].n_sets}, H2 ${dr.H2.before_repair}/${dr.H2.n_sets}, B ${dr["B: module tiling"].before_repair}/${dr["B: module tiling"].n_sets}, trong khi validator chính xác của nhóm không loại nghiệm nào (mọi cặp bị báo đều có khoảng cách thật ≥ 1.04 mm). Cách khắc phục: xoay vi mô (Δ ≈ 1e-8 rad) quanh trọng tâm để phá song song tuyệt đối, cùng kẹp biên; sau sửa, 0 nghiệm bị loại ở mọi hàng. Nhóm sẽ hỏi ban tổ chức liệu checker chấm thật có dùng cùng hàm hay không.`));
c.push(img("figF_validity.png", 520, 228));
c.push(CAP("Hình 7. Số nghiệm bị checker demo loại trước khi sửa (và sau khi sửa) theo phương pháp. Nguồn: mini_30, 120 s, Apple M1 Pro; oracle_repair_summary.csv."));
c.push(H3("B3.6 Hạn chế của kết quả sơ bộ"));
c.push(B("Chỉ một seed; dao động giữa các lần chạy khoảng ±1 bộ mỗi instance (tương đương ±0.001–0.016 n/UB tuỳ UB) nên chênh lệch dưới ~0.005 giữa các phương pháp là nhiễu."));
c.push(B("Tập phát triển nhỏ (30 trong 1000 instance), được dùng để tinh chỉnh; số liệu có thể lạc quan hơn trên dữ liệu mới."));
c.push(B("Các lần chạy chịu tải CPU (load 4–10 trên 8 lõi) nên là cận dưới của hiệu năng; cấu hình máy chấm chưa biết."));
c.push(B(`Đánh giá chính thức dự kiến trên ${N.eval_plan}, so sánh cặp theo instance kèm khoảng tin cậy bootstrap.`));

// B4
c.push(H2("B4. Tài liệu tham khảo"));
c.push(P("*Chỉ liệt kê các tài liệu đã được trích dẫn trong thuyết minh; thông tin thư mục đã được nhóm đối chiếu qua Crossref/arXiv/trang gốc.*", { run: { size: 22 } }));
// placeholder: references appended after body is built (so `cited` is complete)
const refsAt = c.length;

// B5
const c2 = [];
c2.push(H2("B5. Kế hoạch và phương pháp nghiên cứu"));
c2.push(H3("B5.1 Mục tiêu"));
c2.push(B("Xây dựng bộ giải KAS nhận tệp JSON đầu vào theo định dạng đề thi, luôn xuất nghiệm hợp lệ trong vòng 120 giây."));
c2.push(B(`Đạt n/UB trung bình khoảng ${N.target_nub} trên dữ liệu giữ lại (cam kết tối thiểu 0.850), không có nghiệm không hợp lệ theo cả hai checker.`));
c2.push(B("Chứng minh khoa học đóng góp của từng thành phần bằng ablation, nhiều seed, trên tập đánh giá tách khỏi tập tinh chỉnh."));
c2.push(B("Xây dựng sản phẩm demo và trực quan hóa phục vụ vòng chung kết."));
c2.push(H3("B5.2 Nội dung nghiên cứu"));
const nd = [
  ["Nội dung 1: Phân tích bài toán, dữ liệu và checker",
   "Nắm rõ luật chơi, phân bố dữ liệu và cách chấm để thiết kế đúng mục tiêu, tránh các rủi ro hợp lệ.",
   "Đọc đề, thể lệ và mã checker demo; thống kê 1000 instance (số mảnh, cận UB, độ lõm, đối xứng); phân tích cận trên theo diện tích; thử nghiệm checker để phát hiện hành vi bất thường (B3.5); ghi lại các điểm mâu thuẫn của đề để hỏi ban tổ chức."],
  ["Nội dung 2: Hạ tầng hình học và validator độc lập",
   "Có validator chính xác (f64) tương đương checker chính thức để loại hoàn toàn nghiệm không hợp lệ.",
   "Cài đặt kiểm tra bản sao cứng (xoay + dời), nằm trong tấm vải, khe ≥ 1 mm theo khoảng cách đỉnh–cạnh, đủ bộ; so khớp kết quả với checker demo trên hàng trăm bố cục; bộ kiểm thử đơn vị cho các trường hợp biên."],
  ["Nội dung 3: Thuật toán KAS",
   "Hoàn thiện KAS với đủ năm thành phần (B2.2) và các tham số được chọn bằng thực nghiệm.",
   "Nén khối k = 1–2 (và 3–4) bằng sparrow/jagua-rs với nhiều seed; DP ghép khối theo chiều dài (có xoay 180° xen kẽ); nhắm bộ n+1 bằng nén nóng với chiều rộng mục tiêu; hậu xử lý an toàn; luôn giữ nghiệm hợp lệ tốt nhất và có phương án dự phòng nhanh (shelf/BL < 1 s)."],
  ["Nội dung 4: Tăng tốc (Rust, song song)",
   "Dùng trọn 120 s: chạy song song nhiều khối/seed, không mất trạng thái tìm kiếm giữa các bước.",
   "Cài lại bộ điều phối trong một tiến trình Rust (dùng sparrow/jagua-rs như thư viện); thread pool theo mức job; đo số lõi lúc chạy để tự thích nghi; kill criterion: nếu bản Rust chưa tái hiện kết quả H3e (≥ 600 bộ / mini_30, 0 nghiệm lỗi) thì dùng bộ điều phối Python làm đường chính thức và chỉ giữ các mô-đun Rust đã qua kiểm tra."],
  ["Nội dung 5: Thực nghiệm và ablation",
   "Kiểm chứng khoa học hiệu quả và độ ổn định của KAS.",
   `Chia dữ liệu: dev (tinh chỉnh) và eval (${N.eval_plan}, khóa trước khi xem kết quả); 3 seed mỗi cấu hình; ablation A0 (sparrow cùng điều kiện), A1 (bỏ DP), A2 (bỏ seed song song), A3 (tỉ lệ khám phá/nén), A4 (bỏ nhắm n+1), A5 (bỏ hậu xử lý an toàn), và độ nhạy thời gian 30/60/90/110 s; kiểm tra bằng cả validator chính xác và checker demo; so sánh cặp kèm khoảng tin cậy bootstrap.`],
  ["Nội dung 6: Sản phẩm demo và trực quan hóa",
   "Giúp ban giám khảo nắm nhanh kết quả; chuẩn bị cho phần phát triển thêm của vòng chung kết.",
   "Dashboard web hiển thị bố cục 2D, n, WA, mật độ, thời gian và lỗi; trình xem bố cục có phóng to/lọc theo bộ; dự kiến bổ sung trực quan hóa 3D (xếp lớp vải/cuộn) ở vòng chung kết tùy yêu cầu phát triển thêm sẽ được công bố."],
];
nd.forEach(([t, g, m]) => { c2.push(H3(t)); c2.push(P("**Mục tiêu:** " + g)); c2.push(P("**Phương pháp:** " + m)); });
c2.push(H3("B5.3 Tiến độ thực hiện"));
c2.push(CAP("Bảng 3. Kế hoạch thực hiện (các mốc đến 14/12 là đã thực hiện; phần còn lại là kế hoạch và có thể điều chỉnh)."));
c2.push(table([1300, 5600, 2455], [["Thời gian", "Công việc", "Nội dung liên quan"], ...N.timeline], { size: 20 }));
c2.push(gap(80));
c2.push(P("**Rủi ro chính và cách giảm thiểu:** (1) checker chấm thật có thể khác checker demo — đã có hậu xử lý an toàn và sẽ hỏi ban tổ chức; (2) cấu hình máy chấm chưa biết — tham số thời gian và số luồng thích nghi lúc chạy, có biên 10 s dưới giới hạn 120 s; (3) quá khớp dữ liệu huấn luyện — tách eval, bộ kiểm thử tổng hợp (hình tròn, 30 loại mảnh, 256 đỉnh), không mã cứng theo đặc trưng từng instance; (4) cài đặt Rust chậm tiến độ — kill criterion nêu ở Nội dung 4."));

// B6
c2.push(H2("B6. Sản phẩm của đề tài"));
c2.push(B("**Bộ giải kas:** chương trình dòng lệnh đọc JSON đầu vào và ghi JSON đầu ra theo định dạng đề thi, chạy tối đa 120 s và luôn xuất nghiệm hợp lệ (có phương án dự phòng)."));
c2.push(B("**Validator độc lập:** kiểm tra hợp lệ chính xác, đã đối chiếu với checker chính thức, dùng làm cổng chấp nhận mọi nghiệm."));
c2.push(B("**Dashboard web và trình xem bố cục:** hiển thị 2D hiện có; kế hoạch bổ sung trực quan hóa 3D cho vòng chung kết."));
c2.push(B("**Báo cáo kỹ thuật, bộ benchmark và mã nguồn:** mô tả thuật toán, kết quả ablation, hướng dẫn tái lập, khai báo thành phần mã nguồn mở (sparrow, jagua-rs)."));
c2.push(gap(300));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { after: 60 }, keepNext: true, children: runs("Ngày … tháng … năm 2026") }));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { after: 60 }, keepNext: true, children: runs("**Nhóm trưởng**", { }) }));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { after: 60 }, keepNext: true, children: runs("*(Họ tên, chữ ký)*") }));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { before: 700 }, children: runs("[[ĐIỀN: Họ và tên nhóm trưởng]]") }));

// references list
const refParas = N.references.map((r, i) => new Paragraph({
  children: [new TextRun({ text: `[${i + 1}] `, font: FONT, size: 21 }), ...runs(r.text, { run: { size: 21 } }).map(x => x)],
  indent: { left: 500, hanging: 500 }, spacing: { after: 70, line: 252 }, alignment: AlignmentType.LEFT }));
// make ref runs 10.5pt
const refsFixed = N.references.map((r, i) => new Paragraph({
  children: [new TextRun({ text: `[${i + 1}] ${r.text}`, font: FONT, size: 21 })],
  indent: { left: 500, hanging: 500 }, spacing: { after: 70, line: 252 }, alignment: AlignmentType.LEFT }));
const uncited = N.references.filter(r => !cited.has(r.key)).map(r => r.key);
if (uncited.length) console.warn("WARNING uncited references:", uncited.join(", "));

const children = [...c.slice(0, refsAt), ...refsFixed, ...c2];

// ---------- document ----------
const doc = new Document({
  creator: "Nhóm IT Hackathon 2026", title: "Thuyết minh đề tài — IT Hackathon 2026 (bản nháp v1)",
  styles: {
    default: { document: { run: { font: FONT, size: BODY } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 30, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 300, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 27, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 260, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, italics: true }, paragraph: { spacing: { before: 180, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [{ reference: "bul", levels: [
    { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } },
    { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1080, hanging: 270 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1304, bottom: 1304, left: 1417, right: 1134, header: 600, footer: 600 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "808080", space: 2 } },
      children: [new TextRun({ text: N.draft_label, font: FONT, size: 18, color: "C00000", bold: true })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
      new TextRun({ text: N.draft_label + "  |  Trang ", font: FONT, size: 18 }),
      new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 }),
      new TextRun({ text: " / ", font: FONT, size: 18 }),
      new TextRun({ children: [PageNumber.TOTAL_PAGES], font: FONT, size: 18 })] })] }) },
    children,
  }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(OUT, b); console.log("wrote", OUT); });
