const assert=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('./frontend/node_modules/jsdom');
const w=new JSDOM(fs.readFileSync(process.argv[2]||__dirname+'/static/designer.html','utf8'),{runScripts:'dangerously',beforeParse(w){
  w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};Object.assign(w,{TextEncoder,Blob});
}}).window;
const q=s=>w.document.querySelector(s),get=s=>w.eval(s),click=s=>{assert(q(s),'missing '+s);q(s).click()};
function input(s,x){const a=q(s);a.value=x;a.dispatchEvent(new w.Event('input',{bubbles:true}))}
function go(n){const btn=q('#nav button:nth-child('+n+')');assert(!btn.disabled,'disabled '+n);btn.click();assert.equal(get('step'),n-1,'step '+n)}
function contractor(c){const el=q('#case-picker');el.value=c;el.dispatchEvent(new w.Event('change'))}
async function test(){
 contractor('C003');go(2);
 const buyer=get('eligible()[0]'),legal='[data-buyer="'+buyer.id+'"][data-check="legal"]';
 click(legal);input('.legal-note','검토 완료');
 go(3);click('[data-design="max"]');go(4);
 input('#goal-premium','10000000');input('#goal-allowance','10');
 click('#count-unlimited');input('#max-buyers','16');
 go(2);assert(q(legal).checked);assert.equal(q('.legal-note').value,'검토 완료');
 go(4);assert.equal(q('#goal-premium').value,'10,000,000');assert.equal(q('#max-buyers').value,'16');
 click('#next');assert.equal(get('step'),4);assert(get('output.plans.length')>=2);
 w.switchPlan(2);const quote=get('output');
 go(1);go(5);assert.equal(get('planIndex'),1);assert.strictEqual(get('output'),quote);
 click('#actions .alt');assert.equal(get('step'),3);click('#next');assert.strictEqual(get('output'),quote);assert.equal(get('planIndex'),1);
 go(3);click('[data-design="max"]');go(5);assert.strictEqual(get('output'),quote);
 go(3);click('[data-design="pr"]');go(4);input('#goal-premium','6000000');input('#goal-rate','.30');
 go(3);click('[data-design="max"]');go(4);assert.equal(q('#goal-premium').value,'10,000,000');go(5);
 assert.strictEqual(get('output'),quote);assert.equal(get('planIndex'),1);
 go(3);click('[data-design="pr"]');go(4);assert.equal(q('#goal-rate').value,'0.30%');assert.equal(q('#goal-premium').value,'6,000,000');
 go(3);click('[data-design="max"]');go(1);contractor('C001');go(4);
 assert.equal(q('#goal-premium').value,'');assert.equal(get('output'),null);
 go(1);contractor('C003');go(5);assert.strictEqual(get('output'),quote);assert.equal(get('planIndex'),1);
 go(2);input('.legal-note',' ');q('#nav button:nth-child(5)').click();assert.equal(get('step'),1);assert(q('#next').disabled);
 input('.legal-note','검토 완료');go(5);assert.strictEqual(get('output'),quote);
 go(4);input('#goal-premium','10100000');assert.equal(get('output'),null);go(1);go(5);
 assert.notStrictEqual(get('output'),quote);assert.equal(get('output.goal.premium'),10100000);
 go(4);const r=w.activeRows().find(b=>!b.excluded);let complete;
 w.readRequestSheet=()=>new Promise(resolve=>{complete=resolve});
 const loading=w.uploadRequests({files:[{name:'sample.xlsx'}]});go(2);
 complete([{line:5,values:['1',r.bizNo,r.name,'90','50000000','0']}]);await loading;
 go(4);assert(q('#request-status').textContent.includes('sample.xlsx'),q('#request-status').textContent);
 assert.equal(w.activeRows().find(b=>b.id===r.id).submission.desiredCover,50000000);
 click('#wanted-only');go(2);go(4);assert(q('#wanted-only').checked);
 assert(q('#request-panel').textContent.includes('50,000,000'));
 w.clearRequests();go(1);go(4);assert(!q('#request-panel').textContent.includes('sample.xlsx'));
 console.log('PASS direct tabs, plans, same purpose, separate companies and goals, mandatory notes, recalculation, pending upload and removal');
 w.close();
}
test().catch(e=>{console.error(e.stack.slice(0,420));w.close();process.exitCode=1});
