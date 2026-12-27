// node scripts/test_sizes.mjs : src/sizes.ts against the cases shared with the server
import fs from "node:fs";
import assert from "node:assert";
import ts from "typescript";
const js = ts.transpileModule(fs.readFileSync(new URL("../src/sizes.ts", import.meta.url), "utf8"), {
  compilerOptions: { module: "ESNext", target: "ES2022" },
}).outputText;
const S = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));
const C = JSON.parse(fs.readFileSync(new URL("../../tests/size_cases.json", import.meta.url), "utf8"));
for (const g of C.same) assert.equal(new Set(g.map(S.sizeKey)).size, 1, JSON.stringify(g.map(S.sizeKey)));
for (const [a, b] of C.different) assert.notEqual(S.sizeKey(a), S.sizeKey(b));
for (const g of C.sorted) assert.deepEqual(S.sortSizes([...g].reverse()), g);
for (const x of C.bad) assert.throws(() => S.sizeName(x));
assert.throws(() => S.unify({ order: { XXL: 1, "2XL": 2 }, pieces: [] }));
assert.deepEqual(
  S.unify({ order: { 42: 5, 41: 3 }, pieces: [{ size: 41 }, { size: "Size 42" }] }).pieces.map((p) => p.size),
  ["41", "42"],
);
console.log("sizes: all checks passed");
