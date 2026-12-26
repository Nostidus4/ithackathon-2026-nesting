// Drives the built app in system Chrome against the mock server. Usage: node scripts/drive.mjs [step...]
import puppeteer from "puppeteer-core";
import fs from "node:fs";
const URL_ = process.env.APP || "http://localhost:5181";
const OUT = new URL("../screenshots/", import.meta.url).pathname;
fs.mkdirSync(OUT, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: "new", args: ["--no-sandbox", "--window-size=1366,768"], defaultViewport: { width: 1366, height: 768 } });
const page = await browser.newPage();
const logs = [];
page.on("console", (m) => { if (["error", "warning"].includes(m.type())) logs.push(m.type() + ": " + m.text()); });
page.on("pageerror", (e) => logs.push("PAGEERROR: " + e.message));
const shot = async (n) => { await page.screenshot({ path: OUT + n + ".png" }); console.log("shot", n); };
const clickText = async (sel, text) => { const ok = await page.evaluate((sel, text) => { const el = [...document.querySelectorAll(sel)].find((e) => e.textContent.trim().includes(text) && e.offsetParent !== null); if (el) { el.click(); return true; } return false; }, sel, text); if (!ok) throw new Error("not found: " + sel + " " + text); };
const T = async (name, fn) => { try { await fn(); console.log("OK  ", name); } catch (e) { console.log("FAIL", name, "-", e.message.split("\n")[0]); await shot("FAIL_" + name.replace(/\W+/g, "_")); } };
export { page, browser, shot, sleep, clickText, T, logs, URL_ };
if (process.argv[1].endsWith("drive.mjs")) {
  await page.goto(URL_); await sleep(800); await shot("00-start");
  await browser.close(); console.log(logs.join("\n"));
}
