// Shared helpers for e2e scripts against the REAL server (APP=http://localhost:8700). Downloads go to $DL.
import puppeteer from "puppeteer-core";
import fs from "node:fs";
export const URL_ = process.env.APP || "http://localhost:8700";
export const DL = process.env.DL || "/tmp/e2e_dl";
fs.mkdirSync(DL, { recursive: true });
export const SHOTS = process.env.SHOTS || "/tmp/e2e_shots";
fs.mkdirSync(SHOTS, { recursive: true });
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const browser = await puppeteer.launch({
  executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  headless: "new",
  args: ["--no-sandbox", "--window-size=1500,900"],
  defaultViewport: { width: 1500, height: 900 },
});
export const page = await browser.newPage();
export const logs = [];
page.on("console", (m) => {
  if (["error", "warning"].includes(m.type())) logs.push(m.type() + ": " + m.text());
});
page.on("pageerror", (e) => logs.push("PAGEERROR: " + e.message));
const cdp = await page.createCDPSession();
await cdp.send("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: DL, eventsEnabled: true });
export const shot = async (n) => {
  await page.screenshot({ path: `${SHOTS}/${n}.png` });
};
export const results = [];
export const T = async (name, fn) => {
  const t = Date.now();
  try {
    const note = await fn();
    results.push({ name, ok: true, note });
    console.log("OK  ", name, note ?? "", `(${((Date.now() - t) / 1000).toFixed(0)}s)`);
  } catch (e) {
    results.push({ name, ok: false, note: e.message });
    console.log("FAIL", name, "-", e.message.split("\n")[0]);
    await shot("FAIL_" + name.replace(/\W+/g, "_")).catch(() => {});
  }
};
export const clickText = async (sel, text, nth = 0) => {
  const ok = await page.evaluate(
    (sel, text, nth) => {
      const els = [...document.querySelectorAll(sel)].filter(
        (e) => e.textContent.trim().includes(text) && e.offsetParent !== null,
      );
      const el = els[nth];
      if (el) {
        el.click();
        return true;
      }
      return false;
    },
    sel,
    text,
    nth,
  );
  if (!ok) throw new Error("not found: " + sel + " " + text);
};
export const text = (sel) => page.$eval(sel, (e) => e.innerText);
export async function boot(timeBudgetMin = 0.4, extra = {}) {
  await page.goto(URL_);
  await page.evaluate(
    (tb, extra) => {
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
            timeBudget: tb,
            ...extra,
          },
          planJob: null,
          ratioJob: null,
        }),
      );
    },
    timeBudgetMin,
    extra,
  );
  await page.reload();
  await sleep(600);
}
export async function pickSample(name) {
  if (await page.$("select[aria-label='Chọn bộ dữ liệu mẫu']"))
    await page.select("select[aria-label='Chọn bộ dữ liệu mẫu']", name);
  else {
    const ok = await page.evaluate((name) => {
      const el = [...document.querySelectorAll("button")].find(
        (b) => b.innerText.trim().split("\n")[0].trim() === name && b.offsetParent !== null,
      );
      if (el) {
        el.click();
        return true;
      }
      return false;
    }, name);
    if (!ok) throw new Error("sample not found: " + name);
  }
  await page.waitForSelector("#w-ro");
  await sleep(400);
}
export const waitDownload = async (re, ms = 8000) => {
  const t0 = Date.now();
  for (;;) {
    const f = fs.readdirSync(DL).filter((x) => re.test(x) && !x.endsWith(".crdownload"));
    if (f.length) return DL + "/" + f.sort().pop();
    if (Date.now() - t0 > ms) throw new Error("no download " + re);
    await sleep(200);
  }
};
export const clearDl = (re) => {
  for (const f of fs.readdirSync(DL)) if (!re || re.test(f)) fs.rmSync(DL + "/" + f);
};
export const done = async () => {
  await browser.close();
  console.log("LOGS:", logs.slice(0, 20).join("\n"));
  const bad = results.filter((r) => !r.ok);
  console.log(`${results.length - bad.length}/${results.length} passed`);
};
