// node scripts/shot_one.mjs <route> <out.png> [theme] [w] [h] [full]  -- dev helper (BASE env, default :8010)
import { launch, open, shootFull, sleep } from "./lib.mjs";
const [route = "", out = "shot.png", theme = "light", w = "1440", h = "900", full = "1"] = process.argv.slice(2);
const b = await launch();
const { page, logs } = await open(b, route, { w: +w, h: +h, theme, reduce: true });
await sleep(1500);
if (full === "1") await shootFull(page, out, +w); else await page.screenshot({ path: out });
await b.close();
console.log(logs.length ? logs.join("\n") : "no console errors");
