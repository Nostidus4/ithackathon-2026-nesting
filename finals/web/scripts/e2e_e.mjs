// Session E: saved history. Needs a server with the database (a fake engine is enough): APP=http://localhost:8801 node scripts/e2e_e.mjs
import { page, browser, shot, sleep, T, clickText, text, boot, pickSample, done, URL_ } from "./e2e_lib.mjs";
const must = (c, m) => {
  if (!c) throw new Error(m);
};
const q = (s) => page.$(s);
await boot(0.2);
let token = null;
await T("plan runs and is stored", async () => {
  await pickSample("228");
  await page.click('[data-testid="run"]');
  await page.waitForSelector('[data-testid="plan-row"]', { timeout: 90000 });
  await page.waitForSelector('[data-testid="edit-marker"]', { timeout: 90000 });
  await sleep(600);
});
await T("empty-state-free history lists the order", async () => {
  await page.click('[data-testid="history"]');
  await page.waitForSelector('[data-testid="order-row"]', { timeout: 8000 });
  await shot("E1-history");
  const t = await text('[data-testid="history-list"]');
  must(/tính lại từ đầu|không dùng lại/.test(t), "no recompute note");
  must(/lượt tính/.test(t), t.slice(0, 200));
  must(/ngày|\d{2}\/\d{2}\/\d{4}/.test(t), "no date");
  await page.keyboard.press("Escape");
  await sleep(400);
});
await T("save edit stores a version with name and note", async () => {
  await page.click('[data-testid="edit-marker"]');
  await page.waitForSelector('[data-testid="editor"] canvas');
  await sleep(900);
  const c = await page.$('[data-testid="editor"] canvas');
  const b = await c.boundingBox();
  let ok = false;
  outer: for (let fy = 0.45; fy < 0.72; fy += 0.025)
    for (let fx = 0.03; fx < 0.98; fx += 0.013) {
      await page.mouse.click(b.x + b.width * fx, b.y + b.height * fy);
      await sleep(40);
      const t = await page.evaluate(() => document.querySelector('[data-testid="editor"]').innerText);
      if (/cỡ \w+, bộ|\d+ chi tiết/.test(t)) {
        ok = true;
        break outer;
      }
    }
  must(ok, "no piece");
  await page.keyboard.press("ArrowRight");
  await sleep(200);
  await page.type('[data-testid="version-name"]', "Bản thử");
  await page.type('[data-testid="version-note"]', "dời tay 1 mm");
  await page.click('[data-testid="save-edit"]');
  await page.waitForSelector(".toast", { timeout: 10000 });
  const t = await page.$eval(".toast", (e) => e.innerText);
  must(/Đã lưu bản V1/.test(t), t);
  await sleep(500);
  await page.waitForSelector('[data-testid="saved-versions"]', { timeout: 8000 });
  const v = await text('[data-testid="saved-versions"]');
  must(
    /Bản thử/.test(v) && /dời tay 1 mm/.test(v) && /Hợp lệ theo máy chủ|Chưa hợp lệ/.test(v),
    v.replace(/\n/g, " | ").slice(0, 200),
  ); // on a tight real layout a 1 mm nudge may overlap: the server then says so, which is the point await shot("E2-versions");
});
await T("order view: jobs with dates, compare marks the best", async () => {
  await page.click('[data-testid="history"]');
  await page.waitForSelector('[data-testid="open-order"]');
  await page.click('[data-testid="open-order"]');
  await page.waitForSelector('[data-testid="job-row"]');
  await shot("E3-order");
  await page.click('[data-testid="to-compare"]');
  await page.waitForSelector('[data-testid="compare-row"]');
  await sleep(300);
  const n = await page.$$eval('[data-testid="compare-row"]', (e) => e.length);
  const best = await page.$$eval('[data-testid="compare-row"][data-best="1"]', (e) => e.length);
  must(n >= 2 && best === 1, `rows ${n} best ${best}`);
  await shot("E4-compare");
  return `${n} rows`;
});
await T("share link opens read-only without a cookie, revoke closes it", async () => {
  await clickText('[data-testid="compare-row"] button', "Chia sẻ");
  await page.waitForSelector('[data-testid="share-create"]');
  await page.click('[data-testid="share-create"]');
  await page.waitForSelector('[data-testid="share-link"]');
  const link = await page.$eval('[data-testid="share-link"]', (e) => e.value);
  token = link.split("/xem/")[1];
  must(token, link);
  await shot("E5-share");
  const ctx = await browser.createBrowserContext();
  const p2 = await ctx.newPage();
  await p2.goto(link, { waitUntil: "networkidle0" });
  await p2.waitForSelector('[data-testid="shared-view"] canvas', { timeout: 10000 });
  const t = await p2.$eval('[data-testid="shared-view"]', (e) => e.innerText);
  must(/Chỉ xem/.test(t), t.slice(0, 100));
  await p2.screenshot({ path: (process.env.SHOTS || "/tmp") + "/E6-shared.png" });
  await page.click('[data-testid="share-revoke"]');
  await sleep(800);
  await p2.reload({ waitUntil: "networkidle0" });
  await sleep(500);
  const t2 = await p2.$eval("main", (e) => e.innerText);
  must(/không còn hiệu lực|thu hồi/.test(t2), t2.slice(0, 120));
  await ctx.close();
});
await T("reopen a stored run, dated and not recomputed", async () => {
  await page.click('[data-testid="history-back"]');
  await page.waitForSelector('[data-testid="job-row"]');
  await page.click('[data-testid="reopen-job"]');
  await sleep(1200);
  const toast = await page.$$eval(".toast", (e) => e.map((x) => x.innerText).join(" ")).catch(() => "");
  must(/kết quả đã lưu lúc/.test(toast), "toast: " + toast);
  await page.waitForSelector('[data-testid="plan-row"]', { timeout: 8000 });
  await shot("E7-reopened");
});
await T("rename, delete with undo, then really delete", async () => {
  await page.click('[data-testid="history"]');
  await page.waitForSelector('[data-testid="order-row"]');
  await page.click('[aria-label="Đổi tên đơn hàng"]');
  await page.keyboard.down("Control");
  await page.keyboard.press("a");
  await page.keyboard.up("Control");
  await page.keyboard.type("Đơn thử đổi tên");
  await page.keyboard.press("Enter");
  await sleep(800);
  must(/Đơn thử đổi tên/.test(await text('[data-testid="order-list"]')), "rename");
  await clickText('[data-testid="order-row"] button', "Xóa");
  await page.waitForSelector('[data-testid="undo-row"]');
  await shot("E8-undo");
  await page.click('[data-testid="undo"]');
  await sleep(300);
  must(await q('[data-testid="order-row"]'), "undo failed");
  await clickText('[data-testid="order-row"] button', "Xóa");
  await page.waitForSelector('[data-testid="undo-row"]');
  await sleep(7500);
  await page
    .waitForSelector('[data-testid="history-list"] [data-testid="order-list"]', { hidden: true, timeout: 4000 })
    .catch(() => {});
  must(!(await q('[data-testid="order-row"]')), "still listed after delay");
});
await T("wipe all data needs in-page confirmation", async () => {
  await page.click('[data-testid="wipe"]');
  await page.waitForSelector('[data-testid="wipe-confirm"]');
  await shot("E9-wipe");
  await page.click('[data-testid="wipe-yes"]');
  await sleep(1200);
  const me = await page.evaluate(async () => (await fetch("/api/me")).json());
  must(me.stored.orders === 0 && me.stored.jobs === 0, JSON.stringify(me));
  must(/Chưa có gì được lưu/.test(await text('[data-testid="history-list"]')), "no empty state");
});
await done();
