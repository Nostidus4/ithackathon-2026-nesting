// node scripts/make_sizes.mjs <output folder> : turns ../data/44720.json into inputs with other size names, to try the size handling
//   sizes-41-46.json  six numeric sizes, pieces with JSON-number sizes
//   sizes-xs-3xl.json XS S M L XL 2XL 3XL, pieces spelled "xs", "size m", "XXL"
//   sizes-3.json      S M L
//   sizes-10.json     ten numeric sizes 38-47
import fs from "node:fs";
import path from "node:path";
const out = process.argv[2];
if (!out) {
  console.error("usage: node scripts/make_sizes.mjs <output folder>");
  process.exit(1);
}
const base = JSON.parse(fs.readFileSync(new URL("../../data/44720.json", import.meta.url), "utf8"));
const B = ["S", "M", "L", "XL"];
const scale = (vs, k) => {
  const x0 = Math.min(...vs.map((v) => v[0])),
    y0 = Math.min(...vs.map((v) => v[1]));
  return vs.map(([x, y]) => [Math.round((x0 + (x - x0) * k) * 1e3) / 1e3, Math.round((y0 + (y - y0) * k) * 1e3) / 1e3]);
};
/** names: [order name, name written on the pieces]; each size copies the nearest real size and scales it a little. */
function make(names) {
  const n = names.length,
    order = {},
    pieces = [];
  names.forEach(([name, written], i) => {
    const bi = n === 1 ? 0 : Math.round((i * (B.length - 1)) / (n - 1)),
      k = 1 + 0.035 * (i - (n === 1 ? 0 : (bi * (n - 1)) / (B.length - 1)));
    order[name] = Math.round(base.order[B[bi]] * (0.8 + 0.05 * ((i * 7) % 9)));
    for (const p of base.pieces.filter((q) => q.size === B[bi]))
      pieces.push({ ...p, size: written, vertices: scale(p.vertices, k) });
  });
  return { W: base.W, order, pieces };
}
fs.mkdirSync(out, { recursive: true });
const save = (f, d) => fs.writeFileSync(path.join(out, f), JSON.stringify(d));
save("sizes-41-46.json", make([41, 42, 43, 44, 45, 46].map((s) => [String(s), s])));
save(
  "sizes-xs-3xl.json",
  make([
    ["XS", "xs"],
    ["S", "S"],
    ["M", "size m"],
    ["L", "L"],
    ["XL", "XL"],
    ["2XL", "XXL"],
    ["3XL", "3XL"],
  ]),
);
save(
  "sizes-3.json",
  make([
    ["S", "S"],
    ["M", "M"],
    ["L", "L"],
  ]),
);
save("sizes-10.json", make(Array.from({ length: 10 }, (_, i) => [String(38 + i), 38 + i])));
console.log("wrote 4 files to", out);
