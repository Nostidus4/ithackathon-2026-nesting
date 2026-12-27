// node scripts/test_orderedit.mjs : src/orderEdit.ts
import fs from "node:fs";
import assert from "node:assert";
import ts from "typescript";
import { build } from "esbuild";
const r = await build({ entryPoints: [new URL("../src/orderEdit.ts", import.meta.url).pathname], bundle: true, write: false, format: "esm", platform: "node" });
const E = await import("data:text/javascript;base64," + Buffer.from(r.outputFiles[0].text).toString("base64"));
assert.deepEqual(E.checkQty("60"), { value: 60 });
assert.deepEqual(E.checkQty("0"), { value: 0 });
for (const bad of ["", "1,5", "-3", "abc", "1e3", "1000001"]) assert.ok("error" in E.checkQty(bad), bad);
assert.deepEqual(E.checkName(" 39 ", ["M"]), { value: "39" });
for (const bad of ["", "  ", "a|b", "M", "m", "Size 5x".repeat(5)]) assert.ok("error" in E.checkName(bad, ["M", "L"]), bad);
assert.ok("error" in E.checkName("size 5", ["5"]));
const inp = { W: 1500, order: { S: 60, M: 45, L: 0 }, pieces: [{ size: "S", id: "a" }, { size: "M", id: "a" }, { size: "L", id: "a" }] };
const r1 = E.renameSize(inp, "S", "39");
assert.deepEqual(Object.keys(r1.order), ["39", "M", "L"]);
assert.deepEqual(r1.pieces.map((p) => p.size), ["39", "M", "L"]);
assert.equal(inp.order.S, 60);
assert.ok("error" in E.setQty({ order: { S: 5, M: 0 }, pieces: [] }, "S", 0));
assert.equal(E.setQty(inp, "L", 7).input.order.L, 7);
assert.deepEqual(E.renamesBetween(inp, r1), { S: "39" });
assert.deepEqual(E.remapRotKeys({ "S|p|q": 180, "M|x": 0 }, { S: "39" }), { "39|p|q": 180, "M|x": 0 });
assert.equal(E.differs(r1, inp), true);
assert.equal(E.differs(inp, inp), false);
// a middle size renamed to a number: JavaScript puts "39" first in the object, the rows and the rotation keys must still follow the right size
const r2 = E.renameSize(inp, "M", "39");
assert.deepEqual(E.renamesBetween(inp, r2), { M: "39" });
assert.deepEqual(E.orderRows(r2, inp).map((x) => x.size), ["S", "39", "L"]);
assert.deepEqual(E.remapRotKeys({ "S|a": 0, "M|a": 180 }, E.renamesBetween(inp, r2)), { "S|a": 0, "39|a": 180 });
assert.equal(E.differs(E.renameSize(r2, "39", "M"), inp), false);
// letters <-> numbers for the whole table
assert.equal(E.styleOf(["S", "M", "XXL", "3XL"]), "letters");
assert.equal(E.styleOf(["39", "40"]), "numbers");
assert.equal(E.styleOf(["S", "39"]), "mixed");
assert.deepEqual(E.letterNames(5), ["S", "M", "L", "XL", "XXL"]);
assert.deepEqual(E.letterNames(6), ["XS", "S", "M", "L", "XL", "XXL"]);
const n1 = E.restyle(inp, inp, "numbers");
assert.deepEqual(n1.order, { 39: 60, 40: 45, 41: 0 });
assert.deepEqual(n1.pieces.map((p) => p.size), ["39", "40", "41"]);
const n2 = E.restyle(n1, inp, "numbers", 40); // overlaps the current names
assert.deepEqual(n2.order, { 40: 60, 41: 45, 42: 0 });
assert.equal(E.differs(E.restyle(n2, inp, "letters"), inp), false);
const nums = { order: { 28: 5, 30: 6, 32: 7 }, pieces: [{ size: "28" }, { size: "30" }, { size: "32" }] };
const l1 = E.restyle(nums, nums, "letters");
assert.deepEqual(l1.order, { S: 5, M: 6, L: 7 });
assert.equal(E.differs(E.restyle(l1, nums, "numbers"), nums), false); // the file's own 28, 30, 32 come back
console.log("orderedit: all checks passed");
