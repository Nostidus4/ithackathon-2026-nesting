import { page, browser, shot, sleep, clickText, T, logs, URL_ } from "./drive.mjs";
await page.goto(URL_); await sleep(600);
await page.select("select", "228"); await page.waitForSelector("#w-ro");
await T("big marker plan", async () => {
  await page.evaluate(() => { const row = [...document.querySelectorAll("section")].find((s) => s.textContent.includes("3. Giới hạn")); const d = [...row.querySelectorAll("div")].find((x) => x.firstElementChild?.firstElementChild?.textContent === "Số bộ tối đa / sơ đồ"); [...d.querySelectorAll("button")].find((b) => b.textContent === "Nhập").click(); });
  await sleep(100); await page.type('input[aria-label="Số bộ tối đa / sơ đồ"]', "20");
  await page.click('[data-testid="run"]'); await page.waitForSelector('[data-testid="plan-row"]', { timeout: 20000 }); await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: 20000 }); await sleep(500);
  const rows = await page.$$eval('[data-testid="plan-row"]', (r) => r.map((x) => x.innerText.replace(/\s+/g, " ").slice(0, 80))); console.log(rows.join("\n"));
  await clickText("td", "20 bộ"); await sleep(600);
  await page.evaluate(() => document.querySelector("main").scrollTo(0, 1100)); await sleep(500); await shot("40-big-detail");
});
await T("open editor big + fps", async () => {
  await clickText("button", "Chỉnh tay"); await page.waitForSelector('[data-testid="editor"]'); await sleep(800); await shot("41-big-editor");
  const info = await page.evaluate(() => document.querySelector('[data-testid="editor"] aside').innerText.split("\n").slice(0, 8).join(" | ")); console.log(info);
  await page.evaluate(() => { window.__f = []; let last = performance.now(); const tick = (t) => { window.__f.push(t - last); last = t; window.__r = requestAnimationFrame(tick); }; window.__r = requestAnimationFrame(tick); });
  await page.mouse.move(80, 440); for (let i = 0; i < 3; i++) { await page.mouse.wheel({ deltaY: -100 }); await sleep(30); }
  await shot("42-big-zoomed");
  await page.evaluate(() => { window.__f = []; });
  await page.mouse.move(120, 440); await page.mouse.down(); for (let i = 0; i < 60; i++) { await page.mouse.move(120 + i * 6, 440 + i); await sleep(10); } await shot("43-big-dragging"); await page.mouse.up(); await sleep(300);
  console.log((await page.evaluate(() => document.querySelector('[data-testid="editor"] aside').innerText.split("\n").slice(0, 8).join(" | "))));
  const f = await page.evaluate(() => { cancelAnimationFrame(window.__r); const a = window.__f.slice(5); a.sort((x, y) => x - y); return { n: a.length, med: a[Math.floor(a.length / 2)], p95: a[Math.floor(a.length * 0.95)], max: a[a.length - 1] }; }); console.log("frame ms", JSON.stringify(f));
});
await browser.close(); console.log(logs.join("\n"));
