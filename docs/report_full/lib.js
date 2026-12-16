// Helper library for the KAS-AI full technical report (docx package from docs/proposal/node_modules).
const path = require("path");
const fs = require("fs");
const D = require(path.join(__dirname, "../proposal/node_modules/docx"));
const {
  Paragraph, TextRun, Table, TableRow, TableCell, WidthType, AlignmentType, BorderStyle, ShadingType,
  ImageRun, Footer, Header, PageNumber, TabStopType, LevelFormat, HeadingLevel, PageBreak, VerticalAlign,
} = D;

const FONT = "Times New Roman";
const BODY = 23;                    // 11.5 pt
const CW = 9354;                    // content width (twips): A4, left 1418, right 1134
const FD = path.join(__dirname, "../proposal/fig_v2");
const GREEN = "1F6F43", RED = "A23B2A", BLUE = "1F4E79", GREY = "595959";

const TAGS = {
  "ĐO": ["ĐO ĐƯỢC", GREEN],
  "GT": ["GIẢ THUYẾT", "9C6500"],
  "TK": ["THIẾT KẾ (chưa làm)", BLUE],
  "ÂM": ["KẾT QUẢ ÂM", RED],
  "GĐ": ["GIẢ ĐỊNH", "9C6500"],
};

function makeCtx(nums) {
  const st = { fig: 0, tab: 0, figKeys: {}, tabKeys: {}, cites: [], headings: [], h1: 0, h2: 0, h3: 0, children: [] };
  const ref = s => s.replace(/\{cite:([^}]+)\}/g, (_, ks) => "[" + ks.split(",").map(k => { k = k.trim(); if (!st.cites.includes(k)) st.cites.push(k); const n = nums.cite && nums.cite[k]; return n || "?"; }).join(", ") + "]").replace(/\{(fig|tab):([^}]+)\}/g, (_, t, k) => {
    const m = nums[t === "fig" ? "figKeys" : "tabKeys"];
    const n = m && m[k];
    return (t === "fig" ? "Hình " : "Bảng ") + (n || "?");
  });
  function runs(text, base = {}) {
    text = ref(text);
    const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\{\{[^}]+\}\})/g;
    const out = []; let last = 0, m;
    const mk = (t, o) => new TextRun({ text: t, font: o.code ? "Courier New" : FONT, size: o.sz || BODY, bold: o.b, italics: o.i, color: o.color });
    while ((m = re.exec(text))) {
      if (m.index > last) out.push(mk(text.slice(last, m.index), base));
      const tok = m[0];
      if (tok.startsWith("**")) out.push(mk(tok.slice(2, -2), { ...base, b: true }));
      else if (tok.startsWith("{{")) { const t = TAGS[tok.slice(2, -2)]; if (!t) throw new Error("tag " + tok); out.push(mk("[" + t[0] + "]", { ...base, b: true, color: t[1], sz: (base.sz || BODY) - 3 })); }
      else if (tok.startsWith("`")) out.push(mk(tok.slice(1, -1), { ...base, code: true, sz: (base.sz || BODY) - 3 }));
      else out.push(mk(tok.slice(1, -1), { ...base, i: true }));
      last = m.index + tok.length;
    }
    if (last < text.length) out.push(mk(text.slice(last), base));
    return out;
  }
  const add = x => { st.children.push(x); return x; };
  const P = (t, o = {}) => add(new Paragraph({
    children: runs(t, o.run || {}), alignment: o.jc || AlignmentType.JUSTIFIED, keepNext: o.keepNext,
    spacing: { before: o.before || 0, after: o.after ?? 100, line: 264 }, indent: o.indent,
  }));
  const B = (t, lvl = 0, left = false) => add(new Paragraph({
    children: runs(t), numbering: { reference: "bul", level: lvl }, alignment: left ? AlignmentType.LEFT : AlignmentType.JUSTIFIED,
    spacing: { after: 50, line: 259 },
  }));
  const NUM = (t, inst = 1) => add(new Paragraph({
    children: runs(t), numbering: { reference: "num" + inst, level: 0 }, alignment: AlignmentType.JUSTIFIED,
    spacing: { after: 50, line: 259 },
  }));
  const head = (lvl, text, extra = {}) => {
    let label;
    if (lvl === 1) { if (!extra.noNum) st.h1++; st.h2 = 0; st.h3 = 0; label = extra.noNum ? text : `${st.h1}. ${text}`; }
    else if (lvl === 2) { st.h2++; st.h3 = 0; label = `${st.h1}.${st.h2} ${text}`; }
    else { st.h3++; label = `${st.h1}.${st.h2}.${st.h3} ${text}`; }
    if (extra.noNum) { label = text; }
    if (lvl <= 2) st.headings.push({ lvl, text: label });
    const sz = lvl === 1 ? 32 : lvl === 2 ? 26 : 24;
    return add(new Paragraph({
      heading: [null, HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3][lvl],
      pageBreakBefore: lvl === 1 && !extra.noBreak,
      keepNext: true, keepLines: true,
      spacing: { before: lvl === 1 ? 0 : lvl === 2 ? 240 : 160, after: lvl === 1 ? 200 : 100 },
      children: [new TextRun({ text: label, font: FONT, size: sz, bold: true, italics: lvl === 3, color: lvl === 1 ? BLUE : lvl === 2 ? BLUE : "000000" })],
    }));
  };
  const H1 = (t, e) => head(1, t, e), H2 = t => head(2, t), H3 = t => head(3, t);
  const CAP = (t, o = {}) => add(new Paragraph({
    children: runs(t, { sz: 21 }), alignment: AlignmentType.CENTER, keepNext: !!o.keepNext,
    spacing: { before: o.before ?? 60, after: o.after ?? 40, line: 245 },
  }));
  const SRC = t => add(new Paragraph({
    children: runs("Nguồn: " + t, { sz: 18, i: true, color: GREY }), alignment: AlignmentType.LEFT,
    spacing: { before: 20, after: 140, line: 230 },
  }));
  const bd = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
  const borders = { top: bd, bottom: bd, left: bd, right: bd };
  // table: widths sum to <= CW
  function table(key, caption, widths, rows, opt = {}) {
    st.tab++; if (key) st.tabKeys[key] = st.tab;
    CAP(`Bảng ${st.tab}. ${caption}`, { keepNext: true, before: 100 });
    const total = widths.reduce((a, b) => a + b, 0);
    const size = opt.size || 19;
    const trs = rows.map((r, ri) => new TableRow({
      cantSplit: true, tableHeader: ri === 0 && opt.header !== false,
      children: r.map((c, ci) => {
        const isH = ri === 0 && opt.header !== false;
        const bold = isH || (opt.boldRows || []).includes(ri);
        const fill = isH ? "D8E4BC" : (opt.hlRows || []).includes(ri) ? "FFF2CC" : undefined;
        const jc = (opt.center || []).includes(ci) ? AlignmentType.CENTER : AlignmentType.LEFT;
        return new TableCell({
          width: { size: widths[ci], type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.CENTER,
          shading: fill ? { type: ShadingType.CLEAR, color: "auto", fill } : undefined,
          margins: { top: 25, bottom: 25, left: 70, right: 70 },
          children: String(c).split("\n").map(line => new Paragraph({ alignment: jc, spacing: { before: 0, after: 0, line: 235 }, keepNext: ri < Math.min(1, rows.length - 1), children: runs(line, { sz: size, b: bold }) })),
        });
      }),
    }));
    add(new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER, rows: trs }));
  }
  function box(title, paras, color = "EAF1E3") {
    const kids = [];
    if (title) kids.push(new Paragraph({ spacing: { after: 40 }, children: runs(title, { b: true, sz: 21 }) }));
    paras.forEach(t => kids.push(new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 40, line: 250 }, children: runs(t, { sz: 21 }) })));
    add(new Table({
      width: { size: CW, type: WidthType.DXA }, columnWidths: [CW], alignment: AlignmentType.CENTER,
      rows: [new TableRow({ cantSplit: true, children: [new TableCell({ width: { size: CW, type: WidthType.DXA }, borders, shading: { type: ShadingType.CLEAR, color: "auto", fill: color }, margins: { top: 70, bottom: 50, left: 120, right: 120 }, children: kids })] })],
    }));
    add(new Paragraph({ spacing: { after: 80 }, children: [] }));
  }
  function pngSize(f) { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
  function fig(key, file, widthTw, caption, src) {
    st.fig++; st.figKeys[key] = st.fig;
    const full = path.isAbsolute(file) ? file : path.join(FD, file);
    const [w, h] = pngSize(full);
    const wpx = Math.round(widthTw / 20 * 96 / 72);       // twips -> px at 96 dpi (1pt = 20 twips)
    const hpx = Math.round(wpx * h / w);
    add(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 100, after: 40 }, children: [new ImageRun({ type: "png", data: fs.readFileSync(full), transformation: { width: wpx, height: hpx }, altText: { title: key, description: caption.slice(0, 80), name: key } })] }));
    CAP(`Hình ${st.fig}. ${caption}`, { after: 20 });
    if (src) SRC(src);
  }
  const gap = (n = 80) => add(new Paragraph({ spacing: { after: n }, children: [] }));
  const raw = x => add(x);
  return { st, runs, P, B, NUM, H1, H2, H3, CAP, SRC, table, box, fig, gap, raw };
}

function toc(entries, pages) {
  const out = [];
  out.push(new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: "MỤC LỤC", font: FONT, size: 32, bold: true, color: BLUE })] }));
  entries.forEach(e => {
    const pg = pages && pages[e.text] != null ? String(pages[e.text]) : "0";
    out.push(new Paragraph({
      tabStops: [{ type: TabStopType.RIGHT, position: CW, leader: "dot" }],
      spacing: { before: e.lvl === 1 ? 90 : 0, after: e.lvl === 1 ? 20 : 0, line: 245 },
      indent: { left: e.lvl === 1 ? 0 : 360 },
      children: [new TextRun({ text: e.text + "\t" + pg, font: FONT, size: e.lvl === 1 ? 22 : 21, bold: e.lvl === 1 })],
    }));
  });
  return out;
}

module.exports = { D, makeCtx, toc, FONT, BODY, CW, FD, GREEN, RED, BLUE, GREY, TAGS };
