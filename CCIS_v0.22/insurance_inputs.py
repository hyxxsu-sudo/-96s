"""Source information shared with the insurance design simulator."""
from datetime import date

import ksic
import entities


def source_fields(firm, day):
    history = (row for row in firm.get('consent_history', []) if row['effective_on'] <= day)
    current = max(history, key=lambda row: row['effective_on'], default={})
    return dict(ksic=firm.get('ksic'), ksic_code=firm.get('ksic_code'),
                ksic_name=firm.get('ksic_name'), ksic_revision=firm.get('ksic_revision'),
                corporate_no=firm.get('corporate_no'), resident_birth_prefix=entities.birth_prefix(firm),
                head_office_id=firm.get('head_office_id'), business_no=firm.get('business_no'), business_no_synthetic=firm.get('business_no_synthetic', False),
                form=firm.get('form'), company_consent=current.get('company'),
                representative_consent=current.get('representative'),
                consent_effective_on=current.get('effective_on'))


def validate_history(firm, day):
    seen = set()
    for row in firm.get('consent_history', []):
        stamp = row['effective_on']
        if (date.fromisoformat(stamp).isoformat() != stamp or stamp in seen or
                not firm['created'] <= stamp <= day):
            raise ValueError('동의 적용일은 기업 생성일~데이터 기준일 사이의 고유한 날짜여야 합니다.')
        seen.add(stamp)


# Only packaged/generated synthetic profiles. Imports and existing databases are not inferred.
EXAMPLES = {
    'B076': ('64121', '늘봄가상은행', '예금·대출'),
    'B084': ('64132', '다솔가상저축은행', '저축예금·대출'),
    'B088': ('64911', '해온가상리스', '금융리스'),
    'B091': ('84113', '가온가상군청', '지방행정'),
    'B100': ('84213', '솔내가상환경행정청', '환경행정'),
}
C010_CASES = {'B026': (True, True), 'B047': (True, False),
              'B075': (False, True), 'B096': (False, False)}


def add_demo_cases(dataset):
    index = 0
    combinations = list(C010_CASES.values())
    for firm in dataset['companies']:
        if firm['id'] in EXAMPLES:
            code, name, product = EXAMPLES[firm['id']]
            firm.update(ksic.record('기타', code, 'synthetic'))
            firm.update(name=name + ' (가상)', industry='기타', product=product)
        if firm['form'] == '개인':
            company, representative = C010_CASES.get(firm['id'], combinations[index % 4])
            index += 1
            firm['consent_history'] = [dict(effective_on=dataset['as_of'], company=company,
                                            representative=representative)]


def add_demo_trade_cases(dataset):
    """Mark five independent demo pairs and give each branch two more customers for its invoices."""
    from collections import Counter

    links = dataset['links']
    firms = {f['id']: f for f in dataset['companies'] if not f['deleted']}
    frequency = Counter(link['buyer'] for link in links)
    heads = {f.get('head_office_id') for f in firms.values()}
    selected = set()
    for contractor in ('C003', 'C004', 'C005', 'C006', 'C010'):
        candidates = [link for link in links if link['contractor'] == contractor and contractor in firms
                      and link['buyer'] in firms and link['buyer'] not in selected
                      and not firms[link['buyer']].get('head_office_id') and link['buyer'] not in heads]
        if candidates:
            # Prefer a buyer with another contractor so both values can be demonstrated.
            def priority(link):
                firm = firms[link['buyer']]
                return (firm['form'] == '법인' and firm.get('ksic') not in ('K', 'O'),
                        frequency[link['buyer']] > 1)
            related = max(candidates, key=priority)
            related['is_related_company'] = True
            selected.add(related['buyer'])

    extra_contractors = {'B101': ('C001', 'C006'), 'B102': ('C002', 'C007'),
                         'B103': ('C003', 'C008'), 'B104': ('C004', 'C009'),
                         'B105': ('C005', 'C001')}
    pairs = {(link['contractor'], link['buyer']) for link in links}
    for branch, contractors in extra_contractors.items():
        site = firms.get(branch)
        if not site or not site.get('head_office_id'):
            continue
        invoices = [row for row in dataset['sales'] if row['contractor'] == 'C010' and row['buyer'] == branch]
        for contractor in contractors:
            if contractor not in firms or (contractor, branch) in pairs or not invoices:
                continue
            links.append(dict(contractor=contractor, buyer=branch))
            for row in invoices:
                factor = 35 + (int(contractor[1:]) * 13 + row['quarter'] * 7 + int(branch[1:])) % 75
                supply = max(1, row['supply'] * factor // 100)
                vat = supply // 10
                dataset['sales'].append(dict(contractor=contractor, buyer=branch, year=row['year'],
                    quarter=row['quarter'], filed=row['filed'], buyer_business_no=site['business_no'],
                    supply=supply, vat=vat, total=supply + vat, count=max(1, row['count'] * factor // 100),
                    correction=0))
    for link in links:
        link.setdefault('is_related_company', False)

# Additional transactions belong only to the shipped insurance demonstration.
DEMO_BUYERS = {
    'C001': ('B001','B002','B008'),
    'C002': ('B011','B013'),
    'C006': ('B015','B016')
}
DEMO_DATES = {
    'C002': ('2022-01-01','1978-06-12'),
    'C003': ('2023-01-01','1983-03-11'),
    'C004': ('2023-01-01','1994-05-23'),
    'C005': ('2016-01-01','1976-09-07'),
}


def upgrade_demo(dataset):
    if dataset.get('dataset_id') != 'demo-v019-seed42' or dataset.get('design_demo_dates'):
        return False
    firms = {f['id']: f for f in dataset['companies']}
    for cid,(established,birth) in DEMO_DATES.items():
        f = firms.get(cid)
        if not f or f['role'] != '계약자':
            continue
        if cid=='C005' and f.get('established')=='2025-01-01':
            f.update(established=established,age=10)
        f.setdefault('representative_birth',birth)
    pairs = {(l['contractor'],l['buyer']) for l in dataset['links']}
    for owner,extra in DEMO_BUYERS.items():
        if owner not in firms:
            continue
        groups = {}
        for row in dataset['sales']:
            if row['contractor']==owner and (owner,row['buyer']) in pairs:
                groups.setdefault((row['year'],row['quarter']),[]).append(row)
        for index,bid in enumerate(extra):
            if bid not in firms or firms[bid]['deleted'] or (owner,bid) in pairs:
                continue
            dataset['links'].append(dict(contractor=owner,buyer=bid,is_related_company=False))
            for (year,quarter),rows in groups.items():
                supply = sum(r['supply'] for r in rows)*(80+index*10)//(100*len(rows))
                vat = supply//10
                dataset['sales'].append(dict(contractor=owner,buyer=bid,year=year,quarter=quarter,
                    filed=max(r['filed'] for r in rows),buyer_business_no=firms[bid]['business_no'],
                    supply=supply,vat=vat,total=supply+vat,count=max(1,sum(r['count'] for r in rows)//len(rows)),
                    correction=0))
    dataset['design_demo_dates']=True
    return True
