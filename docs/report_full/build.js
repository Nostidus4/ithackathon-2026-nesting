// Build the full technical report: node docs/report_full/build.js
const fs = require("fs");
const path = require("path");
const cp = require("child_process");
const L = require("./lib.js");
const { D, makeCtx, toc, FONT, BODY, CW } = L;
const { Document, Packer, Paragraph, TextRun, AlignmentType, Footer, Header, PageNumber, LevelFormat, BorderStyle, Table, TableRow, TableCell, WidthType } = D;
const N = JSON.parse(fs.readFileSync(path.join(__dirname, "../proposal/numbers_v2.json"), "utf8"));
const REFS = {};
N.references.forEach(r => (REFS[r.key] = r.text));
[
 ["lehuger2026", "Lehuger, Auguste, Henon-Just, Guillaume (2026). Geometry-Aware Reinforcement Learning for 2D Irregular Nesting. arXiv:2606.10611. https://arxiv.org/abs/2606.10611"],
 ["abdou2025", "Abdou, Kirolos, Ibrahim, Amgad Fakhry, Binder, Kai, Huber, Marco F. (2025). Nest smarter, not harder: a hybrid vision-based deep reinforcement learning agent for packing 2D irregular geometries by rotational placement. Journal of Intelligent Manufacturing, 37(4), 1753–1767. DOI: 10.1007/s10845-025-02620-6"],
 ["du2026geonest", "Du, Zhongman, Zhang, Huiming, Yang, Linlin, Xu, Sheng, Zhang, Baochang (2026). GeoNest: Learning to Select Failure-Aware Neighborhoods for the Irregular Knapsack Problem in a Circular Container. arXiv:2609.38863. https://arxiv.org/abs/2609.38863"],
 ["alissa2023", "Alissa, Mohamad, Sim, Kevin, Hart, Emma (2023). Automated Algorithm Selection: from Feature-Based to Feature-Free Approaches. Journal of Heuristics, 29(1), 1–38. DOI: 10.1007/s10732-022-09505-4"],
 ["romera2023funsearch", "Romera-Paredes, Bernardino, et al. (2023). Mathematical discoveries from program search with large language models. Nature, 625(7995), 468–475. DOI: 10.1038/s41586-023-06924-6"],
 ["liu2024eoh", "Liu, Fei, Tong, Xialiang, Yuan, Mingxuan, Lin, Xi, Luo, Fu, Wang, Zhenkun, Lu, Zhichao, Zhang, Qingfu (2024). Evolution of Heuristics: Towards Efficient Automatic Algorithm Design Using Large Language Model. Proceedings of the 41st International Conference on Machine Learning (ICML), PMLR 235. https://proceedings.mlr.press/v235/liu24bs.html"],
 ["russell2021aima", "Russell, Stuart, Norvig, Peter (2021). Artificial Intelligence: A Modern Approach, 4th ed. (US). Pearson. https://aima.cs.berkeley.edu/ (Chương 4, mục 4.1 Local Search and Optimization Problems)"],
].forEach(([k, t]) => (REFS[k] = t));

const sections = ["s0", "s1", "s2", "s3", "s4"].map(s => require("./" + s + ".js"));
const TOCFILE = path.join(__dirname, "_toc_pages.json");

function content(nums) {
  const c = makeCtx(nums);
  sections.forEach(f => f(c));
  // references
  c.H1("Tài liệu tham khảo", { noNum: true });
  c.P("*Chỉ liệt kê các tài liệu được trích dẫn trong báo cáo; thông tin thư mục lấy từ danh mục tài liệu của thuyết minh (đối chiếu Crossref/arXiv/trang gốc).*", { run: { sz: 21 } });
  c.st.cites.forEach((k, i) => {
    if (!REFS[k]) throw new Error("unknown ref " + k);
    c.raw(new Paragraph({ spacing: { after: 50, line: 245 }, indent: { left: 500, hanging: 500 }, children: [new TextRun({ text: `[${i + 1}] ${REFS[k]}`, font: FONT, size: 19 })] }));
  });
  return c;
}
let pass1 = content({});
const nums = { figKeys: pass1.st.figKeys, tabKeys: pass1.st.tabKeys, cite: Object.fromEntries(pass1.st.cites.map((k, i) => [k, i + 1])) };
let c = content(nums);
const pages = fs.existsSync(TOCFILE) ? JSON.parse(fs.readFileSync(TOCFILE, "utf8")) : {};

const cover = [];
const sp = n => new Paragraph({ spacing: { after: n }, children: [] });
cover.push(sp(1800));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ text: "IT HACKATHON 2026", font: FONT, size: 28, bold: true, color: L.GREY })] }));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 500 }, children: [new TextRun({ text: "BÁO CÁO KỸ THUẬT ĐẦY ĐỦ", font: FONT, size: 44, bold: true, color: L.BLUE })] }));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 300 }, children: [new TextRun({ text: "KAS-AI: hệ thống lập sơ đồ cắt thông minh cho doanh nghiệp may", font: FONT, size: 36, bold: true })] }));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 800 }, children: [new TextRun({ text: "Tối ưu xếp mảnh (marker making / nesting) bằng Kit-Aware Sparrow, kết hợp dự báo tiêu hao vải bằng AI", font: FONT, size: 26, italics: true })] }));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: "Tài liệu bổ trợ cho thuyết minh dự thi (26 trang): mô tả đầy đủ thiết lập, dữ liệu, số đo và nguồn tệp của mọi thí nghiệm, kể cả kết quả âm tính.", font: FONT, size: 23 })] }));
cover.push(sp(500));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: [new TextRun({ text: "Phiên bản 16/12/2026", font: FONT, size: 23 })] }));
cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: [new TextRun({ text: "Mục 4.12 (fresh150) được điền một lần khi kas chạy xong trên 150 instance mới.", font: FONT, size: 21, italics: true })] }));
cover.push(sp(300));
const legend = [["ĐO ĐƯỢC", L.GREEN, "đã đo, có tệp nguồn"], ["GIẢ THUYẾT", "9C6500", "ước lượng, chưa kiểm chứng"], ["GIẢ ĐỊNH", "9C6500", "đầu vào do nhóm đặt"], ["THIẾT KẾ (chưa làm)", L.BLUE, "hướng tương lai"], ["KẾT QUẢ ÂM", L.RED, "hướng đã thử và loại bỏ"]];
legend.forEach(([t, col, d]) => cover.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 30 }, children: [new TextRun({ text: "[" + t + "] ", font: FONT, size: 20, bold: true, color: col }), new TextRun({ text: d, font: FONT, size: 20 })] })));
cover.push(new Paragraph({ children: [new D.PageBreak()] }));

const tocParas = toc(c.st.headings, pages);
tocParas.push(new Paragraph({ children: [new D.PageBreak()] }));

const doc = new Document({
  creator: "KAS-AI", title: "KAS-AI: Báo cáo kỹ thuật đầy đủ", description: "Báo cáo kỹ thuật đầy đủ KAS-AI",
  styles: {
    default: { document: { run: { font: FONT, size: BODY } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 32, bold: true }, paragraph: { outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 26, bold: true }, paragraph: { outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 24, bold: true, italics: true }, paragraph: { outlineLevel: 2 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }, { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1000, hanging: 270 } } } }] },
      { reference: "num1", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "(%1)", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 400 } } } }] },
    ],
  },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 }, margin: { top: 1304, bottom: 1247, left: 1418, right: 1134, header: 600, footer: 600 } } },
    headers: {
      default: new Header({ children: [new Paragraph({ alignment: AlignmentType.LEFT, border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "A0A0A0", space: 2 } }, children: [new TextRun({ text: "KAS-AI | Báo cáo kỹ thuật đầy đủ | IT Hackathon 2026", font: FONT, size: 18, color: L.GREY })] })] }),
      first: new Header({ children: [new Paragraph({ children: [] })] }),
    },
    footers: {
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Trang ", font: FONT, size: 19, color: L.GREY }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 19, color: L.GREY })] })] }),
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
    },
    children: [...cover, ...tocParas, ...c.st.children],
  }],
});
Packer.toBuffer(doc).then(buf => {
  const out = path.join(__dirname, "BaoCao_KyThuat_KAS-AI.docx");
  fs.writeFileSync(out, buf);
  fs.writeFileSync(path.join(__dirname, "_headings.json"), JSON.stringify(c.st.headings));
  console.log("wrote", out, (buf.length / 1e6).toFixed(1) + " MB", "figs", c.st.fig, "tabs", c.st.tab, "refs", c.st.cites.length);
});
