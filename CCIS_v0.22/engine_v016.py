"""Frozen v0.16 scoring engine; no database or API dependencies."""
from datetime import date
import calendar
def month(d,i):
 n=d.year*12+d.month-1-i; y,m=divmod(n,12);return date(y,m+1,calendar.monthrange(y,m+1)[1]).isoformat()
def ratio(a,b):return a/b if a is not None and b else None
def score(v,thresholds,high=True):
 if v is None:return 50
 return next((100-i*20 for i,t in enumerate(thresholds) if (v>=t if high else v<=t)),0)
# Required PRD statement fields; missing values are not confirmed zero.
FIN_GROUPS = (
 ('assets','liabilities','equity','current_assets','current_liabilities','cash','short_term_investments','receivables','inventory','other_current_assets','ppe','intangibles','investments','other_noncurrent_assets','accounts_payable','short_term_debt','current_portion_long_debt','other_current_liabilities','long_term_debt','bonds','other_noncurrent_liabilities','capital','capital_surplus','retained_earnings','other_equity','borrowings'),
 ('revenue','cost_of_sales','gross_profit','sga','operating_profit','interest_income','interest','other_nonoperating','pretax_income','tax','net_income'),
 ('cfo','cfi','cff','opening_cash','closing_cash','cash_change'))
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
