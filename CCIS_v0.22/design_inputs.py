"""Insurance-specific source records and the design program's current-date exchange."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
import design_balances

MONEY_FIELDS = ('finance', 'trade', 'buyerUsed', 'used', 'usedRisk', 'declaredRevenue')
SCREEN_VALUES = ('clear', 'cash', 'legal', 'deduct', 'exclude')
FLAG_COUNT = 7


def financial_indicators(statements):
    """As-of reported figures only. None distinguishes an unobserved indicator from false."""
    latest = statements[-1] if statements else {}
    previous = next((r for r in statements if r['year'] == latest['year'] - 1), {}) if latest else {}
    sales, prior = latest.get('revenue'), previous.get('revenue')
    debt = latest.get('borrowings')
    profit, da, interest = (latest.get(k) for k in ('operating_profit','depreciation_amortization','interest'))
    return [
        debt * 10 > sales * 7 if debt is not None and sales is not None and sales > 0 else None,
        profit + da < interest if None not in (profit,da,interest) and interest > 0 else None,
        sales * 10 <= prior * 7 if sales is not None and prior is not None and prior > 0 else None,
    ]


def validate(firm, cutoff):
    allocation=firm.get('design_allocation')
    if allocation is not None:
        if not isinstance(allocation,dict) or firm['role']!='구매자' or firm.get('head_office_id'):
            raise ValueError('보험 시연 배분 기준은 구매자 본점에만 적용합니다.')
        rates=[allocation.get(k) for k in ('financePercent','tradePercent','receivablePercent')]
        if any(type(v) is not int or not 0<=v<=100 for v in rates) or sum(rates[:2])>100:
            raise ValueError('보험 시연 배분율을 확인하세요.')
        stamp=allocation.get('effective')
        if not isinstance(stamp,str) or date.fromisoformat(stamp).isoformat()!=stamp or stamp>cutoff:
            raise ValueError('보험 시연 배분 기준일을 확인하세요.')
    p = firm.get('design_profile')
    if p is None:
        return
    def money(v):
        return type(v) is int and 0 <= v <= 10**13
    if firm.get('head_office_id'):
        raise ValueError('보험 심사자료는 본점에서 관리하세요.')
    if not isinstance(p, dict) or p.get('origin') != 'reviewed':
        raise ValueError('보험 심사자료의 출처를 확인하세요.')
    stamp = p.get('effective')
    if not isinstance(stamp, str) or date.fromisoformat(stamp).isoformat() != stamp or not firm['created'] <= stamp <= cutoff:
        raise ValueError('보험 심사 기준일을 확인하세요.')
    if any(p.get(k) is not None and not money(p[k]) for k in MONEY_FIELDS):
        raise ValueError('보험금액·보증잔액은 0 이상의 정수 원으로 입력하세요.')
    pairs = p.get('pairUsed', {})
    if not isinstance(pairs, dict) or any(not money(v) for v in pairs.values()):
        raise ValueError('계약자별 기인수액을 확인하세요.')
    if p.get('buyerUsed') is not None and sum(pairs.values()) > p['buyerUsed']:
        raise ValueError('계약자별 기인수액 합계가 구매자 전체 기인수액을 초과합니다.')
    if all(p.get(k) is not None for k in ('usedRisk','used')) and p['usedRisk'] > p['used']:
        raise ValueError('위험기업 기인수액이 계약자 기인수 총액을 초과합니다.')
    relations = p.get('relationships', {})
    if not isinstance(relations,dict) or any(type(x) is not bool for x in relations.values()):
        raise ValueError('계약자별 관계기업 여부를 확인하세요.')
    flags = p.get('flags')
    if not isinstance(flags,list) or len(flags)!=FLAG_COUNT or any(x is not None and type(x) is not bool for x in flags):
        raise ValueError('보험 신용도 지표 7개를 확인하세요.')
    if p.get('exempt') is not None and type(p['exempt']) is not bool:
        raise ValueError('심사 확인 및 면세 여부를 확인하세요.')
    if p.get('discount') is not None and (type(p['discount']) not in (int,float) or p['discount'] not in (0,.1,.2)):
        raise ValueError('할인율을 확인하세요.')
    if p.get('screen','') not in ('', *SCREEN_VALUES) or not isinstance(p.get('reason',''),str):
        raise ValueError('추가 제외사유 판정을 확인하세요.')
    if p.get('screen') in ('deduct','exclude') and not p.get('reason','').strip():
        raise ValueError('제외 근거를 기록하세요.')


def make_contract(dataset, sample, evaluate_head=None):
    day = sample['as_of']
    periods = sorted(tuple(p) for p in sample['quarters'])
    if len(periods) != 4:
        raise ValueError('신고된 4분기 자료가 필요합니다.')
    firms = {f['id']: f for f in dataset['companies']}
    cid = sample['contractor_profile']['id']
    supply = invoiced = 0
    totals = defaultdict(int)
    for s in dataset['sales']:
        if s['contractor'] == cid and s['filed'] <= day:
            totals[s['buyer'],s['year'],s['quarter']] += s['total']
            if (s['year'],s['quarter']) in periods:
                supply += s['supply']
                invoiced += s['total']

    model,contract_totals,enabled=design_balances.calculate(dataset,day,financial_indicators)

    def profile(f, r):
        fs = [x for x in f['financials'] if x['available'] <= day]
        fs.sort(key=lambda x:x['year'])
        last = fs[-1] if fs else {}
        p = f.get('design_profile') or {}
        if p.get('effective','') > day:
            p = {}
        automatic = financial_indicators(fs)
        flags = list(p.get('flags', [None] * FLAG_COUNT))
        for i, value in enumerate(automatic):
            if value is not None:
                flags[i] = value
        insurance = {**p, 'flags': flags, 'riskChecked': True,
                     'financialFlags': automatic}
        if enabled:
            balances=contract_totals.get(f['id'],{}) if f['role']=='계약자' else model.get(f['id'],
                dict(finance=0,trade=0,buyerUsed=0,pairUsed={cid:0}))
            for k, value in balances.items():
                if k=='pairUsed':
                    insurance[k]={**value,**p.get(k,{})}
                elif insurance.get(k) is None:
                    insurance[k]=value
            insurance['scenario']=True
            insurance['reviewedFields']=[k for k in ('finance','trade','buyerUsed','used','usedRisk') if p.get(k) is not None]
            insurance['reviewedPair']=cid in p.get('pairUsed',{})
        established = f.get('established')
        insurance['exempt']=False
        insurance['unconfirmedCount']=flags.count(None)
        insurance['watch']=sum(x is True for x in flags)>=2
        insurance['discount']=0
        if established and established<=day:
            start, end = date.fromisoformat(established), date.fromisoformat(day)
            if (end.year-start.year, end.month, end.day) <= (7, start.month, start.day):
                insurance['discount']=.1
                if f.get('representative_birth') and f['representative_birth']<=day:
                    birth=date.fromisoformat(f['representative_birth'])
                    age=end.year-birth.year-int((end.month,end.day)<(birth.month,birth.day))
                    if age<=39:
                        insurance['discount']=.2
        return dict(code=f['id'],name=f['name'],bizNo=f['business_no'],grade=r['display_rating'],
                    pd=None if r['pd_1year'] is None else round(r['pd_1year']*100,10),
                    size=f['size'],revenue=last.get('revenue') if last.get('revenue') is not None else p.get('declaredRevenue'),
                    fiscal=last.get('year'),established=f.get('established'),insurance=insurance,
                    financial={k:last.get(k) for k in ('borrowings','revenue','operating_profit','interest','depreciation_amortization')})

    relations={(x['contractor'],x['buyer']):x.get('is_related_company') for x in dataset['links']}
    ratings={b['buyer_id']:b['rating'] for b in sample['buyers']}
    out=profile(firms[cid],sample['contractor'])
    if firms[cid].get('demo_purpose') in (1,2,3):out['demoPurpose']=firms[cid]['demo_purpose']
    out['representativeBirth']=firms[cid].get('representative_birth')
    if any(x.get('source')=='ccis_demo_reconstructed' and x['available']<=day for x in firms[cid]['financials']):
        out['simulatedFinancials']=True
    buyers=[]
    for b in sample['buyers']:
        site=firms[b['buyer_id']]
        head=firms[site.get('head_office_id') or site['id']]
        rating=ratings.get(head['id'])
        if rating is None:
            if evaluate_head is None:
                raise ValueError('거래 지점의 본점 등급이 필요합니다.')
            rating=evaluate_head(head)
        q=[totals[site['id'],y,period] for y,period in periods]
        if sum(q)!=b['annual_sales_vat_included']:
            raise ValueError('CCIS 분기별·연간 거래액이 일치하지 않습니다.')
        base=profile(head,rating)
        related=base['insurance'].get('relationships',{}).get(cid,relations.get((cid,site['id'])))
        buyers.append(dict(**base,siteCode=site['id'],siteName=site['name'],siteNo=site['business_no'],
                           industry=(head.get('ksic') or '')+(head.get('ksic_code') or ''),industryName=head.get('ksic_name'),
                           sector=head.get('ksic'),quarters=q,sales=sum(q),form=head.get('form'),status=head.get('status'),
                           location=head.get('headquarters'),head=site.get('head_office_id'),corp=head.get('corporate_no'),
                           companyConsent=b.get('company_consent'),repConsent=b.get('representative_consent'),
                           consentDate=b.get('consent_effective_on'),related=related is True))
    result = dict(**out,day=day,periods=periods,buyers=buyers,datasetId=dataset.get('dataset_id'))
    outflow=sum(b['sales'] for b in buyers)
    result['invoiceTotals']=dict(supply=supply, total=invoiced, linked=outflow, other=invoiced-outflow)
    rule=dataset.get('contractor_alignment',{}).get('accounts',{}).get(cid)
    if rule and rule['new']==out['revenue']==supply:
        result['alignedDemo']=True
    result['revision'] = sha256(json.dumps(result,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return result
