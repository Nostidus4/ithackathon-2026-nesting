import { page, browser, shot, sleep, clickText, T, logs, URL_ } from "./drive.mjs";
await page.goto(URL_); await sleep(600);
await page.select("select", "228"); await page.waitForSelector("#w-ro");
const setLimit = async (label, val) => { await page.evaluate((label) => { const row = [...document.querySelectorAll("section")].find((s) => s.textContent.includes("3. Giới hạn")); const d = [...row.querySelectorAll("div")].find((x) => x.firstElementChild?.firstElementChild?.textContent === label); [...d.querySelectorAll("button")].find((b) => b.textContent === "Nhập").click(); }, label); await sleep(100); await page.type(`input[aria-label="${label}"]`, val); };
await T("infeasible via max_length", async () => {
  await setLimit("Chiều dài bàn cắt", "500"); await page.click('[data-testid="run"]'); await page.waitForSelector('[data-testid="job-error"]', { timeout: 15000 }); await sleep(300); await shot("30-infeasible");
});
await T("invalid limit input", async () => { await page.click('input[aria-label="Chiều dài bàn cắt"]', { clickCount: 3 }); await page.type('input[aria-label="Chiều dài bàn cắt"]', "abc"); await sleep(200); await shot("31-limit-invalid"); const dis = await page.$eval('[data-testid="run"]', (b) => b.disabled); if (!dis) throw new Error("run not disabled"); });
await T("user limits echoed", async () => {
  await page.click('input[aria-label="Chiều dài bàn cắt"]', { clickCount: 3 }); await page.type('input[aria-label="Chiều dài bàn cắt"]', "6000");
  await setLimit("Số lớp tối đa / bàn trải", "60"); await setLimit("Số bộ tối đa / sơ đồ", "2");
  await page.click('[data-testid="run"]'); await page.waitForSelector('[data-testid="plan-row"]', { timeout: 20000 }); await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: 20000 }); await sleep(500);
  await page.evaluate(() => document.querySelector("main").scrollTo(0, 900)); await sleep(300); await shot("32-user-limits");
  const t = await page.evaluate(() => document.querySelector('[data-testid="plan-detail"]').innerText); if (!/người dùng nhập/.test(t)) throw new Error("no user source");
});
await T("report", async () => {
  await page.evaluate(() => document.querySelector("main").scrollTo(0, 0)); await clickText("button", "Báo cáo Cutting Plan"); await page.waitForSelector('[data-testid="report"]'); await sleep(400); await shot("33-report");
  await page.emulateMediaType("print"); await sleep(300);
  await page.pdf({ path: new URL("../screenshots/report.pdf", import.meta.url).pathname, format: "A4", printBackground: true, margin: { top: "12mm", bottom: "12mm", left: "12mm", right: "12mm" } });
  await page.emulateMediaType("screen"); console.log("pdf saved");
});
await T("ai note", async () => { await clickText("button", "Đóng"); await clickText("button", "Minh bạch AI"); await sleep(200); await shot("34-ai-note"); });
await browser.close(); console.log(logs.join("\n"));
