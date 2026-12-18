import tempfile,pathlib,app,engine_v016
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as t:
 app.DB=pathlib.Path(t)/'test.db';app.init();app.put('config',app.DEFAULT);d=app.generate();app.put('dataset',d)
 for f in d['companies']:
  assert app.evaluate(f,d['as_of'],app.DEFAULT)==engine_v016.evaluate(f,d['as_of'],app.DEFAULT)
 salt='ab'*16;app.put('password',{'salt':salt,'hash':app.password('test',salt)})
 c=TestClient(app.app);h={'Authorization':'Bearer '+c.post('/api/login',json={'password':'test'}).json()['token']}
 r=c.post('/api/ratings/evaluate',headers=h,json={'id':'C001'}).json();hid=r['history_id'];url=f'/api/history/{hid}/snapshot'
 assert c.get(url,headers=h).json()['matches_archived_engine'] is True
 original=app.evaluate
 app.evaluate=lambda *a: {**original(*a),'score':-1}
 s=c.get(url,headers=h).json();assert s['matches_archived_engine'] is True and s['matches_current_engine'] is False
 app.evaluate=original
 with app.conn() as db:db.execute('DELETE FROM rating_engine_versions WHERE history_id=?',(hid,))
 s=c.get(url,headers=h).json();assert s['engine_id'] is None and s['matches_archived_engine'] is None
 print('PASS: 115 frozen engine comparisons, independent replay, legacy unknown version')
