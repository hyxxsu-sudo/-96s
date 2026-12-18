const {JSDOM,VirtualConsole}=require('jsdom');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {mkdtempSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const {once}=require('node:events');
const {createInterface}=require('node:readline');
const tmp=mkdtempSync(join(tmpdir(),'ccis-dom-'));
const startup="import socket,uvicorn; from app import app; sock=socket.socket(); sock.bind(('127.0.0.1',0)); print(sock.getsockname()[1],flush=True); uvicorn.Server(uvicorn.Config(app,log_level='error')).run(sockets=[sock])";
const server=spawn(process.env.CCIS_PYTHON||'python',['-c',startup],{cwd:resolve(__dirname,'..'),env:{...process.env,CCIS_DB:join(tmp,'check.db'),CCIS_PASSWORD:'local-review-pass'},stdio:['ignore','pipe','inherit']});
const closed=once(server,'close');
(async()=>{
 const base=await new Promise((resolve,reject)=>{
   const lines=createInterface({input:server.stdout});
   lines.once('line',line=>resolve('http://127.0.0.1:'+Number(line)));
   server.once('error',reject);server.once('exit',()=>reject(Error('Server exited before startup')));
 });
 let ready=false;
 for(let i=0;i<150;i++){try{ready=(await fetch(base)).ok}catch{}if(ready)break;await new Promise(r=>setTimeout(r,50))}
 assert(ready,'Server did not become ready');
 const errors=[],vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
 const dom=await JSDOM.fromURL(base,{resources:'usable',runScripts:'dangerously',virtualConsole:vc,pretendToBeVisual:true,beforeParse(w){w.fetch=(path,opts)=>fetch(new URL(path,base),opts);w.confirm=()=>true;w.prompt=()=>'DOM test'}});
 const {document:doc}=dom.window;
 const q=s=>doc.querySelector(s),buttons=()=>[...doc.querySelectorAll('button')],btn=s=>buttons().find(x=>x.textContent===s&&!x.closest('[hidden]'));
 async function wait(fn,msg){for(let i=0;i<200;i++){if(fn())return;await new Promise(r=>setTimeout(r,30))}throw Error(msg+' '+doc.body.textContent.slice(-400))}
 function fill(el,value){Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype,'value').set.call(el,value);el.dispatchEvent(new dom.window.Event('input',{bubbles:true}))}
 async function click(t,ready){await wait(()=>btn(t),'button '+t);btn(t).click();await wait(ready,t)}
 await wait(()=>q('#pw'),'login');fill(q('#pw'),'local-review-pass');q('form').dispatchEvent(new dom.window.Event('submit',{bubbles:true,cancelable:true}));
 await wait(()=>doc.body.textContent.includes('기업신용 현황'),'dashboard');await click('기업정보',()=>q('#search'));assert.equal(q('tbody').rows.length,25);
 const firstId=()=>q('tbody tr td').textContent;
 const col=(name)=>q('button[aria-label="'+name+'"]');
 col('기업 ID 오름차순 정렬').click();await wait(()=>firstId()==='B001','ascending across pages');
 col('기업 ID 내림차순 정렬').click();await wait(()=>firstId()==='C010','descending across pages');
 await click('열 필터',()=>q('select[aria-label="기업 형태 필터"]'));
 function pick(name,value){const el=q('select[aria-label="'+name+' 필터"]');el.value=value;el.dispatchEvent(new dom.window.Event('change',{bubbles:true}))}
 pick('기업 형태','개인기업');await wait(()=>q('tbody').rows.length===16,'all sole proprietors');
 pick('기업 구분','구매자');await wait(()=>q('tbody').rows.length===14,'combined filters');
 assert([...q('tbody').rows].every(r=>r.cells[3].textContent==='개인기업'&&r.cells[5].textContent.includes('-01-')));
 const number=q('tbody tr').cells[5].textContent;
 await click('필터·정렬 초기화',()=>q('tbody').rows.length===25&&firstId()==='C001');
 fill(q('#search'),number.replaceAll('-',''));await wait(()=>q('tbody').rows.length===1,'compact registration number search');
 fill(q('#search'),'C002');await wait(()=>q('tbody').rows.length===1,'search');q('.companylink').click();await wait(()=>doc.body.textContent.includes('2024년 · KSIC G'),'peers');await click('개별 재평가',()=>doc.body.textContent.includes('평가 이력을 저장했습니다.'));
 await click('목록',()=>q('#search')?.value==='C002');await click('신용평가 이력',()=>buttons().some(x=>x.textContent.startsWith('재현 #')));buttons().find(x=>x.textContent.startsWith('재현 #')).click();await wait(()=>doc.body.textContent.includes('현행 엔진 일치'),'snapshot');
 await click('업종 데이터 품질',()=>doc.body.textContent.includes('1,205'));await click('DART 공시',()=>doc.body.textContent.includes('삼성전자'));await click('관측 시점 복원',()=>btn('복원'));await click('복원',()=>doc.body.textContent.includes('관측 당시 입력값'));await click('JSON 입출력',()=>q('input[type=file]'));await click('시스템 설정',()=>doc.body.textContent.includes('TV 등급별 PD'));
 await click('기업정보',()=>q('#search'));await click('기업 추가',()=>doc.body.textContent.includes('KSIC 대분류'));await click('취소',()=>q('#search'));await click('매출정보',()=>doc.body.textContent.includes('매출정보 조회'));
 fill(q('#search'),'C001');await wait(()=>q('tbody').rows.length===1,'C001 search');q('.companylink').click();
 const salesPanel=()=>q('section[aria-label="매출처별 분기 매출"]');
 await wait(salesPanel,'C001 quarterly sales');
 const source=require('../data.json').sales.filter(s=>s.contractor==='C001');
 function checkQuarterTable(years){
   const order=[1,2,3,4].sort((a,b)=>years[a-1]-years[b-1]||a-b);
   const table=salesPanel().querySelector('table');
   const values=row=>[...row.cells].map(c=>c.textContent);
   const headers=values(table.tHead.rows[0]);
   order.forEach((q,i)=>assert(headers[5+i].startsWith(years[q-1]+'년 '+q+'분기')));
   const selected=source.filter(s=>s.year===years[s.quarter-1]);
   const ids=new Set(selected.map(s=>s.buyer));
   assert.equal(table.tBodies[0].rows.length,ids.size);
   const amounts=items=>items.length?items.reduce((sum,s)=>sum+s.total,0).toLocaleString('ko-KR'):'—';
   function expected(items){
     return [...order.map(q=>amounts(items.filter(s=>s.quarter===q))),amounts(items)];
   }
   for(const row of table.tBodies[0].rows){
     const [id,name,identity,number,related,...amountCells]=values(row);
     assert(ids.delete(id));
     assert.equal(related,id.startsWith('O01-')?'—':'부');
     if(id.startsWith('O01-')){
       assert.match(name,/\(가상\)$/);assert.match(number,/^\d{3}-\d{2}-\d{5}$/);
       assert.match(identity,/^\d{6}-(?:•{7}|\d{7})$/);
     }
     assert.deepEqual(amountCells,expected(selected.filter(s=>s.buyer===id)));
   }
   assert.deepEqual(values(table.tFoot.rows[0]).slice(5),expected(selected));
 }
 checkQuarterTable([2026,2026,2026,2025]);
 const yearSelect=salesPanel().querySelector('select');
 yearSelect.value='2026';yearSelect.dispatchEvent(new dom.window.Event('change',{bubbles:true}));
 await wait(()=>salesPanel().querySelector('thead').textContent.includes('2026년 4분기'),'calendar year');
 checkQuarterTable([2026,2026,2026,2026]);
 await click('목록',()=>q('#search'));
 fill(q('#search'),'1년 미만 포함');
 await wait(()=>q('tbody').rows.length===5,'five partial-year contractors');
 assert([...doc.querySelectorAll('.companylink')].every(x=>x.textContent.includes('(1년 미만 포함)')));
 fill(q('#search'),'C010');await wait(()=>q('tbody').rows.length===1,'contractor search');q('.companylink').click();
 await wait(()=>q('section[aria-label="매출처별 분기 매출"] table'),'C010 sales');
 assert(doc.body.textContent.includes('푸른정밀 (가상) (1년 미만 포함)'));
 const grid=q('section[aria-label="매출처별 분기 매출"] table');
 for(const [index,id] of ['B057','B026','B071'].entries()){
  const cells=[...[...grid.tBodies[0].rows].find(r=>r.cells[0].textContent===id).cells].slice(-5,-1);
  assert.deepEqual(cells.map(c=>c.textContent==='—'),[0,1,2,3].map(i=>i<=index));
 }

 const transferRows=()=>[...doc.querySelectorAll('section')].find(s=>s.querySelector('h2')?.textContent==='설계 시뮬레이터 전달 자료')?.querySelector('table')?.querySelectorAll('tbody tr');
 const buyerRow=(id)=>[...(transferRows()??[])].find(row=>row.cells[0]?.textContent===id);
 await wait(()=>doc.body.textContent.includes('거래 구매자 35개')&&buyerRow('B047'),'30 buyer inputs');
 const invoiceHeader=col('법인등록번호(주민등록번호) 오름차순 정렬').closest('th');
 const invoiceRows=[...invoiceHeader.closest('table').tBodies[0].rows];
 function invoiceIdentity(id){
   return invoiceRows.find(row=>row.cells[0].textContent===id).cells[invoiceHeader.cellIndex].textContent;
 }
 assert.match(invoiceIdentity('B026'),/^\d{6}-•{7}$/);
 assert.match(invoiceIdentity('B023'),/^\d{6}-\d{7}$/);
 assert.match(invoiceIdentity('O10-001'),/^\d{6}-•{7}$/);
 assert.match(invoiceIdentity('O10-002'),/^\d{6}-\d{7}$/);
 for(const row of invoiceRows.filter(row=>row.cells[0].textContent.startsWith('O10-'))){
   assert.match(row.cells[1].textContent,/\(가상\)$/);
   assert.match(row.cells[3].textContent,/^\d{3}-\d{2}-\d{5}$/);
 }
 assert.equal(buyerRow('B092').cells[2].textContent,'여');
 assert.equal(buyerRow('B053').cells[2].textContent,'부');
 assert(buyerRow('B091').textContent.includes('84113')&&buyerRow('B100').textContent.includes('84213'));
 assert(buyerRow('B047').textContent.includes('미동의')&&!doc.body.textContent.includes('기준 통과'));
 await click('기업정보',()=>doc.body.textContent.includes('기업정보 조회'));fill(q('#search'),'B047');await wait(()=>q('tbody').rows.length===1,'individual search');q('.companylink').click();
 await click('수정',()=>q('fieldset select'));const selects=doc.querySelectorAll('fieldset select');
 assert.equal(selects[0].value,'yes');assert.equal(selects[1].value,'no');selects[1].value='yes';selects[1].dispatchEvent(new dom.window.Event('change',{bubbles:true}));
 await click('저장',()=>doc.body.textContent.includes('기업정보 조회')&&!q('fieldset'));
 await click('매출정보',()=>doc.body.textContent.includes('매출정보 조회'));fill(q('#search'),'C010');await wait(()=>q('tbody').rows.length===1,'contractor search after consent');q('.companylink').click();
 await wait(()=>doc.body.textContent.includes('거래 구매자 35개')&&buyerRow('B047')&&!buyerRow('B047').textContent.includes('미동의'),'changed consent');
 const branch=buyerRow('B101');
 assert(branch&&branch.textContent.includes('B023')&&branch.textContent.includes('-85-'));
 await click('기업정보',()=>q('#search'));fill(q('#search'),'B026');await wait(()=>q('tbody').rows.length===1,'consenting individual');
 q('.companylink').click();await click('뒷자리 보기',()=>btn('뒷자리 가리기'));
 assert(/\d{6}-[12]\d{6}/.test(q('main').textContent));
 await click('뒷자리 가리기',()=>btn('뒷자리 보기'));assert(!/\d{6}-[12]\d{6}/.test(q('main').textContent));
 await click('목록',()=>q('#search'));fill(q('#search'),'B096');await wait(()=>q('tbody tr').cells[0].textContent==='B096','nonconsenting individual');
 q('.companylink').click();await wait(()=>btn('뒷자리 보기')?.disabled,'masked nonconsenting individual');
 await click('로그아웃',()=>q('#pw'));assert.deepEqual(errors,[]);dom.window.close();console.log('PASS: built React DOM + live HTTP: column filters, cross-page sort both ways, business number search, login, dashboard, list, search, drilldown, dated BOK tables, save rating, back, replay, catalog quality, DART, observation, transfer/settings/editor screens, masked/revealed identifiers, 5 branch invoices, four consent cases, edited source consent with unchanged buyer count, logout')
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{server.kill();await closed;rmSync(tmp,{recursive:true,force:true})})
