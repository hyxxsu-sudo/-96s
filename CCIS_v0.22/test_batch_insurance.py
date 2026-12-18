import tempfile,pathlib,time,zipfile,types
import app
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('dataset',app.generate());app.put('config',app.DEFAULT)
 salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app);h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']}
 # Compare old insurance implementation using identical isolated DB.
 old=types.ModuleType('old');old.__file__=str(pathlib.Path(t)/'app.py')
 exec(compile(pathlib.Path('reference_v011_app.py').read_bytes(),'old_app.py','exec'),old.__dict__)
 old.DB=app.DB
 start=time.perf_counter();expected=[old.insurance(f'C{i:03}') for i in range(1,11)];before=time.perf_counter()-start
 start=time.perf_counter();actual=[app.insurance(f'C{i:03}') for i in range(1,11)];after=time.perf_counter()-start
 for previous,current in zip(expected,actual):
  assert all(current[k]==v for k,v in previous.items() if k not in ('schema_version','buyers'))
  assert len(current['buyers'])==len(previous['buyers'])
  for row,original in zip(current['buyers'],previous['buyers']):
   assert {k:row[k] for k in original}==original
 assert c.get('/api/contractors/C001/insurance-data',headers=h).json()['buyers']==actual[0]['buyers']
 assert c.get('/api/companies/C001/industry-benchmark',headers=h).status_code==200
 assert c.get('/api/companies/C001/industry-benchmark').status_code==401
 start=time.perf_counter();r=c.post('/api/ratings/evaluate-all',headers=h,json={});elapsed=time.perf_counter()-start
 assert r.status_code==200 and len(r.json())==115
 for v,f in zip(r.json(),app.data()['companies']):assert all(v[k]==x for k,x in app.evaluate(f,v['as_of'],app.DEFAULT).items())
 assert len(app.history())==115 and all(app.snapshot(v['history_id'])['matches_current_engine'] for v in r.json())
 original=app.save_rating
 def fail(conn,f,*args):
  if f['id']=='C002':raise RuntimeError('injected failure')
  return original(conn,f,*args)
 app.save_rating=fail
 try:
  try:app.allrun({})
  except RuntimeError:pass
  else:raise AssertionError('expected failure')
  assert len(app.history())==115
 finally:app.save_rating=original
 print(f'PASS: 10 insurance responses checked for legacy rating and sales parity on every linked buyer; {before:.3f}s -> {after:.3f}s; batch 115 ratings and snapshots {elapsed:.3f}s; rollback; industry HTTP/auth')
