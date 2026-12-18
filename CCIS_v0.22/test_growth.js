// node test_growth.js
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/static/designer.html','utf8');
const {runDesign,estimateRange,classify}=vm.runInNewContext(html.split('<script id="design-engine">')[1].split('</script>')[0]+'\n;({runDesign,estimateRange,classify})');
const M=1e6;
const row={name:'B',grade:'TV3',pd:0.1,sector:'C',size:'중소기업',mode:0,amount:100*M,sales:100*M,quarters:[25*M,25*M,25*M,25*M],revenue:10e9,finance:0,trade:0,buyerUsed:0,pairUsed:0,flags:[false,null,null,null,null,null,null]};
const cfg={base:500*M,grade:'TV3',discount:0,used:0,usedRisk:0,sales:1e9,pair:'ar',target:121.6*M,rate:.1};
for(const [quarters,multiplier] of [[[1,0,0,99],3],[[0,20,0,80],2],[[0,0,20,80],3],[[0,0,0,100],6]]){
 assert.equal(estimateRange({...row,quarters:quarters.map(a=>a*M)},cfg).maximum,100*M*multiplier);
}
assert.equal(estimateRange({...row,mode:1,evidence:170*M},cfg).maximum,170*M);
const group=Array.from({length:5},(_,i)=>({...row,id:i+1,submission:{desiredCover:4*M,days:60,sequence:i+1}}));
const rows=group.map((b,i)=>({...b,amount:i?122.6*M:9.6*M,sales:i?122.6*M:9.6*M,quarters:Array(4).fill(i?30.65*M:2.4*M)}));
assert.equal(classify(rows[0],cfg.base),'2% 기준 미달');
for(const [target,category] of [[109.44*M,'선택권 자동 탐색'],[121.6*M,'5% 이상 필수 포함']]){
 const matched=rows.map((b,i)=>i?b:{...b,submission:{...b.submission,desiredCover:target===109.44*M?2*M:4*M}});
 const result=runDesign({...cfg,target},matched),p=result.plans[0],newbie=p.adjustments[1];
 assert(result.within);assert.equal(p.amount,target);assert.equal(newbie.category,category);
 assert.equal(newbie.amount,Math.ceil(newbie.amountCents/85));
 assert.equal(newbie.intakeCents,newbie.amount*85);
 assert.equal(p.smallOmitted,0);
 assert.equal(p.estimatedTotal,490.4*M+newbie.amount);
}
const limited=runDesign({...cfg,sales:253*M},rows);
for(const plan of limited.plans)assert(plan.estimatedTotal<=506*M);
assert(limited.evidence.salesCap);assert(!limited.within);
const full=group.map((b,i)=>i?b:{...b,submission:null});
for(const [quarters,max] of [[[25,25,25,25],300],[[0,20,30,50],200],[[0,0,0,100],600]]){
 const result=runDesign({...cfg,target:999*M},full.map((b,i)=>i?b:{...b,quarters:quarters.map(n=>n*M)}));
 const p=result.plans[0],x=p.adjustments[1];
 const bound=Math.max(...[60,75,90,105,120,135,150,165,180].map(d=>{const t=Math.floor(36500/d);return Math.floor(max*85/t)*M*t;}));
 assert.equal(x.amountCents,bound);
 assert(x.amount<=max*M);assert(x.amount>100*M);
 assert.equal(p.amount,4*24.32*M+bound/100);
 assert.equal(x.amountCents+Object.values(x.cuts).reduce((a,v)=>a+v,0),x.intakeCents);
}
console.log('PASS 300%, annualized 150%, gaps, 2% and 5% reclassification, global ceiling, applied amounts');
