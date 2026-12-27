// Session C (no solver needed): check-file tab, malformed files, reload.
import { page, shot, sleep, T, clickText, text, boot, done } from "./e2e_lib.mjs";
const FILES = process.env.FILES || "/tmp";
const upload = async (idx, f) => {
  const ins = await page.$$('input[type="file"]');
  await ins[idx].uploadFile(f);
  await sleep(300);
};
await boot(0.4);
await page.click('[data-testid="tab-check"]');
await sleep(300);
const errsText = () => page.$$eval('[role="alert"]', (e) => e.map((x) => x.innerText).join(" | "));
await T("check: ok result", async () => {
  await upload(0, process.env.INPUT);
  await upload(1, process.env.RESULT_OK);
  await clickText("button", "Tự do");
  await page.click('[data-testid="run-check"]');
  await page.waitForSelector('[data-testid="check-result"]');
  const t = await text('[data-testid="check-result"]');
  if (!/Hợp lệ/.test(t) || /Không hợp lệ/.test(t)) throw new Error(t.slice(0, 200));
  await shot("C1-ok");
});
await T("check: bad result shows errors", async () => {
  await upload(1, process.env.RESULT_BAD);
  await page.click('[data-testid="run-check"]');
  await sleep(1500);
  const t = await text('[data-testid="check-result"]');
  if (!/Không hợp lệ/.test(t)) throw new Error(t.slice(0, 200));
  await shot("C2-bad");
  return t.replace(/\s+/g, " ").slice(0, 160);
});
await T("check: not JSON", async () => {
  await upload(1, process.env.BROKEN);
  const e = await errsText();
  if (!/không phải JSON/.test(e)) throw new Error(e);
});
await T("check: wrong structure input", async () => {
  await upload(0, process.env.BADINPUT);
  const e = await errsText();
  if (!e) throw new Error("no error shown");
  return e.slice(0, 120);
});
await done();
