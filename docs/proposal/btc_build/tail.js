// references
const refsFixed = N.references.map((r, i) => para(T(`[${i + 1}] ${r.text}`, { sz: 19 }), { indent: { left: 500, hanging: 500 }, after: 40, line: 240, jc: "left" }));
const uncited = N.references.filter(r => !cited.has(r.key)).map(r => r.key);
if (uncited.length) console.warn("WARNING uncited references:", uncited.join(", "));
if (figCount !== FIG_ORDER.length) console.warn("WARNING figure count", figCount);
if (tabCount !== TAB_ORDER.length) console.warn("WARNING table count", tabCount);
const all = [...c.slice(0, refsAt), ...refsFixed, ...c2];
const sections = { B0: "" }; let cur = "B0";
for (const it of all) {
  if (typeof it === "object" && it.sec) { cur = it.sec; if (!(cur in sections)) sections[cur] = ""; continue; }
  sections[cur] += it;
}
fs.writeFileSync(path.join(__dirname, "_work", "btc_parts.json"), JSON.stringify({ sections, imgs }, null, 1));
console.log(Object.keys(sections).map(k => k + ":" + sections[k].length).join(" "), "imgs", imgs.length);
