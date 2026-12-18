import tempfile, pathlib, copy
import app
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db'; app.init(); app.put('config',app.DEFAULT); app.put('dataset',app.generate()); salt='ab'*16; app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app); assert c.get('/api/export').status_code==401
 h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']}
 d=c.get('/api/export',headers=h).json(); old=app.data()['dataset_id']
 assert c.post('/api/import',headers=h,json=d).status_code==200; assert app.data()['dataset_id']==old
 for field in ('total','buyer'):
  bad=copy.deepcopy(d); bad['sales'][0][field]=-1
  assert c.post('/api/import?preview=false',headers=h,json=bad).status_code==422; assert app.data()['dataset_id']==old
 assert c.post('/api/import?preview=false',headers=h,json=d).status_code==200; assert app.data()['dataset_id']!=old
 assert app.get('config')==app.DEFAULT
 assert c.get('/api/contractors/C001/insurance-data',headers=h).json()['complete_four_quarters']
 assert len(c.get('/api/companies',headers=h).json())==115
 assert c.post('/api/ratings/evaluate',headers=h,json={'id':'C001'}).status_code==200
 assert len(c.get('/api/history',headers=h).json())==1
 print('PASS: authentication, preview, rejection, import, insurance, list, rating history')
