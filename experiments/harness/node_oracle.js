// Independent oracle: runs the ORIGINAL (unmodified) demo-checker worker's validate `xt`.
// stdin : {"jobs":[{"problem":{L,W,g,pieces:[{id,count,polygon,circleRadius?}]},
//                    "placements":[{piece,kit,rot,x,y}]}, ...]}
// stdout: {"results":[{valid,n,WA,util,codes:[...],first:[...]}, ...]}
const fs = require('fs'), path = require('path');
const W = path.resolve(__dirname, '../../docs/competition/checker_site/layoutAnalysis.worker-ClhI_8TV.js');
let src = fs.readFileSync(W, 'utf8');
globalThis.self = { postMessage() {} };
src += ';globalThis.__chk={xt};';
(0, eval)(src);
const { xt } = globalThis.__chk;
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const results = input.jobs.map(j => {
  try {
    const r = xt(j.problem, { placements: j.placements });
    return { valid: r.valid, n: r.n, WA: r.WA, util: r.util,
             codes: [...new Set(r.errors.map(e => e.code))],
             first: r.errors.slice(0, 5).map(e => e.message) };
  } catch (e) { return { valid: false, n: 0, codes: ['EXCEPTION'], first: [String(e)] }; }
});
process.stdout.write(JSON.stringify({ results }));
