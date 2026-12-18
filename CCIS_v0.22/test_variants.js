const fs=require('node:fs'),assert=require('node:assert/strict');
const {JSDOM}=require('./frontend/node_modules/jsdom');
const w=new JSDOM(fs.readFileSync(process.argv[2]||__dirname+'/static/designer.html','utf8'),{runScripts:'dangerously',beforeParse(w){w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};}}).window;
w.selectContract('C003');
for(const pair of ['max','ar','pr']){
 const cfg={...w.activeConfig(),pair,target:5e9,rate:.3,premium:1e7,allowance:10};
 const r=w.runDesign(cfg,w.activeRows());
 assert(r.within);
 assert.equal(new Set(r.plans.map(p=>[p.premium,p.amount,p.rate].join('/'))).size,3);
 if(pair==='max'){
  assert.deepEqual(Array.from(r.plans,p=>Math.sign(p.premium-cfg.premium)),[1,0,-1]);
  assert(r.plans[0].amount>r.plans[1].amount);
 }else if(pair==='pr')assert(r.plans.every(p=>p.rate===.3));
 else assert(r.plans[0].errors.every(x=>x===0));
 for(const p of r.plans){
  assert(w.meets(r.goal,p));
  assert(Object.values(p.adjustments).every(x=>x.cover%1000000===0));
 }
 console.log(pair,r.plans.map(p=>[p.amount,p.rate,p.premium]));
}
w.close();
