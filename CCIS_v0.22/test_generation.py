import app, collections
for seed in (42,7,99):
 d=app.generate(seed); assert len(d['companies'])==115 and len(d['links'])==165 and len({l['buyer'] for l in d['links']})==105
 for f in d['companies']:
  for x in f['financials']:
   assert x['assets']==x['liabilities']+x['equity']; assert x['other_noncurrent_liabilities']>=0; assert x['closing_cash']-x['opening_cash']==x['cfo']+x['cfi']+x['cff']
  for x in f['loans']:
   assert x['balance']==x['secured']+x['unsecured']+x['guaranteed']; assert x['balance']<=x['limit']; assert x['opening_balance'] is None or x['opening_balance']+x['new_loan']-x['repayment']==x['balance']
 for x in d['sales']: assert x['total']==x['supply']+x['vat']
 ratings=[app.evaluate(f,d['as_of'],app.DEFAULT) for f in d['companies']]; assert collections.Counter(r['rating_type'] for r in ratings)=={'TV':85,'NTV':20,'NR':10}; assert ratings==[app.evaluate(f,d['as_of'],app.DEFAULT) for f in d['companies']]
 print(seed,dict(collections.Counter(r['display_rating'] for r in ratings)))
