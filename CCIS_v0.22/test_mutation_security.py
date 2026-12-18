import tempfile,pathlib,app
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('config',app.DEFAULT);app.put('dataset',app.generate());salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app)
 def login(p):return {'Authorization':'Bearer '+c.post('/api/login',json={'password':p}).json()['token']}
 h=login('test');old=app.data()
 for x in [{'role':'구매자'},{'financials':None},{'id':'changed'},{'default':'false'}]:
  assert c.patch('/api/companies/C001',headers=h,json=x).status_code==422;assert app.data()==old
 assert c.post('/api/companies',headers=h,json={}).status_code==422
 assert c.patch('/api/companies/C001',headers=h,json={'name':'changed'}).status_code==200
 assert app.data()['companies'][0]['financials']==old['companies'][0]['financials']
 assert c.post('/api/logout',headers=h).status_code==200;assert c.get('/api/export',headers=h).status_code==401
 h=login('test');app.tokens[h['Authorization'][7:]]=0;assert c.get('/api/export',headers=h).status_code==401
 h=login('test');h2=login('test');assert c.post('/api/password',headers=h,json={'old':'test','new':'new-test-password'}).status_code==200
 assert c.get('/api/export',headers=h2).status_code==401;assert c.post('/api/login',json={'password':'test'}).status_code==401;assert c.get('/api/export',headers=login('new-test-password')).status_code==200
 print('PASS: mutation validation, rollback, source preservation, logout, expiry, password rotation')
