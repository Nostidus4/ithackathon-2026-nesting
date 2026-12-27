// Editor drag smoothness with a few hundred pieces (needs a server whose plan has many pieces; see scratchpad fake server).
import { page, shot, sleep, T, clickText, boot, pickSample, done } from "./e2e_lib.mjs";
await boot(0.4);
await pickSample("228");
await page.click('[data-testid="run"]');
await page.waitForSelector('[data-testid="plan-row"]', { timeout: 30000 });
await sleep(800);
await page.click('[data-testid="edit-marker"]');
await page.waitForSelector('[data-testid="editor"]');
await sleep(1200);
const n = await page.evaluate(
  () => /Chi tiết\s*\n?\s*(\d+)/.exec(document.querySelector('[data-testid="editor"]').innerText)?.[1],
);
console.log("pieces", n);
const c = await page.$('[data-testid="editor"] canvas');
const b = await c.boundingBox();
let sel = null;
outer: for (let fy = 0.2; fy < 0.95; fy += 0.05)
  for (let fx = 0.1; fx < 0.6; fx += 0.03) {
    await page.mouse.click(b.x + b.width * fx, b.y + b.height * fy);
    const t = await page.evaluate(() => document.querySelector('[data-testid="editor"]').innerText);
    if (/ĐANG CHỌN\s*\n?\s*\S+ cỡ/i.test(t) || /cỡ \w+, bộ/.test(t)) {
      sel = [b.x + b.width * fx, b.y + b.height * fy];
      break outer;
    }
  }
if (!sel) throw new Error("no piece");
await page.evaluate(() => {
  window.__vms = [];
});
await T("drag frame times", async () => {
  await page.evaluate(() => {
    window.__ft = [];
    let last = performance.now();
    const f = (t) => {
      window.__ft.push(t - last);
      last = t;
      window.__raf = requestAnimationFrame(f);
    };
    window.__raf = requestAnimationFrame(f);
  });
  await page.mouse.move(sel[0], sel[1]);
  await page.mouse.down();
  for (let i = 1; i <= 60; i++) {
    await page.mouse.move(sel[0] + i * 5, sel[1] + Math.sin(i / 5) * 30);
    await sleep(8);
  }
  await page.mouse.up();
  await sleep(200);
  const ft = await page.evaluate(() => {
    cancelAnimationFrame(window.__raf);
    return window.__ft;
  });
  ft.sort((a, b) => a - b);
  const p = (q) => ft[Math.floor(ft.length * q)].toFixed(1);
  return `frames ${ft.length}, median ${p(0.5)} ms, p95 ${p(0.95)} ms, max ${ft[ft.length - 1].toFixed(1)} ms`;
});
const ms = await page.evaluate(() => window.__vms.slice().sort((a, b) => a - b));
console.log(
  `viewer draw during drag: n=${ms.length} median ${ms[Math.floor(ms.length / 2)]?.toFixed(2)} ms, p95 ${ms[Math.floor(ms.length * 0.95)]?.toFixed(2)} ms, max ${ms[ms.length - 1]?.toFixed(2)} ms`,
);
await page.evaluate(() => {
  window.__vms = [];
});
const cb = await c.boundingBox();
await page.mouse.move(cb.x + cb.width / 2, cb.y + cb.height / 2);
for (let i = 0; i < 40; i++) {
  await page.mouse.wheel({ deltaY: i < 20 ? -120 : 120 });
  await sleep(16);
}
await sleep(600);
const zs = await page.evaluate(() => window.__vms.slice().sort((a, b) => a - b));
console.log(
  `viewer draw during wheel zoom: n=${zs.length} median ${zs[Math.floor(zs.length / 2)]?.toFixed(2)} ms, p95 ${zs[Math.floor(zs.length * 0.95)]?.toFixed(2)} ms, max ${zs[zs.length - 1]?.toFixed(2)} ms`,
);
await shot("perf-after-drag");
await done();
