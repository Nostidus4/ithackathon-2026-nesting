// Build proposal v2 .docx from numbers_v2.json + computed_v2.json. Run from repo root (after make_figs_v2.py, make_diagrams.py):
//   node docs/proposal/build_proposal_v2.js
const fs = require("fs");
const path = require("path");
const D = require("docx");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, HeadingLevel, WidthType, ShadingType, BorderStyle, LevelFormat, PageNumber, PageBreak } = D;

const HERE = __dirname;
const N = JSON.parse(fs.readFileSync(path.join(HERE, "numbers_v2.json"), "utf8"));
const C2 = JSON.parse(fs.readFileSync(path.join(HERE, "computed_v2.json"), "utf8"));
const OUT = path.join(HERE, "ThuyetMinh_ITHackathon2026_draft_v2.docx");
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
const FIG_ORDER = ["compose", "chain", "method", "paired", "pipeline", "timeline", "waterfall", "ceiling", "circles", "validity", "dashboard"];
const TAB_ORDER = ["lit", "base", "gain", "m9", "elast", "neg", "final", "plan", "prod"];
const figNo = k => { const i = FIG_ORDER.indexOf(k); if (i < 0) throw new Error("fig " + k); return i + 1; };
const tabNo = k => { const i = TAB_ORDER.indexOf(k); if (i < 0) throw new Error("tab " + k); return i + 1; };
function runs(text, base = {}) {
  text = text.replace(/\{fig:([^}]+)\}/g, (_, k) => "Hình " + figNo(k)).replace(/\{tab:([^}]+)\}/g, (_, k) => "Bảng " + tabNo(k));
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
          alignment: (opt.center || []).includes(ci) ? AlignmentType.CENTER : AlignmentType.LEFT, spacing: { after: 0 }, keepNext: rows.length <= 12 && ri < rows.length - 1 })],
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

// ---------- figures / tables with automatic numbering ----------
const FD = path.join(HERE, "fig_v2");
function pngSize(f) { const b = fs.readFileSync(path.join(FD, f)); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
let figCount = 0, tabCount = 0;
function FIG(key, file, wpx, caption) {
  figCount++; if (figNo(key) !== figCount) throw new Error(`figure order: ${key} is #${figNo(key)} in FIG_ORDER but #${figCount} in text`);
  const [w, h] = pngSize(file);
  return [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 40 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(FD, file)), transformation: { width: wpx, height: Math.round(wpx * h / w) },
      altText: { title: file, description: caption.slice(0, 80), name: file } })] }),
    CAP(`Hình ${figCount}. ${caption}`)];
}
function TAB(key, caption) { tabCount++; if (tabNo(key) !== tabCount) throw new Error(`table order: ${key}`); return CAP(`Bảng ${tabCount}. ${caption}`); }
const f3 = x => x.toFixed(3), f4 = x => x.toFixed(4);
const NR = N.results_table;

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
c.push(P("*Ghi chú: các ô đánh dấu vàng là thông tin cá nhân hoặc số liệu chưa có, cần điền trước khi nộp.*", { before: 80, run: { size: 21 } }));

// B1
c.push(H1("B. MÔ TẢ ĐỀ TÀI"));
c.push(table([9355], [[`**Tóm tắt.** *Bài toán:* xếp n bộ mảnh rập (đa giác lõm hoặc hình tròn, xoay tự do, khe ≥ 1 mm) lên tấm vải 6000 × 1500 mm trong 120 s sao cho n lớn nhất. *Ý tưởng KAS:* bố cục của n bộ giống nhau là chuỗi khối nhỏ (1–4 bộ), được nén chặt bằng sparrow rồi ghép tối ưu bằng quy hoạch động theo chiều dài; bộ giải kas viết bằng Rust. *Kết quả đã kiểm chứng (mini_30, 30 instance):* n/UB trung bình của sparrow là 0.803 (chạy 2 luồng, chưa cùng ngân sách với kas) và của kas là 0.850–0.853; 0 nghiệm không hợp lệ trên 3 bộ kiểm tra; thời gian chạy tối đa 97.5 s trong ngân sách 100 s; hỗ trợ mảnh tròn (20/20 instance tổng hợp hợp lệ). *Trạng thái:* số liệu sơ bộ; xác nhận trên 200 instance (dev-200, eval-200) và so sánh cùng ngân sách với sparrow đang chờ (B3.11).`]], { header: false, size: 21 }));
c.push(gap(80));
c.push(H2("B1. Tổng quan tình hình nghiên cứu trong và ngoài nước"));
c.push(H3("B1.1 Bài toán và phân loại"));
c.push(P(`Bài toán của đề thi là lập sơ đồ cắt vải (*marker making*): xếp nhiều bản sao của một "bộ" mảnh rập (đa giác có thể lõm, hoặc hình tròn), cho phép xoay tự do và không lật, lên tấm vải 6000 × 1500 mm, với khe cắt tối thiểu 1 mm giữa hai mảnh, sao cho số bộ hoàn chỉnh n lớn nhất. Trong hệ phân loại của Wäscher và cộng sự {cite:wascher2007}, đây là bài toán cắt–xếp hình hai chiều với mảnh bất quy tắc (*2D irregular nesting*, thuộc nhóm *irregular knapsack / cutting stock* với một loại bộ lặp lại n lần). Các tổng quan về hình học nesting {cite:bennell2008} và về mô hình toán {cite:leao2020} cho thấy bài toán thuộc lớp NP-khó; các mô hình quy hoạch nguyên chỉ giải được cho số mảnh nhỏ, nên thực tế phải dùng heuristic.`));
c.push(H3("B1.2 Phương pháp xây dựng và metaheuristic"));
c.push(P(`Nhánh kinh điển dựa trên đa giác không vừa (*No-Fit Polygon*, NFP) và chiến lược xếp dần như Bottom-Left-Fill (BLF) {cite:burke2006,burke2007}; thuật toán xây dựng TOPOS {cite:oliveira2000topos} là nguồn gốc của các bộ dữ liệu may mặc TROUSERS, SHIRTS, SWIM. Các phương pháp này đặt mỗi mảnh một lần theo thứ tự đã chọn, nên chất lượng phụ thuộc mạnh vào thứ tự và được bọc bởi metaheuristic (mô phỏng luyện kim lai quy hoạch tuyến tính {cite:gomes2006}, v.v.). Trong thực nghiệm của nhóm (mục B3), các cách tiếp cận xây dựng thuần túy tự cài dừng ở n/UB = 0.755–0.794 (UB là cận trên theo diện tích, xem B3.1).`));
c.push(H3("B1.3 Dòng tối thiểu hóa chồng lấn và hiện trạng (state of the art)"));
c.push(P(`Hướng hiệu quả nhất hiện nay cho strip packing là cho phép chồng lấn tạm thời rồi tối thiểu hóa: Egeblad và cộng sự {cite:egeblad2007} đề xuất tìm kiếm lân cận nhanh theo hướng này; Imamichi và cộng sự {cite:imamichi2009} dùng quy hoạch phi tuyến trong iterated local search; Umetani và cộng sự {cite:umetani2009} dùng guided local search (GLS) cho cực tiểu chồng lấn; các biến thể và mở rộng gồm {cite:leung2012,elkeran2013,wang2017,sato2019}. Gần đây, Gardeyn và cộng sự công bố *sparrow* {cite:gardeyn2025sparrow}, kết hợp GLS với bộ phát hiện va chạm *jagua-rs* {cite:gardeyn2026jagua} (mã nguồn mở: sparrow theo giấy phép MIT, jagua-rs theo MPL-2.0), hỗ trợ xoay liên tục và khoảng cách tối thiểu giữa mảnh, và cải thiện kỷ lục trên các bộ dữ liệu chuẩn.`));
c.push(P(`{tab:lit} tóm tắt mật độ sử dụng vải trung bình trên ba bộ dữ liệu may mặc của ESICUP {cite:esicupdatasets} theo bảng kết quả của Gardeyn và cộng sự {cite:gardeyn2025sparrow} (giới hạn 20 phút, 3 luồng; các số của phương pháp khác được trích lại từ bài này).`, { keepNext: true }));
c.push(TAB("lit", "Mật độ sử dụng vải trung bình E(ρ) (%) trên các bộ dữ liệu may mặc chuẩn (nguồn: Gardeyn và cộng sự, 2025, Table 2). Không có khe cắt, xoay 0°/180°."));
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
c.push(P(`**Quan sát cốt lõi.** Bố cục tối ưu của n bộ giống hệt nhau xấp xỉ là chuỗi các khối nhỏ (1–4 bộ) được nén rất chặt rồi ghép nối tiếp theo chiều dài tấm vải ({fig:compose}). Phép ghép gần như không gây thêm hao hụt: trên 30 nghiệm của kas, mật độ trung bình theo chiều rộng của các khối đứng riêng là 0.8285 còn mật độ của bố cục đã ghép là 0.8288 (research/10, §2). Do đó nên dồn công sức tính toán vào chất lượng của vài khối lặp lại và ghép chúng tối ưu, thay vì tối ưu trực tiếp khoảng 480 mảnh. KAS gồm sáu thành phần:`));
c.push(B("**(i) Phân rã theo bộ.** Bài toán được tách thành các khối gồm k bộ (k = 1…4, tức 9–160 mảnh), mỗi khối được nén bằng thuật toán tối thiểu hóa chồng lấn (sparrow/jagua-rs) trong vùng quy mô mà thuật toán này được thiết kế."));
c.push(B("**(ii) Ghép khối bằng quy hoạch động.** Các khối (cả hướng 0° và quay 180°) được trượt cứng sát nhau tới khe 1 mm; việc chọn chuỗi khối là bài toán ba lô một chiều theo chiều dài, giải chính xác bằng quy hoạch động (DP) để tối đa số bộ trong 6000 mm, đồng thời giảm phần mất do làm tròn ở đuôi tấm."));
c.push(B("**(iii) Dồn tính toán vào khối lặp, song song thật.** Trong pha A (80% thời gian), 4 job chạy đồng thời (khối k = 2, 1, 3, 4; mỗi job 2 luồng), mỗi job chia 50/50 giữa khám phá và nén; mọi lợi ích về chiều rộng của khối được nhân lên n/k lần."));
c.push(B("**(iv) Nhắm vào bộ thứ n+1 (pha B).** Khi phần dư cuối tấm gần đủ cho thêm một bộ (thiếu e ≤ 0.5% chiều dài), thời gian còn lại được dùng để nén nóng khối dùng nhiều nhất tới chiều rộng mục tiêu."));
c.push(B("**(v) Hậu xử lý an toàn theo checker.** Kẹp biên, xoay vi mô để phá song song tuyệt đối và kiểm tra bằng validator chính xác trước khi ghi nghiệm (xem B3.10)."));
c.push(B("**(vi) Một tiến trình Rust, anytime.** Điều phối, DP, validator và ghi file nằm trong một binary tự chứa (kas); nghiệm dự phòng hợp lệ có ngay sau < 1 s và nghiệm tốt nhất luôn được ghi nguyên tử, nên bị ngắt bất kỳ lúc nào vẫn có kết quả hợp lệ (B3.4)."));
c.push(...FIG("compose", "diag_b_compose.png", 624, "Nguyên lý khối–ghép của KAS trên instance set_000278 (bố cục thật do kas sinh ra, mỗi màu là một loại mảnh): nén một khối k bộ, ghép khối bằng DP theo chiều dài 6000 mm, đuôi quyết định số bộ n. Nguồn: results/bench/kas_m9/mini_new_s1/set_000278.json và .log."));
c.push(H3("B2.3 Phần kế thừa và phần đóng góp của nhóm"));
c.push(table([3200, 6155], [
  ["Kế thừa (mã nguồn mở, không phải đóng góp của nhóm)", "Đóng góp của nhóm"],
  ["Thuật toán nén bằng tối thiểu hóa chồng lấn và GLS của sparrow {cite:gardeyn2025sparrow} (giấy phép MIT), dùng như thư viện", "Ý tưởng phân rã theo bộ và quy hoạch động ghép khối theo chiều dài (kas-compose, tự cài)"],
  ["Bộ phát hiện va chạm jagua-rs {cite:gardeyn2026jagua} (giấy phép MPL-2.0)", "Lịch chạy song song, dồn tính toán vào khối lặp, pha B nhắm bộ n+1, xử lý hình tròn bằng đa giác ngoại tiếp"],
  ["Ý tưởng chung về GLS cho cực tiểu chồng lấn {cite:umetani2009,egeblad2007}", "Hậu xử lý an toàn theo checker; validator độc lập; phát hiện và khắc phục lỗi báo sai của checker demo"],
  ["(không kế thừa — phần của nhóm)", "Hạ tầng đánh giá: baseline A/B/C tự cài, thí nghiệm âm tính, bộ dữ liệu tổng hợp (hình tròn, 30 loại, 256 đỉnh), giải phẫu nguồn mất mát"],
], { size: 20 }));
c.push(gap(80));
c.push(P(`Các thành phần mã nguồn mở bên ngoài được khai báo công khai cùng phiên bản trong báo cáo kỹ thuật (xem B5.4 về Điều 9.1 của thể lệ).`));
c.push(H3("B2.4 Tính mới"));
c.push(B("Khai thác tường minh cấu trúc lặp của bộ sản phẩm trong thuật toán tối thiểu hóa chồng lấn, lấp khoảng trống mà chính các tác giả sparrow đã nêu {cite:gardeyn2025sparrow}."));
c.push(B("Kết hợp tối ưu cục bộ cho khối (cỡ phù hợp) với quy hoạch động toàn cục theo chiều dài thay cho tối ưu trực tiếp toàn bộ ~480 mảnh."));
c.push(B("Phân bổ ngân sách thời gian cố định theo giá trị biên của từng thành phần, được kiểm chứng bằng thực nghiệm (kể cả thực nghiệm âm tính, B3.9) thay vì giả định; giải phẫu định lượng nơi vải bị mất (B3.6)."));
c.push(B("Quy trình kiểm tra hai lớp (validator chính xác và checker demo) cùng cách khắc phục lỗi báo sai của checker demo."));
c.push(H3("B2.5 Lợi ích dự kiến"));
c.push(B("**Đối với ngành:** giảm lượng vải thừa nhờ sơ đồ chặt hơn trong thời gian tính toán ngắn; phương pháp áp dụng được cho mọi đơn hàng cùng một bộ rập lặp lại nhiều lần."));
c.push(B("**Đối với tổ chức chủ trì (Khoa CNTT, Trường ĐH Quốc tế):** một bộ mã nguồn, dữ liệu thực nghiệm và báo cáo tái lập được về tối ưu hóa tổ hợp và hình học tính toán, dùng cho đào tạo và nghiên cứu."));
c.push(B("**Đối với xã hội:** góp phần giảm lãng phí nguyên liệu và phát thải trong sản xuất may mặc."));

// B3
c.push(H2("B3. Kết quả nghiên cứu sơ khởi"));
c.push(P(`Các số liệu dưới đây là **sơ bộ**. Chỉ số chính là n/UB, trong đó UB = ⌊L·W / A_bộ⌋ là cận trên theo diện tích; n/UB trung bình trên 30 instance của tập phát triển *mini_30*. Máy chạy: ${N.dev_set}. Nguồn của từng con số nằm trong thư mục results/bench/ của kho mã (được nêu ở chú thích hình/bảng); số nào chưa có được đánh dấu vàng.`));
c.push(H3("B3.1 Dữ liệu và giao thức đánh giá"));
c.push(P(`Tập huấn luyện công khai có ${N.dataset.train_instances} instance, tấm vải ${N.dataset.fabric}; mỗi instance có ${N.dataset.types_per_set} loại mảnh, ${N.dataset.pieces_per_set} mảnh mỗi bộ, đa giác 4–96 đỉnh. Cận UB có trung vị ${N.dataset.UB_median} (khoảng ${N.dataset.UB_range}); bố cục tại UB gồm ${N.dataset.layout_pieces} mảnh. Bộ kiểm thử ẩn có thể có hình tròn (khai báo bằng bán kính nguyên), tới 30 loại mảnh và 256 đỉnh; nhóm đã dựng các bộ dữ liệu tổng hợp tương ứng để kiểm tra độ bền (B3.8).`));
c.push(P(`Giao thức: *mini_30* dùng để loại nhanh ý tưởng và tinh chỉnh; *dev-200* (toàn bộ tập dev 200 instance, chia phân tầng với seed 42; mini_30 là tập con của dev nên hai tập không độc lập) dùng để tinh chỉnh ngưỡng và xác nhận; *eval-200* (${N.eval_plan}) được khóa trước khi xem kết quả và chỉ dùng cho xác nhận cuối. Do mỗi lần chạy mini_30 mất khoảng 55 phút và chênh lệch ±1 bộ trên một instance (tương đương ±0.001–0.016 n/UB tùy UB) là nhiễu, kết luận quan trọng đều cần dev-200 và nhiều seed (B3.11).`));

c.push(H3("B3.2 Chuỗi lập luận nghiên cứu"));
c.push(P(`Thay vì thử thuật toán ngẫu nhiên, nhóm đi theo chuỗi giả thuyết → thí nghiệm → kết quả → quyết định ({fig:chain}); mỗi hộp âm tính (đỏ) là một hướng đã được loại bỏ bằng số đo, và các nhánh này được liệt kê ở B3.9. Những con số trong hình lấy từ các mục tương ứng của B3 và từ research/07_why_coverage_and_final_method.md.`));
c.push(...FIG("chain", "diag_e_chain.png", 624, "Chuỗi lập luận nghiên cứu (L0–L7): giả thuyết, thí nghiệm và kết quả, quyết định; hộp xanh lá là kết quả dương, hộp đỏ là kết quả âm đã loại bỏ. Nguồn: research/07_why_coverage_and_final_method.md, research/exp_S_race.md và các mục B3."));

c.push(H3("B3.3 So sánh các phương pháp"));
c.push(P(`{tab:base} và {fig:method} so sánh các phương pháp trên mini_30. Lưu ý về tính công bằng: các baseline tự cài và sparrow được chạy với giới hạn 120 s; sparrow nguyên bản chạy 2 luồng, 1 seed, trong lúc máy tải biến động (load trung vị 12 trên 8 lõi, research/exp_D_sparrow_reference.md) nên 0.803 là cận dưới của sparrow; các lượt kas dùng 8 luồng với --time 100. Vì vậy phép so sánh kas với sparrow **chưa cùng ngân sách tính toán**; thí nghiệm A0 (sparrow cùng máy, cùng số luồng và thời gian) là hạng mục đang chờ (mục B3.11).`, { keepNext: true }));
c.push(TAB("base", "n/UB trung bình trên mini_30 (một seed, trừ dòng M9 là trung bình 2 lượt). UB tính theo diện tích."));
c.push(table([3000, 1000, 5355], [["Phương pháp", "n/UB", "Ghi chú"], ...NR.map(x => [x.name, f3(x.nub), x.note])], { center: [1], size: 20 }));
c.push(gap(60));
c.push(...FIG("method", "figA_method_bar.png", 560, "n/UB trung bình của các phương pháp trên mini_30 (xám: tự cài; cam: sparrow; xanh dương: KAS bản Python; xanh lá: kas Rust). Nguồn: results/bench/*.csv, kas_gate2/acc2, kas_m9."));
c.push(P(`Bốn họ phương pháp xây dựng/tối thiểu hóa tự cài đều dừng ở 0.75–0.80: chúng cùng một chế độ thất bại (mỗi mảnh được đặt một lần theo luật tham lam và không được dời lại). Sparrow nguyên bản đạt 0.803; KAS tăng lên 0.838 (H3a, khối + DP), 0.847 (H3e, dồn tính toán vào khối) và, sau khi cài lại bằng Rust, 0.8502 (ACC-2) và 0.8521 (M9, trung bình 2 lượt).`));
c.push(P(`So sánh cặp theo instance ({fig:paired}): kas M9 hơn sparrow ở ${C2.m9_k0_vs_sparrow.win}/30 instance, hòa ${C2.m9_k0_vs_sparrow.tie}, kém ${C2.m9_k0_vs_sparrow.loss} ở lượt 0 (lượt 1: ${C2.m9_k1_vs_sparrow.win}/${C2.m9_k1_vs_sparrow.tie}/${C2.m9_k1_vs_sparrow.loss}); trung bình +${C2.m9_mean_vs_sparrow_gain.toFixed(1)} bộ mỗi instance. Do chưa cùng ngân sách (xem trên), các con số này chỉ cho biết khoảng cách tới sparrow trong điều kiện của nhóm, chưa phải ước lượng hiệu ứng thuần của phương pháp.`));
c.push(...FIG("paired", "figB_paired.png", 480, "n/UB từng instance: sparrow (cam, viền đen), kas M9 lượt 0 (xanh lá đặc) và lượt 1 (xanh lá rỗng), sắp theo UB; chấm cam đè lên chấm xanh nghĩa là hòa. Nguồn: results/bench/sparrow_ref, kas_m9."));
const gb = C2.gain_by_ub;
c.push(P(`Lợi ích tăng theo quy mô instance ({tab:gain}): khối 1–4 bộ nằm đúng vùng quy mô mà sparrow được thiết kế, còn bài toán nguyên bản (~480 mảnh) thì không.`, { keepNext: true }));
c.push(TAB("gain", "Số bộ kas M9 (trung bình 2 lượt) hơn sparrow theo quy mô instance (mini_30)."));
c.push(table([2200, 1500, 1900, 1900, 1855], [["Quy mô (UB)", "Số instance", "Hơn sparrow (bộ/instance)", "n/UB kas M9", "n/UB sparrow"],
  ...gb.map(b => [b.bucket, String(b.count), "+" + b.mean_gain_sets.toFixed(2), f3(b.nub_kas), f3(b.nub_sp)])], { center: [1, 2, 3, 4], size: 20 }));
c.push(gap(80));

c.push(H3("B3.4 Bộ giải kas (Rust)"));
c.push(P(`kas là một binary Rust gồm bốn crate: kas-core (đọc/ghi JSON, hình học, validator chính xác, lớp an toàn), kas-blocks (chạy sparrow/jagua-rs như thư viện trong cùng tiến trình), kas-compose (DP và ghép khối) và kas (lịch chạy, đồng hồ, xử lý tín hiệu). Luồng xử lý được mô tả ở {fig:pipeline} và lịch thời gian ở {fig:timeline}.`));
c.push(...FIG("pipeline", "diag_a_pipeline.png", 624, "Sơ đồ xử lý của kas: tiền xử lý (hình tròn → đa giác ngoại tiếp), nghiệm dự phòng tức thì, pha A (4 job khối song song), thư viện khối, DP ghép, pha B (nhắm bộ n+1), hậu xử lý an toàn, validator chính xác và ghi file. Nguồn: kas/crates/*, research/exp_kas_m9.md."));
c.push(B(`**Hình tròn.** Mảnh tròn được thay bằng đa giác đều ngoại tiếp m = 48 cạnh (đỉnh ở bán kính r/cos(π/m); diện tích m·r²·tan(π/m) lớn hơn hình tròn khoảng 0.14% với m = 48), đặt tâm tại trọng tâm để xoay quanh tâm đúng nghĩa; m tăng theo bước 8 khi đường kính vượt bề rộng tấm. Vì hình tròn thật nằm trong đa giác, khe ≥ 1.003 mm giữa các đa giác kéo theo khe thật ≥ 1.003 mm; đầu ra và validator dùng hình tròn chính xác.`));
c.push(B(`**Song song.** 8 luồng chia thành 4 job × 2 luồng. Thí nghiệm E1 (6 instance, 3 lần lặp) cho thấy 8 job × 1 luồng cho khối rộng hơn 4 × 2 trung bình 0.69% (khoảng tin cậy bootstrap 95%: +0.38% đến +1.01%), còn 4 × 2 và 2 × 4 không phân biệt được (research/exp_E1_parallelism.md); vì vậy chọn 4 × 2. Số job thích ứng khi máy có ít luồng hơn.`));
c.push(B(`**Độ bền.** Dự phòng ghi ngay; nghiệm mới chỉ thay khi qua validator và có n lớn hơn; deadline cứng với dự trữ 3 s và watchdog; SIGTERM dừng mềm và ghép lần cuối; job panic được chạy lại với seed khác. Bộ kiểm thử tự động (deadline cứng, ngắt giữa chừng, tiêm panic, số luồng 1–5, đầu vào suy biến) đều đạt (research/exp_kas_gate2.md, exp_kas_m9.md).`));
c.push(...FIG("timeline", "diag_c_timeline.png", 590, "Lịch chạy mặc định (--time 100, 8 luồng) và hành vi anytime thật của kas trên ba instance: n/UB của nghiệm đang giữ tăng nhanh trong vài giây đầu. Nguồn: results/bench/kas_m9/mini_new_s1/set_000693.log, set_000037.log, set_000278.log."));
c.push(P(`Hình trên cho thấy hai điểm: nghiệm hợp lệ tốt dần ngay từ giây đầu (nhờ ghép các khối tạm thời), và phần lớn lợi ích đến sớm; pha B chỉ commit thêm 1 bộ trong một trong 60 lượt chạy (xem dưới).`));
c.push(H3("B3.5 Kết quả của kas trên mini_30 và cải tiến M9"));
c.push(P(`Cấu hình ACC-2 (k = 1, 2 với hai seed, không pha B) đạt ${C2.kas.acc2_sum} bộ (n/UB ${f4(C2.nub["kas Rust ACC-2 (1 lượt)"])}), 0 nghiệm không hợp lệ theo cả ba bộ kiểm tra (validator Rust, validator Python và checker demo), wall tối đa 80.4 s (research/exp_kas_gate2.md). Bản M9 thêm khối k = 3, 4 *thay cho* hai job seed thứ hai (cùng ngân sách tính toán), pha B và hỗ trợ hình tròn; {tab:m9} so sánh M9 với cấu hình cơ sở (cùng binary, --no-k34 --no-tail) theo cặp.`, { keepNext: true }));
c.push(TAB("m9", "Kết quả kas trên mini_30, --time 100, mỗi instance một lần; 3 bộ kiểm tra (Rust exact, Python exact, checker demo) đều báo 0 nghiệm lỗi ở mọi dòng. Nguồn: results/bench/kas_gate2, kas_m9 (compare_all.txt)."));
c.push(table([3200, 1000, 1200, 1500, 2455], [["Cấu hình", "Σn", "n/UB", "wall tối đa (s)", "Ghi chú"],
  ["H3e (Python)", "600", "0.8471", "—", "bộ điều phối Python"],
  ["ACC-2 (Rust)", String(C2.kas.acc2_sum), f4(C2.nub["kas Rust ACC-2 (1 lượt)"]), "80.4", "build trước M9"],
  ["Cơ sở M9, lượt 0", String(C2.kas.base_s0_sum), f4(C2.kas.base_s0_nub), "80.4", "--no-k34 --no-tail"],
  ["Cơ sở M9, lượt 1", String(C2.kas.base_s1_sum), f4(C2.kas.base_s1_nub), "80.7", "--no-k34 --no-tail"],
  ["**M9 mặc định, lượt 0**", "**" + C2.kas.m9_s0_sum + "**", "**" + f4(C2.kas.m9_s0_nub) + "**", "97.3", "so với cơ sở: +3 bộ (+4/−1 instance)"],
  ["**M9 mặc định, lượt 1**", "**" + C2.kas.m9_s1_sum + "**", "**" + f4(C2.kas.m9_s1_nub) + "**", "97.3", "so với cơ sở: +2 bộ (+3/−1 instance)"],
], { center: [1, 2, 3], size: 20 }));
c.push(gap(60));
c.push(P(`Trung bình hai lượt, M9 hơn cơ sở +2.5 bộ (+0.0035 n/UB) nhưng **nằm trong nhiễu**: riêng hai lượt cơ sở đã chênh nhau 3 bộ (599 và 602) và kết quả offline dự báo +4 bộ không tái hiện đầy đủ (hiện tượng "winner's curse": thư viện được chọn sau khi xem bảng). Phần ổn định chỉ khoảng 2 instance (693 và 903 tăng ở cả hai lượt). Pha B chỉ khả thi ở 2/60 lượt (phần thiếu e ≤ 0.5% chiều dài) và commit thêm 1 bộ ở đúng 1 lượt (set_000693, 92.2 s). Do đó nhóm **không** khẳng định M9 tốt hơn cơ sở cho tới khi có kết quả dev-200 (B3.11). Mô tả đầy đủ trong research/exp_kas_m9.md.`));

c.push(H3("B3.6 Giải phẫu nguồn mất mát"));
c.push(P(`Để biết nên cải tiến ở đâu, nhóm phân rã 30 nghiệm ACC-2 bằng raster 2 mm (research/10_loss_anatomy_and_next_ideas.md). Mật độ trung bình ρ = n·A_bộ/(x_max·1500) là 0.829; {fig:waterfall} cho thấy 17.6 điểm n/UB mất do mật độ gồm: khoảng trống trong khối 12.0, vùng ranh giới giữa các khối 2.6, mép trên/dưới 1.5, khe cắt 1.35 (và mép trái 0.14); ngoài ra, phần lẻ của UB làm cận trên rộng hơn thực tế 3.4 điểm (tính chất của cận, không phải hao hụt của bố cục) và đuôi trống tốn 0.8 điểm.`));
c.push(...FIG("waterfall", "diag_d_waterfall.png", 590, "Giải phẫu n/UB của kas (30 nghiệm ACC-2): từ cận trên diện tích (100) đến 85.02; các số là điểm n/UB. Nguồn: research/10_loss_anatomy_and_next_ideas.md §2."));
c.push(B("Phép ghép khối là gần như không mất mát (0.8285 so với 0.8288); vùng ranh giới tốn thêm 1.6 điểm mật độ so với phần trong khối (≈ 8.3 mm chiều dài mỗi ranh giới), đây là hiệu ứng thành khối mà mọi khối đều chịu."));
c.push(B("Nhóm ước lượng phần gần như không thể tránh (khe cắt, mép, khe hẹp dưới 8 mm) khoảng 4.7 điểm (đây là **ước lượng**, chưa kiểm chứng); phần có thể cải thiện khoảng 12–13 điểm, hầu như nằm bên trong khối, tức là bài toán \"nén khối tốt hơn\"."));
c.push(P(`Độ nhạy: nếu mọi khối hẹp đi δ%, DP cho kết quả như {tab:elast} (tính offline trên thư viện khối H3e đã lưu, không phải lần chạy mới; results/bench/loss_anatomy/elasticity.txt). Mỗi 1% chiều rộng khối hẹp đi tương ứng ≈ +1 điểm n/UB (δ = 1% cho +0.99 điểm): muốn đạt 0.86 cần khối hẹp hơn khoảng 1%, và nhóm chưa có đòn bẩy cấu trúc rẻ nào đã được chứng minh cho việc này (B3.9).`, { keepNext: true }));
c.push(TAB("elast", "Độ nhạy của n/UB theo độ hẹp của khối (DP offline trên thư viện H3e, mini_30)."));
c.push(table([2600, 2000, 2000, 2755], [["Khối hẹp đi δ", "Σn (cơ sở 602)", "n/UB", "Tăng so với cơ sở (điểm)"],
  ["0%", "602", "0.8496", "+0.00"], ["0.5%", "606", "0.8545", "+0.49"], ["1.0%", "608", "0.8594", "+0.99"], ["2.0%", "614", "0.8665", "+1.69"], ["4.0%", "627", "0.8847", "+3.51"]], { center: [0, 1, 2, 3], size: 20 }));
c.push(gap(80));

c.push(H3("B3.7 Trần của sparrow khi tăng tính toán"));
c.push(P(`Khi chạy sparrow lâu hơn trên 8 instance (6 luồng), mật độ tăng khoảng 1.1 điểm mỗi lần nhân đôi thời gian: ${(N.sparrow_ceiling.density_30s * 100).toFixed(1)}% ở 30 s, ${(N.sparrow_ceiling.density_120s * 100).toFixed(1)}% ở 120 s và ${(N.sparrow_ceiling.density_1200s * 100).toFixed(1)}% ở 1200 s ({fig:ceiling}). Không lần chạy nào đạt ⌈0.9·UB⌉, nên nhóm đặt mục tiêu thực tế thấp hơn 0.90 (B5.1). Để so sánh thô: kas (ACC-2) đạt mật độ trung bình 0.829 trên mini_30 trong 100 s, cao hơn mật độ 0.813 của sparrow tại 120 s trên tập con 8 instance này; hai phép đo dùng tập instance và số luồng khác nhau nên chỉ mang tính chỉ báo.`));
c.push(...FIG("ceiling", "figE_ceiling.png", 560, "Mật độ tốt nhất khả thi của sparrow theo thời gian chạy (thang log) trên 8 instance; vạch đứng: 120 s. Nguồn: results/bench/sparrow_s1 (ceil.jsonl và log từng lượt), 6 luồng, Apple M1 Pro."));

c.push(H3("B3.8 Mảnh hình tròn và kiểm tra độ bền"));
c.push(P(`Bộ dữ liệu huấn luyện không có hình tròn nhưng đề thi cho phép. Nhóm dựng 20 instance tổng hợp (data/synthetic_circles; tỉ lệ diện tích tròn 0–100%, bán kính 20–740) và chạy kas với --time 100, chỉ để đo, không để tinh chỉnh ({fig:circles}). Kết quả: ${C2.circles.valid_exact}/${C2.circles.n_inst} nghiệm hợp lệ theo cả validator Python và checker demo, wall tối đa ${C2.circles.max_wall} s; n/UB trung bình ${C2.circles.mean_nub_circle_sets.toFixed(3)} trên 18 instance có hình tròn và ${C2.circles.mean_nub_ctrl.toFixed(3)} trên 2 instance đối chứng không có hình tròn; kas hơn shelf ở ${C2.circles.beats_shelf}/${C2.circles.n_inst} instance và hơn tham chiếu xếp lục giác tự dựng ở ${C2.circles.beats_hex}/${C2.circles.n_hex} instance chỉ có hình tròn (tham chiếu này là cận dưới yếu, 0.60–0.76 UB, không phải tối ưu). Bộ UB theo diện tích là cận lỏng với hình tròn nên n/UB ở đây không so được trực tiếp với mini_30.`));
c.push(...FIG("circles", "figG_circles.png", 600, "Kết quả trên 20 instance hình tròn tổng hợp: (a) n/UB theo tỉ lệ diện tích tròn và cỡ bán kính, vạch đỏ là nghiệm shelf dự phòng; (b) số bộ của shelf, tham chiếu lục giác và kas trên 6 instance chỉ có hình tròn. Nguồn: results/bench/circles/m9_t100.jsonl, bounds.jsonl."));
c.push(P(`Ngoài ra, trên bộ robustness data/synthetic_q0 (${C2.q0.n_inst} instance: hình tròn, 30 loại mảnh, 256 đỉnh, tọa độ lệch 1e5, cạnh gần suy biến…), kas cho ${C2.q0.valid}/${C2.q0.n_inst} nghiệm hợp lệ trên cả ba bộ kiểm tra, wall tối đa ${C2.q0.max_wall} s, không panic. Ở ${C2.q0.n_inst - C2.q0.beats_shelf} instance kas chỉ bằng shelf (ví dụ q0_15: một loại mảnh × 40, shelf vốn đã tốt). Hạn chế: m = 48 chưa tinh chỉnh; mỗi instance tròn chỉ chạy một lượt.`));

c.push(H3("B3.9 Kết quả âm tính (bằng chứng cho các lựa chọn thiết kế)"));
c.push(TAB("neg", "Các hướng đã thử và loại bỏ (mini_30 trừ khi ghi khác). Dòng đánh dấu \"ước lượng\" chưa có thực nghiệm đầy đủ."));
c.push(table([2500, 6855], [
  ["Thử nghiệm", "Kết quả"],
  ["H1: nén có khởi tạo (engine tự cài)", "0.797 so với 0.794 của B, nằm trong nhiễu; thêm 1 bộ ở 1/30 instance. Dừng."],
  ["H2: mảnh lớn trước, mảnh nhỏ lấp hốc", "0.793 so với 0.794 của B (+1/−3/=26). Hội tụ về B. Dừng."],
  ["H3b: khởi tạo nóng cho n+1", "0/23 instance tăng. Dừng."],
  ["Khối lớn hơn (k ≤ 6) hoặc thêm thời gian", "0.836, không vượt H3a (0.838)."],
  ["GHFI: dời mảnh nhỏ vào lỗ toàn cục", "0/30 instance tăng bộ; nút thắt là mật độ của mảnh lớn."],
  ["H3d: ăn khớp ở ranh giới khối", "0/6 instance tăng; chiều rộng/bộ gần như phẳng theo k (≈ 380 mm). Kết luận ban đầu \"mỗi ranh giới tốn 50–190 mm\" đã bị nhóm tự đính chính (so với layout đã tối ưu, không phải với chất lượng 20 s của sparrow)."],
  ["LNS theo cửa sổ (mảnh cố định)", "35 s: 0/8; 300 s: 1/8; mỗi vòng ≈ 14.5 s, bị giới hạn tốc độ."],
  ["P1: khối tuần hoàn (hai bên cố định)", `Trên ${C2.p1.n_sets} instance, chu kỳ/chiều rộng khối P/w có trung vị ${C2.p1.median_P_over_w.toFixed(3)} (${C2.p1.min.toFixed(3)}–${C2.p1.max.toFixed(3)}), ngưỡng \"go\" là ≤ 0.985; chỉ 1/${C2.p1.n_sets} instance tăng 1 bộ (set_000070). Dừng (results/bench/periodic/kill8.jsonl)`],
  ["Lấp lỗ rồi nén lại; ghép cặp mảnh", "Cận trên lấp lỗ ≤ +0.5 n/UB (ước lượng); thử ghép cặp bằng trượt thẳng không giảm phần lõm (tỉ lệ diện tích/bao lồi 0.886 so với 0.879 của cặp tự ghép); chỉ bác bỏ dạng đơn giản, không bác bỏ mọi dạng phân cụm như {cite:elkeran2013} (research/10)."],
  ["S: đua seed (nhiều seed ngắn, giữ seed tốt nhất)", "Tương quan Spearman giữa độ rộng khối ở 10–15 s và ở 80 s chỉ 0.08–0.36 (6 instance × 8 seed; k = 1: 0.08 và 0.31, k = 2: 0.29 và 0.36). Ở cùng ngân sách tính toán, lợi tối đa ≈ 0.2% độ rộng (k = 1) và ≈ 0.1% (k = 2), dưới ngưỡng 0.3% đặt trước → dừng. Ngược lại thêm seed *đầy đủ* có lợi: best-of-8 hẹp hơn ≈ 0.9% (k = 1) và 1.25% (k = 2) so với một seed (research/exp_S_race.md; results/bench/race/analysis_T80.txt)."],
  ["Khối k = 3, 4 so với thêm seed", "Khối k = 3, 4 không hẹp hơn trên mỗi bộ (rộng hơn k = 2 khoảng 0.4–0.7%); chỉ giúp độ mịn ở đuôi: +3 đến +6 bộ offline nhưng trong lần chạy thật (cùng ngân sách) chỉ +2.5 bộ và nằm trong nhiễu (B3.5)."],
], { size: 20 }));
c.push(gap(60));
c.push(P(`Các kết quả này dẫn tới kết luận rằng nút thắt là chất lượng (chiều rộng) của khối lặp: ranh giới khối phẳng gần như không tốn gì, nên cải tiến cấu trúc rẻ (lấp lỗ, ghép cặp, khối tuần hoàn) không có hiệu quả; đòn bẩy còn lại chủ yếu là tính toán: khối hẹp thêm khoảng 0.46% mỗi lần nhân đôi thời gian (T20 → T80 giảm 0.92% độ rộng sau hai lần nhân đôi; research/10_loss_anatomy_and_next_ideas.md, §4 mục \"More time per block\"). Thêm seed đầy đủ cũng có lợi (best-of-8 hẹp hơn ≈ 0.9–1.25%, thí nghiệm S ở trên), nên kas hưởng lợi khi máy chấm có nhiều lõi hơn: lịch chạy cho phép tới 8 job khi có từ 16 luồng (research/exp_kas_gate2.md); lợi ích tương ứng khoảng +1 điểm n/UB theo {tab:elast} là **ước lượng**, chưa được kiểm chứng trong kas.`));

c.push(H3("B3.10 Lỗi báo sai của checker demo và cách khắc phục"));
const dr = N.computed.demo_checker_rejections;
c.push(P(`Khi đối chiếu với checker demo của ban tổ chức, nhóm phát hiện hàm kiểm tra giao đoạn thẳng coi hai đoạn song song có hộp bao chồng nhau là cắt nhau, dù hai cạnh cách nhau vài mm, và báo sai lỗi khe cắt (GAP_VIOLATION). Vì một lỗi làm cả lời giải thành n = 0, đây là rủi ro lớn. {fig:validity} cho thấy số nghiệm bị checker demo loại trên kết quả tốt nhất của từng họ phương pháp (bản mini_30 trước khi kas có lớp an toàn tích hợp): A ${dr["A: NFP + BLF"].before_repair}/${dr["A: NFP + BLF"].n_sets}, C ${dr["C: overlap-min"].before_repair}/${dr["C: overlap-min"].n_sets}, sparrow ${dr.sparrow.before_repair}/${dr.sparrow.n_sets}, KAS-H3a ${dr["KAS-H3a"].before_repair}/${dr["KAS-H3a"].n_sets}, H2 ${dr.H2.before_repair}/${dr.H2.n_sets}, B ${dr["B: module tiling"].before_repair}/${dr["B: module tiling"].n_sets}, trong khi validator chính xác của nhóm không loại nghiệm nào (mọi cặp bị báo đều có khoảng cách thật ≥ 1.04 mm). Cách khắc phục: xoay vi mô (Δ ≈ 1e-8 rad) quanh trọng tâm để phá song song tuyệt đối, cùng kẹp biên; sau sửa, 0 nghiệm bị loại ở mọi hàng. Lớp an toàn này đã được cài trong kas (kas-core/safety.rs) và mọi đầu ra của kas trong B3.5–B3.8 đều qua cả hai bộ kiểm tra. Nhóm sẽ hỏi ban tổ chức liệu checker chấm thật có dùng cùng hàm hay không (chưa có trả lời).`));
c.push(...FIG("validity", "figF_validity.png", 580, "Số nghiệm bị checker demo loại trước khi sửa (và sau khi sửa) theo phương pháp, mini_30. Nguồn: results/bench/oracle_repair_summary.csv."));

c.push(H3("B3.11 Kết quả chính thức đang chờ và hạn chế"));
c.push(P(`{tab:final} là bảng sẽ được điền sau khi các lượt chạy dev-200 và eval-200 hoàn tất; các ô vàng là số **chưa có**, nhóm không điền số ước đoán. Lượt dev-200 seed 0 (M9 và cơ sở chạy ghép cặp trên cả 200 instance) hiện đang chạy trên máy phát triển, dự kiến xong khoảng 02:30 ngày 15/12.`, { keepNext: true }));
c.push(TAB("final", "Kết quả xác nhận (dev-200 và eval-200, eval-200 là 200 instance lấy mẫu từ 800 instance eval). Mọi ô vàng là số chưa đo."));
const PH = t => `[[ĐIỀN: ${t}]]`;
c.push(table([3400, 1650, 1650, 1300, 1355], [["Cấu hình", "n/UB (dev-200)", "n/UB (eval-200)", "Nghiệm lỗi", "wall tối đa"],
  ["A0: sparrow cùng máy, cùng thời gian", PH("n/UB"), PH("n/UB"), PH("số"), PH("s")],
  ["kas cơ sở (--no-k34 --no-tail)", PH("n/UB"), PH("n/UB"), PH("số"), PH("s")],
  ["**kas M9 mặc định**", PH("n/UB"), PH("n/UB"), PH("số"), PH("s")],
  ["Ablation --no-k34 / --no-tail / --no-rot180 (nếu kịp)", PH("nếu kịp"), PH("nếu kịp"), PH("số"), PH("s")],
], { center: [1, 2, 3, 4], size: 19 }));
c.push(gap(60));
c.push(B("Mỗi cấu hình chỉ 1–2 lượt trên mini_30; dao động ±1 bộ mỗi instance nên chênh lệch dưới ~0.005 n/UB là nhiễu. Tập mini_30 nhỏ (30/1000) và đã dùng để tinh chỉnh nên có thể lạc quan hơn trên dữ liệu mới."));
c.push(B("Máy chạy là Apple M1 Pro (8 lõi, gồm 2 lõi hiệu năng thấp); cấu hình máy chấm chưa biết. Các lượt có tiến trình nền (trình duyệt, chat) và load do chính kas gây ra; sparrow tham chiếu chạy trong điều kiện tải biến động và 2 luồng, nên khoảng cách kas–sparrow chưa là so sánh cùng điều kiện."));
c.push(B("Hình tròn chỉ kiểm tra trên bộ tổng hợp (không phải dữ liệu thật của đề); chưa tinh chỉnh m. Checker chấm thật có thể khác checker demo (chưa xác nhận)."));
c.push(B(`Đánh giá chính thức dự kiến trên ${N.eval_plan}, so sánh cặp theo instance kèm khoảng tin cậy bootstrap.`));

// B4
c.push(H2("B4. Tài liệu tham khảo"));
c.push(P("*Chỉ liệt kê các tài liệu đã được trích dẫn trong thuyết minh; thông tin thư mục đã được nhóm đối chiếu qua Crossref/arXiv/trang gốc.*", { run: { size: 22 } }));
const refsAt = c.length;

// B5
const c2 = [];
c2.push(H2("B5. Kế hoạch và phương pháp nghiên cứu"));
c2.push(H3("B5.1 Mục tiêu"));
c2.push(B("**Độ hợp lệ và thời gian (cam kết):** kas nhận JSON đầu vào theo định dạng đề thi, luôn xuất nghiệm hợp lệ trong giới hạn 120 giây (hiện chạy --time 100, wall tối đa 97.5 s trên mini_30 và bộ robustness), 0 nghiệm không hợp lệ theo cả validator chính xác và checker demo. Đã đạt trên mini_30 (5 lượt × 30 instance), 20 instance tròn và 18 instance robustness."));
c2.push(B(`**Chất lượng (cam kết):** n/UB trung bình ≥ 0.850 trên 200 instance giữ lại (hiện 0.8502–0.8531 trên mini_30, cần xác nhận). **Mục tiêu mở rộng:** khoảng ${N.target_nub}; giá trị này đòi hỏi khối hẹp thêm ≈ 1% (B3.6) và hiện chưa có đòn bẩy nào được chứng minh, nên không phải cam kết. 0.90 nằm ngoài tầm: không lần chạy sparrow 20 phút nào đạt.`));
c2.push(B("**Chứng minh khoa học:** ablation theo cờ (--no-k34, --no-tail, --no-rot180), thí nghiệm A0 (sparrow cùng điều kiện), nhiều seed, tập đánh giá tách khỏi tập tinh chỉnh, kèm khoảng tin cậy bootstrap."));
c2.push(B("**Sản phẩm demo:** trình xem bố cục và dashboard phục vụ vòng loại; trực quan hóa 3D cho vòng chung kết (B5.2, ND6)."));
c2.push(H3("B5.2 Nội dung nghiên cứu"));
const nd = [
  ["Nội dung 1: Phân tích bài toán, dữ liệu và checker",
   "Nắm rõ luật chơi, phân bố dữ liệu và cách chấm để thiết kế đúng mục tiêu, tránh các rủi ro hợp lệ. (Đã hoàn thành phần lớn.)",
   "Đọc đề, thể lệ và mã checker demo; thống kê 1000 instance (số mảnh, cận UB, độ lõm, đối xứng); phân tích cận trên theo diện tích; thử nghiệm checker để phát hiện hành vi bất thường (B3.10); ghi lại các điểm mâu thuẫn của đề để hỏi ban tổ chức."],
  ["Nội dung 2: Hạ tầng hình học và validator độc lập",
   "Có validator chính xác (f64) tương đương checker chính thức để loại hoàn toàn nghiệm không hợp lệ. (Đã hoàn thành; bản Python và bản Rust đối chiếu nhau.)",
   "Kiểm tra bản sao cứng (xoay + dời), nằm trong tấm vải, khe ≥ 1 mm theo khoảng cách đỉnh–cạnh (có hỗ trợ hình tròn), đủ bộ; so khớp kết quả giữa validator Python, validator Rust và checker demo trên các bố cục sinh ra; bộ kiểm thử đơn vị cho các trường hợp biên."],
  ["Nội dung 3: Thuật toán KAS",
   "Hoàn thiện KAS với đủ sáu thành phần (B2.2) và các tham số được chọn bằng thực nghiệm.",
   "Nén khối k = 1…4 bằng sparrow/jagua-rs; DP ghép khối theo chiều dài (xoay 180° xen kẽ); pha B nhắm bộ n+1; hậu xử lý an toàn; luôn giữ nghiệm hợp lệ tốt nhất và có phương án dự phòng nhanh (shelf < 1 s). Lý giải: các hướng thay thế (B3.9) đã bị loại bằng số đo; giải phẫu mất mát (B3.6) chỉ ra đòn bẩy còn lại là chất lượng khối."],
  ["Nội dung 4: Cài đặt Rust và song song",
   "Dùng trọn ngân sách thời gian: chạy song song các khối, không mất trạng thái tìm kiếm giữa các bước, một binary tự chứa. (Đã đạt: ACC-2 601 bộ, 0 lỗi, vượt kill criterion đặt ra: ≥ 600 bộ, 0 lỗi.)",
   "Điều phối trong một tiến trình Rust dùng sparrow/jagua-rs như thư viện; thread pool theo mức job (4 × 2, chọn theo E1); thích ứng số luồng; deadline cứng và watchdog; kiểm thử tự động. Việc còn lại: tinh chỉnh job_frac/pha B (hiện chỉ thêm ≈ 0.5 bộ/60 lượt) và độ nhạy với số lõi của máy chấm."],
  ["Nội dung 5: Thực nghiệm và ablation",
   "Kiểm chứng khoa học hiệu quả và độ ổn định của KAS. (Đang thực hiện.)",
   `Chia dữ liệu (seed 42, phân tầng): dev 200 / eval 800 instance, trong đó mini_30 là tập con của dev; mini_30 dùng để loại nhanh, dev-200 để tinh chỉnh/xác nhận, eval-200 (${N.eval_plan}, khóa trước khi xem kết quả) chỉ để xác nhận cuối; nhiều seed mỗi cấu hình; ablation theo cờ (bỏ k = 3, 4; bỏ pha B; bỏ rot180), A0 (sparrow cùng máy, cùng số luồng và thời gian) và độ nhạy thời gian 30/60/90/100 s; kiểm tra bằng cả validator chính xác và checker demo; so sánh cặp theo instance kèm khoảng tin cậy bootstrap.`],
  ["Nội dung 6: Sản phẩm demo và trực quan hóa",
   "Giúp ban giám khảo nắm nhanh kết quả; chuẩn bị cho phần phát triển thêm của vòng chung kết.",
   "Dashboard web (đã có, xem {fig:dashboard}) hiển thị bố cục 2D, n, WA, mật độ, thời gian và lỗi; trình xem bố cục có phóng to/lọc theo bộ; dự kiến bổ sung trực quan hóa 3D (xếp lớp vải/cuộn) ở vòng chung kết tùy yêu cầu phát triển thêm sẽ được công bố."],
];
nd.forEach(([t, g, m]) => { c2.push(H3(t)); c2.push(P("**Mục tiêu:** " + g)); c2.push(P("**Phương pháp:** " + m)); });
c2.push(H3("B5.3 Tiến độ thực hiện"));
c2.push(TAB("plan", "Kế hoạch thực hiện (các mốc đến 14/12 là đã thực hiện; phần còn lại là kế hoạch và có thể điều chỉnh)."));
c2.push(table([1500, 5400, 2455], [["Thời gian", "Công việc", "Nội dung liên quan"], ...N.timeline], { size: 20 }));
c2.push(gap(80));
c2.push(P("**Rủi ro chính và cách giảm thiểu:** (1) checker chấm thật có thể khác checker demo — đã có hậu xử lý an toàn và sẽ hỏi ban tổ chức; (2) cấu hình máy chấm chưa biết — số job và luồng thích ứng lúc chạy, có biên 3 s dưới --time 100 và 20 s dưới giới hạn 120 s; (3) quá khớp dữ liệu huấn luyện — tách dev/eval, bộ kiểm thử tổng hợp (hình tròn, 30 loại mảnh, 256 đỉnh), không mã cứng theo đặc trưng từng instance; (4) lợi ích M9 trong nhiễu — dev-200 và nhiều seed trước khi khẳng định; (5) phụ thuộc vào sparrow: trần của lõi nén quyết định trần của kas (B3.7); (6) số lõi của máy chấm: nhiều lõi hơn 8 có lợi (thêm seed), ít lõi hơn thì số job tự giảm và chất lượng giảm theo — nhóm sẽ đo độ nhạy với --threads."));
c2.push(H3("B5.4 Tuân thủ thể lệ, minh bạch và sử dụng AI có trách nhiệm"));
c2.push(B("**Mã nguồn mở:** sparrow (MIT) và jagua-rs (MPL-2.0) được khai báo công khai cùng phiên bản (logs/third_party.md); checker demo của ban tổ chức chỉ chạy cục bộ làm oracle, không phân phối lại (nhóm sẽ hỏi ban tổ chức về quyền sử dụng)."));
c2.push(B("**Sử dụng công cụ AI:** nhóm dùng Claude Code (các mô hình Opus, Sonnet, Haiku, dưới dạng tác tử phân công) để điều phối, phân tích, viết mã thí nghiệm và mã Rust; mọi lần sử dụng được ghi trong logs/ai_usage.md. Kết quả quan trọng được kiểm lại độc lập bằng validator chính xác, checker demo và chạy lại bộ kiểm thử, không chỉ dựa vào báo cáo của tác tử. [[ĐIỀN: xác nhận của nhóm về việc đã rà soát và hiểu toàn bộ nội dung]]"));
c2.push(B("**Điều 9 của thể lệ (mã nguồn):** Điều 9.1 quy định mọi dòng mã của sản phẩm dự thi phải được viết trong khoảng thời gian 24+ giờ thi, và sản phẩm vòng chung kết bắt buộc kế thừa từ sản phẩm vòng loại rồi phát triển thêm; Điều 9.2 yêu cầu kho mã tạo sau thời điểm công bố đề, cấp quyền đọc cho ban tổ chức và commit thường xuyên; Điều 9.3 cho phép dùng thư viện, mã nguồn mở có giấy phép phù hợp, còn mã có sẵn của đội chỉ khi đã công khai trước ngày khai mạc, được khai báo và không được tính điểm sáng tạo/kỹ thuật. KAS được phát triển trong thời gian vòng loại; nhóm sẽ duy trì kho mã theo Điều 9.2, và các thành phần mã nguồn mở bên ngoài (sparrow MIT, jagua-rs MPL-2.0) được khai báo theo Điều 9.3. Nhóm sẽ xác nhận với ban tổ chức cách tính mã của vòng loại đối với yêu cầu \"24+ giờ thi\". [[XÁC NHẬN với BTC]]"));
c2.push(B("**Dữ liệu:** chỉ dùng dữ liệu huấn luyện công khai của đề và dữ liệu tổng hợp do nhóm tạo; không có dữ liệu cá nhân."));

// B6
c2.push(H2("B6. Sản phẩm của đề tài"));
c2.push(P("Phần demo hiện có là dashboard web tĩnh (thư mục web/, HTML + JavaScript, không cần backend): tổng quan KPI, so sánh các lượt chạy, n so với UB từng instance, thời gian chạy và một trình xem layout 2D (phát lại, so sánh song song hai họ thuật toán, tải lên file JSON bất kỳ). {fig:dashboard} là ảnh chụp thật; bản chụp hiển thị dữ liệu của họ KAS-H3e (n/UB 0.847) và các baseline, chưa nạp kết quả của kas Rust (cập nhật trước khi nộp). Mục trình xem layout nằm cùng trang nhưng không có trong ảnh chụp này."));
c2.push(...FIG("dashboard", "shot_dashboard.png", 560, "Ảnh chụp dashboard web (chạy cục bộ, trình duyệt Chrome không giao diện): KPI tổng quan và biểu đồ n so với UB từng instance. Nguồn: web/ (dữ liệu web/data/summary.json, dựng bởi experiments/dashboard/build_data.py)."));
c2.push(TAB("prod", "Danh mục sản phẩm đăng ký và tiêu chí hoàn thiện."));
c2.push(table([2500, 3700, 3155], [["Sản phẩm", "Mô tả", "Tiêu chí hoàn thiện"],
  ["Bộ giải kas (Rust)", "Chương trình dòng lệnh đọc JSON đầu vào, ghi JSON đầu ra theo định dạng đề thi; chạy trong giới hạn thời gian, luôn xuất nghiệm hợp lệ (có phương án dự phòng).", "0 nghiệm không hợp lệ; wall < 120 s; n/UB ≥ 0.850 trên 200 instance giữ lại (xác nhận bằng bootstrap)."],
  ["Validator độc lập và lớp an toàn", "Kiểm tra hợp lệ chính xác (f64, hỗ trợ hình tròn), đối chiếu với checker demo; xoay vi mô và kẹp biên tránh lỗi báo sai.", "Khớp checker demo trên mọi bố cục kiểm thử; test đơn vị và e2e đạt."],
  ["Bộ benchmark và dữ liệu tổng hợp", "Baseline tự cài, kịch bản chạy, bộ synthetic_q0 (18) và synthetic_circles (20), hướng dẫn tái lập.", "Tái lập được các bảng/hình của B3 bằng một lệnh cho mỗi hình."],
  ["Dashboard web và trình xem bố cục", "Hiển thị bố cục 2D, n, WA, mật độ, thời gian, lỗi; phóng to/lọc; kế hoạch bổ sung 3D cho vòng chung kết.", "Mở được mọi đầu ra kas; hiển thị đúng số liệu so với validator."],
  ["Báo cáo kỹ thuật và mã nguồn", "Mô tả thuật toán, kết quả ablation và âm tính, khai báo thành phần mã nguồn mở và việc sử dụng AI.", "Đầy đủ khai báo theo thể lệ."],
], { size: 20 }));
c2.push(gap(300));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { after: 60 }, keepNext: true, children: runs("Ngày … tháng … năm 2026") }));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { after: 60 }, keepNext: true, children: runs("**Nhóm trưởng**", { }) }));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { after: 60 }, keepNext: true, children: runs("*(Họ tên, chữ ký)*") }));
c2.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { before: 700 }, children: runs("[[ĐIỀN: Họ và tên nhóm trưởng]]") }));

// references list
const refsFixed = N.references.map((r, i) => new Paragraph({
  children: [new TextRun({ text: `[${i + 1}] ${r.text}`, font: FONT, size: 19 })],
  indent: { left: 500, hanging: 500 }, spacing: { after: 70, line: 252 }, alignment: AlignmentType.LEFT }));
const uncited = N.references.filter(r => !cited.has(r.key)).map(r => r.key);
if (uncited.length) console.warn("WARNING uncited references:", uncited.join(", "));
if (figCount !== FIG_ORDER.length) console.warn("WARNING figure count", figCount, FIG_ORDER.length);
if (tabCount !== TAB_ORDER.length) console.warn("WARNING table count", tabCount, TAB_ORDER.length);

const children = [...c.slice(0, refsAt), ...refsFixed, ...c2];

// ---------- document ----------
const doc = new Document({
  creator: "Nhóm IT Hackathon 2026", title: "Thuyết minh đề tài — IT Hackathon 2026 (bản nháp v2)",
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
