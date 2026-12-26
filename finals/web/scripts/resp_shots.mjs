// Screenshots of plan result + editor at several widths. Env APP, SHOTS.
import puppeteer from "puppeteer-core";
const APP = process.env.APP, OUT = process.env.SHOTS; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
for (const [w, h] of [[390, 844], [768, 1024], [1280, 720], [1920, 1080]]) {
  const p = await b.newPage(); await p.setViewport({ width: w, height: h }); await p.goto(APP, { waitUntil: "networkidle0" });
  await p.evaluate(() => [...document.querySelectorAll(".orders button")].find((x) => x.innerText.trim().startsWith("228"))?.click()); await sleep(500);
  await p.click('[data-testid="run"]'); await p.waitForFunction(() => [...document.querySelectorAll("button")].some((x) => x.innerText.trim() === "Trình chiếu"), { timeout: 60000 }); await sleep(800);
  await p.evaluate(() => document.querySelector('[data-testid="edit-marker"]')?.click()); await sleep(1200); await p.screenshot({ path: `${OUT}/editor-${w}.png` });
  const ov = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1); console.log(w, "h-overflow", ov); await p.close();
}
await b.close();
