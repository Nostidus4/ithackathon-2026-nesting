// "Quy ra tiền" card on a real run. APP=http://127.0.0.1:8797 SHOTS=/tmp/x node scripts/cost.mjs
import { page, shot, sleep, boot, pickSample, done } from "./e2e_lib.mjs";
const ok = (name, v) => {
  console.log(v ? "ok  " : "FAIL", name);
  if (!v) process.exitCode = 1;
};
const txt = (id) => page.$eval(`[data-testid="${id}"]`, (e) => e.innerText).catch(() => null);
const setIn = async (id, v) => {
  await page.click(`[data-testid="${id}"]`, { clickCount: 3 });
  await page.keyboard.press("Backspace");
  if (v) await page.type(`[data-testid="${id}"]`, v);
  await sleep(250);
};
await page.setViewport({ width: 1440, height: 900 });
await boot(0.3);
await pickSample("44720");
await sleep(800);
await page.click('[data-testid="run"]');
await page.waitForSelector('[data-testid="plan-row"]', { timeout: 120000 });
await sleep(1500);
ok("card shown with a plan", !!(await page.$('[data-testid="cost-card"]')));
ok("price empty at first", (await page.$eval('[data-testid="cost-price"]', (e) => e.value)) === "");
ok("summary asks for a price", /Nhập giá vải/.test(await txt("cost-summary")));
const open = async () => {
  if ((await page.$eval('[data-testid="cost-disc"] > button', (e) => e.getAttribute("aria-expanded"))) !== "true") {
    await page.click('[data-testid="cost-disc"] > button');
    await sleep(600);
  }
};
await open();
ok(
  "card opens",
  (await page.$eval('[data-testid="cost-disc"] > button', (e) => e.getAttribute("aria-expanded"))) === "true",
);
ok("no money without a price", !(await page.$('[data-testid="cost-figures"]')));
await page.$eval('[data-testid="cost-card"]', (e) => e.scrollIntoView({ block: "center" }));
await sleep(300);
await shot("cost-1440-empty");
for (const bad of ["-5", "0", "abc"]) {
  await setIn("cost-price", bad);
  ok(
    "refuses " + bad,
    !!(await page.$('[data-testid="cost-card"] [role=alert]')) && !(await page.$('[data-testid="cost-figures"]')),
  );
}
await shot("cost-1440-error");
await setIn("cost-price", "60k");
ok("60k accepted", /60\.000|000/.test(await txt("cost-total")) || !!(await txt("cost-total")));
console.log("total", await txt("cost-total"), "| each", await txt("cost-each"), "| waste", await txt("cost-waste"));
const m = await page.evaluate(() => {
  const s = document.body.innerText;
  return s;
});
await setIn("cost-eff", "70");
await sleep(300);
console.log("saving:", await txt("cost-saving"));
await shot("cost-1440-filled");
await setIn("cost-eff", "99");
console.log("worse:", await txt("cost-saving"));
await shot("cost-1440-worse");
await setIn("cost-eff", "30");
ok("eff 30 refused", !(await page.$('[data-testid="cost-saving"]')));
await setIn("cost-eff", "70");
await page.reload();
await sleep(2500);
console.log(
  "after reload price:",
  await page.$eval('[data-testid="cost-price"]', (e) => e.value).catch(() => "(card not there)"),
);
await page.setViewport({ width: 390, height: 844 });
await sleep(500);
await open();
await page.$eval('[data-testid="cost-card"]', (e) => e.scrollIntoView({ block: "start" }));
await sleep(400);
await shot("cost-390-filled");
await page.evaluate(() => window.scrollBy(0, 560));
await sleep(300);
await shot("cost-390-filled-2");
await setIn("cost-price", "");
await setIn("cost-eff", "");
await page.$eval('[data-testid="cost-card"]', (e) => e.scrollIntoView({ block: "start" }));
await sleep(300);
await shot("cost-390-empty");
console.log("overflow-x:", await page.evaluate(() => document.documentElement.scrollWidth - innerWidth));
await done();
