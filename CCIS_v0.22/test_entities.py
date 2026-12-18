"""End-to-end checks for consent-gated synthetic identities and branch invoice fixtures."""
import copy
import json
import re
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient
import app

with tempfile.TemporaryDirectory() as tmp:
    app.DB = Path(tmp) / 'entities.db'
    app.init()
    data = app.generate()
    app.put('dataset', data)
    app.put('config', app.DEFAULT)
    salt = 'ab' * 16
    app.put('password', dict(salt=salt, hash=app.password('test', salt)))
    c = TestClient(app.app)
    h = {'Authorization': 'Bearer ' + c.post('/api/login', json={'password':'test'}).json()['token']}
    url = '/api/companies/B026/resident-number'
    assert c.post(url).status_code == 401
    for cid in ('B047','B075','B096','B023'):
        assert c.post(url.replace('B026',cid), headers=h).status_code == 403
    assert c.post(url+'?as_of=2026-12-06', headers=h).status_code == 403
    response = c.post(url, headers=h)
    assert response.is_success and response.headers['cache-control'] == 'no-store'
    number = response.json()['number']
    assert re.fullmatch(r'[0-9]{6}-[12][0-9]{6}',number)
    assert c.post(url, headers=h).json()['number'] == number
    for path in ('export','companies','companies/B026','companies/B026/edit-data','contractors/C010/insurance-data'):
        r=c.get('/api/'+path,headers=h)
        assert r.is_success and number not in r.text
    assert c.get('/api/companies/B026',headers=h).json()['resident_birth_prefix'] == number[:6]
    history=[dict(effective_on='2026-12-06',company=True,representative=True),
             dict(effective_on='2026-12-07',company=True,representative=False)]
    app.patch('B026', {'consent_history':history})
    assert c.post(url,headers=h).status_code == c.post(url+'?as_of=2026-12-06',headers=h).status_code == 403
    buyers = {r['buyer_id']:r for r in app.insurance('C010')['buyers']}
    receipts = app.sales('C010')
    for i in range(101,106):
        branch=buyers[f'B{i}']
        head=buyers[branch['head_office_id']]
        assert branch['business_no'][4:6]=='85' and head['business_no']!=branch['business_no']
        assert branch['corporate_no']==head['corporate_no'] and re.fullmatch(r'\d{6}-\d{7}',head['corporate_no'])
        for key in ('financials','credit-exposures'):
            def read(row):
                return c.get('/api/companies/'+row['buyer_id']+'/'+key+'?as_of=2026-11-15',headers=h).json()
            assert read(branch) and read(branch)==read(head)
        for site in (branch,head):
            rows=[r for r in receipts if r['buyer']==site['buyer_id']]
            detail_rows=app.purchase_invoices(site['buyer_id'])
            assert [{k:v for k,v in r.items() if k!='contractor_name'} for r in detail_rows if r['contractor']=='C010']==rows
            assert len(rows)==4 and all(r['buyer_business_no']==site['business_no'] for r in rows)
            assert sum(r['total'] for r in rows)==site['annual_sales_vat_included']>0
    b=buyers['B101']
    head=b['head_office_id']
    assert c.patch('/api/companies/B101',headers=h,json={'loans':[]}).status_code==422
    assert c.patch('/api/companies/'+head,headers=h,json={'loans':[]}).is_success
    assert app.loans('B101')==app.loans(head)==[]
    bad=copy.deepcopy(data)
    bad['companies'][-1]['corporate_no']=bad['companies'][1]['corporate_no']
    assert c.post('/api/import',headers=h,json=bad).status_code==422
    print('PASS: branch and head raw data equality, propagation, distinct four-quarter sales, independent sums, consent combinations, date, revocation, masked exports')
