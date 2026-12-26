// Assistant e2e on the real server in basic mode (no key): APP=http://127.0.0.1:8795 SHOTS=... node scripts/assistant.mjs
import { page, shot, sleep, T, clickText, boot, done } from "./e2e_lib.mjs";
const pickSample = async (name) => { await page.waitForSelector("button"); await page.evaluate((n) => { const b = [...document.querySelectorAll("button,[role=button],a")].find((e) => e.textContent.trim().startsWith(n)); if (!b) throw new Error("no sample card " + n); b.click(); }, name); await page.waitForSelector('[data-testid="assistant"]', { timeout: 8000 }); if (!(await page.$('[data-testid="assistant-privacy"]'))) await page.click('[data-testid="assistant-toggle"]'); await sleep(300); };
const clear = async (sel) => { await page.click(sel, { clickCount: 3 }); await page.keyboard.press("Backspace"); await sleep(200); };
const must = (c, m) => { if (!c) throw new Error(m); };
const send = async (t) => { await page.click('[data-testid="assistant-text"]', { clickCount: 3 }); await page.keyboard.press("Backspace"); await page.type('[data-testid="assistant-text"]', t); await page.keyboard.press("Enter"); await page.waitForSelector('[data-testid="assistant-proposal"]', { timeout: 8000 }); };
const val = (sel) => page.$eval(sel, (e) => e.innerText);
const PART = process.env.PART || "all";   // "ui": no solver; "ask": runs one solve (wrap in experiments/with_lock.py)
await boot(0.15);
if (PART !== "ask") {
await T("assistant visible, basic mode, privacy note", async () => {
  await pickSample("228"); await page.waitForSelector('[data-testid="assistant"]'); await shot("S0-start");
  const t = await val('[data-testid="assistant"]'); must(t.includes("Cơ bản"), "no basic label"); must(await page.$('[data-testid="assistant-ai-switch"]') === null, "switch visible without key");
  must((await val('[data-testid="assistant-privacy"]')).includes("không gửi dữ liệu ra ngoài"), "privacy text");
});
await T("demo sentence -> proposal -> confirm -> settings changed", async () => {
  const before = await page.$$eval("input", (els) => els.map((e) => e.value));
  await send("Bàn cắt 8 mét, tối đa 80 lớp, mỗi sơ đồ không quá 6 bộ, cho xoay tự do, chạy 1 phút"); await shot("S1-proposal");
  const p = await val('[data-testid="assistant-proposal"]'); must(p.includes("8 m (8000 mm)") && p.includes("80 lớp") && p.includes("6 bộ") && p.includes("1 phút"), "proposal rows: " + p);
  const mid = await page.$$eval("input", (els) => els.map((e) => e.value)); must(JSON.stringify(before) === JSON.stringify(mid), "applied before confirmation");
  must(await page.evaluate(() => document.activeElement?.dataset?.testid === "assistant-apply"), "focus not on Apply (keyboard)");
  await page.keyboard.press("Enter"); await page.waitForSelector('[data-testid="assistant-applied"]'); await sleep(300); await shot("S2-applied");
  const after = await page.$$eval("input", (els) => els.map((e) => e.value)); must(after.includes("8000") && after.includes("80") && after.includes("6"), "settings not filled: " + after.join("|"));
});
await T("contradiction asks one question, applies nothing", async () => {
  await send("Bàn cắt 8 mét hoặc 9 mét"); must(await page.$('[data-testid="assistant-question"]'), "no question"); must(!(await page.$('[data-testid="assistant-apply"]')), "apply offered"); await shot("S3-question");
});
await T("cloth width explained, not changed", async () => {
  await send("đổi khổ vải sang 1800 mm"); const p = await val('[data-testid="assistant-proposal"]'); must(p.includes("Khổ vải cố định"), p); await shot("S4-width");
});
await T("example chip sends", async () => {
  await clear('[data-testid="assistant-text"]'); await clickText('[data-testid="assistant-example"]', "Mỗi bộ 1 chiều"); await page.waitForSelector('[data-testid="assistant-proposal"]'); must((await val('[data-testid="assistant-proposal"]')).includes("9 m"), "chip");
});
}
if (PART !== "ui") {
await T("ask tab disabled before a result, then answers after run", async () => {
  await pickSample("228"); await page.waitForSelector('[data-testid="assistant"]');
  await clickText("button", "Hỏi về kết quả"); must(await page.$eval('[data-testid="assistant-q"]', (e) => e.disabled), "should be disabled"); await shot("S5-ask-disabled");
  await page.click('[data-testid="run"]'); await page.waitForSelector('[data-testid="plan-row"]', { timeout: 60000 }); await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: 60000 }); await sleep(500);
  for (const [i, q] of ["Vì sao chọn?", "Phương án 2 khác gì?", "Sơ đồ phí vải nhất?"].entries()) {
    await clear('[data-testid="assistant-q"]'); await clickText('[data-testid="assistant-example"]', q); await page.waitForFunction((n) => document.querySelector('[data-testid="assistant-answer"]')?.innerText.length > 20, { timeout: 8000 }, i); await sleep(300);
    const a = await val('[data-testid="assistant-answer"]'); console.log("   Q:", q, "\n   A:", a.replace(/\n/g, " | ")); must(/\d/.test(a), "no numbers"); await shot(`S6-answer-${i}`);
  }
});
}
await done();
