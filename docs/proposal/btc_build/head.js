// Generates BTC-template body fragments (WordprocessingML) from the v2 proposal content.
const fs = require("fs");
const path = require("path");
const PROP = path.join(__dirname, "..");   // docs/proposal
const N = JSON.parse(fs.readFileSync(path.join(PROP, "numbers_v2.json"), "utf8"));
N.eval_plan = N.eval_plan.replace("3 seed", "1 seed");
const C2 = JSON.parse(fs.readFileSync(path.join(PROP, "computed_v2.json"), "utf8"));
const FD = path.join(PROP, "fig_v2");
const BODY = 23;       // 11.5 pt body text
const CW = 9354;       // content width twips (A4, left 1418, right 1134)

const esc = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

// references added for the BTC version (research/references_c.bib, references_b.bib; only those cited)
[
 ["lehuger2026", "Lehuger, Auguste, Henon-Just, Guillaume (2026). Geometry-Aware Reinforcement Learning for 2D Irregular Nesting. arXiv:2606.10611. https://arxiv.org/abs/2606.10611"],
 ["abdou2025", "Abdou, Kirolos, Ibrahim, Amgad Fakhry, Binder, Kai, Huber, Marco F. (2025). Nest smarter, not harder: a hybrid vision-based deep reinforcement learning agent for packing 2D irregular geometries by rotational placement. Journal of Intelligent Manufacturing, 37(4), 1753–1767. DOI: 10.1007/s10845-025-02620-6"],
 ["du2026geonest", "Du, Zhongman, Zhang, Huiming, Yang, Linlin, Xu, Sheng, Zhang, Baochang (2026). GeoNest: Learning to Select Failure-Aware Neighborhoods for the Irregular Knapsack Problem in a Circular Container. arXiv:2609.38863. https://arxiv.org/abs/2609.38863"],
 ["alissa2023", "Alissa, Mohamad, Sim, Kevin, Hart, Emma (2023). Automated Algorithm Selection: from Feature-Based to Feature-Free Approaches. Journal of Heuristics, 29(1), 1–38. DOI: 10.1007/s10732-022-09505-4"],
 ["romera2023funsearch", "Romera-Paredes, Bernardino, et al. (2023). Mathematical discoveries from program search with large language models. Nature, 625(7995), 468–475. DOI: 10.1038/s41586-023-06924-6"],
 ["liu2024eoh", "Liu, Fei, Tong, Xialiang, Yuan, Mingxuan, Lin, Xi, Luo, Fu, Wang, Zhenkun, Lu, Zhichao, Zhang, Qingfu (2024). Evolution of Heuristics: Towards Efficient Automatic Algorithm Design Using Large Language Model. Proceedings of the 41st International Conference on Machine Learning (ICML), PMLR 235. https://proceedings.mlr.press/v235/liu24bs.html"],
 ["vovk2005", "Vovk, Vladimir, Gammerman, Alex, Shafer, Glenn (2005). Algorithmic Learning in a Random World. Springer. DOI: 10.1007/b106715"],
 ["angelopoulos2021", "Angelopoulos, Anastasios N., Bates, Stephen (2021). A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification. arXiv:2107.07511. https://arxiv.org/abs/2107.07511"],
 ["hutter2014", "Hutter, Frank, Xu, Lin, Hoos, Holger H., Leyton-Brown, Kevin (2014). Algorithm runtime prediction: Methods & evaluation. Artificial Intelligence, 206, 79–111. arXiv:1211.0906"],
 ["costa2009", "Costa, M. Teresa, Gomes, A. Miguel, Oliveira, José F. (2009). Heuristic approaches to large-scale periodic packing of irregular shapes on a rectangular sheet. European Journal of Operational Research, 192(1), 29–40. DOI: 10.1016/j.ejor.2007.09.012"],
 ["russell2021aima", "Russell, Stuart, Norvig, Peter (2021). Artificial Intelligence: A Modern Approach, 4th ed. (US). Pearson. https://aima.cs.berkeley.edu/ (Chương 4, mục 4.1 Local Search and Optimization Problems)"],
].forEach(([key, text]) => N.references.push({ key, text }));
const refIndex = {}; N.references.forEach((r, i) => (refIndex[r.key] = i + 1));
const cited = new Set();
function cite(keys) {
  const ns = keys.split(",").map(k => { k = k.trim(); if (!refIndex[k]) throw new Error("unknown ref " + k); cited.add(k); return refIndex[k]; });
  return "[" + ns.join(", ") + "]";
}
const FIG_ORDER = ["compose", "sweep", "ab", "chain", "pipeline", "timeline", "waterfall", "dashboard"];
const TAB_ORDER = ["lit", "save", "calc", "ai", "sl", "fc", "gloss", "eb", "base", "infra", "elast", "final", "near", "prod", "appx"];
const figNo = k => { const i = FIG_ORDER.indexOf(k); if (i < 0) throw new Error("fig " + k); return i + 1; };
const tabNo = k => { const i = TAB_ORDER.indexOf(k); if (i < 0) throw new Error("tab " + k); return i + 1; };

function rpr(o) {
  let s = "";
  if (o.b) s += "<w:b/><w:bCs/>";
  if (o.i) s += "<w:i/><w:iCs/>";
  if (o.color) s += `<w:color w:val="${o.color}"/>`;
  const sz = o.sz || BODY;
  s += `<w:sz w:val="${sz}"/><w:szCs w:val="${sz}"/>`;
  if (o.hl) s += `<w:highlight w:val="${o.hl}"/>`;
  return `<w:rPr>${s}</w:rPr>`;
}
const T = (t, o = {}) => t ? `<w:r>${rpr(o)}<w:t xml:space="preserve">${esc(t)}</w:t></w:r>` : "";
function runs(text, base = {}) {
  text = text.replace(/\{fig:([^}]+)\}/g, (_, k) => "Hình " + figNo(k)).replace(/\{tab:([^}]+)\}/g, (_, k) => "Bảng " + tabNo(k));
  text = text.replace(/\{cite:([^}]+)\}/g, (_, k) => cite(k));
  // command-line flags (--no-k34, --time ...): non-breaking hyphens so a flag never splits across lines
  text = text.replace(/(^|[\s(])(--?[a-z][a-z0-9-]*)/g, (m, p1, f) => p1 + f.replace(/-/g, "\u2011"));
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|\[\[[^\]]+\]\])/g;
  let out = "", last = 0, m;
  while ((m = re.exec(text))) {
    out += T(text.slice(last, m.index), base);
    const tok = m[0];
    if (tok.startsWith("**")) out += T(tok.slice(2, -2), { ...base, b: true });
    else if (tok.startsWith("[[")) out += T("«" + tok.slice(2, -2) + "»", { ...base, hl: "yellow" });
    else out += T(tok.slice(1, -1), { ...base, i: true });
    last = m.index + tok.length;
  }
  return out + T(text.slice(last), base);
}
const JC = { both: "both", center: "center", left: "left", right: "right" };
function para(inner, o = {}) {
  const sp = `<w:spacing w:before="${o.before ?? 0}" w:after="${o.after ?? 70}" w:line="${o.line ?? 228}" w:lineRule="auto"/>`;
  const ind = o.indent ? `<w:ind${o.indent.left != null ? ` w:left="${o.indent.left}"` : ""}${o.indent.hanging != null ? ` w:hanging="${o.indent.hanging}"` : ""}/>` : "";
  return `<w:p><w:pPr><w:pStyle w:val="Normal"/>${o.keepNext ? "<w:keepNext/>" : ""}${o.num ? `<w:numPr><w:ilvl w:val="0"/><w:numId w:val="${o.num}"/></w:numPr>` : ""}${sp}${ind}<w:jc w:val="${o.jc ?? "both"}"/></w:pPr>${inner}</w:p>`;
}
const P = (t, o = {}) => { const r = o.run || {}; return para(runs(t, { ...r, sz: r.size || r.sz }), o); };
const B = t => para(runs(t), { num: 90, after: 40, indent: { left: 540, hanging: 270 } });
const H2 = t => ({ sec: t.split(".")[0] });                       // marker: template headings are kept
// B5.1-style sub-heading (template: blue bold 13 pt, Caption style, outline level 2)
const H3 = t => `<w:p><w:pPr><w:pStyle w:val="Caption"/><w:keepNext/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="0"/></w:numPr><w:spacing w:before="200" w:after="100" w:line="276" w:lineRule="auto"/><w:outlineLvl w:val="1"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:b/><w:color w:val="0000FF"/><w:spacing w:val="-4"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:t xml:space="preserve">${esc(t)}</w:t></w:r></w:p>`;
// "Nội dung N: ..." title (template: Normal, bold black 13 pt)
const NDT = t => `<w:p><w:pPr><w:pStyle w:val="Normal"/><w:keepNext/><w:spacing w:before="160" w:after="100" w:line="276" w:lineRule="auto"/></w:pPr><w:r><w:rPr><w:b/><w:color w:val="000000"/><w:spacing w:val="-4"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:t xml:space="preserve">${esc(t)}</w:t></w:r></w:p>`;
const CAP = t => para(runs(t, { sz: 21 }), { jc: "center", before: 60, after: 160, keepNext: t.startsWith("Bảng") && !t.includes("Danh mục thí nghiệm"), line: 252 });
const gap = (n = 120) => `<w:p><w:pPr><w:pStyle w:val="Normal"/><w:spacing w:before="0" w:after="${n}" w:line="240" w:lineRule="auto"/><w:rPr><w:sz w:val="4"/><w:szCs w:val="4"/></w:rPr></w:pPr></w:p>`;

const bd = c => `<w:${c} w:val="single" w:sz="4" w:space="0" w:color="808080"/>`;
const BORDERS = `<w:tblBorders>${["top", "left", "bottom", "right", "insideH", "insideV"].map(bd).join("")}</w:tblBorders>`;
function table(widths, rows, opt = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const hdr = opt.header !== false;
  let x = `<w:tbl><w:tblPr><w:tblW w:w="${total}" w:type="dxa"/><w:jc w:val="center"/>${BORDERS}<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="10" w:type="dxa"/><w:left w:w="90" w:type="dxa"/><w:bottom w:w="10" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>${widths.map(w => `<w:gridCol w:w="${w}"/>`).join("")}</w:tblGrid>`;
  rows.forEach((r, ri) => {
    x += `<w:tr><w:trPr><w:cantSplit/>${ri === 0 && hdr ? "<w:tblHeader/>" : ""}</w:trPr>`;
    r.forEach((c, ci) => {
      const shade = ri === 0 && hdr ? `<w:shd w:val="clear" w:color="auto" w:fill="D8E4BC"/>` : "";
      const jc = (opt.center || []).includes(ci) ? "center" : "left";
      const keep = !opt.nokeep && rows.length <= 12 && ri < rows.length - 1;
      x += `<w:tc><w:tcPr><w:tcW w:w="${widths[ci]}" w:type="dxa"/>${shade}</w:tcPr>` +
        `<w:p><w:pPr><w:pStyle w:val="Normal"/>${keep ? "<w:keepNext/>" : ""}<w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="${jc}"/></w:pPr>${runs(String(c), { sz: opt.size ?? 21, b: ri === 0 && hdr })}</w:p></w:tc>`;
    });
    x += "</w:tr>";
  });
  return x + "</w:tbl>";
}

// figures: inline images, relationships rId{200+n}
const imgs = [];
const figPath = f => fs.existsSync(path.join(__dirname, "assets", f)) ? path.join(__dirname, "assets", f) : path.join(FD, f);
function pngSize(f) { const b = fs.readFileSync(figPath(f)); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
let figCount = 0, tabCount = 0;
function FIG(key, file, wpx, caption) {
  figCount++; if (figNo(key) !== figCount) throw new Error(`figure order: ${key}`);
  const [w, h] = pngSize(file);
  wpx = Math.min(wpx, { dashboard: 560, chain: 380, sweep: 290, ab: 440, pipeline: 380, timeline: 330, waterfall: 400, system: 520, loop: 250, compose: 470 }[key] || 480);
  const cx = Math.round(wpx * 9525), cy = Math.round(wpx * h / w * 9525);
  const rid = "rId" + (200 + figCount), id = 100 + figCount, name = "fig" + figCount + "_" + file;
  imgs.push({ rid, file, src: figPath(file), target: "media/" + name });
  const dr = `<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="${cx}" cy="${cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="${id}" name="${esc(name)}" descr="${esc(caption.slice(0, 80))}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="${id}" name="${esc(name)}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="${rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="${cx}" cy="${cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing>`;
  return [`<w:p><w:pPr><w:pStyle w:val="Normal"/><w:keepNext/><w:spacing w:before="120" w:after="40"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:noProof/></w:rPr>${dr}</w:r></w:p>`, CAP(`Hình ${figCount}. ${caption}`)].join("");
}
function TAB(key, caption) { tabCount++; if (tabNo(key) !== tabCount) throw new Error(`table order: ${key}`); return CAP(`Bảng ${tabCount}. ${caption}`); }
const f3 = x => x.toFixed(3), f4 = x => x.toFixed(4);
const NR = N.results_table;
const c = [];

// one-cell framed box with several paragraphs
function box(paras, size = 21) {
  const inner = paras.map(t => para(runs(t, { sz: size }), { after: 50, line: 264 })).join("");
  return `<w:tbl><w:tblPr><w:tblW w:w="${CW}" w:type="dxa"/><w:jc w:val="center"/>${BORDERS}<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="110" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/><w:right w:w="110" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="${CW}"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:tcW w:w="${CW}" w:type="dxa"/></w:tcPr>${inner}</w:tc></w:tr></w:tbl>`;
}
