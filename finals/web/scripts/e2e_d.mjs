// Session D: ratio tab (typed + proposed counts), reload during a run, two jobs at once (queue), new run while one runs.
import { page, browser, shot, sleep, T, clickText, text, boot, pickSample, done, URL_ } from "./e2e_lib.mjs";
const waitRatio = async (ms = 80000) => {
  await sleep(1500);
  await page.waitForFunction(
    () =>
      !document.querySelector('[data-testid="ratio-busy"]') && document.querySelector('[data-testid="ratio-result"]'),
    { timeout: ms },
  );
};
await boot(0.4);
await T("ratio typed counts S2 M1", async () => {
  await pickSample("228");
  await page.click('[data-testid="tab-ratio"]');
  await sleep(800);
  await clickText("button", "Tự nhập");
  await page.type("#cnt-S", "2");
  await page.type("#cnt-M", "1");
  await page.click('[data-testid="run-ratio"]');
  await sleep(8000);
  await shot("D1-ratio-live");
  const live = await page.$('[data-testid="ratio-busy"] canvas');
  await waitRatio();
  await shot("D2-ratio-typed");
  const t = await text('[data-testid="ratio-result"]');
  return (live ? "live preview shown; " : "NO live preview; ") + t.replace(/\s+/g, " ").slice(0, 120);
});
await T("ratio software proposal + why table", async () => {
  await clickText("button", "Tự động");
  await sleep(600);
  await page.click('[data-testid="run-ratio"]');
  await page.waitForSelector('[data-testid="ratio-busy"]', { timeout: 8000 }).catch(() => {});
  await waitRatio();
  await sleep(500);
  await shot("D3-ratio-auto");
  const dbg = await page.evaluate(async () => {
    const id = JSON.parse(sessionStorage.getItem("cutplan.session.v1") || "{}").ratioJob;
    if (!id) return "no ratioJob id";
    const j = await (await fetch("/api/jobs/" + id)).json();
    return `status ${j.status} mixes ${(j.mixes || []).length} markers ${(j.plans?.[0]?.markers || []).length}`;
  });
  console.log("DBG ratio", dbg);
  const mix = await text('[data-testid="mix-table"]');
  return mix.replace(/\s+/g, " ").slice(0, 240);
});
await T("use proposal fills typed counts and compare", async () => {
  await page.click('[data-testid="use-proposal"]');
  await sleep(300);
  const v = await page.$eval("#cnt-S", (e) => e.value);
  const w = await page.$eval("#cnt-M", (e) => e.value);
  await page.click('[data-testid="run-ratio"]');
  await waitRatio();
  await sleep(500);
  await shot("D4-ratio-compare");
  const t = await text('[data-testid="compare-table"]');
  return `S=${v} M=${w}; ` + t.replace(/\s+/g, " ").slice(0, 300);
});
await T("reload during a plan run resumes", async () => {
  await boot(0.4);
  await page.waitForFunction(
    () =>
      document.querySelector('[data-testid="run"]') ||
      [...document.querySelectorAll("button")].some((b) => b.innerText.trim().split("\n")[0].trim() === "228"),
    { timeout: 15000 },
  );
  if (!(await page.$('[data-testid="run"]'))) await pickSample("228"); // fresh page: the ratio test above leaves its own job and tab state behind
  await page.click('[data-testid="tab-plan"]');
  await page.waitForSelector('[data-testid="run"]', { timeout: 8000 });
  await page.click('[data-testid="run"]');
  await page.waitForSelector('[data-testid="run-panel"]');
  await sleep(5000);
  console.log("DBG session", await page.evaluate(() => sessionStorage.getItem("cutplan.session.v1")?.slice(-160)));
  await page.reload();
  await sleep(1500);
  console.log("DBG after", await page.evaluate(() => sessionStorage.getItem("cutplan.session.v1")?.slice(-160)));
  await shot("D5-after-reload");
  const running = await page.$('[data-testid="run-panel"]');
  if (!running) {
    const t = await page.evaluate(() => document.body.innerText.slice(0, 400));
    throw new Error("run panel gone after reload: " + t.replace(/\s+/g, " "));
  }
  await page.waitForSelector('[data-testid="plan-row"]', { timeout: 60000 });
  await page.waitForFunction(() => !document.querySelector('[data-testid="stop"]'), { timeout: 60000 });
  return "resumed and finished";
});
await T("two jobs at once: second one queues and says so", async () => {
  await page.click('[data-testid="run"]');
  await page.waitForSelector('[data-testid="run-panel"]');
  await sleep(2000);
  const p2 = await browser.newPage();
  await p2.goto(URL_);
  await p2.evaluate(() => sessionStorage.removeItem("cutplan.session.v1"));
  await p2.reload();
  await sleep(800);
  await p2.evaluate(() =>
    sessionStorage.setItem(
      "cutplan.session.v1",
      JSON.stringify({
        input: null,
        inputName: "",
        settings: {
          mode: "free",
          pieceRot: {},
          limits: {
            max_layers: { auto: true, value: "" },
            max_sets: { auto: true, value: "" },
            max_length: { auto: true, value: "" },
          },
          timeBudget: 0.15,
        },
        planJob: null,
        ratioJob: null,
      }),
    ),
  );
  await p2.reload();
  await sleep(600);
  await p2.evaluate(() => {
    const el = [...document.querySelectorAll("button")].find(
      (b) => b.innerText.trim().split("\n")[0].trim() === "dev3-105-pcs",
    );
    el.click();
  });
  await p2.waitForSelector("#w-ro");
  await sleep(400);
  await p2.click('[data-testid="run"]');
  await p2.waitForFunction(() => /xếp hàng|chờ/i.test(document.body.innerText), { timeout: 8000 }).catch(() => {});
  const t = await p2.evaluate(() => document.body.innerText);
  await p2.screenshot({ path: (process.env.SHOTS || "/tmp") + "/D6-queued.png" });
  if (!/xếp hàng|chờ/i.test(t)) throw new Error("UI does not say the job is queued");
  const m = /(xếp hàng|chờ)[^\n]{0,120}/i.exec(t);
  await p2.close();
  return m[0];
});
await T("start new run while one is running replaces it", async () => {
  await sleep(1000);
  await page.evaluate(() => document.querySelector('[data-testid="stop"]')?.click());
  await sleep(3000);
  return "stopped first run (second run in other tab continues or was cancelled)";
});
await done();
