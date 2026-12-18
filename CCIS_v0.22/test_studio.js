// Run from the repository root with node CCIS_v0.22/test_studio.js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('./frontend/node_modules/jsdom');
const html = fs.readFileSync(__dirname + '/static/designer.html', 'utf8');
const w = new JSDOM(html, {
  runScripts: 'dangerously',
  beforeParse(win) {
    win.scrollTo = win.HTMLElement.prototype.scrollIntoView = () => {};
    Object.assign(win, {TextEncoder, TextDecoder, Blob, Response, DecompressionStream});
  }
}).window;
const q = selector => w.document.querySelector(selector);
const all = selector => [...w.document.querySelectorAll(selector)];
function type(field, value) {
  field.value = value;
  field.dispatchEvent(new w.Event('input', {bubbles:true}));
}
const enter = field => field.dispatchEvent(new w.KeyboardEvent('keydown', {key:'Enter'}));
const drop = files => q('#request-drop').ondrop({preventDefault(){}, dataTransfer:{files}});

function request() {
  const rows = [
    ['순번','사업자등록번호','구매자명','결제기간 (일)','희망 가입보험금액 (원)','현재 매출채권 잔액 (원)'],
    ['1','101-81-00321','우림기술','90','50000000','0']
  ].map((values, i) => '<row r="'+(8+i)+'">'+values.map((v,j) =>
    '<c t="inlineStr" r="'+'BCDEFG'[j]+(8+i)+'"><is><t>'+v+'</t></is></c>').join('')+'</row>');
  return w.storedPackage({
    'xl/workbook.xml':'<workbook><sheets><sheet name="희망 구매자" id="r1"/></sheets></workbook>',
    'xl/_rels/workbook.xml.rels':'<Relationships><Relationship Type="worksheet" Id="r1" Target="worksheets/sheet1.xml"/></Relationships>',
    'xl/worksheets/sheet1.xml':'<worksheet><sheetData>'+rows.join('')+'</sheetData></worksheet>'
  });
}
async function test() {
  w.selectContract('C001');
  const input = q('#firm-query');
  input.dispatchEvent(new w.CompositionEvent('compositionstart'));
  type(input, '푸른정밀'.normalize('NFD'));
  enter(input);
  assert.equal(q('#case-picker').value,'C001');
  input.dispatchEvent(new w.CompositionEvent('compositionend'));
  enter(input);
  assert.equal(q('#case-picker').value,'C010');
  for (const [code, key] of [['C003','bizNo'],['C010','corporateNo']]) {
    type(q('#firm-query'), w.eval('catalog')[code][key].replaceAll('-',''));
    enter(q('#firm-query'));
    assert.equal(q('#case-picker').value, code);
  }
  for (const code of Object.keys(w.eval('catalog'))) {
    w.selectContract(code);
    w.go(1);
    assert.equal(all('.screening [data-exclude]').length, w.reviewerCandidates().length);
    assert.equal(all('.screening tbody tr').length, w.activeRows().length);
  }
  w.selectContract('C010');
  w.go(1);
  q('.screening [data-exclude]').click();
  w.go(2);
  assert.equal(w.eval('step'),1);
  assert(q('.screening textarea.exclude-note:required:focus'));
  type(q('.screening .exclude-note:required'), '심사 의견');
  w.go(2);
  assert.equal(all('.purpose-card').length,3);
  q('[data-design="ar"]').click();
  w.go(3);
  q('.limit-actions button:last-child').click();
  assert(!q('#max-buyers').disabled);
  q('.limit-actions button:first-child').click();
  assert(q('#max-buyers').disabled);
  q('#request-lookup-toggle').click();
  type(q('#lookup-query'),'1018100321');
  const hits = all('#request-lookup tbody tr').filter(row=>!row.hidden);
  assert.equal(hits.length,1);
  assert.match(hits[0].textContent,/우림기술/);
  assert(q('.request-actions a[download]').download.endsWith('.xlsx'));
  const file = request();
  await drop([Object.assign(file,{name:'신청서.xlsx'})]);
  assert.match(q('#request-status').textContent,/1곳 반영/);
  const result = () => w.activeRows().find(b=>b.submission).submission;
  assert.equal(result().days,90);
  assert.equal(result().desiredCover,50000000);
  await drop([{name:'invalid.txt'}]);
  assert(q('#request-status.error'));
  w.go(1);
  assert.equal(q('.exclude-note:required').value,'심사 의견');
  w.go(3);
  assert.equal(result().desiredCover,50000000);
  w.clearRequests();
  assert(!w.activeRows().some(b=>b.submission));
  console.log('PASS Studio B search, review, navigation, lookup, XLSX drop and removal');
}
test().catch(error=>{console.error(error);process.exitCode=1;}).finally(()=>w.close());
