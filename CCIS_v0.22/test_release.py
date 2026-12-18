"""v0.18 integration checks with an isolated database, including pre-journal migration."""
import copy
import json
import pathlib
import sqlite3
import tempfile
import app
import ksic
import peer_reference
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as folder:
    app.DB = pathlib.Path(folder) / 'old.db'
    d = json.loads((app.ROOT / 'data.json').read_text(encoding='utf-8'))
    with sqlite3.connect(app.DB) as db:
        db.execute('CREATE TABLE kv(k TEXT PRIMARY KEY,v TEXT)')
        db.executemany('INSERT INTO kv VALUES(?,?)', [('dataset',json.dumps(d)),('config',json.dumps(app.DEFAULT))])
    app.init()
    app.init()
    assert len(app.recorded_observations()) == 1
    client = TestClient(app.app)
    salt = 'ab' * 16
    app.put('password',{'salt':salt,'hash':app.password('test',salt)})
    h = {'Authorization':'Bearer '+client.post('/api/login',json={'password':'test'}).json()['token']}
    def read(path):
        response = client.get('/api/'+path,headers=h)
        assert response.is_success, (path,response.text)
        return response.json()

    assert client.get('/').status_code == client.get('/static/app.js').status_code == 200
    for path in ['observations','observations/1/companies/C001','references/dart','companies/C002/peer-reference','import-schema','ksic?scope=all']:
        assert client.get('/api/'+path).status_code == 401
    codes=read('ksic?scope=all')
    assert len(codes)==1205 and len({r['ksic'] for r in codes})==21
    for row in codes:
        ksic.validate(row,required=True)
        assert all(row[key] for key in ['ksic_division_name','ksic_group_name','ksic_class_name'])
    legacy=copy.deepcopy(d['companies'][0])
    for key in ('ksic_division_name','ksic_group_name','ksic_class_name'):
        del legacy[key]
    ksic.validate(legacy,required=True)
    assert read('import-schema')==json.loads((app.ROOT/'dataset.schema.json').read_text(encoding='utf-8'))
    assert len(read('references/dart?as_of=2026-03-09'))==0
    dart=read('references/dart?as_of=2026-03-10')[0]
    assert dart['receipt']=='20260310002820' and len(dart['observations'])==6
    assert dart['observations'][-1]['operating_profit']==-11526297000000
    pre=read('companies/C002/peer-reference?as_of=2025-10-28')
    assert not pre
    q=read('companies/C002/peer-reference?as_of=2025-10-29')[0]
    assert q['year']==2024 and q['section']=='G' and len(q['metrics'])==8
    assert next(m for m in q['metrics'] if m['metric']=='interest_coverage')['q75'] is None
    agg, prior=read('companies/C002/peer-reference?as_of=2026-10-21')
    assert agg['kind']=='aggregate' and len(agg['metrics'])==5 and prior==q
    assert not read('companies/C001/peer-reference')
    assert [x['year'] for x in read('companies/C002/financials?as_of=2025-03-31')]==[2023]
    assert not read('companies/C002/credit-exposures?as_of=2025-03-31')
    assert not read('contractors/C002/sales?as_of=2025-03-31')
    assert client.get('/api/companies/C002?as_of=9999-01-01',headers=h).status_code==422

    cid='C002'
    initial=read('observations')[0]['id']
    old=read(f'observations/{initial}/companies/{cid}')
    revision=read('companies/C002/edit-data')['revision']
    assert client.patch('/api/companies/C002?if_match='+revision,headers=h,json={'default':True,'name':'변경 기업'}).status_code==200
    assert client.patch('/api/companies/C002?if_match='+revision,headers=h,json={'name':'stale'}).status_code==409
    assert read('companies/C002/rating')['default_flag']
    assert read(f'observations/{initial}/companies/{cid}')==old
    cfg=read('config')
    assert client.post('/api/config',headers=h,json=cfg).status_code==200
    assert client.post('/api/config',headers=h,json=cfg).status_code==409
    latest=read('observations')[0]['id']
    assert read(f'observations/{latest}/companies/{cid}')['config']['version']==2
    assert client.delete('/api/companies/C002',headers=h).status_code==200
    assert client.get('/api/companies/C002',headers=h).status_code==404
    assert read(f'observations/{latest}/companies/{cid}')['company']['name']=='변경 기업'
    assert client.post('/api/companies',headers=h,json=dict(id='TEST-A',name='농업 가상기업',role='구매자',industry='기타',ksic_code='01110')).status_code==200
    assert read('companies/TEST-A')['ksic_division_name']=='농업'

    private=copy.deepcopy(d)
    firm=private['companies'][1]
    for row in firm['loans']:row['available']=d['as_of']
    assert client.post('/api/import?preview=false',headers=h,json=private).status_code==200
    day='2026-12-06'
    assert read('companies/C002/credit-exposures?as_of='+day)==[]
    assert read('companies/C002/rating?as_of='+day)['credit_score'] is None
    result=client.post('/api/ratings/evaluate',headers=h,json={'id':cid,'as_of':day}).json()
    snapshot=read(f"history/{result['history_id']}/snapshot")
    assert not snapshot['company']['loans'] and snapshot['matches_archived_engine']
    assert read(f'observations/{initial}/companies/{cid}')==old
    assert read('companies/C002/credit-exposures?as_of='+d['as_of'])
    before=read('observations')
    private['companies'][1]['loans'][0]['available']='2030-01-01'
    assert client.post('/api/import?preview=false',headers=h,json=private).status_code==422
    assert read('observations')==before
    bad=copy.deepcopy(d)
    bad['sales'][0]['quarter']=True
    assert client.post('/api/import',headers=h,json=bad).status_code==422
    assert app.export()['ratings']==app.companies()
    print('PASS: 1205 KSIC leaves, 21 sections, hierarchy, source dates, 7-sector BOK edition boundaries, DART, import schema, late loan receipt, archive/config revisions, stale edits, atomic rejection and legacy baseline')

with tempfile.TemporaryDirectory() as folder:
    app.DB=pathlib.Path(folder)/'password.db'
    app.init()
    salt='cc'*16
    app.put('password',{'salt':salt,'hash':app.password('ChangeMe-2026!',salt)})
    client=TestClient(app.app)
    response=client.post('/api/login',json={'password':'ChangeMe-2026!'}).json()
    assert response['must_change_password']
    h={'Authorization':'Bearer '+response['token']}
    assert client.get('/api/export',headers=h).status_code==403
    assert client.post('/api/password',headers=h,json={'old':'ChangeMe-2026!','new':'test-only-new-password'}).status_code==200
    assert client.get('/api/export',headers=h).status_code==401
    assert not client.post('/api/login',json={'password':'test-only-new-password'}).json()['must_change_password']
    print('PASS: bootstrap password rotation, restricted session and token invalidation')

for seed in (42,7,99):
    scenario=app.generate(seed)
    base=copy.deepcopy(scenario)
    matched=peer_reference.apply_margin_scenario(scenario)
    assert matched>0
    for f,g in zip(scenario['companies'],base['companies']):
        assert f['loans']==g['loans']
        for x,old in zip(f['financials'],g['financials']):
            assert not app.financial_errors(x)
            if f['form']=='개인' or x['year']!=2025:
                assert x==old
            else:
                quartiles=peer_reference.EDITIONS['2024']['sections'][f['ksic']]['values']['operating_margin']
                margin=100*x['operating_profit']/x['revenue']
                assert quartiles[0]-1e-6<=margin<=quartiles[2]+1e-6
    repeat=app.generate(seed)
    peer_reference.apply_margin_scenario(repeat)
    assert repeat['companies']==scenario['companies']
    print('PASS: 2024 BOK margin scenario, seed',seed,'matched',matched,'statements')
