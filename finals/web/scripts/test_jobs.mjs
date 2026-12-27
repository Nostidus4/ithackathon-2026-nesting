// Polling survives a lost connection (src/jobs.ts runJob). Virtual time, so it runs in a second.  Run: node scripts/test_jobs.mjs
import { build } from "esbuild";
import { pathToFileURL, fileURLToPath } from "url";
import assert from "assert";
import { mkdtempSync } from "fs";
import { tmpdir } from "os";
import { join, dirname } from "path";
const here = dirname(fileURLToPath(import.meta.url));
const out = join(mkdtempSync(join(tmpdir(), "nep-")), "jobs.mjs");
await build({
  entryPoints: [join(here, "../src/jobs.ts")],
  outfile: out,
  format: "esm",
  bundle: true,
  logLevel: "silent",
  define: { "process.env.NODE_ENV": '"production"' },
});
let clock = 0;
Date.now = () => clock;
globalThis.document = { hidden: false };
globalThis.setTimeout = (fn, ms) => {
  clock += ms;
  queueMicrotask(fn);
  return 0;
};
const reply = (status, body) => ({ ok: status < 400, status, json: async () => body });
const state = (status) => ({
  job_id: "j1",
  status,
  plans: [],
  trace: [],
  log: [],
  phase: "",
  progress: 0,
  elapsed_s: 0,
});
const { runJob, GIVE_UP_AFTER_MS } = await import(pathToFileURL(out).href);

// 1. twenty seconds of outage in the middle of a run: same job, resumes, reports lost then restored
let n = 0;
const urls = [];
globalThis.fetch = async (u) => {
  urls.push(u);
  n++;
  if (n >= 3 && n < 10) throw new TypeError("fetch failed");
  return reply(200, state(n < 12 ? "running" : "done"));
};
const links = [];
const s = await runJob(
  "j1",
  () => {},
  () => false,
  undefined,
  (l) => links.push(l),
);
assert.strictEqual(s.status, "done");
assert.ok(links.includes(true) && links.at(-1) === false, "lost then restored: " + links);
assert.ok(urls.every((u) => u === "/api/jobs/j1"));

// 2. server answers 503 for a while: retried too
n = 0;
globalThis.fetch = async () => {
  n++;
  return n < 5 ? reply(503, { detail: "Service Unavailable" }) : reply(200, state("done"));
};
assert.strictEqual(
  (
    await runJob(
      "j1",
      () => {},
      () => false,
    )
  ).status,
  "done",
);

// 3. never comes back: gives up only after more than a minute
clock = 0;
globalThis.fetch = async () => {
  throw new TypeError("fetch failed");
};
await assert.rejects(
  runJob(
    "j1",
    () => {},
    () => false,
  ),
  /hơn 1 phút/,
);
assert.ok(clock > GIVE_UP_AFTER_MS, "gave up after " + clock + " ms");

// 4. job deleted (404): no retry, friendly message
n = 0;
globalThis.fetch = async () => {
  n++;
  return reply(404, { detail: "Không tìm thấy lượt tính (mã sai, hoặc đã bị xóa khỏi lịch sử)." });
};
await assert.rejects(
  runJob(
    "j1",
    () => {},
    () => false,
  ),
  (e) => e.status === 404 && !/Máy chủ trả lỗi/.test(e.message),
);
assert.strictEqual(n, 1);

// 5. a background tab tells the server (it gets a longer grace before an unwatched job is stopped)
globalThis.document.hidden = true;
const seen = [];
globalThis.fetch = async (u) => {
  seen.push(u);
  return reply(200, state("done"));
};
await runJob(
  "j1",
  () => {},
  () => false,
);
assert.ok(seen[0].endsWith("?bg=1"));
console.log("jobs polling: all checks passed");
