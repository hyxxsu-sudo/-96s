// Node 22.18+ supports importing TypeScript with type stripping.
const assert = require('node:assert/strict');
async function run() {
  const {trendRows} = await import('./frontend/src/trends.ts');
  const company = {
    financials: [
      {year:2024, available:'2025-04-01', revenue:0, operating_profit:-1000000},
      {year:2025, available:'2026-04-01', revenue:10}
    ],
    loans: [
      {month:'2025-01-31', balance:10, overdue:0},
      {month:'2025-01-31', balance:20, overdue:null},
      {month:'2025-06-30', available:'2026-01-01', balance:50, overdue:2}
    ]
  };
  const financial = trendRows(company,'financials','2025-12-31');
  assert.equal(financial.length,1);
  assert.equal(financial[0].operating_profit,-1000000);
  assert.equal(financial[0].revenue,0);
  assert.deepEqual(trendRows(company,'loans','2025-12-31'),[{period:'2025-01-31',balance:30,overdue:null}]);
  assert.deepEqual(trendRows(company,'loans','2024-12-31'),[]);
  console.log('PASS: production TypeScript trend logic, aggregation, receipt dates, signed values, zero, NULL and empty state');
}
run().catch(e=>{console.error(e);process.exitCode=1});
