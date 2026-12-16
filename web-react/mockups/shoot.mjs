// Screenshot mockups: node mockups/shoot.mjs [A B C]
import path from "node:path";
import { fileURLToPath } from "node:url";
import { launch, sleep } from "../scripts/lib.mjs";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const dirs = process.argv.slice(2).length ? process.argv.slice(2) : ["A", "B", "C"];
const b = await launch();
for (const d of dirs) {
  const p = await b.newPage(); const logs = [];
  p.on("console", (m) => { if (["error", "warning"].includes(m.type())) logs.push(m.text()); });
  p.on("pageerror", (e) => logs.push("pageerror " + e.message));
  await p.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
  await p.goto("file://" + path.join(HERE, d, "index.html"), { waitUntil: "networkidle0" });
  await p.evaluate(() => document.fonts.ready); await sleep(400);
  await p.screenshot({ path: path.join(HERE, d, "shot.png") });
  await p.screenshot({ path: path.join(HERE, d, "shot_full.png"), fullPage: true });
  const h = await p.evaluate(() => document.documentElement.scrollHeight);
  const over = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  console.log(d, "height", h, "hscroll", over, logs.join(" | "));
  await p.close();
}
await b.close();
