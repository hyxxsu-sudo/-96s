const fs=require('node:fs'),assert=require('node:assert/strict'),{DatabaseSync}=require('node:sqlite');
const {JSDOM}=require(process.cwd()+'/CCIS_v0.22/frontend/node_modules/jsdom');
const root=process.argv[2];
const db=new DatabaseSync(':memory:');
db.exec(fs.readFileSync(root+'/dist/drizzle/0000_site_access.sql','utf8'));
db.exec(fs.readFileSync(root+'/dist/drizzle/0001_confirmed_designs.sql','utf8'));
const env={DB:{prepare(sql){
 const st=db.prepare(sql);let args=[];
 return {bind(...a){args=a;return this},async all(){return {results:st.all(...args)}},async first(){return st.get(...args)},async run(){return {meta:st.run(...args)}}};
}}};
const initial=crypto.randomUUID(),c=require('node:crypto');
const seal=(bytes,key)=>{
 const iv=c.randomBytes(12),cipher=c.createCipheriv('aes-256-gcm',key,iv);
 return Buffer.concat([iv,cipher.update(bytes),cipher.final(),cipher.getAuthTag()]).toString('base64');
};
const key=c.randomBytes(32),salt=c.randomBytes(16);
const wrapped=seal(key,c.pbkdf2Sync(initial,salt,600000,32,'sha256'));
const pageKey=c.randomBytes(32);
env.DASARANG_PAGE_V11=pageKey.toString('base64');
const webPage=process.argv[3]?fs.readFileSync(process.argv[3]):
 require(require('node:path').resolve(root,'scripts/compose.cjs')).compose(fs.readFileSync('CCIS_v0.22/static/designer.html','utf8'));
const payload=seal(require('node:zlib').gzipSync(webPage),pageKey);
const origin='https://unit.invalid';
(async()=>{
const src=fs.readFileSync(root+'/dist/server/index.js','utf8').split('// sealed payload')[0]+'const sealed='+JSON.stringify(payload)+';';
const load=async code=>(await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))).default;
const next=await load(src);
let worker=next;
if(process.argv[4]){
 const old=fs.readFileSync(process.argv[4],'utf8').split('// sealed payload')[0];
 const oldPage=fs.readFileSync(process.argv[5]);
 const older=seal(require('node:zlib').gzipSync(oldPage),key);
 worker=await load(old+'const sealed='+JSON.stringify(older)+';');
}
const call=(path,body,uid='owner',ref=origin,bindings=env,extra={})=>worker.fetch(new Request(origin+path,{method:body?'POST':'GET',headers:{...extra,...(uid?{'oai-authenticated-user-id':uid}:{}),origin:ref,'content-type':'application/json'},body:body?JSON.stringify(body):undefined}),bindings);
assert.equal((await call('/challenge',{},'')).status,503);
db.prepare("INSERT INTO site_access(id,owner_id,revision,salt,envelope) VALUES(1,'owner',1,?,?)").run(salt.toString('base64'),wrapped);
const guest=await(await call('/',null,'')).text();
assert(guest.includes('id="pass"')&&!guest.includes('id="toggle"')&&!guest.includes('ccis-catalog'));
assert(!(await(await call('/',null,'visitor')).text()).includes('id="toggle"'));
assert.equal((await call('/challenge',{},'')).status,200);
assert.equal((await call('/password',{},'visitor')).status,403);
assert.equal((await call('/password',{},'')).status,401);
assert.equal((await call('/challenge',{},'owner','https://other.invalid')).status,403);
assert.equal((await call('/challenge',{},'owner',origin,{})).status,503);
const passProof=require('node:crypto').pbkdf2Sync(initial,salt,600000,32,'sha256').toString('base64');
if(worker===next){
 for(const bad of [undefined,require('node:crypto').randomBytes(32).toString('base64')]){
  const res=await call('/unlock',{revision:1,proof:passProof},'',origin,{DB:env.DB,DASARANG_PAGE_V11:bad});
  assert.equal(res.status,503);
  assert.equal(db.prepare('select failures from site_access').get().failures,0);
 }
}
const page=await(await call('/')).text();
assert(!page.includes('ccis-catalog')&&!page.includes(initial));
function device(uid='owner'){
 const dom=new JSDOM(uid==="owner"?page:guest,{runScripts:'dangerously',url:origin,beforeParse(w){
  w.fetch=(p,opts)=>call(p,JSON.parse(opts.body),uid,origin,env,opts.headers["X-Plan-Session"]?{"X-Plan-Session":opts.headers["X-Plan-Session"]}:{});w.HTMLDialogElement.prototype.showModal=function(){this.open=true};w.HTMLDialogElement.prototype.close=function(){this.open=false};w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  Object.defineProperty(w,'crypto',{value:crypto});w.TextEncoder=TextEncoder;
 }});
 const d=dom.window.document,q=id=>d.getElementById(id);
 async function go(p,n,a=n){
  if(n!==undefined&&q('extra').hidden)q('toggle').click();
  q('pass').value=p;
  if(n!==undefined){q('nextPass').value=n;q('again').value=a;}
  await q('gate').onsubmit({preventDefault(){}});
  return q('message')?.textContent??'';
 }
 return {go,q,d,close:()=>dom.window.close()};
}
const a=device(),b=device(),c=device('');
assert((await c.go(crypto.randomUUID())).includes('확인'));
await c.go(initial);assert(c.q('case-picker'));
await b.go(initial);
assert.equal(b.d.querySelectorAll('#case-picker option').length,10);
assert.equal([...b.d.querySelectorAll('#case-picker option')].filter(o=>o.textContent.includes('(1년 미만 포함)')).length,5);
const wa=c.d.defaultView,wb=b.d.defaultView;
assert.equal((await call('/plans',{action:'list'},'')).status,401);
wa.selectContract('C003');
wa.go(1);
const first=wa.eval('eligible()[0]');
wa.document.querySelector('[data-check="legal"][data-buyer="'+first.id+'"]').click();
const note=c.q('note-'+first.id);
note.value='종결 확인 · <img src=x onerror=alert(1)>';note.dispatchEvent(new wa.Event('input'));
wa.go(2);wa.changePair('max');wa.go(3);
wa.eval('config.premium=1e7;config.allowance=10;calculate()');
assert.equal(wa.eval('step'),4);
assert.equal(wa.eval('output.plans.length'),3);
wa.switchPlan(2);
function checkStaffReport(container,amounts){
 const tabs=container.querySelectorAll('.sheet-tabs [role=tab]');
 tabs[1].click();
 const report=container.querySelector('.staff-pane .st-report');
 assert(report&&!report.closest('.staff-pane').hidden);
 assert.equal(report.querySelectorAll('.st-row').length,4);
 assert(!container.querySelector('.client-pane .strategy'));
 const bars=[...report.querySelectorAll('.st-strip span')];
 assert.deepEqual(bars.map(b=>Number(b.style.getPropertyValue('--weight'))),amounts);
 const key=report.querySelector('.st-key');
 key.click();
 assert(report.querySelector('.st-detail').textContent.includes(key.firstElementChild.textContent));
 key.click();
 tabs[0].click();
}
const amounts=Array.from(wa.eval('Object.values(output.plans[planIndex].adjustments).map(b=>b.amountCents)')).sort((a,b)=>b-a);
if(worker===next)checkStaffReport(c.q('result'),amounts);
const chosen=wa.eval('output.plans[planIndex].premium');
wa.beginSave();c.q('saveName').value='저장 테스트 <script>';
await wa.saveSelected({preventDefault(){}});
assert(!c.q("saveNotice").hidden,c.q('saveError').textContent);
assert.equal(db.prepare("SELECT COUNT(*) AS n FROM confirmed_designs").get().n,1);
if(worker!==next){
 const previous=await wa.studioRequest({action:'list'});
 const orig=await wa.studioRequest({action:'open',id:previous.items[0].id});
 assert.equal(wa.eval('Object.values(catalog).flatMap(c=>c.buyers).length'),162);
 worker=next;
 const migrated=device('');await migrated.go(initial);
 const view=migrated.d.defaultView;
 assert.equal(view.eval('Object.values(catalog).flatMap(c=>c.buyers).length'),172);
 await view.listSaved();await view.openSaved(orig.id);
 for(let i=0;i<5;i++){view.showSavedStep(i);assert(migrated.q('savedPage').textContent.length>0);}
 await view.openSaved(orig.id,true);
 assert.equal(view.eval('step'),1);
 assert.equal(view.eval('config.premium'),1e7);
 assert(view.eval('[...draft.values()].some(x=>x.legalNote.includes("종결 확인"))'));
 assert.equal(JSON.stringify(await view.studioRequest({action:'open',id:orig.id})),JSON.stringify(orig));
 assert.equal(JSON.stringify(await wa.studioRequest({action:'list'})),JSON.stringify(previous));
 console.log('PASS 162 to 172: existing password and session, saved plan, 5 tabs, edit review and original immutable');
 migrated.close();
}
await wb.listSaved();
const list=await wb.studioRequest({action:'list'});
assert.equal(list.items.length,1);
assert.equal(list.items[0].meta.premium,chosen);
assert.equal(list.items[0].meta.number,2);
assert.equal(b.d.querySelectorAll('.savedItem').length,1);
await wb.openSaved(list.items[0].id);
assert.equal(b.d.querySelectorAll('#archive nav button').length,5);
const saved=()=>b.q("savedPage").textContent;
assert(saved().includes(chosen.toLocaleString('ko-KR')+'원'));
for(const [i,field] of ['세온정밀','종결 확인','확정 보험료 안에서 최대 보장','10,000,000','보험 설계 결과'].entries()){
 wb.showSavedStep(i);
 assert(saved().includes(field),i+' '+saved().slice(0,225));
 assert(!b.d.querySelector('#savedPage input,#savedPage textarea,#savedPage script,#archive img,#savedPage [onclick]'));
}
if(!process.argv[4]){
 checkStaffReport(b.q('savedPage'),amounts);
 console.log('PASS staff strategy, exact allocation and buyer details after web login and shared-plan restore');
}
wb.backToStudio();assert.equal(wb.eval('source.code'),'C001');
assert(!Buffer.from(db.prepare('SELECT snapshot FROM confirmed_designs').get().snapshot).includes('종결 확인'));
console.log('PASS five shared tabs, selected plan only, legal notes, non-executable display, preserved draft');

assert.equal((await call('/plans',{action:'delete',id:list.items[0].id,created:list.items[0].created},'')).status,401);
const original=list.items[0], read=()=>wa.studioRequest({action:"open",id:original.id});
const before=JSON.stringify(await read());
await wa.listSaved();await wa.openSaved(original.id,true);
assert.equal(wa.eval("step"),3,c.q("shelfMessage")?.textContent);
assert.equal(wa.eval("config.premium"),1e7);
assert.equal(wa.eval("draft.get(eligible()[0].id).legalNote"),note.value);
wa.eval("config.premium=10100000;calculate()");
assert.equal(wa.eval("step"),4);
wa.beginSave();
assert.match(c.q('saveName').value,/수정안/);
await wa.saveSelected({preventDefault(){}});
assert.equal(c.d.querySelectorAll('.savedItem').length,2,c.q('saveError').textContent);
assert.equal(JSON.stringify(await read()),before);
assert.equal(wa.eval("revisionDraft"),null);
assert.equal(wa.eval("config.premium"),1e7);
const copy=(await wb.studioRequest({action:"list"})).items.find(v=>v.id!==original.id);
assert.equal(copy.meta.parentId,original.id);
assert.equal((await wb.studioRequest({action:'open',id:copy.id})).inputs.config.premium,10100000);
await assert.rejects(()=>wa.studioRequest({action:'delete',id:copy.id,created:copy.created+1}));
await wa.openSaved(copy.id);
c.q('removeSaved').click();assert(c.q('removePlanDialog').open);
assert.equal(c.q('deleteName').textContent,copy.meta.title);
c.q('cancelDelete').click();
assert.equal((await wb.studioRequest({action:"list"})).items.length,2);
wa.requestRemoval();await wa.removeSelected();
assert.deepEqual((await wb.studioRequest({action:"list"})).items.map(v=>v.id),[original.id]);
await assert.rejects(()=>wa.studioRequest({action:'open',id:copy.id}));
assert.equal(JSON.stringify(await read()),before);
const legacy=await read();
delete legacy.inputs;
const recovered=wb.recoverV4(legacy);
const recoveredState=wb.restoreDossier(recovered.inputs,true);
assert.equal(recoveredState.config.premium,1e7);
assert.equal(recoveredState.config.allowance,10);
assert([...recoveredState.entries.values()].some(v=>v.legalNote===note.value));
console.log('PASS authenticated guest edit as copy, delete cancel/confirm, cross-client visibility, unchanged original, legacy restore');

const random=()=>crypto.randomUUID()+'한글';
const v2=random(),v3=random();
assert((await a.go(initial,'짧음')).includes('12자'));
assert((await a.go(initial,v2,v3)).includes('일치'));
assert((await a.go(initial,initial)).includes('다른'));
assert((await a.go(random(),v2)).includes('확인'));
assert((await a.go(initial,v2)).includes('완료'));
await assert.rejects(()=>wb.studioRequest({action:'list'}));c.close();b.close();
assert.equal((await call('/challenge',{},'another')).status,200);
assert((await a.go(initial)).includes('확인'));
const other=device("");await other.go(v2);
assert(other.q('case-picker'));assert.equal((await other.d.defaultView.studioRequest({action:'list'})).items[0].meta.premium,chosen);other.close();
const ch=await(await call('/challenge',{})).json();
const derive=(pw,salt)=>require('node:crypto').pbkdf2Sync(pw,Buffer.from(salt,'base64'),600000,32,'sha256').toString('base64');
const proof=derive(v2,ch.salt);
const make=()=>{const newSalt=require('node:crypto').randomBytes(16).toString('base64');return {revision:ch.revision,proof,newSalt,newProof:derive(v3,newSalt)}};
assert.equal((await call('/password',make(),'another')).status,403);
assert.equal((await call('/password',make(),'')).status,401);
const results=await Promise.all([call('/password',make()),call('/password',make())]);
assert.deepEqual(results.map(r=>r.status).sort(),[200,409]);
assert.equal((await call('/unlock',{revision:ch.revision,proof})).status,409);
assert((await a.go(v2)).includes('확인'));
await a.go(v3);assert(a.q('case-picker'));a.close();
const row=db.prepare('SELECT * FROM site_access').get();
for(const p of [initial,v2,v3,proof])assert(!JSON.stringify(row).includes(p));
for(let i=0;i<5;i++)assert.equal((await call('/unlock',{revision:3,proof})).status,403);
assert.equal((await call('/challenge',{})).status,429);
console.log('PASS anonymous password access, administrator-only changes, wrong password, fail closed, 5 partial-year labels, change twice, another client, concurrent change, old value rejected, rate limit, no DB, origin check');
})().catch(err=>{console.error(err.name,err.message.slice(0,260),err.stack?.split('\n').filter(line=>line.includes('test-auth.cjs:')).slice(-2));process.exitCode=1});
