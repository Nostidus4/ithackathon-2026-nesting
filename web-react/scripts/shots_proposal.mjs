// node scripts/shots_proposal.mjs -> docs/proposal/fig_v2/dash_*.png (1600x1000 @2x, light)
import { launch, sleep, BASE } from "./lib.mjs";
const OUT = new URL("../../docs/proposal/fig_v2/", import.meta.url).pathname;
const b = await launch();
async function shot(name, route, wait, opts = {}) {
  const page = await b.newPage();
  await page.setViewport({ width: 1600, height: 1000, deviceScaleFactor: 2 });
  await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "light" }]);
  await page.goto(`${BASE}#/${route}${route.includes("?") ? "&" : "?"}theme=light`, { waitUntil: "networkidle0" });
  await sleep(wait);
  if (opts.clip) { const c = await opts.clip(page); await page.screenshot({ path: OUT + name, clip: c }); }
  else await page.screenshot({ path: OUT + name, fullPage: !!opts.full });
  await page.close();
}
await shot("dash_story.png", "", 9000);
await shot("dash_viewer_ab.png", "viewer?ds=mini_30&set=set_000278&a=kas_new_s0&b=sparrow_a120&mode=ab", 2500, { clip: async () => ({ x: 0, y: 56, width: 1600, height: 790 }) });
await shot("dash_compare.png", "compare?ds=mini_30", 2500, { clip: async () => ({ x: 200, y: 70, width: 1200, height: 760 }) });
await shot("dash_compare_dev200.png", "compare?ds=dev_200", 2500, { clip: async () => ({ x: 200, y: 70, width: 1200, height: 760 }) });
await b.close();
