import copy,tempfile,pathlib,app
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('config',app.DEFAULT);d=app.generate();app.put('dataset',d)
 f=d['companies'][0]; day=d['as_of']; assert app.evaluate(f,day,app.DEFAULT)['rating_type']=='TV'
 for group in app.FIN_GROUPS:
  for key in group:
   g=copy.deepcopy(f);g['financials'][-1][key]=None
   assert app.evaluate(g,day,app.DEFAULT)['rating_type']!='TV',key
 g=copy.deepcopy(f);g['financials'][-1]['tax']=1;assert app.financial_errors(g['financials'][-1])
 salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)});c=TestClient(app.app);h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']}
 for path in ['companies','companies/C001/rating','companies/C001/benchmark','contractors/C001/insurance-data']:
  for day in ['bad','2027-01-01','20261207']:
   assert c.get('/api/'+path,params={'as_of':day},headers=h).status_code==422,(path,day)
 bad=copy.deepcopy(d);bad['companies'][0]['financials'][-1]['tax']=1
 assert c.post('/api/import',json=bad,headers=h).status_code==422
 print('PASS: all required financial fields, reconciliation, import rejection, date guards')
