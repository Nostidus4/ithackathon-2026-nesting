// node scripts/shots_v4.mjs [filter]  -> ../docs/proposal/fig_v2/dash_v4_<page>.png (+ _dark / _mobile variants for overview)
// Needs a static server: nice -n 19 npx vite preview --port 8011   and   BASE=http://localhost:8011/
import { launch, open, shootFull, sleep } from "./lib.mjs";
const OUT = new URL("../../docs/proposal/fig_v2/", import.meta.url).pathname;
const pages = {
  overview: "", optimise: "compare", viewer: "viewer?ds=mini_30&set=set_000278&a=kas_new_s0&b=sparrow_a120&mode=ab",
  forecast: "forecast", business: "business", verify: "verify",
};
const filt = process.argv[2] || "";
const b = await launch();
const bad = [];
for (const [name, r] of Object.entries(pages)) {
  if (!name.includes(filt)) continue;
  const variants = name === "overview" ? [["", "light", 1440, 900, false], ["_dark", "dark", 1440, 900, false], ["_mobile", "light", 390, 844, true]] : [["", "light", 1440, 900, false]];
  for (const [suf, theme, w, h, mobile] of variants) {
    const { page, logs } = await open(b, r, { w, h, theme, mobile, reduce: true });
    await sleep(2200);
    if (name !== "viewer") await shootFull(page, `${OUT}dash_v4_${name}${suf}.png`, w); else await page.screenshot({ path: `${OUT}dash_v4_${name}${suf}.png` });
    if (logs.length) bad.push([name + suf, logs]);
    await page.close();
  }
}
await b.close();
console.log(bad.length ? JSON.stringify(bad, null, 1) : "no console errors/warnings");
