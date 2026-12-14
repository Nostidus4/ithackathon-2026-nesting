import { launch, open, sleep } from "./lib.mjs";
process.env.BASE = process.env.BASE || "http://localhost:8012/";
const b = await launch();
const { page, logs } = await open(b, "viewer?ds=mini_30&set=set_000278&a=kas_new_s0", {});
await page.evaluate(() => {}); await sleep(800);
const seen = new Set();
await page.click('[data-testid="replay-bar"] button'); 
for (let i = 0; i < 24; i++) { await sleep(500); seen.add(await page.$eval('[data-testid="replay-n"]', (e) => e.textContent.trim())); }
const chip = await page.$eval('[data-testid="replay-bar"]', (e) => e.innerText);
await page.screenshot({ path: new URL("../screenshots/v3/viewer_replay_FIXTURE.png", import.meta.url).pathname });
console.log("n values seen:", [...seen], "\n", chip.replace(/\n/g, " | "), "\nlogs", logs);
await b.close();
