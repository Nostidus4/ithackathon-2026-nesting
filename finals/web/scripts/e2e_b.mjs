// Session B: manual editor on a real plan: delete/add back, lock all but one, drag onto others, renest, save, export, check tab.
import {
  page,
  shot,
  sleep,
  T,
  clickText,
  text,
  boot,
  pickSample,
  waitDownload,
  clearDl,
  done,
  DL,
} from "./e2e_lib.mjs";
import fs from "node:fs";
const finish = async (ms = 70000) => {
  await page.waitForSelector('[data-testid="plan-row"]', { timeout: ms });
  await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: ms });
  await sleep(500);
};
const exportJson = async (tag) => {
  clearDl(/ketqua/);
  await clickText("button", "File kết quả JSON");
  const f = await waitDownload(/ketqua\.json$/);
  fs.copyFileSync(f, `${DL}/${tag}.json`);
  fs.rmSync(f);
};
const canvasBox = async () => {
  const c = await page.$('[data-testid="editor"] canvas');
  return c.boundingBox();
};
const selText = () =>
  page.evaluate(() => {
    const h = [...document.querySelectorAll('[data-testid="editor"] .h-sec')].find(
      (e) => e.textContent === "Đang chọn",
    );
    return h ? h.parentElement.innerText : "";
  });
/** click grid points of the canvas until a piece gets selected; skip points listed in `avoid` (px) */
async function pickPiece(avoid = [], clickOpts = {}) {
  const b = await canvasBox();
  for (let fy = 0.2; fy < 0.95; fy += 0.07)
    for (let fx = 0.08; fx < 0.98; fx += 0.037) {
      const x = b.x + b.width * fx,
        y = b.y + b.height * fy;
      if (avoid.some(([ax, ay]) => Math.hypot(ax - x, ay - y) < 25)) continue;
      await page.mouse.click(x, y, clickOpts);
      await sleep(40);
      const t = await selText();
      if (/cỡ \w+, bộ|\d+ chi tiết/.test(t)) return [x, y, t];
    }
  throw new Error("no piece found");
}
const E = (k) => page.evaluate((k) => document.querySelector('[data-testid="editor"]').innerText, k);
const MODE = process.env.MODE || "free";
const MODE_LABEL = { one_way: "Tất cả 1 chiều", per_set: "Mỗi bộ 1 chiều", free: "Tự do" }[MODE];
const openEditor = async () => {
  if (!(await page.$('[data-testid="edit-marker"]'))) {
    await clickText("button,a", "Mở sơ đồ");
    await sleep(800);
  }
  await page.click('[data-testid="edit-marker"]');
  await page.waitForSelector('[data-testid="editor"]');
  await sleep(900);
};
const renestDone = () =>
  page.waitForFunction(
    () =>
      document.querySelector('[data-testid="editor-msg"]') ||
      (!document.body.innerText.includes("Giác lại phần chưa khóa") &&
        !document.querySelector('[data-testid="renest"]')?.disabled),
    { timeout: 70000 },
  );
const saveClose = async () => {
  await page.click('[data-testid="save-edit"]');
  await sleep(3000);
};
await boot(0.4);
await T(`plan 228 ${MODE}`, async () => {
  await pickSample("228");
  await clickText("button", MODE_LABEL);
  await page.click('[data-testid="run"]');
  await finish();
  await exportJson(`edit_base_${MODE}`);
});
const wholeSet = async (on) => {
  await page.evaluate((on) => {
    const b = [...document.querySelectorAll("button")].find((x) => x.textContent.trim() === "Chọn cả bộ");
    if (b && (b.getAttribute("aria-pressed") === "true") !== on) b.click();
  }, on);
  await sleep(150);
};
const wholeOff = () => wholeSet(false);
await T("delete piece shows missing warning, add back", async () => {
  await openEditor();
  await shot(`B1-editor-${MODE}`);
  await wholeOff();
  const [x, y, t] = await pickPiece();
  await page.keyboard.press("Delete");
  await sleep(300);
  if (!(await page.$('[data-testid="missing-banner"]'))) throw new Error("no missing banner after delete");
  await shot(`B2-deleted-${MODE}`);
  await page.click('[data-testid="restore"]');
  await sleep(300);
  if (await page.$('[data-testid="missing-banner"]')) throw new Error("banner still shown after add back");
  return t.replace(/\s+/g, " ");
});
await T("deleting a whole set warns and blocks saving", async () => {
  await wholeSet(true);
  await pickPiece();
  await page.keyboard.press("Delete");
  await sleep(300);
  if (!(await page.$('[data-testid="vanished-banner"]'))) throw new Error("no vanished-set banner");
  const dis = await page.$eval('[data-testid="save-edit"]', (b) => b.disabled);
  if (!dis) throw new Error("save not blocked");
  await shot(`B3-vanished-${MODE}`);
  await clickText('[data-testid="vanished-banner"] button', "Thêm lại");
  await sleep(300);
  await wholeSet(false);
  await page.keyboard.press("Escape");
  if (await page.$('[data-testid="vanished-banner"]')) throw new Error("banner still there after restore");
});
await T("lock all but one, drag it onto others, renest", async () => {
  await page.evaluate(() => document.activeElement?.blur());
  await page.keyboard.down("Control");
  await page.keyboard.press("a");
  await page.keyboard.up("Control");
  await sleep(100);
  await page.keyboard.press("l");
  await sleep(200);
  await page.keyboard.press("Escape");
  await sleep(100);
  const [x, y] = await pickPiece();
  await page.keyboard.press("l");
  await sleep(150);
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 60, y + 5, { steps: 6 });
  await page.mouse.move(x + 90, y + 20, { steps: 6 });
  await sleep(100);
  await page.mouse.up();
  await sleep(300);
  await shot(`B5-dropped-${MODE}`);
  const over = /Chồng lấn\s*\n?\s*(\d+)/.exec(await E());
  await page.click('[data-testid="renest"]');
  await renestDone();
  await sleep(800);
  await shot(`B6-renested-${MODE}`);
  const msg = await page.$('[data-testid="editor-msg"]');
  if (msg) throw new Error("renest error: " + (await msg.evaluate((e) => e.innerText)).replace(/\s+/g, " "));
  await saveClose();
  await exportJson(`edit_locked_${MODE}`);
  return "overlap before renest: " + (over ? over[0].replace(/\s+/g, " ") : "none");
});
await T("delete a piece and let the software place it", async () => {
  await openEditor();
  await wholeOff();
  await pickPiece();
  await page.keyboard.press("Delete");
  await sleep(200);
  if (!(await page.$('[data-testid="missing-banner"]'))) throw new Error("no banner");
  await page.click('[data-testid="renest"]');
  await renestDone();
  await sleep(800);
  await shot(`B7-placed-${MODE}`);
  const msg = await page.$('[data-testid="editor-msg"]');
  if (msg) throw new Error("renest error: " + (await msg.evaluate((e) => e.innerText)).replace(/\s+/g, " "));
  if (await page.$('[data-testid="missing-banner"]')) throw new Error("piece still missing after renest");
  const d = await text('[data-testid="delta"]');
  await saveClose();
  await exportJson(`edit_placed_${MODE}`);
  return d.replace(/\s+/g, " ");
});
await done();
