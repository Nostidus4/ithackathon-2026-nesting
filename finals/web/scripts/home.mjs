// The logo opens the front page and keeps the open order and a running job. APP=http://localhost:8793 SHOTS=/tmp/x node scripts/home.mjs
import { page, shot, sleep, boot, pickSample, done } from "./e2e_lib.mjs";
const vis = (id) =>
  page.evaluate((i) => {
    const e = document.querySelector(`[data-testid="${i}"]`);
    return !!e && e.getBoundingClientRect().height > 0;
  }, id);
const ok = (name, v) => {
  console.log(v ? "ok  " : "FAIL", name);
  if (!v) process.exitCode = 1;
};
await page.setViewport({ width: 1440, height: 900 });
await boot(0.3);
await pickSample("44720");
await sleep(1000);
ok("order open", !(await vis("empty")));
await page.click('[data-testid="home"]');
await sleep(900);
ok("logo: front page", (await vis("empty")) && (await vis("resume")));
await shot("h1-home");
await page.click('[data-testid="resume"]');
await sleep(900);
ok("back to the order", !(await vis("empty")) && (await vis("run")));
await page.click('[data-testid="run"]');
await sleep(2500);
await page.click('[data-testid="home"]');
await sleep(900);
ok("front page while running", await vis("empty"));
await shot("h2-running");
await page.goBack();
await sleep(900);
ok("browser Back returns", !(await vis("empty")));
await page.click('[data-testid="tab-check"]');
await sleep(700);
await page.click('[data-testid="home"]');
await sleep(900);
ok("logo from another tab", await vis("empty"));
await page.click('[data-testid="tab-plan"]');
await sleep(700);
ok("tab returns to the order", !(await vis("empty")));
await page.waitForSelector('[data-testid="plan-row"]', { timeout: 60000 }).catch(() => {});
ok("the job finished", !!(await page.$('[data-testid="plan-row"]')));
await sleep(1200);
await page.click('[data-testid="home"]');
await sleep(900);
ok("front page with a result", await vis("empty"));
await page.reload();
await sleep(2500);
ok("reload stays on the front page", await vis("empty"));
await pickSample("228");
await sleep(1200);
ok(
  "another order opens",
  !(await vis("empty")) && (await page.evaluate(() => document.body.innerText.includes("228"))),
);
await done?.();
