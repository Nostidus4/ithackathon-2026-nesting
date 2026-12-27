// node scripts/test_milestones.mjs : src/milestones.ts
import assert from "node:assert";
import { build } from "esbuild";
const r = await build({ entryPoints: [new URL("../src/milestones.ts", import.meta.url).pathname], bundle: true, write: false, format: "esm" });
const M = await import("data:text/javascript;base64," + Buffer.from(r.outputFiles[0].text).toString("base64"));
const p = (t, efficiency) => ({ t, efficiency });
assert.equal(M.milestones([]), null);
assert.deepEqual(M.milestones([p(2, 80)]), { first: p(2, 80), near: null, best: p(2, 80) });
const m = M.milestones([p(0.5, 79), p(4, 87.2), p(9, 88), p(12, 88), p(13, 87.9)]);
assert.deepEqual([m.first.t, m.near.t, m.best.t], [0.5, 4, 9]); // the first time the best value was reached
assert.deepEqual(M.withFinal([p(15.6, 84.89)], 85.076, 16.6), [p(15.6, 84.89), p(16.6, 85.076)]);
assert.deepEqual(M.withFinal([p(13.7, 87.398)], 87.3985, 14.3), [p(13.7, 87.398)]); // only rounding
assert.equal(M.minutes(59.2), null);
assert.equal(M.minutes(552.4), "9 phút 12 giây");
console.log("milestones: all checks passed");
