// Editable order table on a real run. APP=http://127.0.0.1:8798 SHOTS=/tmp/x SIX=/tmp/f66s/sizes-41-46.json node scripts/e2e_order.mjs
import fs from "node:fs";
import { page, shot, sleep, boot, pickSample, done, logs } from "./e2e_lib.mjs";
const ok = (n, v) => (console.log(v ? "ok  " : "FAIL", n), v || (process.exitCode = 1));
const rows = () => page.$$eval('[data-testid="order-row"]', (r) => r.map((e) => [e.dataset.size, e.querySelectorAll("input")[1].value]));
const set = async (label, v, key = "Enter") => {
  const el = await page.$(`input[aria-label="${label}"]`);
  await el.click({ clickCount: 3 });
  await page.keyboard.press("Backspace");
  if (v) await page.type(`input[aria-label="${label}"]`, v);
  if (key) await page.keyboard.press(key);
  await sleep(250);
};
await page.setViewport({ width: 1440, height: 900 });
await boot(0.3);
await pickSample("44720");
await sleep(500);
ok("order disclosure open on desktop", (await page.$eval('[data-testid="order-disc"] > button', (e) => e.getAttribute("aria-expanded"))) === "true");
ok("limits disclosure open", (await page.$eval('[data-testid="limits-disc"] > button', (e) => e.getAttribute("aria-expanded"))) === "true");
console.log(JSON.stringify(await rows()));
await shot("order-1440-loaded");
// invalid values never reach the order
for (const bad of ["1,5", "-3", "abc", ""]) {
  await set("Số lượng đặt của cỡ S", bad, "Enter");
  ok("refuses qty " + JSON.stringify(bad) + " and shows message", !!(await page.$('[data-testid="order-row"] [role=alert]')));
  await page.keyboard.press("Escape");
  await sleep(100);
}
ok("S unchanged after bad input", (await rows())[0][0] === "S");
await set("Tên cỡ S", "M", "Enter");
ok("duplicate name refused", !!(await page.$('[data-testid="order-row"] [role=alert]')));
await set("Tên cỡ S", "a|b", "Enter");
ok("| refused", !!(await page.$('[data-testid="order-row"] [role=alert]')));
await page.keyboard.press("Escape");
// the real edit: rename and quantities
for (const [a, b] of [["S", "39"], ["M", "40"], ["L", "41"], ["XL", "42"]]) await set(`Tên cỡ ${a}`, b, "Enter");
const q = { 39: "60", 40: "45", 41: "0", 42: "30" };
for (const [k, v] of Object.entries(q)) await set(`Số lượng đặt của cỡ ${k}`, v, "Tab");
console.log(JSON.stringify(await rows()));
ok("renamed + quantities", JSON.stringify(await rows()) === JSON.stringify([["39", "60"], ["40", "45"], ["41", "0"], ["42", "30"]]));
ok("reset button visible", !!(await page.$x?.("//button[contains(.,'Trả về số trong file')]")?.then((a) => a.length)) || (await page.evaluate(() => [...document.querySelectorAll("button")].some((b) => /Trả về số trong file/.test(b.textContent)))));
await shot("order-1440-edited");
await page.click('[data-testid="run"]');
await page.waitForSelector('[data-testid="plan-row"]', { timeout: 150000 });
await sleep(2500);
const session = await page.evaluate(() => JSON.parse(sessionStorage.getItem("cutplan.session.v1")));
const jobId = session.planJob;
const job = await page.evaluate(async (id) => (await fetch("/api/jobs/" + id)).json(), jobId);
fs.writeFileSync((process.env.SHOTS || "/tmp") + "/job.json", JSON.stringify({ job, input: session.input }));
const plan = job.plans?.[0];
console.log("plans", job.plans?.length, "valid", plan?.validation?.ok, JSON.stringify(plan?.validation?.errors?.slice(0, 2)));
ok("plan valid", plan?.validation?.ok === true);
const prod = {};
for (const m of plan.markers) for (const [s, c] of Object.entries(m.counts)) prod[s] = (prod[s] || 0) + c * m.layers;
console.log("produced", JSON.stringify(prod), "order", JSON.stringify(session.input.order));
ok("exact quantities", Object.entries(session.input.order).every(([s, n]) => (prod[s] || 0) === n));
ok("pieces carry new names", session.input.pieces.every((p) => ["39", "40", "41", "42"].includes(p.size)));
await page.evaluate(() => document.querySelector('[data-testid="eight"]')?.scrollIntoView({ block: "start" }));
await sleep(500);
await shot("eight-1440");
await page.setViewport({ width: 390, height: 844 });
await sleep(600);
await page.evaluate(() => document.querySelector('[data-testid="eight"]')?.scrollIntoView({ block: "start" }));
await sleep(400);
await shot("eight-390");
await page.setViewport({ width: 1440, height: 900 });
await sleep(400);
console.log("eight text:", await page.$eval('[data-testid="eight-metrics"]', (e) => e.innerText.replace(/\n+/g, " | ")));
// the plan of the old order must vanish when the order changes
await set("Số lượng đặt của cỡ 39", "61", "Enter");
await sleep(500);
ok("plan cleared after edit", !(await page.$('[data-testid="eight"]')));
// reset
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => /Trả về số trong file/.test(b.textContent)).click());
await sleep(500);
console.log(JSON.stringify(await rows()));
ok("reset returns file values", JSON.stringify((await rows()).map((r) => r[0])) === '["S","M","L","XL"]');
ok("reset button gone", !(await page.evaluate(() => [...document.querySelectorAll("button")].some((b) => /Trả về số trong file/.test(b.textContent)))));
// edit, reload keeps it
await set("Tên cỡ S", "Size 5", "Enter");
await page.reload();
await sleep(1500);
ok("reload keeps edit", (await rows())[0][0] === "Size 5");
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => /Trả về số trong file/.test(b.textContent)).click());
await sleep(300);
ok("reset after reload works", (await rows())[0][0] === "S");
// six-size file via paste
const six = fs.readFileSync(process.env.SIX, "utf8");
await page.evaluate((t) => { sessionStorage.clear(); }, six);
await boot(0.3);
await page.evaluate(() => 0);
const sel = await page.$("input[type=file]");
await sel.uploadFile(process.env.SIX);
await page.waitForSelector("#w-ro", { timeout: 15000 });
await sleep(500);
console.log("six:", JSON.stringify(await rows()));
ok("six size rows", (await rows()).length === 6);
await shot("order-1440-six");
await page.setViewport({ width: 390, height: 844 });
await sleep(500);
console.log("390 order disc expanded:", await page.$eval('[data-testid="order-disc"] > button', (e) => e.getAttribute("aria-expanded")).catch((e) => "n/a " + e.message));
if (!(await page.$('[data-testid="order-rows"]'))) await page.$eval('[data-testid="order-disc"] > button', (e) => e.click()).catch(() => {});
await sleep(600);
await page.evaluate(() => document.querySelector('[data-testid="order-rows"]')?.scrollIntoView({ block: "start" }));
await shot("order-390");
console.log("logs", logs?.length);
await done?.();
