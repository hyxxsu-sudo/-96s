import app,industry_quality,copy,tempfile,pathlib
from fastapi.testclient import TestClient
D=app.generate(); original=copy.deepcopy(D)
q=industry_quality.audit(D);assert q['total']==115 and q['counts']['synthetic']==115 and D==original
f=D['companies'][0]; f['ksic_origin']='user_entered';D['companies'][1]['ksic_group']='999';del D['companies'][2]['ksic_code'];D['companies'][3]['deleted']=True
q=industry_quality.audit(D);assert q['counts']==dict(synthetic=111,user_entered=1,invalid=1,missing=1)
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('dataset',D);salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app);assert c.get('/api/ksic/quality').status_code==401
 h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']};assert c.get('/api/ksic/quality',headers=h).json()==q;assert app.data()==D
print('PASS: quality coverage, legacy missing, invalid hierarchy, user origin, deleted exclusion, auth, read-only')
