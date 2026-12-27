// Unit tests for src/numParse.ts and src/safe.ts.  Run: node scripts/test_numparse.mjs   (types are stripped with esbuild, which vite already ships)
import { build } from "esbuild";
import { pathToFileURL } from "url";
import assert from "assert";
import { mkdtempSync } from "fs";
import { tmpdir } from "os";
import { join, dirname } from "path";
import { fileURLToPath } from "url";
const here = dirname(fileURLToPath(import.meta.url));
const out = mkdtempSync(join(tmpdir(), "nep-"));
const load = async (f) => {
  const o = join(out, f + ".mjs");
  await build({
    entryPoints: [join(here, "../src", f + ".ts")],
    outfile: o,
    format: "esm",
    bundle: true,
    logLevel: "silent",
  });
  return import(pathToFileURL(o).href);
};
const { parseNum } = await load("numParse");
const { maxOf, minOf } = await load("safe");
const v = (s, o) => {
  const r = parseNum(s, o);
  return r.empty ? "empty" : "value" in r ? r.value : "error";
};
const cases = [
  ["8000", 8000],
  ["8.000", 8000],
  ["8,000", 8000],
  ["8 000", 8000],
  ["1.234.567", 1234567],
  ["1,234,567", 1234567],
  ["1.234,5", 1234.5],
  ["1,234.5", 1234.5],
  ["8,5", 8.5],
  ["8.5", 8.5],
  ["0,500", 0.5],
  ["0.500", 0.5],
  ["  42 ", 42],
  ["", "empty"],
  ["   ", "empty"],
  ["1e3", "error"],
  ["0x10", "error"],
  ["-5", "error"],
  ["abc", "error"],
  ["8.00", 8],
  ["1..2", "error"],
  ["12.34.5", "error"],
  ["8000mm", "error"],
  ["Infinity", "error"],
  ["1" + "0".repeat(400), "error"],
];
for (const [s, want] of cases) assert.strictEqual(v(s), want, `parseNum(${JSON.stringify(s)})`);
assert.strictEqual(v("8,5", { integer: true }), "error");
assert.strictEqual(v("8.000", { integer: true }), 8000);
assert.strictEqual(v("0", { min: 1 }), "error");
assert.strictEqual(v("300", { max: 200 }), "error");
const big = Array.from({ length: 300000 }, (_, i) => i);
assert.strictEqual(maxOf(big), 299999);
assert.strictEqual(minOf(big), 0);
assert.strictEqual(maxOf([]), -Infinity);
assert.strictEqual(maxOf([-3, -1]), -1);
console.log("numParse and safe: all", cases.length + 8, "checks passed");
const { safeName } = await load("exporters");
assert.strictEqual(safeName("Đơn hàng") + "_P1.csv", "Don_hang_P1.csv");
assert.strictEqual(safeName("đồng phục Ế"), "dong_phuc_E");
assert.strictEqual(safeName("a/b:c"), "a_b_c");
assert.strictEqual(safeName("???"), "ket_qua");
console.log("safeName ok");
