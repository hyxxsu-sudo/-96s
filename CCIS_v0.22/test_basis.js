// node test_basis.js [designer.html]
const assert=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('./frontend/node_modules/jsdom');
const w=new JSDOM(fs.readFileSync(process.argv[2]||__dirname+'/static/designer.html','utf8'),{runScripts:'dangerously',beforeParse(w){w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{}; Object.assign(w,{TextEncoder,Blob});}}).window;
const q=s=>w.document.querySelector(s),cases=process.argv[3]?['C003']:Array.from(w.document.querySelectorAll('#case-picker option')).map(o=>o.value);
async function test(){
 let count=0,short=0,plans=0,bound=0;
 for(const cid of cases){
  w.selectContract(cid);
  for(const pair of cid==='C003'?['ar','max','pr']:['ar']){
   const out=w.runDesign({...w.activeConfig(),pair,target:5e9,rate:.3,premium:1e7,allowance:10},w.activeRows());
   w.finishSearch({output:out});
   for(const [i,p] of out.plans.entries()){
    w.switchPlan(i+1);
    const table=q('.basis-table');
    assert.equal(table.querySelectorAll('th button').length,8);
    const rows=Array.from(table.tBodies[0].rows);
    assert.equal(rows.length,p.ids.length);
    const all=out.all.filter(b=>p.ids.includes(b.id));
    let total=0;
    for(const [idx,row] of rows.entries()){
     const v=Array.from(row.cells,c=>c.textContent),b=all[idx],a=p.adjustments[b.id];
     assert.equal(v.length,8);assert.equal(v[0],String(idx+1));assert.equal(v[1],b.bizNo);assert.equal(v[2],b.name);
     assert.equal(v[3],b.quarters[0]?'1년 이상':'1년 미만');assert.equal(v[4],a.days+'일');
     assert.equal(v[5],b.quarters.reduce((s,t)=>s+t,0).toLocaleString('ko-KR')+'원');
     assert.equal(v[6],(a.amountCents/100).toLocaleString('ko-KR')+'원');
     assert(!/확인 필요|절사|100만 원 단위/.test(v[7]),cid+' '+v[7]);
     if(!b.quarters[0]){short++;assert(v[7].includes('연환산'))}
     if(v[7].includes('잔여한도')&&v[7].includes('최대')){bound++;assert(b.remaining>=a.cover&&b.remaining<a.cover+1e6)}
     count++;total+=a.amountCents/100;
    }
    assert.equal(total,p.amount);
    assert(!/100만 원 (단위|미만 절사|미만 끝자리)/.test(q('#result').textContent));
    plans++;
    if(cid==='C003'&&pair==='ar'&&i===0){
     if(process.argv[3])fs.writeFileSync(process.argv[3],Buffer.from(await w.designWorkbook().arrayBuffer()));
     const snap=w.capturePage(w.resultScreen()),page=w.readPage(snap);
     assert.equal(page.querySelectorAll('.basis-table tbody tr').length,p.ids.length);
     table.querySelectorAll('th button')[6].click();table.querySelectorAll('th button')[6].click();
     assert.equal(Number(table.tBodies[0].rows[0].cells[6].textContent.replace(/[,원]/g,'')),Math.max(...Object.values(p.adjustments).map(x=>x.amountCents/100)));
     table.parentElement.previousElementSibling.querySelectorAll('button')[1].click();
    }
   }
  }
 }
 console.log('PASS',cases.length,'contractors',plans,'plans',count,'rows',short,'short',bound,'at limit');w.close()
}
test().catch(e=>{console.error(e);process.exitCode=1;w.close()});
