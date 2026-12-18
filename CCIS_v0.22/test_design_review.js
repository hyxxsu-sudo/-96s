// Run after installing the frontend development dependencies: node test_design_review.js
const {JSDOM}=require('./frontend/node_modules/jsdom');
const fs=require('node:fs'),assert=require('node:assert/strict');
const dom=new JSDOM(fs.readFileSync(__dirname+'/static/designer.html','utf8'),{runScripts:'dangerously',beforeParse(w){
  w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  Object.assign(w,{TextEncoder,Blob});
}});
const w=dom.window,g=s=>w.eval(s),q=s=>w.document.querySelector(s);
assert.equal(g('contractCap(7000000000,10000000000)'),1e10);
assert.equal(g('contractCap(7000000001,10000000000)'),5e9);
assert.equal(g('step'),0);
q('#next').click();
const b=g('eligible()[0]'),base=g('base()');
// The OS may deliver the last input before or after compositionend.
const search=q('#search'), visible=()=>[...w.document.querySelectorAll('.screening tbody tr')].filter(r=>!r.hidden);
const initial=visible().length, text=b.name.split(' ')[0];
function typeQuery(value,composing=false,index=value.length){
 search.value=value;search.setSelectionRange(index,index);
 search.dispatchEvent(new w.InputEvent('input',{bubbles:true,isComposing:composing}));
 assert.equal(q('#search'),search);assert.equal(w.document.activeElement,search);
 assert.equal(search.selectionStart,index);
}
search.focus();
search.dispatchEvent(new w.CompositionEvent('compositionstart'));
for(const value of ['ㄱ','가',text]){typeQuery(value,true);assert.equal(visible().length,initial);}
search.dispatchEvent(new w.CompositionEvent('compositionend',{data:text}));
assert(visible().length>0&&visible().length<initial);
assert(visible().some(r=>r.textContent.includes(b.name)));
typeQuery(text.normalize('NFD'),false,1);
assert(visible().some(r=>r.textContent.includes(b.name)));
typeQuery(b.code.toLowerCase());assert.equal(visible().length,1);
typeQuery(b.bizNo.replaceAll('-',''));assert.equal(visible().length,1);
typeQuery('없는기업9999');assert.equal(visible().length,0);
typeQuery('');assert.equal(visible().length,initial);
const box=k=>q('[data-buyer="'+b.id+'"][data-check="'+k+'"]');
const note=value=>{const n=q('.legal-note');n.value=value;n.dispatchEvent(new w.Event('input'));};
box('legal').click();
assert.equal(b.state,'적격');assert.equal(g('base()'),base);
assert(q('#next').disabled);
note('   ');w.go(2);assert.equal(g('step'),1);
note('종결 자료 확인');assert(!q('#next').disabled);
box('violation').click();assert.equal(b.state,'제외');assert.equal(g('base()'),base);box('violation').click();
box('cash').click();assert.equal(b.state,'제외');assert.equal(g('base()'),base-b.sales);box('cash').click();
const saved=g('JSON.parse(JSON.stringify(dossier()))');w.restoreDossier(saved);q('#next').click();
assert.equal(q('.legal-note').value,'종결 자료 확인');
q('#next').click();q('[data-design="ar"]').click();q('#next').click();
g('config.target=1500000000;config.rate=.4;calculate()');
assert.equal(g('step'),4);assert(q('#result').textContent.includes('종결 자료 확인'));
assert(w.designWorkbook().size>0);
const terms=Array.from({length:10},(_,i)=>({
  id:i+1,name:'B'+i,grade:'TV3',pd:.5,sector:'C',size:'중소기업',mode:0,amount:100e6,sales:100e6,
  quarters:Array(4).fill(25e6),revenue:10e9,finance:0,trade:0,buyerUsed:0,pairUsed:0,
  flags:[i===0,i===0,null,null,null,null,null],legal:i<7?'예':'아니요',submission:{sequence:i+1,days:60,desiredCover:10e6}
}));
const c={base:1e9,grade:'TV3',discount:0,used:0,usedRisk:0,sales:2e9,pair:'ar',target:608e6,rate:.3};
const first=w.runDesign(c,terms).plans[0];
assert.equal(first.ids.length,10);assert.equal(first.riskShare,.7);assert.equal(first.cap,1e10);
terms[7].legal='예';
const second=w.runDesign(c,terms).plans[0];
assert.equal(second.riskShare,.8);assert.equal(second.cap,5e9);assert.equal(first.rate,second.rate);
assert.equal(second.surcharge,0);
dom.window.close();
console.log('PASS review, note gate, restored case, legal share, deduplication, 70% boundary, no legal surcharge');
