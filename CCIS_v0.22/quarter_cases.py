"""Synthetic partial-year invoices. Keep the real company names and all annual figures intact."""
from collections import defaultdict
from hashlib import sha256
import json

# Per contractor: first trade in Jan-Mar, Apr-Jun or Jul-Sep 2026 respectively.
CASES = {
    'C003': ('B069','B085','B026'),
    'C004': ('B086','B018','B013'),
    'C005': ('B056','B080','B014'),
    'C007': ('B043','B015','B090'),
    'C010': ('B057','B026','B071'),
}

def fingerprint(sales):
    return sha256(json.dumps(sales,sort_keys=True).encode()).hexdigest()

def redistribute(data):
    """For original demo records only. Keep VAT=floor(supply/10) for every invoice."""
    before=fingerprint(data['sales'])
    removed=set()
    for owner, buyers in CASES.items():
        for first, buyer in enumerate(buyers,1):
            ledger=sorted((s for s in data['sales'] if s['contractor']==owner and s['buyer']==buyer),
                          key=lambda s:(s['year'],s['quarter']))
            if [(r['year'],r['quarter']) for r in ledger]!=[(2025,4),(2026,1),(2026,2),(2026,3)]:
                raise ValueError('Expected original four quarters')
            if any(r['correction'] or r['vat']!=r['supply']//10 for r in ledger):
                raise ValueError('Unexpected invoice data')
            totals={k:sum(r[k] for r in ledger) for k in ('supply','vat','total','count')}
            kept=ledger[first:]
            weights=[r['supply'] for r in kept]
            def split(n):
                cumulative=[n*sum(weights[:i])//sum(weights) for i in range(len(weights)+1)]
                return [b-a for a,b in zip(cumulative,cumulative[1:])]
            residual=totals['supply']-10*totals['vat']
            for i,(r,vat,count) in enumerate(zip(kept,split(totals['vat']),split(totals['count']))):
                supply=10*vat+residual//len(kept)+int(i<residual%len(kept))
                if vat!=supply//10 or count<1:raise ValueError('Cannot reconcile '+owner+buyer)
                r.update(supply=supply,vat=vat,total=supply+vat,count=count)
            if any(sum(r[k] for r in kept)!=v for k,v in totals.items()):raise ValueError('Annual change')
            removed.update(id(s) for s in ledger[:first])
    data['sales']=[s for s in data['sales'] if id(s) not in removed]
    data['short_trade_demo']={'original':before,'updated':fingerprint(data['sales'])}

def migrate(data,template):
    # A user-edited ledger, another build or an already upgraded DB is never replaced.
    if data.get('dataset_id')!='demo-v019-seed42' or data.get('short_trade_demo'):return False
    rule=template.get('short_trade_demo',{})
    if rule.get('original')!=fingerprint(data['sales']):return False
    if template.get('presentation_seed'):
        # Upgrade old four-quarter seeds before applying the separate presentation migration.
        if data['links']!=template['links']:return False
        from copy import deepcopy
        prior=deepcopy(data)
        redistribute(prior)
        if prior['short_trade_demo']!=rule:return False
        data['sales']=prior['sales']
        data['short_trade_demo']=rule
        return True
    if rule.get('updated')!=fingerprint(template['sales']):return False
    if data['links']!=template['links']:return False
    data['sales']=template['sales']
    data['short_trade_demo']=rule
    return True

def owners(data,day):
    """Derive the display marker from filed, linked sales, consolidated by buyer."""
    active={f['id']:f for f in data['companies'] if not f['deleted'] and f['created']<=day}
    pairs={(l['contractor'],l['buyer']) for l in data['links']}
    periods=defaultdict(set)
    volume=defaultdict(lambda:defaultdict(int))
    for r in data['sales']:
        if r['filed']>day:continue
        cid,bid=r['contractor'],r['buyer']
        period=(r['year'],r['quarter'])
        periods[cid].add(period)
        if (cid,bid) not in pairs or bid not in active:continue
        f=active[bid]
        volume[cid,f.get('corporate_no') or f.get('head_office_id') or bid][period]+=r['total']
    windows={cid:sorted(qs)[-4:] for cid,qs in periods.items() if len(qs)>=4}
    return {cid for (cid,_),v in volume.items() if cid in windows and
            not v.get(windows[cid][0],0) and any(v.get(q,0)>0 for q in windows[cid][1:])}
