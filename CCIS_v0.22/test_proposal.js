const fs=require('node:fs'),assert=require('node:assert/strict'),{JSDOM}=require('./frontend/node_modules/jsdom');
const w=new JSDOM(fs.readFileSync(process.argv[2]||__dirname+'/static/designer.html','utf8'),{runScripts:'dangerously',beforeParse(w){w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};Object.assign(w,{TextEncoder,Blob})}}).window;
const q=s=>w.document.querySelector(s),qa=s=>[...w.document.querySelectorAll(s)];
const text=s=>q(s).textContent;
function checkStrategy(root,out,p){
 const strategy=root.querySelector('.staff-pane .strategy');
 assert(!root.querySelector('.client-pane .strategy'));
 assert.deepEqual([...strategy.querySelectorAll('.st-row h4')].map(h=>h.textContent),
  ['01설계 목표','02구매자별 배분','03선택권 판단','04설계 결과']);
 const goal=strategy.querySelector('.st-row p').textContent;
 const g=out.goal;
 assert(goal.includes(w.strategyMoney(g.pair==='ar'?g.target:g.premium)));
 if(g.pair!=='max')assert(goal.includes(g.rate.toFixed(2)+'%'));
 assert.equal(strategy.querySelector('.st-status').textContent.includes('목표 충족'),w.meets(g,p));
 const figures=[...strategy.querySelectorAll('.st-figures strong')].map(el=>el.textContent);
 assert.deepEqual(figures,[w.strategyMoney(p.premium),w.strategyMoney(p.amount),...(g.pair==='max'?[]:[p.rate.toFixed(3)+'%'])]);
 const bars=[...strategy.querySelectorAll('.st-strip span')];
 const keys=[...strategy.querySelectorAll('.st-key')];
 const selected=out.all.filter(b=>p.ids.includes(b.id)).map(b=>({...b,...p.adjustments[b.id]})).sort((a,b)=>b.amountCents-a.amountCents);
 assert.equal(keys.length,p.ids.length);
 assert.equal(bars.length,keys.length);
 let total=0;
 keys.forEach((key,i)=>{
  const b=selected[i],share=parseFloat(key.querySelector('b').textContent);
  assert.equal(key.firstElementChild.textContent,b.name);
  assert.equal(Number(bars[i].style.getPropertyValue('--weight')),b.amountCents);
  assert.equal(key.style.getPropertyValue('--swatch'),bars[i].style.getPropertyValue('--swatch'));
  assert(Math.abs(share-b.amountCents/p.amount)<.1);
  total+=Math.round(share*10);
 });
 assert.equal(total,1000);
 const detail=strategy.querySelector('.st-detail');
 keys[0].click();
 assert(detail.textContent.includes(selected[0].name)&&detail.textContent.includes(w.strategyMoney(selected[0].amountCents/100)));
 keys[1].click();
 assert(detail.textContent.includes(selected[1].name));
 assert.equal(keys[0].getAttribute('aria-expanded'),'false');
 keys[1].click();
 assert.equal(detail.textContent,'');
}
const setNote=(note,value)=>{note.value=value;note.dispatchEvent(new w.Event('input',{bubbles:true}));};
try{
 for(const [id,n,cfg] of [['C008',1,{pair:'max',premium:70e6,allowance:50}],['C010',2,{pair:'ar',target:25e8,rate:.4}],['C009',3,{pair:'pr',premium:6e6,allowance:10,rate:.3}]]){
  w.selectContract(id);
  assert(text('.case-tags').includes(n+'번 시연'));
  assert(!/\(가상\)|목적\d 시연용/.test(text('#case-picker')));
  const out=w.runDesign({...w.activeConfig(),...cfg},w.activeRows());w.finishSearch({output:out});
  assert.equal(out.plans.length,3);
  const strategies=new Set();
  out.plans.forEach((p,i)=>{
   w.switchPlan(i+1);
   const [client,staff]=qa('.sheet-tabs [role=tab]');
   client.click();
   assert(q('.staff-pane').hidden&&!q('.client-pane').hidden);
   assert(!/TV\d|유효등급|전략|평균부도확률|미확인|\(가상\)|검토의견/.test(text('.client-pane')));
   staff.click();
   assert(!q('.staff-pane').hidden&&q('.client-pane').hidden);
   assert(/목표|보험료|가입/.test(text('.strategy')));
   assert(!/대손율|지원협약|미확인|NaN|undefined/.test(text('.staff-sheet')));
   assert(text('.staff-sheet').includes('유효신용등급'));
   for(const pane of ['.staff-sheet','.client-sheet']){
    const rows=qa(pane+' tbody tr');
    assert.equal(rows.length,p.ids.length);
    assert.equal(rows.reduce((s,r)=>s+Number(r.cells[r.cells.length-5].textContent.replaceAll(',',''))*1e6,0),p.cover);
    assert.equal(Math.round(rows.reduce((s,r)=>s+Number(r.cells[r.cells.length-2].textContent.replaceAll(',',''))*1e6,0)),p.amount);
    assert.equal(text(pane+' .premium-line strong'),p.premium.toLocaleString('ko-KR')+'원');
   }
   checkStrategy(q('#result'),out,p);
   strategies.add(text('.strategy'));
   if(p.primeOmitted)assert(text('.strategy').includes('우량 구매자'));
   if(p.smallOmitted)assert(text('.strategy').includes('선택권'));
  });
  assert.equal(strategies.size,3);
  console.log(id,'3 plans verified');
 }
 w.selectContract("C010");w.go(1);
 const box=q('[data-exclude]'),id=box.dataset.exclude,sel='#exclude-note-'+id;
 assert(q(sel).disabled);box.click();assert(!q(sel).disabled&&q(sel).required&&q('#next').disabled);
 setNote(q(sel),'   ');w.go(3);assert.equal(w.eval('step'),1);assert.equal(w.document.activeElement.id,'exclude-note-'+id);
 setNote(q(sel),'개별 판단 (가상) <img src=x>');assert(!q('#next').disabled);w.go(2);w.go(1);
 assert(q('[data-exclude]').checked&&q(sel).value.includes('개별 판단'));
 const r=w.runDesign({...w.activeConfig(),pair:'ar',rate:.4,target:25e8},w.activeRows());
 assert(r.plans.every(p=>!p.ids.includes(+id)));w.finishSearch({output:r});
 assert(!text('.client-pane').includes('개별 판단'));assert(text('.staff-pane').includes('개별 판단'));
 const rec=w.makeRecord('테스트','sample');w.eval('currentRecord='+JSON.stringify(rec));w.showSavedStep(4);
 assert(q('#savedPage .staff-pane').hidden);qa('#savedPage .sheet-tabs [role=tab]')[1].click();
 assert(!q('#savedPage .staff-pane').hidden);assert(text('#savedPage .staff-pane').includes('개별 판단 (가상)'));assert(!q('#savedPage img'));
 checkStrategy(q('#savedPage'),r,r.plans[0]);
 w.go(1);q('[data-exclude]').click();assert(q(sel).disabled&&!q('#next').disabled);
 console.log('PASS gates, saved tabs, exclusions and restored notes');
}finally{w.close()}

