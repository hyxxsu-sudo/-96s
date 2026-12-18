// node test_goals.js
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/static/designer.html','utf8');
const {runDesign,relativeError,quote}=vm.runInNewContext(html.split('<script id="design-engine">')[1].split('</script>')[0]+'\n;({runDesign,relativeError,quote})');
for(const [k,g,step] of [['rate',.4,.001],['target',1e9,1],['premium',1e6,10]]){
 for(const sign of [-1,1]){
  const edge=g*(1+sign*.02);
  assert.equal(relativeError(k,{[k]:edge},{[k]:g}),.02);
  assert(relativeError(k,{[k]:edge+sign*step},{[k]:g})>.02);
 }
}
const M=1e6;
const rows=Array.from({length:5},(_,i)=>({id:i+1,name:'B'+i,grade:'TV3',pd:i+1,sector:'C',size:'중소기업',mode:0,amount:100*M,sales:100*M,quarters:[25*M,25*M,25*M,25*M],revenue:10e9,finance:0,trade:0,buyerUsed:0,pairUsed:0,flags:[false,null,null,null,null,null,null],submission:i?{desiredCover:4*M,days:60,sequence:i+1}:null}));
const c={base:500*M,grade:'TV3',discount:0,used:0,usedRisk:0,sales:1e9,pair:'ar',target:304*M,rate:.4,premium:1e6};
const candidates=[];
for(let d=60;d<=180;d+=15){
 // Enumerate all terms and whole-million choices independently of the optimizer.
 const turn=Math.floor(36500/d);
 for(let units=Math.ceil(2000/turn);units<=Math.floor(25500/turn);units++){
  const buyers=rows.map((b,i)=>{
   const days=i?60:d, t=Math.floor(36500/days),cover=(i?4:units)*M;
   return {days,cover,amountCents:cover*t,cycleRisk:b.pd/100/(t/100),risky:false};
  });
  const amount=buyers.reduce((n,b)=>n+b.amountCents,0);
  const p=quote(buyers,amount,{...c,extra:0});
  candidates.push({target:amount/100,rate:p.rate,premium:p.premium});
 }
}
for(const [pair,[a,b]] of Object.entries({ar:['target','rate'],ap:['target','premium']})){
 for(const offset of [0,.01,1]){
  const goal={...c,pair,[a]:candidates[3][a]*(1+offset),[b]:candidates[3][b]*(1+offset)};
  if(b==='rate')goal[b]=Math.round(goal[b]*1000)/1000;
  goal[a]=Math.round(goal[a]);
  if(b!=='rate')goal[b]=Math.round(goal[b]);
  const cases=candidates.map(p=>[relativeError(a,p,goal),relativeError(b,p,goal)]);
  const result=runDesign(goal,rows);
  assert(result.exact);
  const low=Math.min(...cases.map(t=>Math.max(...t)));
  assert.equal(result.within,low<=.02);
  const best=result.within?result.plans[0]:result.plans[2];
  assert.equal(Math.max(...best.errors),low);
  if(!result.within){
    assert.equal(result.plans.length,3);
    for(let i=0;i<2;i++)assert.equal(result.plans[i].errors[i],Math.min(...cases.map(t=>t[i])));
  }
  assert.equal(JSON.stringify(result.plans),JSON.stringify(runDesign({...goal,priority:b},rows).plans));
 }
}

for(const pair of ['max','pr']){
 for(const rule of [{premium:500000,allowance:10},{premium:candidates[13].premium,allowance:0},{premium:1800000,allowance:30}]){
  const g={...c,pair,...rule,rate:.4};
  const permitted=candidates.filter(p=>p.premium>=g.premium-g.allowance*10000&&p.premium<=g.premium+g.allowance*10000);
  const result=runDesign(g,rows);
  assert.equal(result.within,permitted.length>0);
  const main=result.plans[0];
  assert(result.plans.every(p=>p.premium<=g.premium+g.allowance*10000));
  if(permitted.length){
   if(pair==='max'){
    assert.equal(main.amount,Math.max(...permitted.map(p=>p.target)));
    assert.equal(result.plans.at(-1).rate,Math.min(...permitted.map(p=>p.rate)));
   }else{
    assert.equal(Math.abs(main.rate-g.rate),Math.min(...permitted.map(p=>Math.abs(p.rate-g.rate))));
   }
  }
 }
}
console.log('PASS independent enumeration, fixed premium range, max receivables, minimum rate, custom rate and real demand');
