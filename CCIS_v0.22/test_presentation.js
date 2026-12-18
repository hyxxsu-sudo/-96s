const assert=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('./frontend/node_modules/jsdom');
const open=f=>new JSDOM(fs.readFileSync(f,'utf8'),{runScripts:'dangerously',beforeParse(w){w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};}}).window;
const w=open(__dirname+'/static/designer.html'),old=process.argv[2]&&open(process.argv[2]);
const cases=[['C008',1,'max',70000000,50,0,0],['C010',2,'ar',0,0,2500000000,.4],['C009',3,'pr',6000000,10,0,.3]];
for(const [cid,n,pair,premium,allowance,target,rate] of cases){
 w.selectContract(cid);
 const el=w.document.querySelector('#case-picker option:checked'),c=w.eval('source'),rows=w.activeRows(),ttl=c.invoiceTotals.total;
 assert(el.textContent.includes(n+'번 시연'));
 assert(c.alignedDemo&&c.invoiceTotals.supply===c.revenue);
 const major=rows.filter(b=>b.sales*100>=ttl*2);
 assert(major.length>=5&&major.length<=10&&rows.length-major.length>=10);
 assert(rows.every(b=>b.sales===b.quarters.reduce((a,v)=>a+v,0)));
 const result=w.runDesign({...w.activeConfig(),pair,target,rate,premium,allowance},rows);
 assert(result.within&&result.plans.length===3);
 assert(result.plans.every(p=>w.meets(result.goal,p)));
 console.log(cid,n,major.length,rows.length-major.length,Math.round(1000*major.reduce((s,b)=>s+b.sales,0)/ttl)/10,result.plans.map(p=>[p.amount,p.premium,p.rate]));
 if(old){
  old.selectContract(cid);
  const past=JSON.parse(JSON.stringify(old.eval('dossier()'))),prior=JSON.stringify(past);
  w.startRevision({id:'previous',meta:{title:'previous'},inputs:past});
  assert.equal(w.eval('step'),1);
  assert(w.activeRows().every(b=>b.sales===b.amount));
  assert.equal(JSON.stringify(past),prior);
  assert(w.document.querySelector('.editWarning').textContent.includes('최신 거래액'));
  w.endRevision();
 }
}
old?.close();w.close()
