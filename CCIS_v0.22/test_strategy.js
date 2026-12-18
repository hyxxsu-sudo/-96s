// Run with the same jsdom installation as test_proposal.js.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {JSDOM}=require('./frontend/node_modules/jsdom');
const w=new JSDOM(fs.readFileSync(__dirname+'/static/designer.html','utf8'),{
 runScripts:'dangerously',beforeParse(win){
  win.scrollTo=()=>{};win.HTMLElement.prototype.scrollIntoView=()=>{};
  Object.assign(win,{TextEncoder,Blob});
 }
}).window;
const config={base:6e9,grade:'TV4',discount:0,used:0,usedRisk:0,pair:'max',sales:6e9,premium:3600000,allowance:5};
const buyers=[120,90,60,60,30,25].map((u,i)=>{
 const sales=u*7600000;
 return {id:i+1,name:'ABCDEF'[i]+'사',grade:i===5?'TV10':'TV6',pd:i===5?12:1.824,
  size:'중소기업',finance:0,trade:0,pairUsed:0,buyerUsed:0,sector:'C',flags:[],
  amount:sales,sales,revenue:i===3?250000000:1e10,quarters:Array(4).fill(sales/4),mode:1,evidence:sales};
});
function render(overrides={},rows=buyers){
 const out=w.runDesign({...config,...overrides},rows);
 w.testOutput=out;w.eval('output=window.testOutput;planIndex=0');
 const before=JSON.stringify(out),p=out.plans[0],ids=new Set(p.ids);
 const details=out.all.map(b=>({...b,...p.adjustments[b.id]}));
 const div=w.document.createElement('div');
 div.innerHTML=w.proposalSheet(p,out.goal,details,ids,true);
 const strategy=div.querySelector('.strategy');
 assert.equal(strategy.querySelectorAll('h3').length,1);
 assert.equal(strategy.querySelectorAll('li').length,2);
 assert(!strategy.querySelector('table,dl,img,script'));
 assert(!/undefined|NaN|Infinity/.test(strategy.textContent));
 assert(!w.proposalSheet(p,out.goal,details,ids,false).includes('설계전략'));
 assert.equal(JSON.stringify(out),before);
 return strategy.textContent;
}
try{
 w.selectContract('C008');
 const limited=render();
 for(const t of ['60%','6,080만 원','E사는 포함하고 F사는 제외','464만 9,070원','357만 5,040원','21억 2,800만 원','5%p'])assert(limited.includes(t),t);
 const all=render({premium:4650000});
 assert(all.includes('선택권을 행사하지 않았습니다')&&all.includes('22억 6,784만 원'));
 assert(!all.includes('F사는 제외'));
 const capped=render({unlimited:false,maxBuyers:5});
 assert(capped.includes('한도 5곳')&&!capped.includes('464만 9,070원'));
 const missed=render({premium:80000000});
 assert(missed.includes('목표 미충족')&&missed.includes('하한보다')&&!missed.includes('추천합니다'));
 const renamed=render({},buyers.map((b,i)=>i===5?{...b,name:'파랑<img src=x>'}:b));
 assert(renamed.includes('파랑<img src=x>')&&!renamed.includes('F사'));
 const noChoice=render({base:3e9},buyers.slice(0,5));
 assert(noChoice.includes('선택권을 행사할 수 있는 구매자가 없었습니다'));
 console.log('PASS strategy narrative, repricing, exclusions, targets and safe staff-only output');
}finally{w.close()}
