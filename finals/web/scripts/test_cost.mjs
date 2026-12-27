// node scripts/test_cost.mjs : src/cost.ts with hand-computed cases
import fs from "node:fs";
import assert from "node:assert";
import ts from "typescript";
const src = fs
  .readFileSync(new URL("../src/cost.ts", import.meta.url), "utf8")
  .replace('from "./numParse"', 'from "NUMPARSE"');
const np = ts.transpileModule(fs.readFileSync(new URL("../src/numParse.ts", import.meta.url), "utf8"), {
  compilerOptions: { module: "ESNext", target: "ES2022" },
}).outputText;
const npUrl = "data:text/javascript;base64," + Buffer.from(np).toString("base64");
const js = ts
  .transpileModule(src, { compilerOptions: { module: "ESNext", target: "ES2022" } })
  .outputText.replace("NUMPARSE", npUrl);
const C = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));
const eq = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, `${a} != ${b}`);
// price: every spelling means 60000
for (const t of ["60000", "60.000", "60 000", "60k", "60K", " 60.000 ", "60.000 đ", "60,000"])
  assert.equal(C.parsePrice(t).value, 60000, t);
assert.equal(C.parsePrice("60,5k").value, 60500);
assert.equal(C.parsePrice("1.234.567").value, 1234567);
assert.ok(C.parsePrice("").empty);
assert.ok(C.parsePrice("   ").empty);
for (const t of ["0", "-5", "-60.000", "abc", "60 nghìn", "1e3", "0k", "999999999999"])
  assert.ok(C.parsePrice(t).error, "should refuse " + t);
assert.equal(C.parsePrice("-5").error, "Giá vải phải lớn hơn 0.");
// efficiency
assert.equal(C.parseEff("78").value, 78);
assert.equal(C.parseEff("78,5").value, 78.5);
assert.ok(C.parseEff("").empty);
for (const t of ["39,9", "100", "0", "-3", "x"]) assert.ok(C.parseEff(t).error, t);
// money: 100 m at 60.000 = 6.000.000; waste 7,5 m = 450.000; 200 products = 30.000 each
const plans = [
  { total_fabric_m: 100, waste_m: 7.5 },
  { total_fabric_m: 102.5, waste_m: 9 },
  { total_fabric_m: 100, waste_m: 7 },
];
const m = C.planMoney(plans, 60000, 200);
eq(m[0].fabric, 6_000_000);
eq(m[0].perProduct, 30_000);
eq(m[0].waste, 450_000);
eq(m[0].vsCheapest, 0);
eq(m[1].fabric, 6_150_000);
eq(m[1].vsCheapest, 150_000);
eq(m[2].vsCheapest, 0);
eq(m[1].waste, 540_000);
assert.equal(C.planMoney(plans, 60000, 0)[0].perProduct, null);
assert.deepEqual(C.planMoney([], 1, 1), []);
// efficiency of the workshop: area 80 m2 on 1,5 m cloth: 80e6 mm2 / (1500 x 0.8) = 66.666,67 mm = 66,667 m at 80%
eq(C.fabricAtEfficiency(80e6, 1500, 100), 53.333333333);
eq(C.fabricAtEfficiency(80e6, 1500, 80), 66.6666666667);
let s = C.savingAt(80e6, 1500, 80, 60, 60000);
eq(s.metres, 6.6666666667);
eq(s.money, 400000);
assert.equal(s.worse, false);
s = C.savingAt(80e6, 1500, 80, 70, 60000);
eq(s.metres, -3.3333333333);
eq(s.money, -200000);
assert.equal(s.worse, true); // plan worse than the workshop
// format
assert.equal(C.dong(1234567), "1.234.567 đ");
assert.equal(C.dong(0.4), "0 đ");
assert.equal(C.dongShort(2_500_000_000), "2,5 tỷ đ");
assert.equal(C.dongShort(999_999_999), "999.999.999 đ");
assert.equal(C.signedDong(150000), "+150.000 đ");
assert.equal(C.signedDong(-150000), "−150.000 đ");
assert.equal(C.signedDong(0), "0 đ");
console.log("cost: all checks passed");
