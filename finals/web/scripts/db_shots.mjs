// History / versions / compare / shared page in all three styles at 1280 and 390 px, plus reopening a stored ratio run.
// Needs a server with the database (fake engine is enough). Env APP, SHOTS. Prints what it saw and saves screenshots.
import puppeteer from "puppeteer-core";
const APP = process.env.APP, OUT = process.env.SHOTS; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const clickText = (p, sel, t) => p.evaluate((sel, t) => { const e = [...document.querySelectorAll(sel)].find((x) => x.textContent.includes(t) && x.offsetParent !== null); e?.click(); return !!e; }, sel, t);
const ONLY = process.env.ONLY ? process.env.ONLY.split(",") : null;
for (const [w, h] of [[1280, 800], [390, 844]]) for (const style of ["studio", "blueprint", "atelier"]) {
  if (ONLY && !ONLY.includes(style + "-" + w)) continue;
  const ctx = await b.createBrowserContext(); const p = await ctx.newPage(); await p.setViewport({ width: w, height: h }); const errs = []; p.on("pageerror", (e) => errs.push(e.message));
  const tag = `${style}-${w}`; const shot = (n) => p.screenshot({ path: `${OUT}/db-${n}-${tag}.png` });
  try {
    await p.goto(`${APP}?style=${style}`, { waitUntil: "networkidle0" });
    await p.evaluate(() => sessionStorage.setItem("cutplan.session.v1", JSON.stringify({ input: null, inputName: "", settings: { mode: "free", pieceRot: {}, limits: { max_layers: { auto: true, value: "" }, max_sets: { auto: true, value: "" }, max_length: { auto: true, value: "" } }, timeBudget: 0.2 }, planJob: null, ratioJob: null }))); await p.reload({ waitUntil: "networkidle0" });
    await clickText(p, "button", "228"); await sleep(700); await p.waitForSelector('[data-testid="run"]'); await p.click('[data-testid="run"]'); await p.waitForSelector('[data-testid="edit-marker"]', { timeout: 60000 }); await sleep(700);
    await p.click('[data-testid="edit-marker"]'); await p.waitForSelector('[data-testid="editor"] canvas'); await sleep(900);
    const c = await p.$('[data-testid="editor"] canvas'); const bb = await c.boundingBox(); let ok = false;
    outer: for (let fy = 0.3; fy < 0.8; fy += 0.025) for (let fx = 0.03; fx < 0.98; fx += 0.013) { await p.mouse.click(bb.x + bb.width * fx, bb.y + bb.height * fy); await sleep(30); const t = await p.evaluate(() => document.querySelector('[data-testid="editor"]').innerText); if (/cỡ \w+, bộ|\d+ chi tiết/.test(t)) { ok = true; break outer; } }
    if (ok) { await p.keyboard.press("ArrowRight"); await p.type('[data-testid="version-note"]', "dời tay 1 mm").catch(() => {}); await p.click('[data-testid="save-edit"]'); await sleep(1500); }
    await shot("1versions");
    await clickText(p, "button", "Giác theo cỡ"); await sleep(500); await clickText(p, "button", "Tự nhập"); await sleep(300);
    await p.type("#cnt-S", "1").catch(() => {}); await p.click('[data-testid="run-ratio"]'); await p.waitForFunction(() => !document.querySelector('[data-testid="ratio-busy"]') && document.querySelector('[data-testid="ratio-result"]'), { timeout: 60000 }).catch(() => {}); await sleep(500);
    await p.click('[data-testid="history"]'); await p.waitForSelector('[data-testid="order-row"]'); await sleep(500); await shot("2list");
    await p.click('[data-testid="open-order"]'); await p.waitForSelector('[data-testid="job-row"]'); await sleep(400); await shot("3order");
    await p.click('[data-testid="to-compare"]'); await p.waitForSelector('[data-testid="compare-row"]'); await sleep(400); await shot("4compare");
    await clickText(p, '[data-testid="compare-row"] button', "Chia sẻ"); await p.waitForSelector('[data-testid="share-create"]'); await p.click('[data-testid="share-create"]'); await p.waitForSelector('[data-testid="share-link"]'); await sleep(300); await shot("5share");
    const link = await p.$eval('[data-testid="share-link"]', (e) => e.value);
    const p2 = await ctx.newPage(); await p2.setViewport({ width: w, height: h }); await p2.goto(link.replace("/#", "/?style=" + style + "#"), { waitUntil: "networkidle0" }); await sleep(900); await p2.screenshot({ path: `${OUT}/db-6shared-${tag}.png` }); await p2.close();
    await p.click('[data-testid="history-back"]'); await p.waitForSelector('[data-testid="job-row"]');
    const rows = await p.$$eval('[data-testid="job-row"]', (e) => e.map((x) => x.innerText.includes("Giác theo cỡ"))); const idx = rows.findIndex(Boolean); let ratioOk = "no ratio job";
    if (idx >= 0) { const btns = await p.$$('[data-testid="job-row"]'); const btn = await btns[idx].$('[data-testid="reopen-job"]'); if (btn) { await btn.click(); await sleep(1500); ratioOk = (await p.$('[data-testid="ratio-result"]')) ? "ratio result shown" : "ratio result MISSING"; await shot("7ratio-reopened"); } else ratioOk = "no reopen button on ratio job"; }
    console.log(tag, "|", ratioOk, "| page errors", errs.length, errs.slice(0, 2).join(" / "));
  } catch (e) { console.log(tag, "FAILED", e.message.slice(0, 160)); await shot("fail").catch(() => {}); }
  await ctx.close();
}
await b.close();
