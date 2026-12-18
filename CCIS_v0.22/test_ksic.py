import app,ksic,json,zipfile,copy,tempfile,pathlib
from fastapi.testclient import TestClient
old=json.loads(zipfile.ZipFile('../CCIS_v0.14.zip').read('data.json')) if pathlib.Path('../CCIS_v0.14.zip').exists() else None
d=json.loads(pathlib.Path('data.json').read_text(encoding='utf-8'))
for f in d['companies']:ksic.validate(f,True)
assert len(d['companies'])==115 and len({f['ksic_code'] for f in d['companies']})==26
if old:
 for a,b in zip(old['companies'],d['companies']):
  if b['id'] in app.insurance_inputs.EXAMPLES:continue
  assert all(b[k]==v for k,v in a.items());assert app.evaluate(a,d['as_of'],app.DEFAULT)==app.evaluate(b,d['as_of'],app.DEFAULT)
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('config',app.DEFAULT);app.put('dataset',d);salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app);h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']}
 assert c.get('/api/ksic').status_code==401 and len(c.get('/api/ksic',headers=h).json())==21
 for x in [{'ksic_code':'99999'},{'ksic_code':'46311'},{'ksic_division':'99'},{'industry':'건설업'}]:
  assert c.patch('/api/companies/C001',headers=h,json=x).status_code==422;assert app.data()==d
 assert c.patch('/api/companies/C001',headers=h,json={'ksic_code':'26310'}).status_code==200
 f=app.firm('C001');assert f['ksic_code']=='26310' and f['ksic_origin']=='user_entered'
 bad=copy.deepcopy(d);bad['companies'][0]['ksic_group']='999';assert c.post('/api/import',headers=h,json=bad).status_code==422
 legacy=copy.deepcopy(d)
 for f in legacy['companies']:
  for k in list(f):
   if k.startswith('ksic_'):del f[k]
 assert c.post('/api/import',headers=h,json=legacy).status_code==200
print('PASS: 115 firms, 26 assigned codes, hierarchy, API, legacy import, invalid updates, rating regression (prior ZIP when available)')
