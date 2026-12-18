"""Source-linked training assumptions. Amounts are calculated at read time in KRW."""
from collections import defaultdict

# Identifiers refer to the supplied synthetic dataset only; rates are scenario inputs.
SAMPLE_ALLOCATION = {
    'B023': ('101-81-00281', 10, 0),
    'B007': ('101-81-00146', 0, 10),
    'B052': ('101-81-00530', 5, 5),
}


def install(dataset):
    if dataset.get('dataset_id') != 'demo-v019-seed42':
        return False
    changed = False
    for firm in dataset['companies']:
        key = SAMPLE_ALLOCATION.get(firm['id'])
        if key and firm.get('business_no') == key[0] and 'design_allocation' not in firm:
            firm['design_allocation'] = dict(effective='2026-12-07', financePercent=key[1],
                                             tradePercent=key[2], receivablePercent=1)
            changed = True
    return changed


def distribute(amount, weights):
    total = sum(weights.values())
    if not total:
        return {}
    allocated = {k: amount*v//total for k,v in weights.items()}
    order = sorted(weights,key=lambda k:(-(amount*weights[k]%total),k))
    for k in order[:amount-sum(allocated.values())]:
        allocated[k] += 1
    return allocated


def calculate(dataset, day, financial_indicators):
    firms = {f['id']: f for f in dataset['companies'] if not f['deleted'] and f['created']<=day}
    rules = {k:f['design_allocation'] for k,f in firms.items()
             if f.get('design_allocation') and f['design_allocation']['effective']<=day}
    if not rules:
        return {},{},False
    links = {(row['contractor'],row['buyer']) for row in dataset['links']}
    quarterly = defaultdict(lambda:defaultdict(lambda:defaultdict(int)))
    for row in dataset['sales']:
        owner,site = row['contractor'],row['buyer']
        if row['filed']>day or (owner,site) not in links or owner not in firms or site not in firms:
            continue
        head=firms[site].get('head_office_id') or site
        quarterly[owner][(row['year'],row['quarter'])][head] += row['total']
    weights=defaultdict(dict)
    for owner,periods in quarterly.items():
        for period in sorted(periods,reverse=True)[:4]:
            for head,amount in periods[period].items():
                weights[head][owner]=weights[head].get(owner,0)+amount
    buyers={}
    for head,rule in rules.items():
        f=firms[head]
        latest=max((s for s in f['financials'] if s['available']<=day),key=lambda s:s['year'],default={})
        exposures=[r for r in f['loans'] if r['month']<=day and r.get('available',r['month'])<=day]
        month=max((r['month'] for r in exposures),default=None)
        guaranteed=sum(r['guaranteed'] for r in exposures if r['month']==month) if month else None
        ar=latest.get('receivables')
        cover=ar*rule['receivablePercent']//100 if ar is not None else None
        pairs=distribute(cover,weights[head]) if cover is not None else {}
        buyers[head]=dict(finance=guaranteed*rule['financePercent']//100 if guaranteed is not None else None,
                          trade=guaranteed*rule['tradePercent']//100 if guaranteed is not None else None,
                          buyerUsed=cover,pairUsed=pairs,
                          trace=dict(**rule,month=month,guaranteed=guaranteed,year=latest.get('year'),receivables=ar,
                                     weights=weights[head],totalWeight=sum(weights[head].values())))
    contractor={}
    for owner in quarterly:
        used=risk=0
        complete=True
        for head,shares in weights.items():
            if owner not in shares:
                continue
            f=firms[head]
            p=f.get('design_profile') or {}
            if p.get('effective','')>day:
                p={}
            model=buyers.get(head)
            pair=p.get('pairUsed',{}).get(owner,model['pairUsed'].get(owner) if model else 0)
            if pair is None:
                complete=False
                continue
            used+=pair
            if not pair:
                continue
            flags=p.get('flags',[None]*7)
            auto=financial_indicators(sorted((s for s in f['financials'] if s['available']<=day),key=lambda s:s['year']))
            flags=[auto[i] if i<len(auto) and auto[i] is not None else v for i,v in enumerate(flags)]
            if f.get('ksic') in ('F','M','L','A') or p.get('screen')=='legal' or sum(x is True for x in flags)>=2:
                risk+=pair
        contractor[owner]=dict(used=used if complete else None,usedRisk=risk if complete else None)
    return buyers,contractor,True
