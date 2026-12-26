import { page, browser, shot, sleep, clickText, T, logs, URL_ } from "./drive.mjs";
await page.goto(URL_); await sleep(600);
await T("load sample", async () => { await page.select("select", "228"); await page.waitForSelector("#w-ro"); await sleep(300); await shot("01-input-loaded"); });
await T("run plan + stop", async () => {
  await page.click('[data-testid="run"]'); await page.waitForSelector('[data-testid="run-panel"]'); await sleep(3500); await shot("02-running");
  await page.click('[data-testid="stop"]'); await page.waitForSelector('[data-testid="plan-row"]', { timeout: 8000 }); await sleep(2500);
  const n = await page.$$eval('[data-testid="plan-row"]', (r) => r.length); console.log("plans:", n);
  await shot("03-plans");
});
await T("plan detail", async () => {
  await page.evaluate(() => document.querySelector("main").scrollTo(0, 560)); await sleep(300); await shot("04-detail-a");
  await page.evaluate(() => document.querySelector("main").scrollTo(0, 1300)); await sleep(300); await shot("05-detail-b");
});
await browser.close(); console.log(logs.join("\n"));
