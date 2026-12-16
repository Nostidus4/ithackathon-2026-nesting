// node scripts/smoke.mjs  -> console errors, horizontal overflow, per route x theme
import { launch, open, sleep } from "./lib.mjs";
const routes = ["", "compare", "viewer", "insights", "try?sample=1", "forecast", "business", "verify", "viewer?ds=mini_30&set=set_000278&a=kas_new_s0&b=sparrow_a120&mode=ab"];
const b = await launch(); let bad = 0;
for (const theme of ["light", "dark"]) for (const [w, h, mobile] of [[1440, 900, false], [390, 844, true]]) for (const r of routes) {
  const { page, logs } = await open(b, r, { w, h, theme, mobile }); await sleep(1200);
  const o = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth, ov: [...document.querySelectorAll("body *")].filter((e) => { const r = e.getBoundingClientRect(); return r.right > window.innerWidth + 1 && r.width > 0 && getComputedStyle(e).position !== "fixed"; }).slice(0, 3).map((e) => e.tagName + "." + String(e.className).slice(0, 40)) }));
  const flag = logs.length || o.sw > o.iw;
  if (flag) bad++;
  console.log(`${flag ? "FAIL" : "ok  "} ${theme} ${w} #/${r}`, o.sw > o.iw ? `overflow ${o.sw}>${o.iw} ${o.ov}` : "", logs.slice(0, 3).join(" | "));
  await page.close();
}
await b.close(); process.exit(bad ? 1 : 0);
