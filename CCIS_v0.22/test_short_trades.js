// Run with node test_short_trades.js after installing frontend development dependencies.
const {JSDOM}=require('./frontend/node_modules/jsdom');
const fs=require('node:fs'),assert=require('node:assert/strict');
const w=new JSDOM(fs.readFileSync(__dirname+'/static/designer.html','utf8'),{runScripts:'dangerously',beforeParse(w){
 w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
}}).window;
const data=JSON.parse(fs.readFileSync(__dirname+'/data.json'));
const cases=['C003','C004','C005','C007','C010'];
const opts=Array.from(w.document.querySelectorAll('#case-picker option'));
assert.equal(opts.length,10);
assert.deepEqual(opts.filter(o=>o.textContent.includes('(1년 미만 포함)')).map(o=>o.value).sort(),cases);
for(const {value:cid} of opts){
 w.selectContract(cid);
 const changed=cases.includes(cid);
 assert.equal(w.document.querySelector('.firm').textContent.includes('(1년 미만 포함)'),changed);
 w.go(1);
 const rows=w.activeRows();
 const partial=Array.from(rows.filter(b=>b.quarters.findIndex(v=>v>0)>0));
 assert.deepEqual(partial.map(b=>b.quarters.filter(Boolean).length).sort(),changed?[1,2,3]:[]);
 assert.equal(Array.from(w.document.querySelectorAll('small')).filter(x=>x.textContent.startsWith('1년 미만 ·')).length,partial.length);
 for(const b of partial){
  assert(!b.excluded);
  const ledger=data.sales.filter(r=>r.contractor===cid&&r.buyer===b.sites[0].code).sort((a,b)=>a.quarter-b.quarter);
  assert(ledger.every(r=>r.year===2026&&r.total===r.supply+r.vat&&r.vat===Math.floor(r.supply/10)));
  assert.deepEqual(ledger.map(r=>r.total),Array.from(b.quarters.filter(Boolean)));
  assert(ledger.every((r,i)=>r.quarter===4-ledger.length+i));
 }
 const result=w.runDesign({...w.activeConfig(),pair:'ar',target:5e9,rate:.3},rows);
 assert(result.plans.length);
 for(const b of result.all.filter(r=>!r.excluded)){
  const start=b.quarters.findIndex(x=>x>0);
  assert.equal(b.estimateMax,start>0?Math.floor(b.sales*6/(4-start)):b.sales*3);
  for(const plan of result.plans){
   const info=plan.adjustments[b.id];
   if(info)assert(info.amount<=b.estimateMax);
  }
 }
 console.log(cid,w.eval('source.name'),partial.length,'short,',result.plans.length,'plans');
}
w.close();
