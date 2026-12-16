// dev helper: node scripts/shot_many.mjs <outdir> name=route[@theme[@w]] ...
import { launch, open, sleep } from "./lib.mjs";
const [dir, ...specs] = process.argv.slice(2);
const b = await launch();
for (const sp of specs) {
  const [name, rest] = sp.split("="); const [route, theme = "light", w = "1440"] = rest.split("@");
  const { page, logs } = await open(b, route, { w: +w, h: 900, theme, reduce: true });
  await sleep(1400);
  await page.screenshot({ path: `${dir}/${name}.png`, fullPage: true });
  console.log(name, logs.length ? logs.join(" | ") : "ok");
  await page.close();
}
await b.close();
