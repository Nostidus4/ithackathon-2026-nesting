// First paint of a big marker in the editor: draw times of the first frames (env APP must serve a plan with many pieces).
import { page, sleep, boot, pickSample, done } from "./e2e_lib.mjs";
await boot(0.4);
await pickSample("228");
await page.click('[data-testid="run"]');
await page.waitForSelector('[data-testid="plan-row"]', { timeout: 30000 });
await sleep(800);
await page.evaluate(() => {
  window.__vms = [];
});
await page.click('[data-testid="edit-marker"]');
await page.waitForSelector('[data-testid="editor"] canvas');
await sleep(1500);
const v = await page.evaluate(() => window.__vms.slice());
console.log(
  "draws",
  v.length,
  "first 6 (ms):",
  v
    .slice(0, 6)
    .map((x) => x.toFixed(1))
    .join(", "),
  "max",
  Math.max(...v).toFixed(1),
  "median",
  v
    .slice()
    .sort((a, b) => a - b)
    [Math.floor(v.length / 2)].toFixed(2),
);
await done();
