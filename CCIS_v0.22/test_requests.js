// node test_requests.js
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/static/designer.html','utf8');
const {runDesign,goalValues,budgetScores}=vm.runInNewContext(html.split('<script id="design-engine">')[1].split('</script>')[0]+'\n;({runDesign,goalValues,budgetScores})');
const M=1e6, config={base:500*M,grade:'TV3',discount:0,used:0,usedRisk:0,sales:1e9,pair:'ar',target:130*M,rate:.1,premium:160000,allowance:10};
const rows=Array.from({length:6},(_,i)=>({id:i+1,name:'B'+i,grade:'TV3',pd:.1,sector:'C',size:'중소기업',mode:0,amount:i?96*M:20*M,sales:i?96*M:20*M,quarters:Array(4).fill(i?24*M:5*M),revenue:10e9,finance:0,trade:0,buyerUsed:0,pairUsed:0,flags:Array(7).fill(null),submission:{sequence:i+1,days:60,desiredCover:i?4*M:7.5*M}}));
for(const pair of ['ar','max','pr']){
 const g={...config,pair};
 const result=runDesign(g,rows);
 for(const p of result.plans){
  assert.equal(p.ids.length,6);
  assert.equal(p.adjustments[1].cover,7*M);
  assert.equal(p.adjustments[1].days,60);
  if(g.pair!=='ar')assert(p.premium<=260000);
 }
 const short=runDesign(g,rows.map((r,i)=>i?r:{...r,revenue:20*M}));
 assert(short.plans.every(p=>p.adjustments[1].cover===4*M));
}
const fixed=goalValues({...config,pair:'max',premium:10000000,allowance:10});
assert.equal(fixed.low,9900000);assert.equal(fixed.high,10100000);
for(const p of [fixed.low,fixed.high])assert.equal(budgetScores(fixed,{premium:p,rateUnits:300,target:1e9})[0][0],0);
assert.throws(()=>goalValues({...config,pair:'pr',allowance:.5}),/만 원/);
console.log('PASS requested optional buyers and limits across three modes, inclusive premium tolerance');
