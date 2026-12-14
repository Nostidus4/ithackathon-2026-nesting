// Demo mode, number traceability (A6), old-route redirects, pan/zoom frame times on the largest layout.
import { launch, open, sleep } from "./lib.mjs";
import fs from "fs";
const SUM = JSON.parse(fs.readFileSync(new URL("../public/data/summary.json", import.meta.url)));
const b = await launch(); let fail = 0; const ok = (c, m) => { console.log(c ? "PASS" : "FAIL", m); if (!c) fail++; };

// A6 traceability
{ const { page, logs } = await open(b, "", {}); await sleep(2500);
  const t = await page.evaluate(() => ({ kas: document.querySelector('[data-testid="hero-kas"]').textContent, rv: document.querySelector('[data-testid="hero-rival"]').textContent, inv: document.querySelector('[data-testid="hero-invalid"]').textContent }));
  const st = SUM.story;
  ok(t.kas === st.headline.kas_nub.toFixed(3) && t.rv === st.headline.rival_nub.toFixed(3) && t.inv.replace(/\s/g, "") === `${st.invalid_total}/${st.runs_total}`, `A6 hero numbers ${JSON.stringify(t)} == summary.story`);
  // recompute from per-method results (independent of story block)
  const M = Object.fromEntries(SUM.methods.map((m) => [m.key, m])); const mini = SUM.datasets.find((d) => d.key === "mini_30").instances;
  const mean = (k) => mini.reduce((a, i) => a + M[k].results[i].n / M[k].results[i].ub, 0) / mini.length;
  ok(mean("kas_new_s0").toFixed(3) === t.kas && mean("sparrow_a120").toFixed(3) === t.rv, "A6 hero numbers recomputed from methods[].results");
  ok(logs.length === 0, "no console messages on story " + logs.join("|"));
  await page.close(); }

// redirects
for (const [from, to] of [["overview", ""], ["analysis", "insights"], ["upload", "try"]]) {
  const { page } = await open(b, from, {}); await sleep(500);
  const h = await page.evaluate(() => location.hash.replace(/\?.*/, "")); ok(h === `#/${to}`, `redirect #/${from} -> ${h}`); await page.close(); }

// demo mode
{ const { page, logs } = await open(b, "", {}); await sleep(1500);
  await page.keyboard.press("d"); await sleep(1000);
  const bar = async () => page.evaluate(() => document.querySelector('[aria-label="Điều khiển demo"]')?.innerText.replace(/\n/g, " ").slice(0, 70));
  const t0 = Date.now(); const scenes = new Set(); let paused = false;
  await sleep(3000); scenes.add(await bar());
  await page.keyboard.press(" "); await sleep(300); const p1 = await bar(); await sleep(1500); const p2 = await bar(); ok(p1 === p2 && /tạm dừng/.test(p1), "Space pauses demo: " + p1);
  await page.keyboard.press(" "); await sleep(300);
  await page.keyboard.press("ArrowRight"); await sleep(700); scenes.add(await bar());
  await page.keyboard.press("ArrowLeft"); await sleep(700); scenes.add(await bar());
  await page.mouse.wheel({ deltaY: 300 }); await sleep(400); const pw = await bar(); ok(/tạm dừng/.test(pw), "wheel pauses demo: " + pw);
  await page.keyboard.press("ArrowRight"); await page.keyboard.press(" "); await sleep(500);
  // let it run through remaining scenes at full speed: restart and wait full length
  await page.keyboard.press("Escape"); await sleep(300); ok((await bar()) === undefined, "Esc exits demo");
  await page.keyboard.press("d"); await sleep(500); const ts = Date.now();
  while (Date.now() - ts < 66000) { await sleep(2000); const s = await bar(); if (s) scenes.add(s.split("·")[1]?.trim().slice(0, 12)); if (s && /hết/.test(s)) break; }
  const fin = await bar(); ok(/hết/.test(fin ?? ""), `demo ran to end in ${((Date.now() - ts) / 1000).toFixed(0)} s: ${fin}`);
  console.log("scenes seen:", [...scenes]); ok(logs.length === 0, "no console errors during demo " + logs.join("|")); await page.close(); }

// pan/zoom frame times on largest layout
{ const set = Object.entries(SUM.instances).sort((a, c) => c[1].max_pieces - a[1].max_pieces)[0];
  const M = SUM.methods.find((m) => m.results[set[0]] && m.results[set[0]].n * set[1].n_pieces === set[1].max_pieces);
  const { page, logs } = await open(b, `viewer?ds=${set[1].dataset}&set=${set[0]}&a=${M.key}`, {}); await sleep(2500);
  const box = await page.$eval("canvas[role=application]", (e) => { const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
  const res = await page.evaluate(async ({ x, y }) => {
    const c = document.querySelector("canvas[role=application]"); const ft = []; let last = performance.now(); let run = true;
    const loop = (t) => { ft.push(t - last); last = t; if (run) requestAnimationFrame(loop); }; requestAnimationFrame(loop);
    const t0 = performance.now();
    while (performance.now() - t0 < 5000) {                    // wheel zoom in/out around cursor + drag pan, every frame
      const t = (performance.now() - t0) / 1000;
      c.dispatchEvent(new WheelEvent("wheel", { clientX: x, clientY: y, deltaY: Math.sin(t * 2) * 40, bubbles: true, cancelable: true }));
      c.dispatchEvent(new PointerEvent("pointerdown", { clientX: x, clientY: y, pointerId: 1, bubbles: true }));
      c.dispatchEvent(new PointerEvent("pointermove", { clientX: x + Math.sin(t * 3) * 30, clientY: y, pointerId: 1, bubbles: true }));
      c.dispatchEvent(new PointerEvent("pointerup", { clientX: x, clientY: y, pointerId: 1, bubbles: true }));
      await new Promise((r) => requestAnimationFrame(r));
    }
    run = false; ft.shift(); ft.sort((a, b) => a - b);
    return { frames: ft.length, p50: ft[Math.floor(ft.length * 0.5)], p95: ft[Math.floor(ft.length * 0.95)], max: ft[ft.length - 1] };
  }, box);
  console.log(`largest layout ${set[0]} (${set[1].max_pieces} pieces, ${M.key}) frame times ms:`, JSON.stringify(res));
  const dr = await page.evaluate(() => 1); ok(res.p95 <= 16.8, `A3 frame p95 ${res.p95?.toFixed(1)} ms <= 16.7`); ok(logs.length === 0, "no console errors " + logs.join("|")); await page.close(); }
await b.close(); process.exit(fail ? 1 : 0);
