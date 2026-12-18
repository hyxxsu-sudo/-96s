import app
f=app.generate()['companies'][0]
a=app.benchmark_comparison(f,'2026-12-07'); assert a['status']=='reference_only' and len(a['metrics'])==5 and a['year']==2025
assert app.benchmark_comparison(f,'2026-06-01')['status']=='no_published_matching_year'
assert app.benchmark_comparison(next(f for f in app.generate()['companies'] if f['id']=='B100'),'2026-12-07')['status']=='no_financials'
print('PASS: benchmark matching year, publication cutoff, missing financials')
