// Session A: plan flows on the real server: free/per_set/one_way, stop early, infeasible, one-size, exports.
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
const MODES = { one_way: "Tất cả 1 chiều", per_set: "Mỗi bộ 1 chiều", free: "Tự do" };
const setMode = (m) => clickText("button", MODES[m]);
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
const ON = (process.env.ONLY || "free,per_set,one_way,stop").split(",");
await boot(0.4);
if (ON.includes("free"))
  await T("plan free sample 228 + live preview", async () => {
    await pickSample("228");
    await setMode("free");
    await page.click('[data-testid="run"]');
    await page.waitForSelector('[data-testid="run-panel"]', { timeout: 8000 });
    await sleep(9000);
    const pv = await page.$('[data-testid="preview"]');
    await shot("A1-running");
    if (!pv) throw new Error("no preview element while running");
    await finish();
    const n = await page.$$eval('[data-testid="plan-row"]', (r) => r.length);
    await shot("A1-done");
    await exportJson("free_228");
    return n + " plans";
  });
if (ON.includes("per_set"))
  await T("plan per_set 228 export", async () => {
    await setMode("per_set");
    await page.click('[data-testid="run"]');
    await finish();
    await exportJson("per_set_228");
  });
if (ON.includes("one_way"))
  await T("plan one_way 228 export", async () => {
    await setMode("one_way");
    await page.click('[data-testid="run"]');
    await finish();
    await exportJson("one_way_228");
  });
if (ON.includes("stop"))
  await T("stop early", async () => {
    await page.click('[data-testid="run"]');
    await sleep(7000);
    await page.click('[data-testid="stop"]');
    await finish(15000);
    await exportJson("stop_228");
  });
await done();
