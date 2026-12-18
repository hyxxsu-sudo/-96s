import app, copy
f=copy.deepcopy(next(f for f in app.generate()['companies'] if f['financials'] and f['industry']=='제조업'))
f['form']='법인'; f['financials']=[x for x in f['financials'] if x['year']<=2024]
a=app.industry_comparison(f,'2025-10-29'); assert a['status']=='reference_only' and len(a['metrics'])==5
assert app.industry_comparison(f,'2025-10-28')['status']!='reference_only'
f['form']='개인'; assert app.industry_comparison(f,'2025-10-29')['status']=='outside_population'
f['form']='법인';f['ksic']='G';assert app.industry_comparison(f,'2025-10-29')['status']!='reference_only'
print('PASS: industry matching, population, publication cutoff')
