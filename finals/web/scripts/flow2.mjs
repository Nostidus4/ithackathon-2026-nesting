import { page, browser, shot, sleep, clickText, T, logs, URL_ } from "./drive.mjs";
await page.goto(URL_); await sleep(600);
await page.select("select", "228"); await page.waitForSelector("#w-ro");
await T("free mode + rot modal", async () => {
  await clickText("label", "Tự do"); await clickText("button", "Góc xoay từng chi tiết"); await page.waitForSelector('[role="dialog"]');
  await page.select('select[aria-label="Áp BK cho mọi cỡ"]', "180"); await page.select('select[aria-label="DEM cỡ S"]', "0"); await sleep(200); await shot("06-rot-modal");
  await clickText("button", "Xong");
});
await T("limits input", async () => {
  const btns = await page.$$("section button"); void btns;
  await clickText("button", "Nhập"); await page.type('input[aria-label="Số lớp tối đa / bàn trải"]', "60"); await shot("07-limits");
});
await T("run + wait", async () => { await page.click('[data-testid="run"]'); await page.waitForSelector('[data-testid="plan-row"]', { timeout: 20000 }); await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: 20000 }); await sleep(500); });
await T("open editor", async () => { await clickText("button", "Chỉnh tay"); await page.waitForSelector('[data-testid="editor"]'); await sleep(500); await shot("08-editor"); });
await browser.close(); console.log(logs.join("\n"));
