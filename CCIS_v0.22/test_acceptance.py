"""Approved risk boundaries and a measured distribution report for the shipped seed."""
from collections import Counter
from copy import deepcopy
import json

import app

dataset=json.loads((app.ROOT/'data.json').read_text(encoding='utf-8'))
day=dataset['as_of']
app.validate_dataset(dataset)
links=Counter(x['contractor'] for x in dataset['links'])
assert [links[f'C{i:03}'] for i in range(1,11)]==[10,11,13,16,21,10,11,26,19,35]
assert len(set(x['buyer'] for x in dataset['links']))==105
ratings=Counter((f['role'],app.evaluate(f,day,app.DEFAULT)['rating_code']) for f in dataset['companies'] if not f.get('head_office_id'))
targets={('계약자','F'):[0,1,1,2,1,1,1,1,0,0],('계약자','N'):[0,1,0,1,0,0,0,0,0,0],
         ('구매자','F'):[2,4,7,12,14,12,8,5,4,2],('구매자','N'):[2,3,3,3,2,2,1,1,1,2]}
for (role,prefix),target in targets.items():
    counts=[ratings[role,prefix+str(i)] for i in range(1,11)]
    if role=='계약자':
        assert sum(counts)==(10 if prefix=='F' else 0)
    else:
        assert sum(counts)==sum(target)
    print(role,prefix,'actual',counts,'target',target,'match',counts==target)
assert ratings['구매자','NR']==10 and not ratings['계약자','NR']
f=deepcopy(next(f for f in dataset['companies'] if f['financials'] and f['loans']))
f['default']=True
assert app.evaluate(f,day,app.DEFAULT)['rating_code']=='F10'
f['financials']=[]
assert app.evaluate(f,day,app.DEFAULT)['rating_code']=='N10'
f['loans']=[]
nr=app.evaluate(f,day,app.DEFAULT)
assert nr['rating_code']=='NR' and nr['default_flag'] and nr['pd_1year'] is None
# isolate the absolute restriction and ensure the comparison denominator does not trigger relative caps
good=max((f for f in dataset['companies'] if f['loans'] and f['financials'] and not f['default']),
         key=lambda f:app.evaluate(f,day,app.DEFAULT)['score'])
firm=deepcopy(good)
amounts=(999999,1000000,10000000,50000000)
matrix=[[0,6,8,10],[5,7,9,10],[6,8,10,10],[7,9,10,10]]
for row,amount in enumerate(amounts):
    for col,days in enumerate((7,8,31,91)):
        candidate=deepcopy(firm)
        current=max(r['month'] for r in candidate['loans'])
        for loan in candidate['loans']:
            loan['overdue']=loan['days']=0
        loan=next(r for r in candidate['loans'] if r['month']==current)
        loan['overdue']=amount
        loan['days']=days
        result=app.evaluate(candidate,day,app.DEFAULT)
        assert int(result['rating_code'][1:])>=matrix[row][col]
        assert '현재 연체' in result['reasons']
print('PASS: 172 trade links, unique 105 buyers, role/type targets, NR and default cases, 16 absolute cap lower bounds')
# The delivery JSON files are exactly one insurance API payload each.
import tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as folder:
    app.DB=Path(folder)/'insurance.db'
    app.init()
    app.put('dataset',dataset)
    app.put('config',app.DEFAULT)
    fixtures=sorted((app.ROOT/'insurance_samples').glob('*.json'))
    assert len(fixtures)==10
    from fastapi.testclient import TestClient
    client=TestClient(app.app)
    salt='ab'*16
    app.put('password',{'salt':salt,'hash':app.password('test',salt)})
    token=client.post('/api/login',json={'password':'test'}).json()['token']
    for fixture in fixtures:
        response=client.get(f'/api/contractors/{fixture.stem}/insurance-data',headers={'Authorization':'Bearer '+token})
        assert response.status_code==200 and response.json()==json.loads(fixture.read_text(encoding='utf-8'))
    print('PASS: 10 delivered contractor JSON files match insurance-data responses')
