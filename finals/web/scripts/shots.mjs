// Screenshots of the main screens. APP=http://localhost:8799 SHOTS=/tmp/x node scripts/shots.mjs [WxH]
import puppeteer from "puppeteer-core";
const APP = process.env.APP || "http://localhost:8700", OUT = process.env.SHOTS || "/tmp", [w, h] = (process.argv[2] || "1440x900").split("x").map(Number);
const b = await puppeteer.launch({ executablePath: process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const p = await b.newPage(); await p.setViewport({ width: w, height: h }); const errs = []; p.on("pageerror", (e) => errs.push(e.message)); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
const shot = async (n) => { await new Promise((r) => setTimeout(r, 700)); await p.screenshot({ path: `${OUT}/${w}-${n}.png` }); };
await p.goto(APP, { waitUntil: "networkidle0" }); await shot("1-landing");
await p.evaluate(() => [...document.querySelectorAll(".orders button")].find((x) => x.innerText.trim().startsWith("228")).click()); await p.waitForSelector('[data-testid="run"]'); await shot("2-order");
await p.click('[data-testid="run"]'); await shot("3-running"); await p.waitForFunction(() => [...document.querySelectorAll("button")].some((x) => x.innerText.trim() === "Trình chiếu"), { timeout: 240000 }); await shot("4-result");
await p.evaluate(() => [...document.querySelectorAll("button")].find((x) => x.innerText.trim() === "Trình chiếu").click()); await shot("5-present"); await p.keyboard.press("Escape");
await p.click('[data-testid="tab-ratio"]'); await shot("6-ratio"); await p.click('[data-testid="tab-check"]'); await shot("7-check");
console.log("page errors:", errs.length ? errs : "none"); await b.close();
