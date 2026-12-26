import { page, boot, pickSample, shot, T, done, sleep, browser } from "./e2e_lib.mjs";
await page.setViewport({ width: 1440, height: 900 }); await boot(1); await shot("1landing");
await T("run", async () => { await pickSample("282626"); await shot("2loaded"); await page.click("[data-testid=run]"); await sleep(12000); await shot("3running"); await page.waitForFunction(() => !document.querySelector("[data-testid=run]").innerText.includes("Đang"), { timeout: 120000 }); await sleep(1500); await shot("4result"); });
await T("detail", async () => { await page.evaluate(() => [...document.querySelectorAll("button,a")].find((b) => b.innerText.includes("Mở sơ đồ")).click()); await sleep(1500); await shot("5detail"); });
await T("editor", async () => { await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => /chỉnh/i.test(b.innerText) && b.offsetParent && !b.innerText.includes("Mở sơ đồ để")).click()); await sleep(2000); await shot("6editor"); await page.keyboard.press("Escape"); await sleep(600); });
await T("ratio", async () => { await page.evaluate(() => [...document.querySelectorAll("button,a")].find((b) => b.innerText.trim() === "Giác theo cỡ").click()); await sleep(1200); await shot("7ratio"); });
await T("check", async () => { await page.evaluate(() => [...document.querySelectorAll("button,a")].find((b) => b.innerText.trim() === "Kiểm tra file").click()); await sleep(1200); await shot("8check"); });
await T("history", async () => { await page.click("[data-testid=history]"); await sleep(1500); await shot("9history"); });
await done();
