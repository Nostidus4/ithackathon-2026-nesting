// Loads the ORIGINAL (unmodified) site worker and runs its checker in node.
const fs=require('fs'),path=require('path');
const W=path.resolve(__dirname,'../../docs/competition/checker_site/layoutAnalysis.worker-ClhI_8TV.js');
let src=fs.readFileSync(W,'utf8');
globalThis.self={postMessage(){}};
src+=';globalThis.__chk={xt,F,it,Mt,Z,tt,st};';
(0,eval)(src);
const {xt,F,it,Z,tt,st}=globalThis.__chk;
const DATA='/Users/mac/Documents/ITHackathon/data/official_repo/train/';
function toProblem(inp,g=1){return {L:inp.L,W:inp.W,g,pieces:inp.pieces.map(p=>({id:p.id,count:p.quantity,polygon:p.vertices}))};}
function run(label,prob,pl){const r=xt(prob,{placements:pl});console.log(label.padEnd(34),r.valid?`VALID n=${r.n} util=${r.util.toFixed(4)}`:'INVALID '+r.errors.map(e=>e.code).join(','));return r;}
// naive shelf layout of ONE set, rot 0
function naive(inp,prob,margin=5){const pl=[];let x=margin,y=margin,rowH=0;
 for(const p of prob.pieces)for(let k=0;k<p.count;k++){const b=it(F(p.polygon,0,0,0));const w=b.maxX-b.minX,h=b.maxY-b.minY;
  if(x+w+margin>inp.L){x=margin;y+=rowH+margin;rowH=0;}
  // F(...,x,y) puts bbox min at (x+radius-?); compute offset so that bbox min == (x,y)
  pl.push({piece:p.id,kit:0,rot:0,x:x-b.minX,y:y-b.minY});x+=w+margin;rowH=Math.max(rowH,h);}
 return pl;}
const inp=JSON.parse(fs.readFileSync(DATA+'set_000000.json'));const prob=toProblem(inp);
const pl=naive(inp,prob);
run('naive 1 set rot0',prob,pl);
// variants
let v=JSON.parse(JSON.stringify(pl));v[1].x=v[0].x;v[1].y=v[0].y;run('overlap (same pos)',prob,v);
v=JSON.parse(JSON.stringify(pl));v[0].x-=50;run('outside border (x<0)',prob,v);
v=JSON.parse(JSON.stringify(pl));v.pop();run('incomplete kit',prob,v);
v=JSON.parse(JSON.stringify(pl));v[0].rot=360;run('rot=360',prob,v);
v=JSON.parse(JSON.stringify(pl));v[0].rot=-1;run('rot=-1',prob,v);
v=JSON.parse(JSON.stringify(pl));v[0].rot=37.5;v[0].x=3000;v[0].y=700;run('free rotation 37.5',prob,v);
v=JSON.parse(JSON.stringify(pl));v.forEach(p=>p.kit=p.kit);v[0].piece='nope';run('unknown piece',prob,v);
// two kits: duplicate placed set shifted
let two=[];for(let k=0;k<2;k++)for(const p of pl)two.push({...p,kit:k,y:p.y+k*600});run('2 kits stacked (maybe ok)',prob,two);
// gap sweep with two unit squares 100x100
const sq=[[0,0],[100,0],[100,100],[0,100]];
const sp={L:6000,W:1500,g:1,pieces:[{id:'S',count:2,polygon:sq}]};
// squares are integer polygons => rot 0 gives float centroid shifts? use x,y integer
for(const gap of [0,0.5,0.999,0.9999989,0.9999991,1,1.0001]){
 const p=[{piece:'S',kit:0,rot:0,x:10,y:10},{piece:'S',kit:0,rot:0,x:10+100+gap,y:10}];run('squares gap='+gap,sp,p);}
// rotated (float) squares gap sweep
for(const gap of [0.5,0.9999989,0.9999991,1]){
 const p=[{piece:'S',kit:0,rot:90,x:10,y:10},{piece:'S',kit:0,rot:90,x:10+100+gap,y:10}];run('rot90 squares gap='+gap,sp,p);}
// border touching: choose x so that bbox.minX / maxX is exactly at the target (x is the circumscribed-square corner, NOT bbox corner)
{const sq1={L:6000,W:1500,g:1,pieces:[{id:'S',count:1,polygon:sq}]};const b0=it(F(sq,0,0,0));
 for(const d of [0,-1e-7,-2e-6]){run('bbox.minX='+d,sq1,[{piece:'S',kit:0,rot:0,x:d-b0.minX,y:10-b0.minY}]);}
 for(const d of [6000,6000+5e-7,6000+2e-6]){run('bbox.maxX='+d,sq1,[{piece:'S',kit:0,rot:0,x:d-b0.maxX,y:10-b0.minY}]);}}
// export vertices & import reconstruction (re-implementation of rs() from main bundle)
function rsImport(poly,verts){if(verts.length!==poly.length)return null;
 for(const r of [0,90,180,270]){const s=F(poly,r,0,0);const x=+(verts[0][0]-s[0][0]).toFixed(6),y=+(verts[0][1]-s[0][1]).toFixed(6);
  if(F(poly,r,x,y).every(([a,b],i)=>Math.abs(a-verts[i][0])<1e-5&&Math.abs(b-verts[i][1])<1e-5))return {rot:r,x,y};}return null;}
const P0=prob.pieces[0];
const base=F(P0.polygon,0,100,100);
console.log('import rot0 ok:',JSON.stringify(rsImport(P0.polygon,base.map(q=>q.map(c=>+c.toFixed(6))))));
console.log('import rot90 ok:',JSON.stringify(rsImport(P0.polygon,F(P0.polygon,90,100,100).map(q=>q.map(c=>+c.toFixed(6))))));
console.log('import rot37 (vertices only):',JSON.stringify(rsImport(P0.polygon,F(P0.polygon,37,100,100).map(q=>q.map(c=>+c.toFixed(6))))));
console.log('import mirrored:',JSON.stringify(rsImport(P0.polygon,base.map(([a,b])=>[2*300-a,b]))));
// write example output file in site export format for naive layout
const idx=new Map();const code=i=>{let t=i+1,n='';while(t>0){t--;n=String.fromCharCode(65+t%26)+n;t=Math.floor(t/26);}return n;};
const out={placements:pl.map(q=>{const pi=prob.pieces.findIndex(p=>p.id===q.piece);const k=q.piece+'|'+q.kit;idx.set(k,(idx.get(k)||0)+1);
 return {set_id:q.kit,piece_id:code(pi)+idx.get(k),vertices:F(prob.pieces[pi].polygon,q.rot,q.x,q.y).map(a=>a.map(c=>+c.toFixed(6)))};})};
fs.writeFileSync(path.join(__dirname,'example_output_set_000000.json'),JSON.stringify(out));
console.log('wrote example_output_set_000000.json placements:',out.placements.length,out.placements[0].piece_id,out.placements[1].piece_id);
