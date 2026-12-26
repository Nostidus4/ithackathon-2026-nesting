// Assistant block in every state and style, at sidebar widths and browser zoom. Env APP (mock with MOCK_AI=1 for the AI states), SHOTS.
import puppeteer from "puppeteer-core";
const APP = process.env.APP, OUT = process.env.SHOTS; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const states = { ai: { ai_available: true }, off: { ai_available: true, off: true }, basic: { ai_available: false } };
for (const [state, st] of Object.entries(states)) for (const style of ["studio", "blueprint", "atelier"]) for (const [w, h, z] of [[1440, 900, 1], [1100, 800, 1.25], [1100, 800, 1.5], [390, 844, 1], [240, 900, 1], [280, 900, 1]]) {
  const forced = w < 300;
  const p = await b.newPage(); await p.setViewport({ width: forced ? 1440 : Math.round(w / z), height: Math.round(h / z), deviceScaleFactor: z }); await p.setRequestInterception(true);
  p.on("request", (r) => r.url().endsWith("/api/assistant/status") ? r.respond({ status: 200, contentType: "application/json", body: JSON.stringify({ ai_available: st.ai_available, provider: "gemini", model: "x", max_text: 400, max_question: 300 }) }) : r.continue());
  await p.goto(APP + "?style=" + style, { waitUntil: "networkidle0" });
  if (st.off) await p.evaluate(() => localStorage.setItem("assistant.useAi", "0")); else await p.evaluate(() => localStorage.removeItem("assistant.useAi"));
  await p.reload({ waitUntil: "networkidle0" });
  await p.evaluate(() => [...document.querySelectorAll("button")].find((x) => x.innerText.trim().startsWith("228"))?.click()); await sleep(800);
  if (forced) await p.evaluate((w) => { document.querySelector('[data-testid="assistant"]').style.width = w + 'px'; }, w); await sleep(300);
  const box = await p.evaluate(() => { const e = document.querySelector('[data-testid="assistant"]'); const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, over: document.documentElement.scrollWidth > innerWidth + 1 }; });
  const el = await p.$('[data-testid="assistant"]'); await el.screenshot({ path: `${OUT}/ai-${state}-${style}-${w}x${z}.png` });
  console.log(state, style, w, "zoom", z, "height", Math.round(box.h), "width", Math.round(box.w), box.over ? "H-OVERFLOW" : "");
  await p.close();
}
await b.close();
