"""Deterministic presentation seed. Never synthesize transactions on a live request."""
from collections import defaultdict
import hashlib, json, random

# Relative annual order sizes, before quarterly seasonality and reconciliation.
MAJOR = {
 'C008': {'B036':19.6,'B037':16.1,'B063':11.9,'B071':9.2,'B035':8.1,'B065':6.4,'B001':5.1,'B078':3.7},
 'C010': {'B028':22.1,'B035':16.9,'B014':12.0,'B063':9.2,'B031':5.4,'B105':2.1,'B066':4.8,'B104':1.6,'B026':5.0},
 'C009': {'B020':24.1,'B041':17.2,'B013':12.6,'B034':10.4,'B032':8.3,'B083':5.1,'B018':3.6},
}
PURPOSE={'C008':1,'C010':2,'C009':3}
# Preserve shared exposure weights (including head/branch pairs) for every other applicant.
LOCKED={'B007','B102','B052','B103','B023','B101'}
DATES=[(2025,4),(2026,1),(2026,2),(2026,3)]

def digest(d):
    return hashlib.sha256(json.dumps([d[k] for k in ('companies','links','sales')],sort_keys=True).encode()).hexdigest()

def rebuild(d):
    assert d['dataset_id']=='demo-v019-seed42' and not d.get('presentation_seed')
    before=digest(d)
    firms={x['id']:x for x in d['companies']}
    drop=set()
    for cid,major in MAJOR.items():
        rng=random.Random('2026-12-16:'+cid)
        firm=firms[cid]
        firm['demo_purpose']=PURPOSE[cid]
        firm['employees']={'C008':99,'C009':9,'C010':12}[cid]
        firm['product']={'C008':'업무용 컴퓨터 및 산업용 단말기','C009':'냉장·냉동 육류 도매','C010':'공장·창고 신축 및 증축'}[cid]
        records=defaultdict(list)
        for r in d['sales']:
            if r['contractor']==cid:records[r['buyer']].append(r)
        weights={}
        for bid,rows in sorted(records.items()):
            if bid in LOCKED: continue
            assert all(r['supply']//10==r['vat'] and not r['correction'] for r in rows)
            # Small customers include intermittent orders and seasonal repeat purchases.
            other=bid.startswith('O')
            amount=major.get(bid)
            if amount is None:
                if cid=='C008':amount=rng.uniform(.055,.29) if other else rng.uniform(.16,.59)
                elif cid=='C009':amount=rng.uniform(.42,1.28) if other else rng.uniform(.48,1.28)
                else:amount=rng.uniform(.15,.61) if other else rng.uniform(.16,.63)
            # Some repeat accounts remain immediately below the 2% threshold.
            shoulders={'C008':{'B006':1.53,'B044':1.07,'B055':.87},
                       'C010':{'B017':1.52,'B057':1.19,'B051':.98},
                       'C009':{'B074':1.51,'B025':1.26}}
            amount=shoulders[cid].get(bid,amount)
            rows.sort(key=lambda r:(r['year'],r['quarter']))
            slots=list(range(len(rows)))
            if bid not in major and len(rows)==4 and not firms.get(bid,{}).get('head_office_id'):
                # Existing customers have first-quarter activity. Keep their initial order.
                miss=rng.choices([0,1,2],[.34,.44,.22])[0]
                for k in rng.sample([1,2,3],miss):
                    drop.add(id(rows[k]));slots.remove(k)
            vol=(.32 if cid=='C010' else .16) if bid in major else .43
            seasonal=[rng.uniform(1-vol,1+vol) for _ in slots]
            if cid=='C010' and bid in major and len(slots)==4:
                seasonal[rng.randrange(4)]*=1.62
            for i,v in zip(slots,seasonal):
                weights[id(rows[i])]=amount*v/sum(seasonal)
        for period in DATES:
            allq=[r for bid,rows in records.items() if bid not in LOCKED for r in rows if (r['year'],r['quarter'])==period]
            supply=sum(r['supply'] for r in allq)
            vat=sum(r['vat'] for r in allq)
            residual=supply-10*vat
            active=[r for r in allq if id(r) not in drop]
            assert 0<=residual<=9*len(active),(cid,period,residual,len(active))
            total=sum(weights[id(r)] for r in active)
            parts=[vat*weights[id(r)]/total for r in active]
            taxes=[int(v) for v in parts]
            for i in sorted(range(len(parts)),key=lambda i:taxes[i]-parts[i])[:vat-sum(taxes)]:taxes[i]+=1
            ones=[0]*len(active)
            for _ in range(residual):
                i=rng.choice([j for j,n in enumerate(ones) if n<9]);ones[i]+=1
            for r,v,y in zip(active,taxes,ones):
                value=10*v+y
                if r['buyer'] in major:
                    lo,hi={'C008':(6,20),'C009':(12,34),'C010':(1,5)}[cid]
                else:lo,hi=(1,2) if cid=='C010' else (1,5)
                r.update(supply=value,vat=v,total=value+v,count=rng.randint(lo,hi))
            assert sum(r['supply'] for r in active)==supply and sum(r['vat'] for r in active)==vat
    d['sales']=[r for r in d['sales'] if id(r) not in drop]
    d['presentation_seed']={'before':before,'after':digest(d)}

def migrate(d,sample):
    if d.get('dataset_id')!='demo-v019-seed42' or d.get('presentation_seed'):return False
    marker=sample.get('presentation_seed',{})
    if marker.get('before')!=digest(d) or marker.get('after')!=digest(sample):return False
    d['companies']=sample['companies']
    d['sales']=sample['sales']
    d['presentation_seed']=marker
    return True
