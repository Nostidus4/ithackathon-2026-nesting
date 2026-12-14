import puppeteer from "puppeteer-core";
export const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
export const BASE = process.env.BASE || "http://localhost:8010/";
export async function launch() {
  return puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=1"] });
}
/** Open a page, collect console errors/warnings + failed requests. */
export async function open(browser, route, { w = 1440, h = 900, theme = "light", mobile = false, reduce = false } = {}) {
  const page = await browser.newPage();
  const logs = [];
  page.on("console", (m) => { if (["error", "warning"].includes(m.type())) logs.push(`${m.type()}: ${m.text()}`); });
  page.on("pageerror", (e) => logs.push("pageerror: " + e.message));
  page.on("requestfailed", (r) => logs.push("requestfailed: " + r.url()));
  page.on("response", (r) => { if (r.status() >= 400) logs.push(`http ${r.status()}: ${r.url()}`); });
  if (mobile) await page.emulate({ viewport: { width: w, height: h, deviceScaleFactor: 2, isMobile: true, hasTouch: true }, userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148" });
  else await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
  await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: theme }, { name: "prefers-reduced-motion", value: reduce ? "reduce" : "no-preference" }]);
  await page.goto(`${BASE}#/${route}${route.includes("?") ? "&" : "?"}theme=${theme}`, { waitUntil: "networkidle0" });
  return { page, logs };
}
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
