// node scripts/shots.mjs [filterSubstring]  -> screenshots/v3/*.png
import { launch, open, sleep } from "./lib.mjs";
const OUT = new URL("../screenshots/v3/", import.meta.url).pathname;
const pages = { story: "", compare: "compare", viewer: "viewer?ds=mini_30&set=set_000278&a=kas_new_s0&b=sparrow_a120&mode=ab", viewer_single: "viewer?ds=mini_30&set=set_000278&a=kas_new_s0", insights: "insights", try: "try?sample=1" };
const filt = process.argv[2] || "";
const b = await launch();
for (const [name, r] of Object.entries(pages)) {
  if (!name.includes(filt)) continue;
  for (const theme of ["light", "dark"]) for (const [vp, w, h, mobile] of [["desktop", 1440, 900, false], ["mobile", 390, 844, true]]) {
    if (vp === "mobile" && theme === "dark" && name.endsWith("single")) continue;
    const { page, logs } = await open(b, r, { w, h, theme, mobile }); await sleep(name === "story" ? 6500 : 1800);
    if (name === "story" || name === "insights") { await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 500) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 150)); } window.scrollTo(0, 0); }); await sleep(1500); }
    const full = name !== "viewer" && name !== "viewer_single";
    await page.screenshot({ path: `${OUT}${name}_${theme}_${vp}.png`, fullPage: full });
    if (name === "story" && vp === "desktop") await page.screenshot({ path: `${OUT}${name}_${theme}_${vp}_fold.png` });
    if (logs.length) console.log(name, theme, vp, logs);
    await page.close();
  }
}
await b.close();
