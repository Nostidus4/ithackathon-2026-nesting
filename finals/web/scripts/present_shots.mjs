import puppeteer from "puppeteer-core";
const [w, h] = (process.argv[2] || "1280x720").split("x").map(Number); const APP = process.env.APP, OUT = process.env.SHOTS;
const b = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true }); const p = await b.newPage(); await p.setViewport({ width: w, height: h });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); const errs = []; p.on("pageerror", (e) => errs.push(e.message));
await p.goto(APP, { waitUntil: "networkidle0" }); await p.evaluate(() => [...document.querySelectorAll(".orders button")].find((x) => x.innerText.trim().startsWith("228")).click()); await p.waitForSelector('[data-testid="run"]'); await p.click('[data-testid="run"]');
await p.waitForFunction(() => [...document.querySelectorAll("button")].some((x) => x.innerText.trim() === "Trình chiếu"), { timeout: 60000 }); await sleep(800);
await p.evaluate(() => [...document.querySelectorAll("button")].find((x) => x.innerText.trim() === "Trình chiếu").click()); await sleep(250); await p.screenshot({ path: `${OUT}/present-${w}-early.png` }); await sleep(900); await p.screenshot({ path: `${OUT}/present-${w}.png` });
await p.keyboard.press("ArrowRight"); await sleep(900); await p.screenshot({ path: `${OUT}/present-${w}-next.png` }); console.log("errors", errs); await b.close();
