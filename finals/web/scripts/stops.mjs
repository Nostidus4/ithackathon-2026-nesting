// Stopping at once is not called an impossible order; two new tabs that start together both keep their job. APP=... SHOTS=... node scripts/stops.mjs
import { page, shot, sleep, boot, pickSample } from "./e2e_lib.mjs";
const ok = (name, v) => {
  console.log(v ? "ok  " : "FAIL", name);
  if (!v) process.exitCode = 1;
};
await page.setViewport({ width: 1440, height: 900 });
await boot(0.5);
await pickSample("228");
await sleep(1000);
const ctx = await page.browser().createBrowserContext();
const tabs = [await ctx.newPage(), await ctx.newPage()];
await page.click('[data-testid="run"]');
await page.waitForFunction(() => [...document.querySelectorAll("button")].some((b) => /Dừng, giữ/.test(b.innerText)), {
  timeout: 15000,
});
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => /Dừng, giữ/.test(b.innerText)).click());
await page.waitForFunction(() => document.querySelector('[data-testid="job-error"],[data-testid="plan-row"]'), {
  timeout: 40000,
});
const txt = await page.evaluate(
  () => document.querySelector('[data-testid="job-error"]')?.innerText || "(a plan was ready)",
);
console.log(txt);
ok("no false message", !/khả thi|giới hạn/.test(txt));
await shot("s1-early-stop");
const ids = await Promise.all(
  tabs.map(async (t) => {
    await t.goto(process.env.APP);
    await sleep(1200);
    return t.evaluate(async () => {
      const s = await (await fetch("/api/samples/228")).json();
      window.__s = s;
      return !!s.W;
    });
  }),
);
console.log("sample", ids);
for (const t of tabs) {
  await t.bringToFront();
  await t.evaluate(() =>
    [...document.querySelectorAll("button")].find((b) => b.innerText.trim().split("\n")[0].trim() === "228").click(),
  );
  await t.waitForSelector('[data-testid="run"]');
  await sleep(700);
}
await Promise.all(tabs.map((t) => t.evaluate(() => document.querySelector('[data-testid="run"]').click())));
await sleep(5000);
for (const [i, t] of tabs.entries()) {
  const b = await t.evaluate(() => document.body.innerText);
  ok("tab " + (i + 1) + " keeps its job", !/Lỗi:/.test(b) && /Dừng, giữ|xếp hàng|Phương án/.test(b));
}
for (const t of tabs)
  await t.evaluate(() =>
    [...document.querySelectorAll("button")].find((b) => /Dừng, giữ|^Hủy$/.test(b.innerText.trim()))?.click(),
  );
await sleep(800);
process.exit(process.exitCode || 0);
