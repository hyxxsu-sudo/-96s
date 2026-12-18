"""Complete transport rows, KSIC source data, independent dual consent, old files and edits."""
import copy
import json
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import app
from insurance_inputs import EXAMPLES


def run():
    with tempfile.TemporaryDirectory() as tmp:
        app.DB=Path(tmp)/'test.db'
        app.init()
        source=json.loads((app.ROOT/'data.json').read_text(encoding='utf-8'))
        app.put('dataset',source)
        app.put('config',app.DEFAULT)
        app.put('password',{'salt':'aa'*16,'hash':app.password('test','aa'*16)})
        client=TestClient(app.app)
        auth={'Authorization':'Bearer '+client.post('/api/login',json={'password':'test'}).json()['token']}
        def get(path):
            r=client.get('/api/'+path,headers=auth)
            assert r.status_code==200,r.text
            return r.json()
        path='contractors/C010/insurance-data'
        result=get(path)
        def by_id(response):
            return {r['buyer_id']:r for r in response['buyers']}
        rows=by_id(result)
        expected_ids=[link['buyer'] for link in source['links'] if link['contractor']=='C010']
        assert [r['buyer_id'] for r in result['buyers']]==expected_ids and len(rows)==35
        assert get('contractors/C010/buyers')==result['buyers']
        assert result['schema_version']=='2.1'
        assert set(result).isdisjoint({'buyer_screening','contractor_screening','excluded_buyers'})
        for row in rows.values():
            assert set(row)=={'buyer_id','company','corporate_no','resident_birth_prefix','head_office_id','business_no','business_no_synthetic','ksic','ksic_code','ksic_name','ksic_revision','form',
                              'company_consent','representative_consent','consent_effective_on','rating','annual_sales_vat_included','is_related_company'}
        for cid,(code,_,_) in EXAMPLES.items():
            assert rows[cid]['ksic_code']==code and rows[cid]['ksic'] in ('K','O')
        for cid,states in {'B026':(True,True),'B047':(True,False),'B075':(False,True),'B096':(False,False)}.items():
            assert (rows[cid]['company_consent'],rows[cid]['representative_consent'])==states
        pairs={}
        for owner in (f'C{i:03}' for i in range(1,11)):
            buyers=get('contractors/'+owner+'/buyers')
            ledger=get('contractors/'+owner+'/sales')
            for buyer in buyers:
                bid=buyer['buyer_id']
                pairs[owner,bid]=buyer['is_related_company']
                if buyer['head_office_id']:
                    invoices=[s for s in ledger if s['buyer']==bid]
                    assert len({(s['year'],s['quarter']) for s in invoices})==len(invoices)==4
                    assert all(s['buyer_business_no']==buyer['business_no'] for s in invoices)
                    assert sum(s['total'] for s in invoices)==buyer['annual_sales_vat_included']>0
        assert len(pairs)==172 and all(type(v) is bool for v in pairs.values())
        related=[pair for pair,v in pairs.items() if v]
        assert len(related)==len({c for c,b in related})==len({b for c,b in related})==5
        assert all(any(other==bid and not v for (_,other),v in pairs.items()) for _,bid in related)
        for branch in ('B101','B102','B103','B104','B105'):
            owners={c for c,b in pairs if b==branch}
            assert len(owners)==3 and 'C010' in owners
        assert ('C001','B101') in pairs and ('C001',rows['B101']['head_office_id']) not in pairs
        earlier=get(path+'?as_of=2026-12-06')
        assert list(by_id(earlier))==expected_ids
        old=by_id(earlier)['B026']
        assert old['company_consent'] is None and old['representative_consent'] is None
        detail=get('companies/B026?as_of=2026-12-06')
        assert not detail['consent_history'] and detail['company_consent'] is None
        assert 'insurance_screening' not in detail and all('insurance_screening' not in r for r in get('companies'))
        initial=get('companies/B047/rating')
        updated=[{'effective_on':'2026-12-06','company':True,'representative':True},
                 {'effective_on':'2026-12-07','company':False,'representative':True}]
        assert client.patch('/api/companies/B047',headers=auth,json={'consent_history':updated}).status_code==200
        assert by_id(get(path+'?as_of=2026-12-06'))['B047']['company_consent'] is True
        assert by_id(get(path))['B047']['company_consent'] is False
        assert list(by_id(get(path)))==expected_ids
        assert get('companies/B047/rating')==initial
        for bad in [updated+[updated[-1]],[{**updated[0],'effective_on':'2027-01-01'}],
                    [{**updated[0],'company':'true'}],[{**updated[0],'representative':1}]]:
            assert client.patch('/api/companies/B047',headers=auth,json={'consent_history':bad}).status_code==422
        legacy=copy.deepcopy(source)
        legacy['links'][0].pop('is_related_company')
        invalid=copy.deepcopy(source)
        invalid['links'][0]['is_related_company']='false'
        assert client.post('/api/import?preview=true',headers=auth,json=invalid).status_code==422
        for firm in legacy['companies']:firm.pop('consent_history',None)
        assert client.post('/api/import?preview=false',headers=auth,json=legacy).status_code==200
        missing=legacy['links'][0]
        assert next(b for b in get('contractors/'+missing['contractor']+'/buyers')
                    if b['buyer_id']==missing['buyer'])['is_related_company'] is None
        assert list(by_id(get(path)))==expected_ids
        assert all(row['company_consent'] is None for row in get(path)['buyers'] if row['form']=='개인')
        assert client.patch('/api/companies/C010',headers=auth,json={'industry':'기타','ksic_code':'84113'}).status_code==200
        public_contractor=get(path)
        assert public_contractor['contractor_profile']['ksic']=='O' and list(by_id(public_contractor))==expected_ids
        for seed in (42,7,99):
            d=app.generate(seed)
            cases=[f for f in d['companies'] if f['role']=='구매자']
            assert sum(f['ksic']=='K' for f in cases)==3 and sum(f['ksic']=='O' for f in cases)==2
            assert {(row['company'],row['representative']) for f in cases if f['form']=='개인'
                    for row in f['consent_history']}=={(a,b) for a in (True,False) for b in (True,False)}
        print('PASS: all linked buyers, all 5 K/O examples, four consent combinations, null and historical values, unfiltered public contractor, grade & data validation')

run()
