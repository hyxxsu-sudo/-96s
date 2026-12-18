// node test_floor.js
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/static/designer.html','utf8');
const {runDesign,pricedBuyer,allocateContract}=vm.runInNewContext(html.split('<script id="design-engine">')[1].split('</script>')[0]+'\n;({runDesign,pricedBuyer,allocateContract})');
const M=1e6;
const buyers=Array.from({length:5},(_,i)=>({id:i+1,name:'B'+i,grade:'TV3',pd:i+1,sector:'C',size:'중소기업',mode:0,amount:100*M,sales:100*M,quarters:[25*M,25*M,25*M,25*M],revenue:10e9,finance:0,trade:0,buyerUsed:0,pairUsed:0,flags:[false,null,null,null,null,null,null],submission:{desiredCover:10*M,days:60,sequence:i+1}}));
const config={base:500*M,grade:'TV3',discount:0,used:0,usedRisk:0,sales:1e9,pair:'ar',target:1*M,rate:.4,premium:1e6};
const base=buyers[0];
for(const [r,expected] of [[base,""],[{...base,submission:{...base.submission,desiredCover:3.9*M}},"신청서 희망액"],[{...base,revenue:15*M},"구매자 한도"],[{...base,revenue:15*M,submission:{...base.submission,desiredCover:2.8*M}},"신청서 희망액·구매자 한도"]]){
 const result=runDesign(config,[r,...buyers.slice(1)]);
 assert.equal(result.all[0].floorException,expected);
 for(const plan of result.plans){
  let total=0;
  for(const b of result.all){
   const actual={...b,...plan.adjustments?.[b.id]};
   if(!actual.floorException)assert(actual.amountCents>=b.sales*20);
   else assert.equal(actual.cover,b.maxUnits*M);
   assert.equal(actual.cover%M,0);
   assert(actual.cover<=b.submission.desiredCover&&actual.cover<=b.remaining);
   assert.equal(actual.amountCents+Object.values(actual.cuts).reduce((n,x)=>n+x,0),b.intakeCents);
   total+=actual.amountCents;
  }
  assert.equal(total,plan.amount*100);
 }
}
const exact=pricedBuyer({...base,sales:121600000,days:60,remaining:100*M,bindingLimits:[]},config.base);
assert.equal(exact.minUnits,4);
const over=pricedBuyer({...base,sales:121600001,days:60,remaining:100*M,bindingLimits:[]},config.base);
assert.equal(over.minUnits,5);
const free=runDesign(config,[{...base,revenue:25*M,submission:null},...buyers.slice(1)]);
for(const plan of free.plans)assert(plan.terms[1]<=90);
const capped=runDesign(config,[{...base,revenue:15*M,submission:null},...buyers.slice(1)]);
for(const plan of capped.plans)assert.equal(plan.terms[1],60);
const items=buyers.map(b=>pricedBuyer({...b,days:60,remaining:100*M,bindingLimits:[]},config.base));
assert.equal(allocateContract(items,50*M,0,{used:1e10-19*M,usedRisk:0},'proportional'),null);
assert.throws(()=>runDesign(config,[{...base,revenue:1*M},...buyers.slice(1)]),/100만 원 미만/);
console.log('PASS 20% lower bound, 1-won boundary, no arbitrary exceptions, fixed and flexible terms, contract allocation');
