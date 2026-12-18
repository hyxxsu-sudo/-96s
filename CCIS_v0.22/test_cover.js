// node test_cover.js
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/static/designer.html','utf8');
const {pricedBuyer,runDesign,allocateContract}=vm.runInNewContext(html.split('<script id="design-engine">')[1].split('</script>')[0]+'\n;({pricedBuyer,runDesign,allocateContract})');
const M=1e6;
const row={amount:100*M,days:60,remaining:200*M,grade:'TV3',pd:1,sector:'C',bindingLimits:['한도'],size:'중소기업',mode:0,sales:100*M,quarters:[25*M,25*M,25*M,25*M],revenue:10e9,finance:0,trade:0,buyerUsed:0,pairUsed:0,flags:[false,null,null,null,null,null,null]};
function checked(b){
  assert.equal(b.cover%M,0);
  assert.equal(b.amountCents,b.cover*Math.round(b.turnover*100));
  assert(b.cover<=b.remaining&&b.amountCents<=b.intakeCents);
  if(b.submission)assert(b.cover<=b.submission.desiredCover);
  assert.equal(Object.values(b.cuts).reduce((a,v)=>a+v,0)+b.amountCents,b.intakeCents);
}
for(const days of [47,60,75,90,105,120,135,150,165,180])for(const remaining of [0,M-1,M,M+1,15*M-0.1,17*M,500*M])for(const wish of [null,M-1,M,M+1,12.56*M,100*M]){
 const b=pricedBuyer({...row,days,remaining,submission:wish?{desiredCover:wish,days}:null},500*M);
 checked(b);
 assert.equal(b.cover,Math.floor(Math.min(remaining,wish??Infinity,85*M/b.turnover)/M+1e-12)*M);
}
const members=Array.from({length:5},(_,i)=>({...pricedBuyer({...row,submission:{desiredCover:10*M,days:60,sequence:i+1}},500*M),id:i+1}));
for(const mode of ['sequence','proportional'])for(const risk of [true,false]){
 const list=members.map(b=>({...b,contractRisk:risk}));
 const cap=risk?5e9:1e10;
 const used=cap-47.7*M;
 const allocation=allocateContract(list,50*M,risk?50*M:0,{used,usedRisk:risk?used:0},mode);
 assert(allocation);
 assert.equal(allocation.cap,cap);
 assert.equal(allocation.members.reduce((n,b)=>n+b.cover,0),47*M);
 for(const b of allocation.members)checked(b);
 if(mode==='sequence')assert.equal(allocation.members.at(-1).cover,7*M);
 else assert(allocation.members.every(b=>[9*M,10*M].includes(b.cover)));
}
const c={base:500*M,grade:'TV3',discount:0,used:0,usedRisk:0,sales:1e9,pair:'ar',priority:'target',target:304*M,rate:0.4};
const input=members.map(b=>({...row,id:b.id,name:'B'+b.id,submission:b.submission}));
assert.throws(()=>runDesign(c,input.map((b,i)=>i?b:{...b,submission:{days:75,desiredCover:999999}})),/100만 원 미만/);
const out=runDesign(c,input);
assert.equal(out.plans[0].amount,304*M);
assert.equal(out.plans[0].cover,50*M);
assert.equal(out.exact,true);
const small=input.map((b,i)=>i?b:{...b,amount:4*M,sales:4*M,submission:null});
const flex=runDesign({...c,base:65*M},small);
assert(flex.plans[0].terms[1]>60);
for(const pair of ['ar','pr','ap']){
 const result=runDesign({...c,pair,premium:80*M,budgetOnly:pair!=='ar',distribution:'proportional',used:1e10-47.7*M},input);
 const plan=result.plans[0];
 assert.equal(plan.cover,47*M);
 assert.equal(plan.amount,47*M*6.08);
 assert(plan.adjustments);
}
console.log('PASS 420 amount boundaries, allocation modes, risk caps, minimum, variable terms and objective pairs');
