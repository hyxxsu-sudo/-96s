import engine_v016
import ksic
import observations
import peer_reference
import interchange
import insurance_inputs
import design_inputs
import quarter_cases
import presentation_cases
import design_balances
import registration
import entities
from fastapi.responses import JSONResponse
import industry_quality
import time, math, json, random, sqlite3, os, hashlib, hmac, secrets, calendar
from datetime import date, timedelta
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
ROOT=Path(__file__).parent; DB=Path(os.environ.get('CCIS_DB', ROOT/'ccis.db')); app=FastAPI(title='CCIS prototype'); tokens={}; restricted_tokens=set(); SESSION_SECONDS=3600
DEFAULT={'cuts':[95,90,80,70,60,50,40,30,20,0],'TV':[.05,.1,.25,.5,1,2,4,8,15,35],'NTV':[1,2,3,4,6,8,12,15,22,35],'weights_tv':[.7,.25,.05],'weights_ntv':[.9,.1],'version':1}
def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init():
 with conn() as c:
  c.executescript('CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT); CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, company TEXT, payload TEXT); CREATE TABLE IF NOT EXISTS rating_snapshots(history_id INTEGER PRIMARY KEY, company_json TEXT NOT NULL, config_json TEXT NOT NULL); CREATE TABLE IF NOT EXISTS rating_engine_versions(history_id INTEGER PRIMARY KEY, engine_id TEXT NOT NULL);')
  observations.install(c)
  row=c.execute("SELECT v FROM kv WHERE k='dataset'").fetchone()
  if row:
   dataset=json.loads(row[0])
   changed=registration.assign(dataset)
   changed=entities.fill_demo_invoice_buyers(dataset) or changed
   old_numbers=[f.get('corporate_no') for f in dataset['companies']]
   entities.corporate_numbers(dataset['companies'])
   if dataset.get('dataset_id')=='demo-v019-seed42' and not any(f.get('head_office_id') for f in dataset['companies']):
    changed=entities.add_branches(dataset,existing_demo=True) or changed
   if dataset.get('dataset_id')=='demo-v019-seed42' and not any('is_related_company' in l for l in dataset['links']):
    insurance_inputs.add_demo_trade_cases(dataset)
    changed=True
   changed=design_balances.install(dataset) or changed
   changed=insurance_inputs.upgrade_demo(dataset) or changed
   if dataset.get('dataset_id')=='demo-v019-seed42' and not dataset.get('contract_financials_restored'):
    samples=json.loads((ROOT/'data.json').read_text(encoding='utf-8'))
    restored={f['id']:f for f in samples['companies'] if f['id'] in ('C009','C010')}
    for firm in dataset['companies']:
     template=restored.get(firm['id'])
     if (template and not firm['financials'] and firm['role']=='계약자'
         and firm.get('business_no')==template['business_no'] and firm['created']==template['created']):
      firm['financials']=[x for x in template['financials'] if x['available']<=dataset['as_of']]
    dataset['contract_financials_restored']=True
    changed=True
   if dataset.get('dataset_id')=='demo-v019-seed42' and not dataset.get('contractor_alignment'):
    sample=json.loads((ROOT/'data.json').read_text(encoding='utf-8'))
    meta=sample.get('contractor_alignment',{})
    templates={f['id']:f for f in sample['companies']}
    applied={}
    for firm in dataset['companies']:
     cid=firm['id']
     rule=meta.get('accounts',{}).get(cid)
     if not rule or firm['role']!='계약자':continue
     # Only migrate the original synthetic accounts, never an edited company or changed invoice ledger.
     digest=hashlib.sha256(json.dumps([firm['financials'],firm['loans']],sort_keys=True).encode()).hexdigest()
     supply=sum(r['supply'] for r in dataset['sales'] if r['contractor']==cid)
     if digest==rule['before'] and supply==rule['new'] and firm.get('business_no')==templates[cid].get('business_no'):
      for key in ('financials','loans'):firm[key]=templates[cid][key]
      applied[cid]=rule
    if applied:
     c.execute("INSERT INTO kv VALUES(?,?)",('backup_'+secrets.token_hex(8),row[0]))
     dataset['contractor_alignment']={**meta,'accounts':applied}
     changed=True
   if dataset.get('dataset_id')=='demo-v019-seed42' and not dataset.get('short_trade_demo'):
    sample=json.loads((ROOT/'data.json').read_text(encoding='utf-8'))
    if quarter_cases.migrate(dataset,sample):
     c.execute("INSERT INTO kv VALUES(?,?)",('backup_'+secrets.token_hex(8),row[0]))
     changed=True
   if dataset.get('dataset_id')=='demo-v019-seed42' and not dataset.get('presentation_seed'):
    sample=json.loads((ROOT/'data.json').read_text(encoding='utf-8'))
    if presentation_cases.migrate(dataset,sample):
     c.execute("INSERT INTO kv VALUES(?,?)",('backup_'+secrets.token_hex(8),row[0]))
     changed=True
   if changed or old_numbers!=[f.get('corporate_no') for f in dataset['companies']]:
    c.execute("UPDATE kv SET v=? WHERE k='dataset'",(json.dumps(dataset,ensure_ascii=False),))
def get(k,default=None):
 with conn() as c: r=c.execute('SELECT v FROM kv WHERE k=?',(k,)).fetchone()
 return json.loads(r[0]) if r else default
def put(k,v):
 with conn() as c:c.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(k,json.dumps(v,ensure_ascii=False)))
def password(p,s):return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),200000).hex()
def auth(request:Request,authorization:str=Header(default='')):
 t=authorization.removeprefix('Bearer ')
 if not authorization.startswith('Bearer ') or tokens.get(t,0)<=time.monotonic():
  tokens.pop(t,None);restricted_tokens.discard(t);raise HTTPException(401,'Authentication required')
 if t in restricted_tokens and request.url.path not in ('/api/password','/api/logout'):
  raise HTTPException(403,'초기 비밀번호를 변경한 뒤 로그인하세요.')
 return t
class Login(BaseModel):password:str
@app.post('/api/login')
def login(x:Login):
 p=get('password');
 if not p or not hmac.compare_digest(password(x.password,p['salt']),p['hash']):raise HTTPException(401,'Invalid password')
 t=secrets.token_urlsafe(32);tokens.update({t:time.monotonic()+SESSION_SECONDS})
 must_change=x.password=='ChangeMe-2026!'
 if must_change:restricted_tokens.add(t)
 return {'token':t,'must_change_password':must_change}
@app.post('/api/logout')
def logout(t=Depends(auth)):
 tokens.pop(t,None);restricted_tokens.discard(t);return {'ok':True}
@app.post('/api/password')
def change_password(x:dict,t=Depends(auth)):
 p=get('password');old=x.get('old');new=x.get('new')
 if not isinstance(old,str) or not hmac.compare_digest(password(old,p['salt']),p['hash']):raise HTTPException(403,'Invalid current password')
 if not isinstance(new,str) or not 12<=len(new)<=128 or new in (old,'ChangeMe-2026!'):raise HTTPException(422,'New password must be different and 12-128 characters')
 salt=secrets.token_hex(16);put('password',{'salt':salt,'hash':password(new,salt)});tokens.clear();restricted_tokens.clear();return {'ok':True}
def month(d,i):
 n=d.year*12+d.month-1-i; y,m=divmod(n,12);return date(y,m+1,calendar.monthrange(y,m+1)[1]).isoformat()
def generate_base(seed=42,as_of='2026-12-07'):
 r=random.Random(seed); d=date.fromisoformat(as_of); firms=[]; links=[]; sales=[]; industries=['제조업','도소매업','건설업','정보통신업','운수업','전문서비스업','사업지원업']; prefixes=['한결','서진','세온','다온','우림','이든','새빛','가온','해솔','푸른','온누리']; suffix=['정밀','유통','산업','기술','물류','솔루션','기공','개발','상사','시스템']
 for i in range(110):
  role='계약자' if i<10 else '구매자'; j=i if i<10 else i-10; typ=('TV' if j<8 else 'NTV') if i<10 else ('TV' if j<70 else 'NTV' if j<90 else 'NR'); q=r.random(); rev=int(r.uniform(5,500)*1e8); age=r.randint(1,30); cid=('C' if i<10 else 'B')+f'{j+1:03}'; fs=[]; loans=[]
  if role=='계약자' or typ=='TV':
   cash=0
   for y in range(d.year-3,d.year):
    if date(y+1,4,1)>d:continue
    revenue=int(rev*(1+(.28*q-.12))**(y-d.year+1)); assets=int(revenue*(1.35-.9*q)); equity=int(assets*(.03+.83*q)); debt=assets-equity; ca=int(assets*(.35+.3*q)); cl=int(debt*(.75-.35*q)); opening=cash; cash=int(ca*.25); op=int(revenue*(q*.28-.07)); interest=max(1,int(debt*(.07-.045*q))); net=op-interest; cfo=int(op*(.5+.6*q)); inv=-int(assets*.03); fin=cash-opening-cfo-inv
    fs.append({'year':y,'available':f'{y+1}-04-01','assets':assets,'liabilities':debt,'equity':equity,'current_assets':ca,'current_liabilities':cl,'cash':cash,'inventory':int(ca*.3),'receivables':int(ca*(.45-.3*q)),'borrowings':int(debt*(.85-.5*q)),'revenue':revenue,'operating_profit':op,'interest':interest,'net_income':net,'cfo':cfo,'cfi':inv,'cff':fin,'opening_cash':opening,'closing_cash':cash})
  if typ!='NR' and not (typ=='TV' and i%17==0):
   for k in range(12,0,-1):
    for bank in ['가상은행 A','가상은행 B','가상은행 C','가상은행 D'][:2+int(q*3)]:
     bal=int(rev*(.12+.2*(1-q))*(1+(12-k)*(.045-.07*q))); limit=int(bal/(.22+.76*(1-q))); overdue=int(bal*.025) if q<.13 and (k==1 or k%3==0) else 0
     loans.append({'month':month(d,k),'bank':bank,'balance':bal,'limit':limit,'overdue':overdue,'days':45 if overdue else 0,'secured':int(bal*(.15+.8*q)),'unsecured':bal-int(bal*(.15+.8*q))})
  if role=='계약자' and typ=='NTV':
   for statement in fs:
    statement['source']='ccis_demo_reconstructed'
  firms.append({'id':cid,'name':prefixes[i%11]+suffix[i//11]+' (가상)','role':role,'industry':industries[i%7],'business_no':'SYN-'+cid,'size':'중소기업' if i<10 or i%4 else '중견기업','age':age,'form':'개인' if i%7==0 else '법인','financials':fs,'loans':loans,'default':q<.035,'deleted':False,'created':f'{d.year-3}-01-01'})
 buyers=[f['id'] for f in firms[10:]];r.shuffle(buyers); offset=0
 for i,n in enumerate([5,8,12,15,20,7,10,25,18,30]):
  cid=f'C{i+1:03}'; bs=buyers[offset:min(offset+n,100)];offset+=len(bs);bs+=r.sample([b for b in buyers if b not in bs],n-len(bs)); links.extend({'contractor':cid,'buyer':b} for b in bs)
  f=firms[i]; revenue=f['financials'][-1]['revenue'] if f['financials'] else 3_000_000_000; others=[f'O{i+1:02}-{j+1:03}' for j in range(min(50,max(5,int(revenue/500_000_000))))]; customers=bs+others; weights=[r.uniform(.3,2) for _ in customers]; quarters=[]
  for z in range(12):
   m=d.year*12+d.month-1-z; y,mm=divmod(m,12)
   if mm not in (2,5,8,11):continue
   end=date(y,mm+1,calendar.monthrange(y,mm+1)[1]); filed=end+timedelta(days=25)
   if filed<=d:quarters.append((y,mm//3+1,filed.isoformat()))
  # extend lookback to ensure four filed quarters
  z=12
  while len(quarters)<4:
   y,mm=divmod(d.year*12+d.month-1-z,12);z+=1
   if mm in (2,5,8,11):quarters.append((y,mm//3+1,(date(y,mm+1,calendar.monthrange(y,mm+1)[1])+timedelta(days=25)).isoformat()))
  for y,q,fil in quarters[:4]:
   for b,w in zip(customers,weights):
    supply=int(revenue/4*w/sum(weights)*r.uniform(.85,1.15));vat=supply//10;sales.append({'contractor':cid,'buyer':b,'year':y,'quarter':q,'filed':fil,'supply':supply,'vat':vat,'total':supply+vat,'count':r.randint(1,20)})
 return {'seed':seed,'as_of':as_of,'companies':firms,'links':links,'sales':sales}
def generate(seed=42,as_of='2026-12-07'):
 d=generate_base(seed,as_of); r=random.Random(seed+17)
 for f in d['companies']:
  f.update(representative='가상대표 '+f['id'],corporate_no=None if f['form']=='개인' else 'SYN-CORP-'+f['id'],established=f"{max(1900,date.fromisoformat(as_of).year-f['age'])}-01-01", headquarters=r.choice(['서울','경기','부산','대전','인천','대구']),employees=r.randint(3,250),closing_month=12,product=f['industry']+' 관련 제품·서비스',status='정상',ksic={'제조업':'C','도소매업':'G','건설업':'F','정보통신업':'J','운수업':'H','전문서비스업':'M','사업지원업':'N'}[f['industry']])
  for x in f['financials']:
   ca=x['current_assets']; a=x['assets']; cl=x['current_liabilities']; l=x['liabilities']; e=x['equity']; rev=x['revenue']; op=x['operating_profit']; b=x['borrowings']; short=max(0,min(cl,max(b-(l-cl),b//2))); long=b-short; cost=int(rev*.65); gross=rev-cost
   x.update(short_term_investments=0,other_current_assets=ca-x['cash']-x['inventory']-x['receivables'],ppe=int((a-ca)*.8),intangibles=0,investments=0,other_noncurrent_assets=a-ca-int((a-ca)*.8),accounts_payable=(cl-short)//2,short_term_debt=short,current_portion_long_debt=0,other_current_liabilities=cl-short-(cl-short)//2,long_term_debt=long,bonds=0,other_noncurrent_liabilities=l-cl-long,capital=e//2,capital_surplus=0,retained_earnings=e-e//2,other_equity=0,cost_of_sales=cost,gross_profit=gross,sga=gross-op,interest_income=0,other_nonoperating=0,pretax_income=x['net_income'],tax=0,cash_change=x['closing_cash']-x['opening_cash'])
  prev={}
  for x in f['loans']:
   b=x['balance']; old=prev.get(x['bank']); delta=b-old if old is not None else None; prev[x['bank']]=b; guaranteed=min(b//5,x['secured']); secured=x['secured']-guaranteed; x.update(bank_type='은행',working_capital=b*7//10,facility=b-b*7//10,other=0,guaranteed=guaranteed,secured=secured,unsecured=b-guaranteed-secured,guarantor='가상보증기관',new_loan=max(0,delta) if delta is not None else None,repayment=max(0,-delta) if delta is not None else None,opening_balance=old,overdue_count=int(x['overdue']>0))
 for x in d['sales']:x.update(correction=0,buyer_business_no='SYN-'+x['buyer'])
 for i,f in enumerate(d['companies']):ksic.assign(f,i)
 insurance_inputs.add_demo_cases(d)
 registration.assign(d)
 entities.corporate_numbers(d['companies'])
 entities.add_branches(d)
 entities.fill_demo_invoice_buyers(d)
 insurance_inputs.add_demo_trade_cases(d)
 d['dataset_id']=secrets.token_hex(8)
 return d
def ratio(a,b):return a/b if a is not None and b else None
def score(v,thresholds,high=True):
 if v is None:return 50
 return next((100-i*20 for i,t in enumerate(thresholds) if (v>=t if high else v<=t)),0)
# Required PRD statement fields; missing values are not confirmed zero.
FIN_GROUPS = (
 ('assets','liabilities','equity','current_assets','current_liabilities','cash','short_term_investments','receivables','inventory','other_current_assets','ppe','intangibles','investments','other_noncurrent_assets','accounts_payable','short_term_debt','current_portion_long_debt','other_current_liabilities','long_term_debt','bonds','other_noncurrent_liabilities','capital','capital_surplus','retained_earnings','other_equity','borrowings'),
 ('revenue','cost_of_sales','gross_profit','sga','operating_profit','interest_income','interest','other_nonoperating','pretax_income','tax','net_income'),
 ('cfo','cfi','cff','opening_cash','closing_cash','cash_change'))
DATASET_SCHEMA = interchange.dataset_schema(FIN_GROUPS)
FIN_EQUATIONS = (
 ('assets',('liabilities','equity')),('assets',('current_assets','ppe','intangibles','investments','other_noncurrent_assets')),
 ('current_assets',('cash','short_term_investments','receivables','inventory','other_current_assets')),
 ('current_liabilities',('accounts_payable','short_term_debt','current_portion_long_debt','other_current_liabilities')),
 ('liabilities',('current_liabilities','long_term_debt','bonds','other_noncurrent_liabilities')),
 ('equity',('capital','capital_surplus','retained_earnings','other_equity')),
 ('borrowings',('short_term_debt','current_portion_long_debt','long_term_debt','bonds')),
 ('revenue',('cost_of_sales','gross_profit')),('gross_profit',('sga','operating_profit')),
 ('cash_change',('cfo','cfi','cff')),('closing_cash',('opening_cash','cash_change')),('closing_cash',('cash',)))
def financial_errors(x):
 errors=[]
 for group in FIN_GROUPS:
  for k in group:
   if x.get(k) is not None and type(x[k]) is not int:errors.append(k+': invalid amount')
 for lhs,rhs in FIN_EQUATIONS:
  if all(type(x.get(k)) is int for k in (lhs,*rhs)) and x[lhs]!=sum(x[k] for k in rhs):errors.append(lhs+': reconciliation')
 for lhs,terms in [('pretax_income',{'operating_profit':1,'interest_income':1,'interest':-1,'other_nonoperating':1}),('net_income',{'pretax_income':1,'tax':-1})]:
  if all(type(x.get(k)) is int for k in (lhs,*terms)) and x[lhs]!=sum(x[k]*v for k,v in terms.items()):errors.append(lhs+': reconciliation')
 return errors
def financial_complete(x):
 return all(type(x.get(k)) is int for group in FIN_GROUPS for k in group) and not financial_errors(x)
def checked_date(as_of,d,f=None):
 value=as_of if as_of is not None else d['as_of']
 try:
  if date.fromisoformat(value).isoformat()!=value:raise ValueError()
 except (ValueError,TypeError):raise HTTPException(422,'Invalid as_of')
 if value>d['as_of'] or (f is not None and value<f.get('created','')):raise HTTPException(422,'Date outside available company data')
 return value
def evaluate(f,d,cfg):
 fs=sorted([x for x in f['financials'] if x['available']<=d],key=lambda x:x['year']); ls=[x for x in f['loans'] if month(date.fromisoformat(d),12)<=x['month']<=d]; F=L=None; details={}; reasons=[]; B=.5*next((v for t,v in [(20,100),(10,90),(7,80),(5,70),(3,55),(1,35),(0,15)] if max(0,date.fromisoformat(d).year-int(f.get('established',d)[:4]))>=t),15)+.2*{'대기업':90,'중견기업':80,'중소기업':65}.get(f['size'],50)+.3*{'제조업':65,'도소매업':60,'건설업':45,'정보통신업':75,'운수업':55,'전문서비스업':75,'사업지원업':60}.get(f['industry'],50)
 fs=[x for x in fs if financial_complete(x)]
 if fs and fs[-1]['year'] != max(x['year'] for x in f['financials'] if x['available']<=d):fs=[]
 if fs:
  x=fs[-1]; p=fs[-2] if len(fs)>1 and fs[-2]['year']==x['year']-1 else None; a=x['assets']; e=x['equity']; rev=x['revenue']; ca=x['current_assets']; cl=x['current_liabilities']; debt=x['borrowings']; vals=[(ratio(x['liabilities'],e) if e>0 else 999,[.5,1,2,3,5],False,10),(ratio(e,a),[.6,.45,.3,.2,.1],True,8),(ratio(debt,a),[.1,.2,.35,.5,.7],False,7),(ratio(ca,cl),[2,1.5,1,.8,.5],True,12),(ratio(ca-x['inventory'],cl),[1.5,1.2,1,.7,.4],True,8),(ratio(x['operating_profit'],rev),[.15,.1,.05,.02,0],True,7),(ratio(x['net_income'],a),[.12,.08,.04,.01,0],True,5),(ratio(x['net_income'],rev),[.12,.08,.04,.01,0],True,3),(ratio(rev,p['revenue'])-1 if p and p['revenue'] else None,[.2,.1,.05,0,-.1],True,6),(ratio(a,p['assets'])-1 if p and p['assets'] else None,[.2,.1,.05,0,-.1],True,4),(ratio(rev,x['receivables']),[12,8,6,4,2],True,6),(ratio(rev,a),[2,1.5,1,.7,.3],True,4),(ratio(x['operating_profit'],x['interest']),[8,5,3,1.5,1],True,10),(ratio(x['cfo'],debt),[.5,.3,.15,.05,0],True,10)]; names=['debt_equity','equity_assets','borrowings_assets','current_ratio','quick_ratio','operating_margin','roa','net_margin','revenue_growth','asset_growth','receivables_turnover','asset_turnover','interest_coverage','cfo_debt']; details['financial']=[{'metric':n,'value':v,'absolute_score':score(v,t,h),'relative_proxy_score':score(v,[z*(1.1 if f['industry']=='제조업' else .95) for z in t],h),'weight':w} for n,(v,t,h,w) in zip(names,vals)]; F=sum(z['weight']*(.6*z['absolute_score']+.4*z['relative_proxy_score'])/100 for z in details['financial'])
 if ls:
  latest=max(x['month'] for x in ls); now=[x for x in ls if x['month']==latest]; bal=sum(x['balance'] for x in now); lim=sum(x['limit'] for x in now); ov=sum(x['overdue'] for x in now); days=max(x['days'] for x in now); first=[x for x in ls if x['month']==min(z['month'] for z in ls)]; growth=bal/max(1,sum(x['balance'] for x in first))-1; past=sum(x['overdue']>0 for x in ls if x['month']!=latest); concentration=max((sum(x['balance'] for x in now if x['bank']==b) for b in {x['bank'] for x in now}),default=0)/max(1,bal); unsecured=sum(x.get('unsecured',0) for x in now)/max(1,bal); repayments=sum(x.get('repayment') or 0 for x in ls); details['credit']={'delinquency':max(0,100-15*past-(80 if ov else 0)),'balance_change':score(growth,[.02,.1,.2,.4,.7],False),'utilization':score(ratio(bal,lim),[.3,.5,.65,.8,.95],False),'concentration':score(concentration,[.3,.5,.7,.85,1],False),'unsecured_mix':score(unsecured,[.1,.25,.4,.6,.8],False),'repayment':20 if ov else min(100,70+30*repayments/max(1,bal))}; L=sum(v*w for v,w in zip(details['credit'].values(),[.3,.2,.15,.1,.1,.15]))
 typ='TV' if F is not None else 'NTV' if L is not None else 'NR'; s=None; g=None
 if typ=='TV':
  w=cfg['weights_tv'];s=w[0]*F+w[1]*L+w[2]*B if L is not None else (w[0]*F+w[2]*B)/(w[0]+w[2])
 elif typ=='NTV':s=cfg['weights_ntv'][0]*L+cfg['weights_ntv'][1]*B
 if s is not None:
  g=next(i+1 for i,t in enumerate(cfg['cuts']) if s>=t)
  if L is None:g=max(g,3);reasons.append('여신 미확보')
  if L is not None and ov:
   row=0 if ov<1e6 else 1 if ov<1e7 else 2 if ov<5e7 else 3; col=0 if days<=7 else 1 if days<=30 else 2 if days<=90 else 3; rel=ov/max(1,fs[-1]['revenue'] if fs else bal)*100; cap=max([0]+[v for t,v in zip([.1,.5,1,2,5],[5,7,8,9,10]) if rel>=t]);g=max(g,[[0,6,8,10],[5,7,9,10],[6,8,10,10],[7,9,10,10]][row][col],cap);reasons.append('현재 연체')
  if f['default']:g=10;reasons.append('부실')
 if f['default'] and g is None:reasons.append('부실 정보 존재')
 return {'company_id':f['id'],'rating_type':typ,'rating_code':('F' if typ=='TV' else 'N')+str(g) if g else 'NR','display_rating':typ+str(g) if g else '무등급','score':round(s,4) if s is not None else None,'pd_1year':cfg[typ][g-1]/100 if g else None,'financial_score':F,'credit_score':L,'basic_score':B,'default_flag':f['default'],'reasons':reasons,'score_details':details,'as_of':d,'version':cfg['version']}
init()
if get('config') is None:put('config',DEFAULT)
if get('dataset') is None:put('dataset',json.loads((ROOT/'data.json').read_text(encoding='utf-8')))
if get('password') is None:
 salt=secrets.token_hex(16);put('password',{'salt':salt,'hash':password(os.environ.get('CCIS_PASSWORD','ChangeMe-2026!'),salt)})
def data():return get('dataset')
def inputs(connection=None):
 if connection is None:
  with conn() as c:return inputs(c)
 rows={row['k']:json.loads(row['v']) for row in connection.execute("SELECT k,v FROM kv WHERE k IN ('dataset','config')")}
 return rows['dataset'],rows['config']

def firm(cid):
 f=next((f for f in data()['companies'] if f['id']==cid and not f['deleted']),None)
 if not f:raise HTTPException(404,'Company not found')
 return f
def eligible_inputs(f, day):
 history={'consent_history':[row for row in f['consent_history'] if row['effective_on']<=day]} if 'consent_history' in f else {}
 return {**f, **history, **({'design_profile':None} if (f.get('design_profile') or {}).get('effective','')>day else {}), 'financials':[x for x in f['financials'] if x['available']<=day],
         'loans':[x for x in f['loans'] if x['month']<=day and x.get('available',x['month'])<=day]}

def rating(f,as_of=None):
 day=checked_date(as_of,data(),f)
 return evaluate(eligible_inputs(f,day),day,get('config'))
def industry_comparison(f, as_of):
 records=json.loads((ROOT/'industry_reference.json').read_text(encoding='utf-8'))
 fs=sorted([x for x in f['financials'] if x['available']<=as_of],key=lambda x:x['year'])
 if not fs:return {'status':'no_financials','metrics':[]}
 if f.get('form')!='법인':return {'status':'outside_population','metrics':[]}
 x=fs[-1]; ref=next((z for z in records['observations'] if z['ksic']==f.get('ksic') and f.get('industry')=='제조업' and z['year']==x['year'] and z['published']<=as_of),None)
 if not ref:return {'status':'no_published_matching_industry_year','metrics':[]}
 p=next((z for z in fs if z['year']==x['year']-1),{})
 def growth(k):
  v=ratio(x.get(k),p.get(k));return v-1 if v is not None else None
 values={'revenue_growth':growth('revenue'),'asset_growth':growth('assets'),'operating_margin':ratio(x.get('operating_profit'),x.get('revenue')),'debt_equity':ratio(x.get('liabilities'),x.get('equity')) if (x.get('equity') or 0)>0 else None,'borrowings_assets':ratio(x.get('borrowings'),x.get('assets'))}
 return {'status':'reference_only','scope':records['scope'],'source':records['source'],'year':x['year'],'published':ref['published'],'metrics':[{'metric':k,'company':v,'reference':ref[k],'difference':v-ref[k] if v is not None else None} for k,v in values.items()]}
@app.get('/api/companies/{cid}/industry-benchmark',dependencies=[Depends(auth)])
def industry_benchmark(cid:str,as_of:str=None):
 f=firm(cid);return industry_comparison(f,checked_date(as_of,data(),f))
def benchmark_comparison(f, as_of):
 records=json.loads((ROOT/'benchmark.json').read_text(encoding='utf-8'))
 available=[x for x in records['observations'] if x['published']<=as_of]
 fs=sorted([x for x in f['financials'] if x['available']<=as_of],key=lambda x:x['year'])
 if not fs:return {'status':'no_financials','metrics':[]}
 x=fs[-1]; ref=next((z for z in available if z['year']==x['year']),None)
 if not ref:return {'status':'no_published_matching_year','metrics':[]}
 p=next((z for z in fs if z['year']==x['year']-1),{})
 def growth(k):
  v=ratio(x.get(k),p.get(k));return v-1 if v is not None else None
 values={'revenue_growth':growth('revenue'),'asset_growth':growth('assets'),'operating_margin':ratio(x.get('operating_profit'),x.get('revenue')),'debt_equity':ratio(x.get('liabilities'),x.get('equity')) if (x.get('equity') or 0)>0 else None,'borrowings_assets':ratio(x.get('borrowings'),x.get('assets'))}
 return {'status':'reference_only','scope':records['scope'],'source':records['url'],'year':x['year'],'published':ref['published'],'metrics':[{'metric':k,'company':v,'reference':ref[k],'difference':v-ref[k] if v is not None else None} for k,v in values.items()]}
@app.get('/api/companies/{cid}/benchmark',dependencies=[Depends(auth)])
def benchmark(cid:str,as_of:str=None):return benchmark_comparison(firm(cid),checked_date(as_of,data(),firm(cid)))
@app.get('/api/ksic/quality',dependencies=[Depends(auth)])
def ksic_quality():
 return industry_quality.audit(data())
@app.get('/api/ksic',dependencies=[Depends(auth)])
def ksic_catalog(scope:str='sample'):
 if scope=='all':return list(ksic.full_catalog())
 if scope!='sample':raise HTTPException(422,'Unknown catalog scope')
 return [dict(industry=industry,**ksic.record(industry,code,'user_entered')) for industry,(_,_,codes) in ksic.CATALOG.items() for code in codes]
@app.get('/api/companies',dependencies=[Depends(auth)])
def companies(as_of:str=None):
 d,config=inputs(); as_of=checked_date(as_of,d)
 return list_ratings(d,config,as_of)

def list_ratings(d,config,as_of):
 short=quarter_cases.owners(d,as_of)
 return [{**({'includes_short_trade':True} if f['id'] in short else {}),**{k:v for k,v in f.items() if k not in ('financials','loans','consent_history')},**evaluate(eligible_inputs(f,as_of),as_of,config),**insurance_inputs.source_fields(f,as_of)} for f in d['companies'] if not f['deleted'] and f.get('created','')<=as_of]
@app.get('/api/companies/{cid}',dependencies=[Depends(auth)])
def detail(cid:str,as_of:str=None):
 d=data()
 f=next((row for row in d['companies'] if row['id']==cid and not row['deleted']),None)
 if f is None:raise HTTPException(404,'Company not found')
 day=checked_date(as_of,d,f)
 if f['role']=='계약자' and cid in quarter_cases.owners(d,day):f={**f,'includes_short_trade':True}
 if as_of is None:return {**f,**insurance_inputs.source_fields(f,day)}
 result=eligible_inputs(f,day)
 return {**result,**insurance_inputs.source_fields(f,day)}
@app.post('/api/companies/{cid}/resident-number',dependencies=[Depends(auth)])
def reveal_resident_number(cid:str,as_of:str=None):
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  d=json.loads(c.execute("SELECT v FROM kv WHERE k='dataset'").fetchone()[0])
  f=next((r for r in d['companies'] if r['id']==cid and not r['deleted']),None)
  if not f:raise HTTPException(404,'기업을 찾을 수 없습니다.')
  day=checked_date(as_of,d,f)
  for cutoff in (day,d['as_of']):
   fields=insurance_inputs.source_fields(f,cutoff)
   if f.get('form')!='개인' or not (fields['company_consent'] is True and fields['representative_consent'] is True):
    raise HTTPException(403,'기업과 대표자 정보제공동의가 모두 필요합니다.')
  c.execute("INSERT OR IGNORE INTO kv VALUES('demo_identity_secret',?)",(json.dumps(secrets.token_hex(32)),))
  key=bytes.fromhex(json.loads(c.execute("SELECT v FROM kv WHERE k='demo_identity_secret'").fetchone()[0]))
  return JSONResponse({'number':entities.demo_resident_number(f,key)},headers={'Cache-Control':'no-store'})
@app.get('/api/companies/{cid}/financials',dependencies=[Depends(auth)])
def financials(cid:str,as_of:str=None):return detail(cid,as_of)['financials']
@app.get('/api/companies/{cid}/credit-exposures',dependencies=[Depends(auth)])
def loans(cid:str,as_of:str=None):return detail(cid,as_of)['loans']
@app.get('/api/companies/{cid}/rating',dependencies=[Depends(auth)])
def ratings(cid:str,as_of:str=None):return rating(firm(cid),as_of)
@app.get('/api/contractors/{cid}/insurance-data',dependencies=[Depends(auth)])
def insurance(cid:str,as_of:str=None):
 d,cfg=inputs()
 return insurance_snapshot(cid,as_of,d,cfg)

def insurance_snapshot(cid,as_of,d,cfg):
 active={f['id']:f for f in d['companies'] if not f['deleted']}; f=active.get(cid)
 if f is None or f['role']!='계약자':raise HTTPException(404,'Contractor not found')
 as_of=checked_date(as_of,d,f); rows=[s for s in d['sales'] if s['contractor']==cid and s['filed']<=as_of]; quarters=sorted({(s['year'],s['quarter']) for s in rows},reverse=True)[:4]; totals={}
 for row in rows:
  if (row['year'],row['quarter']) in quarters:totals[row['buyer']]=totals.get(row['buyer'],0)+row['total']
 buyer_rows=[]
 for link in d['links']:
  buyer=active.get(link['buyer'])
  if link['contractor']!=cid or buyer is None or buyer['created']>as_of:continue
  buyer_rows.append({'buyer_id':buyer['id'],'company':buyer['name'],**insurance_inputs.source_fields(buyer,as_of),
                     'is_related_company':link.get('is_related_company'),
                     'annual_sales_vat_included':totals.get(buyer['id'],0),
                     'rating':evaluate(eligible_inputs(buyer,as_of),as_of,cfg)})
 return {'schema_version':'2.1','currency':'KRW','dataset_id':d.get('dataset_id'),
         'contractor':evaluate(eligible_inputs(f,as_of),as_of,cfg),
         'contractor_profile':{'id':f['id'],'name':f['name'],**insurance_inputs.source_fields(f,as_of)},
         'buyers':buyer_rows,'as_of':as_of,'quarters':quarters,
         'complete_four_quarters':len(quarters)==4}
@app.get('/api/companies/{cid}/design-evidence',dependencies=[Depends(auth)])
def design_evidence(cid:str,as_of:str=None):
 d=data()
 firms={f['id']:f for f in d['companies'] if not f['deleted']}
 f=firms.get(cid)
 if f is None:raise HTTPException(404,'기업을 찾을 수 없습니다.')
 day=checked_date(as_of,d,f)
 head=firms[f.get('head_office_id') or cid]
 buyers,owners,scenario=design_balances.calculate(d,day,design_inputs.financial_indicators)
 fs=sorted((r for r in head['financials'] if r['available']<=day),key=lambda r:r['year'])
 p=head.get('design_profile') or {}
 if p.get('effective','')>day:p={}
 return {'head':head['id'],'as_of':day,'record':p,'scenario':scenario,'model':buyers.get(head['id'],owners.get(head['id'])),
         'fiscal':fs[-1]['year'] if fs else None,'flags':design_inputs.financial_indicators(fs)}

@app.get('/api/contractors/{cid}/design-inputs',dependencies=[Depends(auth)])
def insurance_design(cid:str,as_of:str=None):
 d,cfg=inputs()
 snapshot=insurance_snapshot(cid,as_of,d,cfg)
 day=snapshot['as_of']
 try:
  return design_inputs.make_contract(d,snapshot,lambda f:evaluate(eligible_inputs(f,day),day,cfg))
 except ValueError as e:
  raise HTTPException(422,str(e))

@app.get('/api/contractors/{cid}/sales',dependencies=[Depends(auth)])
def sales(cid:str,as_of:str=None):
 d=data()
 day=checked_date(as_of,d)
 return [s for s in d['sales'] if s['contractor']==cid and s['filed']<=day]
@app.get('/api/companies/{cid}/purchase-invoices',dependencies=[Depends(auth)])
def purchase_invoices(cid:str,as_of:str=None):
 d=data()
 companies={f['id']:f for f in d['companies']}
 f=companies.get(cid)
 if not f or f['deleted']:raise HTTPException(404,'기업을 찾을 수 없습니다.')
 day=checked_date(as_of,d,f)
 return [{**s,'contractor_name':companies[s['contractor']]['name']} for s in d['sales']
         if s['buyer']==cid and s['filed']<=day]
@app.get('/api/contractors/{cid}/buyers',dependencies=[Depends(auth)])
def buyers(cid:str,as_of:str=None):return insurance(cid,as_of)['buyers']
@app.post('/api/ratings/evaluate',dependencies=[Depends(auth)])
def run(x:dict):
 d=data(); cfg=get('config'); f=next((f for f in d['companies'] if f['id']==x.get('id') and not f['deleted']),None)
 if f is None:raise HTTPException(404,'Company not found')
 as_of=checked_date(x.get('as_of'),d,f)
 with conn() as c:return save_rating(c,f,as_of,cfg,d.get('dataset_id'),x.get('reason','개별 평가'))
def save_rating(c,f,as_of,cfg,dataset_id,reason):
 f=eligible_inputs(f,as_of)
 result=engine_v016.evaluate(f,as_of,cfg);result['dataset_id']=dataset_id;result['evaluated_at']=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat();result['change_reason']=reason
 cur=c.execute('INSERT INTO history(company,payload) VALUES (?,?)',(f['id'],json.dumps(result,ensure_ascii=False)))
 hid=cur.lastrowid
 c.execute('INSERT INTO rating_snapshots VALUES (?,?,?)',(hid,json.dumps(f,ensure_ascii=False),json.dumps(cfg,ensure_ascii=False)))
 c.execute('INSERT INTO rating_engine_versions VALUES (?,?)',(hid,'v0.16'))
 return {**result,'history_id':hid,'snapshot_available':True}
@app.post('/api/ratings/evaluate-all',dependencies=[Depends(auth)])
def allrun(x:dict):
 d=data(); cfg=get('config'); as_of=checked_date(x.get('as_of'),d)
 with conn() as c:
  return [save_rating(c,f,checked_date(as_of,d,f),cfg,d.get('dataset_id'),x.get('reason','개별 평가')) for f in d['companies'] if not f['deleted'] and f.get('created','')<=as_of]
@app.get('/api/history',dependencies=[Depends(auth)])
def history():
 with conn() as c:return [{**json.loads(r['payload']),'history_id':r['id'],'snapshot_available':bool(r['snapshot'])} for r in c.execute('SELECT h.id,h.payload,s.history_id AS snapshot FROM history h LEFT JOIN rating_snapshots s ON h.id=s.history_id ORDER BY h.id DESC')]
@app.get('/api/history/{hid}/snapshot',dependencies=[Depends(auth)])
def snapshot(hid:int):
 with conn() as c:r=c.execute('SELECT h.payload,s.company_json,s.config_json,e.engine_id FROM history h JOIN rating_snapshots s ON h.id=s.history_id LEFT JOIN rating_engine_versions e ON h.id=e.history_id WHERE h.id=?',(hid,)).fetchone()
 if not r:raise HTTPException(404,'Snapshot unavailable (legacy or unknown history)')
 original=json.loads(r['payload']); f=json.loads(r['company_json']); cfg=json.loads(r['config_json']); replay=evaluate(f,original['as_of'],cfg)
 archived=engine_v016.evaluate(f,original['as_of'],cfg) if r['engine_id']=='v0.16' else None
 return {'engine_id':r['engine_id'],'archived_replay':archived,'matches_archived_engine':all(original.get(k)==v for k,v in archived.items()) if archived is not None else None,'history_id':hid,'original':original,'company':f,'config':cfg,'replayed':replay,'matches_current_engine':all(original.get(k)==v for k,v in replay.items())}
@app.get('/api/export',dependencies=[Depends(auth)])
def export():
 d,cfg=inputs()
 return {**d,'ratings':list_ratings(d,cfg,d['as_of']),'config':cfg}
@app.post('/api/regenerate',dependencies=[Depends(auth)])
def regen(x:dict):
 try:
  day=x.get('as_of','2026-12-07')
  if date.fromisoformat(day).isoformat()!=day:raise ValueError()
  dataset=generate(int(x.get('seed',42)),day)
  method=x.get('method','legacy')
  if method not in ('legacy','bok2024_margin'):raise ValueError('Unknown generation method')
  matched=peer_reference.apply_margin_scenario(dataset) if method=='bok2024_margin' else 0
 except (TypeError,ValueError,OverflowError) as e:raise HTTPException(422,str(e) or 'Invalid seed or date')
 replace_dataset(dataset)
 return {'ok':True,'method':method,'calibrated_statements':matched}

def replace_dataset(dataset):
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  c.execute("INSERT INTO kv SELECT ?,v FROM kv WHERE k='dataset'",('backup_'+secrets.token_hex(8),))
  c.execute("UPDATE kv SET v=? WHERE k='dataset'",(json.dumps(dataset,ensure_ascii=False),))
@app.get('/api/config',dependencies=[Depends(auth)])
def config():return get('config')
@app.post('/api/config',dependencies=[Depends(auth)])
def updateconfig(x:dict):
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  old=json.loads(c.execute("SELECT v FROM kv WHERE k='config'").fetchone()[0])
  if 'version' in x and x['version']!=old['version']:raise HTTPException(409,'모형 버전이 변경되었습니다. 다시 열어 주세요.')
  new={**old,**x,'version':old['version']+1};
  for k,n in [('cuts',10),('TV',10),('NTV',10),('weights_tv',3),('weights_ntv',2)]:
   if not isinstance(new[k],list) or len(new[k])!=n or any(type(v) not in (int,float) or not math.isfinite(v) for v in new[k]):raise HTTPException(422,'Invalid numeric array: '+k)
  if new['weights_tv'][0]+new['weights_tv'][2]<=0 or new['TV'][-1]!=new['NTV'][-1] or any(a>=b for a,b in zip(new['TV'][:-1],new['NTV'][:-1])):raise HTTPException(422,'Invalid cross-model policy')
  if len(new['cuts'])!=10 or new['cuts'][-1]!=0 or any(a<=b for a,b in zip(new['cuts'],new['cuts'][1:])) or new['cuts'][0]>100 or any(len(new[k])!=10 or any(not 0<=v<=100 for v in new[k]) or any(a>b for a,b in zip(new[k],new[k][1:])) for k in ['TV','NTV']) or new['NTV'][0]!=new['TV'][4] or any(abs(sum(new[k])-1)>1e-8 or any(v<0 for v in new[k]) for k in ['weights_tv','weights_ntv']):raise HTTPException(422,'Invalid model configuration')
  for key,value in [('config_version_'+str(old['version']),old),('config_previous',old),('config',new)]:
   c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))
  return new
def mutate_company(cid,x,creating=False,expected=None):
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  d=json.loads(c.execute("SELECT v FROM kv WHERE k='dataset'").fetchone()[0]); before=json.dumps(d,ensure_ascii=False)
  f=next((f for f in d['companies'] if f['id']==cid),None)
  if creating:
   if f is not None:raise HTTPException(409,'Duplicate ID')
   f={'financials':[],'loans':[],'age':1,'size':'중소기업','industry':'기타','default':False,'deleted':False,'created':d['as_of'],**x};d['companies'].append(f)
  else:
   if f is None or f['deleted']:raise HTTPException(404,'Company not found')
   if expected is not None and expected!=company_revision(f):raise HTTPException(409,'기업 정보가 변경되었습니다. 다시 열어 주세요.')
   if any(k in x and x[k]!=f.get(k) for k in ('id','created')):raise HTTPException(422,'Immutable identity or creation date')
   if x.get('form',f.get('form'))!=f.get('form') and f.get('business_no_synthetic') and 'business_no' not in x:
    f.pop('business_no',None)
    f.pop('business_no_synthetic',None)
   if 'business_no' in x and x['business_no']!=f.get('business_no'):
    f.pop('business_no_synthetic',None)
   f.update(x)
  try:
   if 'established' in x:
    if not x['established']:
     f.pop('established',None)
    else:
     start, end = date.fromisoformat(x['established']), date.fromisoformat(d['as_of'])
     f['age'] = end.year-start.year-int((end.month,end.day)<(start.month,start.day))
   if 'ksic_code' in x:
    f.update(ksic.record(f['industry'],x['ksic_code'],'user_entered'))
   ksic.validate(f,required=creating or 'industry' in x)
   entities.corporate_numbers(d['companies'])
   entities.sync_branches(d,f)
   validate_dataset(d)
  except (ValueError,KeyError,TypeError,OverflowError,ZeroDivisionError,AttributeError,IndexError) as e:raise HTTPException(422,str(e))
  c.execute('INSERT INTO kv VALUES (?,?)',('backup_'+secrets.token_hex(8),before))
  c.execute("UPDATE kv SET v=? WHERE k='dataset'",(json.dumps(d,ensure_ascii=False),))
  return f
@app.post('/api/companies',dependencies=[Depends(auth)])
def add(x:dict):
 if not isinstance(x.get('id'),str):raise HTTPException(422,'Company ID required')
 return mutate_company(x['id'],x,True)
@app.patch('/api/companies/{cid}',dependencies=[Depends(auth)])
def patch(cid:str,x:dict,if_match:str=None):return mutate_company(cid,x,expected=if_match)
@app.delete('/api/companies/{cid}',dependencies=[Depends(auth)])
def delete(cid:str,if_match:str=None):return mutate_company(cid,{'deleted':True},expected=if_match)
@app.get('/',response_class=HTMLResponse)
def home():return (ROOT/'index.html').read_text(encoding='utf-8')

# Dataset interchange: validate before any database write.
def validate_dataset(raw):
 import re
 def require(ok,msg):
  if not ok: raise ValueError(msg)
 def integer(v): return type(v) is int
 def iso(v): return isinstance(v,str) and date.fromisoformat(v).isoformat()==v
 interchange.check(DATASET_SCHEMA,raw)
 require(isinstance(raw,dict),'Dataset must be an object')
 d={k:raw[k] for k in ('seed','as_of','companies','links','sales')}
 require(iso(d['as_of']),'Invalid as_of')
 require(all(isinstance(d[k],list) for k in ('companies','links','sales')),'Invalid collections')
 registration.assign(d)
 entities.fill_demo_invoice_buyers(d)
 registration.validate(d['companies'])
 entities.corporate_numbers(d['companies'])
 entities.validate(d['companies'])
 ids={}
 for f in d['companies']:
  cid=f['id']; require(isinstance(cid,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',cid) and cid not in ids,'Invalid or duplicate company ID')
  require(f['role'] in ('계약자','구매자') and all(isinstance(f[k],str) for k in ('name','industry','size')) and type(f['default']) is bool and type(f['deleted']) is bool and iso(f['created']),'Invalid company '+cid)
  require(isinstance(f['financials'],list) and isinstance(f['loans'],list),'Invalid company records')
  ksic.validate(f)
  insurance_inputs.validate_history(f,d['as_of'])
  design_inputs.validate(f,d['as_of'])
  for field in ('established','representative_birth'):
   if f.get(field):
    require(iso(f[field]) and f[field]<=d['as_of'],'설립일과 대표자 생년월일을 확인하세요.')
  ids[cid]=f; years=set(); months=set()
  for x in f['financials']:
   require(integer(x['year']) and x['year'] not in years and iso(x['available']) and x['available']<=d['as_of'],'Invalid financial period '+cid); years.add(x['year'])
   require(x.get('depreciation_amortization') is None or (integer(x['depreciation_amortization']) and x['depreciation_amortization']>=0),'감가상각비·무형자산상각비를 확인하세요.')
   require(x['year']<=int(x['available'][:4]),'Financial received before reporting year '+cid)
   require(not financial_errors(x),'Financial detail reconciliation '+cid+': '+', '.join(financial_errors(x)))
   for keys in [('assets','liabilities','equity'),('closing_cash','opening_cash','cfo','cfi','cff')]:
    require(all(x.get(k) is None or integer(x[k]) for k in keys),'Invalid financial amount')
    if all(x.get(k) is not None for k in keys):
     require((x[keys[0]]==sum(x[k] for k in keys[1:])) if len(keys)==3 else (x[keys[0]]-x[keys[1]]==sum(x[k] for k in keys[2:])),'Financial reconciliation '+cid)
  periods={x['year']:x for x in f['financials']}
  for year,record in periods.items():
   opening=record.get('opening_cash'); closing=periods.get(year-1,{}).get('closing_cash')
   if opening is not None and closing is not None:require(opening==closing,'Cash rollforward '+cid)
  balances={}
  for x in sorted(f['loans'],key=lambda item:item['month']):
   old=balances.get(x['bank'])
   if old and old['month']==month(date.fromisoformat(x['month']),1) and x.get('opening_balance') is not None:
    require(old['balance']==x['opening_balance'],'Monthly loan rollforward '+cid)
   balances[x['bank']]=x
   if 'available' in x:require(iso(x['available']) and x['month']<=x['available']<=d['as_of'],'Invalid loan receipt date')
   key=(x['month'],x['bank']); require(iso(x['month']) and x['month']<=d['as_of'] and key not in months,'Invalid loan period'); months.add(key)
   require(all(integer(x[k]) and x[k]>=0 for k in ('balance','limit','overdue','days','secured','unsecured','guaranteed')),'Invalid loan amount')
   require(x['balance']==x['secured']+x['unsecured']+x['guaranteed'] and x['overdue']<=x['balance']<=x['limit'],'Loan reconciliation '+cid)
   if x.get('opening_balance') is not None: require(x.get('new_loan') is not None and x.get('repayment') is not None and x['opening_balance']+x['new_loan']-x['repayment']==x['balance'],'Loan rollforward')
 for f in d['companies']:
  profile=f.get('design_profile') or {}
  for owner in set(profile.get('relationships',{})) | set(profile.get('pairUsed',{})):
   require(owner in ids and ids[owner]['role']=='계약자','보험자료의 계약자 ID를 확인하세요.')
 pairs=set()
 for l in d['links']:
  a,b=l['contractor'],l['buyer']; require(a in ids and b in ids and ids[a]['role']=='계약자' and ids[b]['role']=='구매자' and (a,b) not in pairs,'Invalid trade link'); pairs.add((a,b))
 seen=set()
 for x in d['sales']:
  a,b=x['contractor'],x['buyer']; key=(a,b,x['year'],x['quarter']); require(a in ids and ids[a]['role']=='계약자' and ((a,b) in pairs or (isinstance(b,str) and re.fullmatch(r'O[0-9]+-[0-9]+',b))) and key not in seen,'Invalid sales link'); seen.add(key)
  require(integer(x['year']) and x['quarter'] in (1,2,3,4) and iso(x['filed']) and x['filed']<=d['as_of'],'Invalid sales period')
  require(all(integer(x[k]) and x[k]>=0 for k in ('supply','vat','total','count')) and x['total']==x['supply']+x['vat'],'Sales reconciliation')
 cfg=get('config')
 for f in d['companies']: evaluate(f,d['as_of'],cfg)
 if 'generation_method' in raw:
  require(raw['generation_method'] in ('legacy','bok2024_margin'),'Unknown generation method')
  d['generation_method']=raw['generation_method']
 d['dataset_id']=secrets.token_hex(8)
 return d
@app.post('/api/import',dependencies=[Depends(auth)])
def import_dataset(raw:dict,preview:bool=True):
 try: d=validate_dataset(raw)
 except (ValueError,KeyError,TypeError,OverflowError,ZeroDivisionError,AttributeError,IndexError) as e: raise HTTPException(422,str(e))
 result={'companies':len(d['companies']),'links':len(d['links']),'sales':len(d['sales']),'preview':preview}
 if not preview:
  replace_dataset(d)
  result['dataset_id']=d['dataset_id']
 return result

@app.get('/api/companies/{cid}/peer-reference', dependencies=[Depends(auth)])
def peer_data(cid:str, as_of:str=None):
 f=firm(cid)
 return peer_reference.comparisons(f, checked_date(as_of,data(),f))

@app.get('/api/references/dart', dependencies=[Depends(auth)])
def dart_reference(as_of:str=None):
 day=checked_date(as_of,data())
 sample=json.loads((ROOT/'dart_reference.json').read_text(encoding='utf-8'))
 return [sample] if sample['published']<=day else []

@app.get('/api/observations', dependencies=[Depends(auth)])
def recorded_observations(before:int=None):
 with conn() as c:return observations.list_recent(c,before)

@app.get('/api/observations/{oid}/companies/{cid}', dependencies=[Depends(auth)])
def observed_company(oid:int,cid:str,as_of:str=None):
 with conn() as c:obs=observations.get(c,oid)
 if not obs:raise HTTPException(404,'Observation not found')
 d=obs['dataset']
 f=next((r for r in d['companies'] if r['id']==cid and not r['deleted']),None)
 if f is None:raise HTTPException(404,'Company unavailable in this observation')
 day=checked_date(as_of,d,f)
 source=eligible_inputs(f,day)
 return dict(observation_id=oid,recorded_at=obs['recorded_at'],dataset_id=d.get('dataset_id'),
             dataset_as_of=d['as_of'],engine_id=obs['engine_id'],company=source,config=obs['config'],
             rating=engine_v016.evaluate(source,day,obs['config']))

app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')

@app.get('/api/dataset-info', dependencies=[Depends(auth)])
def dataset_info():
 d=data()
 return {k:d.get(k) for k in ('dataset_id','seed','as_of')}

def company_revision(f):
 return hashlib.sha256(json.dumps(f,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

@app.get('/api/companies/{cid}/edit-data', dependencies=[Depends(auth)])
def edit_data(cid:str):
 f=firm(cid)
 return {'revision':company_revision(f),'company':f}

@app.get('/api/import-schema', dependencies=[Depends(auth)])
def import_schema():
 return DATASET_SCHEMA.model_json_schema()
