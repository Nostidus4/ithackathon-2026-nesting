import { page, browser, shot, sleep, clickText, T, logs, URL_ } from "./drive.mjs";
const SP = "/private/tmp/claude-501/s/290663003661/scratchpad";
await page.goto(URL_); await sleep(600);
await T("input errors: malformed", async () => {
  await clickText("button", "Dán nội dung JSON"); await page.type("textarea", '{"W": 1500, "order": {"S": 10,, }'); await clickText("button", "Đọc dữ liệu"); await sleep(200); await shot("20-err-malformed");
  const t = await page.evaluate(() => document.querySelector('[role="alert"]')?.innerText); if (!t || !/Không đọc được JSON/.test(t)) throw new Error(t);
});
await T("input errors: bad shape file", async () => {
  const [fc] = await Promise.all([page.waitForFileChooser(), page.click('[role="button"]')]); await fc.accept([SP + "/badshape.json"]); await sleep(300); await shot("21-err-shape");
  const t = await page.evaluate(() => document.querySelector('[role="alert"]')?.innerText); if (!/W \(khổ vải\)/.test(t)) throw new Error(t);
});
await T("missing pieces warning", async () => {
  const [fc] = await Promise.all([page.waitForFileChooser(), page.click('[role="button"]')]); await fc.accept([SP + "/missing_pieces.json"]); await page.waitForSelector('[data-testid="set-warning"]'); await sleep(200);
  await page.evaluate(() => document.querySelector("aside").scrollTo(0, 300)); await shot("22-missing-warning");
});
await T("ratio tab manual", async () => {
  await page.select("select", "228"); await sleep(300); await clickText("button", "Giác theo tỷ lệ cỡ");
  await clickText("button", "Tôi nhập số bộ"); await page.type("#cnt-S", "2"); await page.type("#cnt-M", "1"); await page.type("#cnt-XL", "1"); await page.click('[data-testid="run-ratio"]'); await page.waitForSelector('[data-testid="ratio-result"]', { timeout: 15000 }); await sleep(300); await shot("23-ratio-manual");
});
await T("ratio tab auto", async () => { await clickText("button", "Phần mềm gợi ý"); await page.click('[data-testid="run-ratio"]'); await sleep(2500); await shot("24-ratio-auto"); });
await T("check tab", async () => {
  await clickText("button", "Kiểm tra file"); await sleep(200);
  const inputs = await page.$$('main input[type="file"]');
  await page.evaluate(() => { const c = [...document.querySelectorAll("input[type=checkbox]")].find((x) => x.parentElement.textContent.includes("Dùng đơn hàng đang mở")); if (c) c.click(); });
  await sleep(200); const ins = await page.$$('main input[type="file"]');
  void inputs; await ins[0].uploadFile("/Users/mac/Documents/ITHackathon/finals/data/dev3-105-pcs.json"); await sleep(200);
  const ins2 = await page.$$('main input[type="file"]'); await ins2[ins2.length - 1].uploadFile(SP + "/dev3_result_ok.json"); await sleep(200);
  await page.click('[data-testid="run-check"]'); await page.waitForSelector('[data-testid="check-result"]'); await sleep(300); await shot("25-check-ok");
  const ins3 = await page.$$('main input[type="file"]'); await ins3[ins3.length - 1].uploadFile(SP + "/dev3_result_bad.json"); await sleep(200);
  await page.click('[data-testid="run-check"]'); await sleep(800); await shot("26-check-bad");
});
await browser.close(); console.log(logs.join("\n"));
