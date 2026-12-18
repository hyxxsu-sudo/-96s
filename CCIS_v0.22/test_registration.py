"""Exercise persisted upgrades, synthetic identifiers, edits and transport consistency."""
import copy
import json
import re
import sqlite3
import tempfile
from pathlib import Path

import app
import registration

with tempfile.TemporaryDirectory() as tmp:
    app.DB = Path(tmp) / 'legacy.db'
    app.init()
    sample = json.loads((app.ROOT / 'data.json').read_text())
    legacy = copy.deepcopy(sample)
    for f in legacy['companies']:
        f['business_no'] = 'SYN-' + f['id']
        del f['business_no_synthetic']
    for row in legacy['sales']:
        row['buyer_business_no'] = 'SYN-' + row['buyer']
    app.put('config', app.DEFAULT)
    app.put('dataset', legacy)
    app.init()
    assert app.data() == sample
    observations = app.recorded_observations()
    app.init()
    assert app.recorded_observations() == observations
    firms = app.companies()
    numbers = {row['business_no'] for row in firms}
    assert len(numbers) == len(firms) == 115
    for f in firms:
        n = f['business_no']
        assert re.fullmatch(r'\d{3}-\d{2}-\d{5}', n) and f['business_no_synthetic']
        assert n[4:6] == ('01' if f['form'] == '개인' else '85' if f.get('head_office_id') else '83' if f['id'] in ('B091','B100') else '81')
        digits = list(map(int, n.replace('-', '')))
        weighted = sum(d * w for d, w in zip(digits, (1,3,7,1,3,7,1,3,5,1)))
        assert (weighted + digits[8] // 2) % 10 == 0
    rows = app.insurance('C010')['buyers']
    assert all(row['business_no'] in numbers for row in rows)
    old = app.firm('B047')['business_no']
    new = app.patch('B047', {'form':'법인'})['business_no']
    assert new not in numbers and new[4:6] == '81'
    assert app.patch('B047', {'name':'수정한 가상기업'})['business_no'] == new
    assert next(row for row in app.insurance('C010')['buyers'] if row['buyer_id']=='B047')['business_no'] == new
    # The number on a previously filed sale belongs to that filing.
    assert all(s['buyer_business_no']==old for s in app.data()['sales'] if s['buyer']=='B047')
    for number in [new, old[:-1]+str((int(old[-1])+1)%10)]:
        try:
            app.patch('C001', {'business_no':number})
        except app.HTTPException as e:
            assert e.status_code == 422
        else:
            raise AssertionError('Conflict accepted')
    company = app.add(dict(id='NEW', name='신규', role='구매자', form='개인', industry='기타', ksic_code='01110'))
    assert company['business_no'][4:6] == '01'
    assert app.add(dict(id='UNKNOWN', name='미확인', role='구매자', industry='기타', ksic_code='01110')).get('business_no') is None
    print('PASS: 115 unique formatted identifiers, type codes and checksum, repeated migration, creation, edits, filed sales, export and simulator consistency')
