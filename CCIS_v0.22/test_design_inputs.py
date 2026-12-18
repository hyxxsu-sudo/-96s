"""Check financial provenance, branch links and edits as consumed by the design UI."""
import json
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient
import app
from design_inputs import financial_indicators


def run():
    assert financial_indicators([]) == [None, None, None]
    periods = [dict(year=2024,revenue=100), dict(year=2025,revenue=70,borrowings=49,
               operating_profit=6,depreciation_amortization=4,interest=10)]
    assert financial_indicators(periods) == [False, False, True]
    periods[-1].update(borrowings=50,interest=11)
    assert financial_indicators(periods) == [True, True, True]
    with tempfile.TemporaryDirectory() as directory:
        app.DB = Path(directory)/'check.db'
        app.init()
        dataset = json.loads((app.ROOT/'data.json').read_text())
        app.put('dataset', dataset)
        app.put('config', app.DEFAULT)
        client = TestClient(app.app)
        app.app.dependency_overrides[app.auth] = lambda: 'test'
        try:
            urls = ['/api/contractors/'+f['id']+'/design-inputs' for f in dataset['companies'] if f['role']=='계약자']
            for url in urls:
                response = client.get(url)
                assert response.status_code == 200,response.text
                c = response.json()
                assert c['insurance']['discount']=={'C002':.1,'C003':.1,'C004':.2}.get(c['code'],0)
                for b in c['buyers']:
                    ins = b['insurance']
                    assert ins['watch'] == (ins['flags'].count(True)>=2)
                    assert ins['unconfirmedCount'] == ins['flags'].count(None)
                    assert sum(b['quarters']) == b['sales']
                    assert len(b['insurance']['financialFlags']) == 3
            contractor='/api/contractors/C004/design-inputs'
            for stamp, discount in [('2019-12-07',.2),('2019-12-06',0),(None,0),('2023-01-01',.2)]:
                response=client.patch('/api/companies/C004',json={'established':stamp})
                assert response.status_code==200,response.text
                assert client.get(contractor).json()['insurance']['discount']==discount
            url='/api/contractors/C010/design-inputs'
            first = client.get(url).json()
            def buyer(c,bid):
                return next(b for b in c['buyers'] if b['siteCode']==bid)
            assert len(first['buyers'])==35
            assert buyer(first,'B101')['code']=='B023'
            assert sum(b['sales'] for b in first['buyers'] if b['code']=='B023')==137976268
            source = next(f for f in dataset['companies'] if f['id']=='B023')
            assert buyer(first,'B023')['revenue']==source['financials'][-1]['revenue']
            b=buyer(first,'B023')['insurance']
            assert b['finance']==178891619 and b['trade']==0 and b['buyerUsed']==16655033
            assert sum(b['pairUsed'].values())==b['buyerUsed'] and len({x['code'] for x in first['buyers'] if x['insurance'].get('trace')})==3
            evidence=client.get('/api/companies/B101/design-evidence').json()
            assert evidence['head']=='B023' and evidence['model']['finance']==b['finance']
            import copy
            updated=copy.deepcopy(source['financials'])
            updated[-1]['receivables']+=100
            # A source-only calculation uses the changed receivable and never patches the source on disk.
            from design_balances import calculate
            variant=copy.deepcopy(dataset)
            next(f for f in variant['companies'] if f['id']=='B023')['financials']=updated
            newer=calculate(variant,first['day'],financial_indicators)[0]['B023']
            assert newer['buyerUsed']==b['buyerUsed']+1

            profile = dict(origin='reviewed',effective=dataset['as_of'],finance=1234,trade=0,
                           buyerUsed=6000,pairUsed={'C010':1000},relationships={'C010':False},flags=[None]*7)
            response=client.patch('/api/companies/B023',json={'design_profile':profile})
            assert response.status_code==200,response.text
            changed=client.get(url).json()
            assert first['revision']!=changed['revision']
            assert all(buyer(changed,k)['insurance']['finance']==1234 for k in ('B023','B101'))
            assert buyer(changed,'B023')['insurance']['pairUsed']['C010']==1000
            assert buyer(client.get(url+'?as_of=2026-12-06').json(),'B023')['insurance'].get('finance') is None
            assert client.patch('/api/companies/B023',json={'design_profile':{**profile,'buyerUsed':999}}).status_code==422
        finally:
            app.app.dependency_overrides.pop(app.auth,None)
    print('PASS: current and as-of financial sources, ten contractors, head/branch mapping, validated edit and API refresh')


if __name__ == '__main__':
    run()
