// Session B: manual editor on a real plan: delete/add back, lock all but one, drag onto others, renest, save, export, check tab.
import { page, shot, sleep, T, clickText, text, boot, pickSample, waitDownload, clearDl, done, DL } from "./e2e_lib.mjs";
import fs from "node:fs";
const finish = async (ms = 70000) => { await page.waitForSelector('[data-testid="plan-row"]', { timeout: ms }); await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: ms }); await sleep(500); };
const exportJson = async (tag) => { clearDl(/ketqua/); await clickText("button", "File kết quả JSON"); const f = await waitDownload(/ketqua\.json$/); fs.copyFileSync(f, `${DL}/${tag}.json`); fs.rmSync(f); };
const canvasBox = async () => { const c = await page.$('[data-testid="editor"] canvas'); return c.boundingBox(); };
const selText = () => page.evaluate(() => { const h = [...document.querySelectorAll('[data-testid="editor"] .h-sec')].find((e) => e.textContent === "Đang chọn"); return h ? h.parentElement.innerText : ""; });
/** click grid points of the canvas until a piece gets selected; skip points listed in `avoid` (px) */
async function pickPiece(avoid = [], clickOpts = {}) {
  const b = await canvasBox();
  for (let fy = 0.2; fy < 0.95; fy += 0.07) for (let fx = 0.08; fx < 0.98; fx += 0.037) {
    const x = b.x + b.width * fx, y = b.y + b.height * fy; if (avoid.some(([ax, ay]) => Math.hypot(ax - x, ay - y) < 25)) continue;
    await page.mouse.click(x, y, clickOpts); await sleep(40); const t = await selText(); if (/cỡ/.test(t) && !/chi tiết$/.test(t.trim())) return [x, y, t];
  }
  throw new Error("no piece found");
}
const E = (k) => page.evaluate((k) => document.querySelector('[data-testid="editor"]').innerText, k);
await boot(0.4);
await T("plan 228 free for editing", async () => { await pickSample("228"); await clickText("label", "Tự do"); await page.click('[data-testid="run"]'); await finish(); await exportJson("edit_base"); });
await T("open editor, delete piece shows missing warning, add back", async () => {
  await page.click('[data-testid="edit-marker"]'); await page.waitForSelector('[data-testid="editor"]'); await sleep(800); await shot("B1-editor");
  const [x, y, t] = await pickPiece(); await page.keyboard.press("Delete"); await sleep(300);
  const banner = await page.$('[data-testid="missing-banner"]'); if (!banner) throw new Error("no missing banner after delete");
  await shot("B2-deleted"); await page.click('[data-testid="restore"]'); await sleep(300);
  if (await page.$('[data-testid="missing-banner"]')) throw new Error("banner still shown after add back");
  return t.replace(/\s+/g, " ");
});
await T("delete then let software place it (renest)", async () => {
  const [x, y] = await pickPiece(); await page.keyboard.press("Delete"); await sleep(200); if (!(await page.$('[data-testid="missing-banner"]'))) throw new Error("no banner");
  await page.click('[data-testid="renest"]'); await page.waitForFunction(() => !document.querySelector('[data-testid="missing-banner"]') || document.querySelector('[data-testid="editor-msg"]'), { timeout: 60000 }); await sleep(600); await shot("B3-renest-missing");
  const msg = await page.$('[data-testid="editor-msg"]'); if (msg) throw new Error("renest error: " + (await msg.evaluate((e) => e.innerText)));
});
await T("delta panel present", async () => { const t = await text('[data-testid="delta"]'); return t.replace(/\s+/g, " "); });
await T("lock all but one, drag it onto others, renest, save, export", async () => {
  await page.keyboard.down("Control"); await page.keyboard.press("a"); await page.keyboard.up("Control"); await sleep(100); await page.keyboard.press("l"); await sleep(200);
  await page.keyboard.press("Escape"); await sleep(100);
  const [x, y, t] = await pickPiece(); await page.keyboard.press("l"); await sleep(150);   // unlock that one piece
  await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + 60, y + 5, { steps: 6 }); await page.mouse.move(x + 90, y + 20, { steps: 6 }); await sleep(100); await shot("B4-dragging"); await page.mouse.up(); await sleep(300);
  await shot("B5-dropped"); const info = await E(); const over = /Chồng lấn\s*\n?\s*(\d+)/.exec(info);
  await page.click('[data-testid="renest"]'); await page.waitForFunction(() => document.querySelector('[data-testid="editor-msg"]') || !document.querySelector('[data-testid="renest"]').disabled && !document.body.innerText.includes("Giác lại phần chưa khóa"), { timeout: 60000 }); await sleep(800); await shot("B6-after-renest");
  const msg = await page.$('[data-testid="editor-msg"]'); if (msg) throw new Error("renest error: " + (await msg.evaluate((e) => e.innerText)).replace(/\s+/g, " "));
  await page.click('[data-testid="save-edit"]'); await sleep(2500); await exportJson("edit_after"); return "overlap before renest: " + (over ? over[0].replace(/\s+/g, " ") : "none");
});
await done();
