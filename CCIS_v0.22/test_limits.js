// Run with node test_limits.js. The engine is the same source used in the browser worker.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(__dirname+'/static/designer.html','utf8');
const {buyerLimits} = vm.runInNewContext(html.split('<script id="design-engine">')[1].split('</script>')[0]+'\n;({buyerLimits})');
for (const grade of ['TV1','TV6','TV10','NTV3','NTV8','']) {
  for (const sector of ['F','C']) for (const size of ['중소기업','중소기업 이외']) for (const watch of [false,true]) {
    const buyer={grade,sector,size,revenue:null,flags:[true,watch,null,null,null,null,null],finance:0,trade:0,pairUsed:1e6,buyerUsed:2e6};
    const result=buyerLimits(buyer);
    assert.equal(result.watch,watch);
    assert.equal(result.salesLimit,null);
    assert.equal(result.single,buyerLimits({...buyer,revenue:9e10}).single);
    const group=(size==='중소기업'?(sector==='F'?3:5):(sector==='F'?10:15))*1e8;
    assert.equal(result.group,watch?group/2:group);
    assert.equal(result.remaining,Math.min(result.single-buyer.pairUsed,result.group-buyer.buyerUsed));
    assert.equal(buyerLimits({...buyer,revenue:0}).remaining,0);
  }
}
console.log('PASS: 48 combinations for pair and shared limits with missing revenue');
