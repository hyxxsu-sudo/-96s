import tempfile,pathlib,app
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('config',app.DEFAULT);app.put('dataset',app.generate());salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app);h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']}
 r=c.post('/api/ratings/evaluate',headers=h,json={'id':'C001','reason':'snapshot test'}).json();url=f"/api/history/{r['history_id']}/snapshot"
 assert c.get(url).status_code==401
 assert c.get(url,headers=h).json()['matches_current_engine']
 assert c.patch('/api/companies/C001',headers=h,json={'name':'changed','default':True}).status_code==200
 assert c.post('/api/config',headers=h,json={'weights_tv':[.6,.3,.1]}).status_code==200
 assert c.post('/api/regenerate',headers=h,json={'seed':99}).status_code==200
 s=c.get(url,headers=h).json();assert s['matches_current_engine'] and s['company']['name']!='changed' and s['config']['version']==1
 assert c.post('/api/ratings/evaluate',headers=h,json={'id':'C001','as_of':'2027-01-01'}).status_code==422
 assert c.get('/api/companies/C001/benchmark',headers=h).status_code==200
 print('PASS: snapshot replay after company edit, model change, regeneration; auth, future date, benchmark HTTP')
